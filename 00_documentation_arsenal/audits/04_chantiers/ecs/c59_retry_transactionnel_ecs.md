# Chantier ECS (C59) — Retry transactionnel de la consigne ECS : rendre le rattrapage d'un timeout sûr et effectif

| Champ | Valeur |
|---|---|
| **Chantier** | Corriger l'orchestrateur de retry de la consigne ECS (`dhw_setpoint`) pour qu'un timeout de confirmation pendant un cycle soit rattrapé **sans jamais** produire une consigne fausse, obsolète ou hors cycle. |
| **Domaine** | ECS (exécution transactionnelle via l'écrivain souverain). Contrat générique impliqué : `contrats/boiler/retry_transactionnel.md`. |
| **Statut** | **Ouvert (2026-11-04) — cadrage livré : constats, architecture cible A + B + C validée dans son principe par l'opérateur, arbitrages AR-1 à AR-7 rendus (§5.1 ; AR-2 sous condition), amendements contractuels proposés et en attente de relecture.** Implémentation de l'architecture cible **non autorisée** à ce stade (§11). **Seule exception : correctif ciblé D10 (Lot 0-bis, 2026-11-22, §13), demandé par l'opérateur après l'incident du jour — contrat `application_consigne.md` V1.3, script bridge, checker T17 ; fusionné et déployé le 2026-11-22, chemin nominal validé en L4.** **Le 2026-12-28, le propriétaire a accepté de réparer le retry existant, par trois modifications seulement (§14) ; les Lots 1 et 2 restent soumis à son accord.** |
| **Priorité** | P1 — un cycle ECS peut échouer sans rattrapage (constaté) ; le mécanisme actuel peut, par lecture du code, appliquer une valeur fausse (boost) ou une consigne haute hors cycle (chemin watchdog). |
| **Ouvert le** | 2026-11-04, sur décision de l'opérateur, à la suite de l'incident du jour (§1). |
| **Registre** | Ligne **C59**, ① Actifs, [`REGISTRE_CHANTIERS.md`](../../REGISTRE_CHANTIERS.md). Ce document est la source faisant foi. |
| **Dépendances** | Aucune. Disjoint de **C48** (convergence documentaire Boilerack). Le chauffage (`heating_setpoint`) possède son propre orchestrateur de retry, **hors périmètre** : aucun amendement ne doit le modifier (§6.1). |

---

## 1. Incident déclencheur (2026-11-04)

Un cycle ECS ponctuel planifié de l'après-midi n'a pas chauffé l'eau. Traces relevées en lecture
seule dans Home Assistant ; détail horodaté hors dépôt :
`arsenal-runtime/analyses/c59_incident_ecs_20261104/traces_incident.md` (niveau **L3**).

1. Le cycle demande 46 °C (ballon à 30,7 °C). À l'échéance locale de 15 s, l'ACK lu vaut `accepted`
   (état transitoire) : aucun ACK terminal corrélé. Le bridge conclut en *timeout local HA*.
2. `ecs_appliquer_consigne_confirmee` lit ce statut **sans corrélation** et le rabat sur `timeout`.
   Le cycle ferme la session (`ecs_cycle_session_close` vide `input_text.ecs_target_temp_session`) et s'arrête.
3. L'armement du retry s'est déclenché dans la même milliseconde, a lu la consigne de session
   (46) **avant** son vidage, et a démarré le timer de 30 s.
4. À l'expiration, le déclenchement exige une consigne de session valide : elle est vide. Abandon
   **silencieux**, `retry_pending` laissé à `on`, aucun état terminal.
5. La commande a néanmoins été exécutée : la **télémétrie** de consigne passe à une valeur ≠ 10
   environ 52 s après l'émission, hors cycle. Le gardien hors cycle la ramène à 10 °C
   (comportement conforme). Le ballon gagne à peine 1,3 °C.

   *Rectificatif (instruction du 2026-11-04, §12).* Une version antérieure de ce point disait que
   la chaudière avait appliqué la consigne « environ 52 s après la commande ». Ce n'est pas
   établi. `binary_sensor.ecs_chauffe_en_cours_local` ne mesure pas une chauffe : il vaut
   « consigne télémétrée ≠ 10 » (`12_template_sensors/ecs/chauffe_en_cours.yaml`, l. 36-41).
   L'instant d'écriture dans la chaudière est seulement **borné** : après l'émission, au plus tard
   à l'arrivée de la télémétrie (+52 s).

---

## 2. Constats sur le runtime actuel

Référence : `origin/main` = `6a5c83c3`. « Observé » = établi par les traces du §1 ; « lecture » =
établi par lecture du code, non observé.

| Réf | Constat | Établi par |
|---|---|---|
| **D1** | Timeout sur **consigne haute** : la fermeture de session du cycle vide la consigne que le retry relira ; le retry s'arme puis s'abandonne à l'expiration. | Observé |
| **D2** | Timeout sur **retour basse** (10 °C) : même mécanique que D1. Si le retry pouvait aller au bout, il réémettrait la **consigne de session (haute)** au lieu de 10 °C. | Lecture |
| **D3** | Timeout sur **boost** : le script boost ne ferme pas la session. Le retry **peut aller au bout** et émet la consigne de session (`effective_target_int`), **inférieure** au boost demandé. Il s'exécute en parallèle de l'attente thermique du cycle ; une étape suivante du cycle peut alors trouver le bridge occupé (`mode: single`) et voir son appel ignoré. | Lecture |
| **D4** | Chemin **watchdog** : le watchdog appelle le bridge à 10 °C, éteint `ecs_cycle_en_cours` mais ne vide pas la consigne de session. Sur timeout, le retry peut réémettre la **consigne haute hors cycle** — contraire à l'invariant « aucune consigne haute hors cycle » (`contrats/ecs/09`). Le gardien hors cycle ne la corrige que si `ecs_pipeline_en_cours` est aussi à `off`. | Lecture |
| **D5** | Un abandon à l'expiration (condition fausse) laisse `retry_pending = on` et `attempt1_id` renseigné : **aucun état terminal**. L'incohérence ne se résorbe qu'à la transaction suivante, quelle qu'elle soit. | Observé (15:40:45 → 15:41:12) |
| **D6** | Une tentative 2 **sans transaction** (no-op « consigne déjà appliquée », ou arrêt en précheck) n'écrit jamais le helper de requête : `retry_count` reste à 1, `attempt1_id` reste renseigné, aucun retry ne peut plus s'armer. La transaction suivante, quelle qu'elle soit, est ensuite **prise à tort pour la tentative 2** (journal « retry réussi » ou « épuisé » erroné), puis le compteur revient à 0. | Lecture |
| **D7** | `ecs_appliquer_consigne_confirmee` conclut sur `sensor.boiler_ack_dhw_set_setpoint_status` **sans corrélation** au `request_id` (le bridge ne le lui transmet pas). C'est contraire au « contrat de sortie » de `application_consigne.md` (« L'appelant qui ne peut pas corréler ne peut pas conclure »). Après un no-op du bridge, elle lit le statut d'une transaction antérieure. | Lecture ; le 2026-11-04, lecture non corrélée de `accepted` |
| **D8** | Le **no-op local** du bridge (« Consigne ECS déjà appliquée ») n'est décrit par **aucun contrat**. Il repose sur une lecture de télémétrie (`sensor.boiler_dhw_setpoint`) et ne produit aucun ACK. | Lecture |
| **D9** | Hors cycle (gardien hors cycle, gardien post-prélèvement, sortie de panne), la consigne de session est vide : chaque timeout journalise « ECS retry bloqué ». Le retry ne sert jamais ces appelants ; il ne produit que du bruit. | Lecture |
| **D10** | Une **erreur** levée par `mqtt.publish` (ex. `Unauthorized`, utilisateur non administrateur) interrompt le bridge **après** l'écriture du helper et **avant** sa libération. L'erreur remonte aux appelants (`confirmee`, cycle) : la fermeture de session, qui vide aussi le helper, n'est pas atteinte. Le précheck « helper résiduel » fait ensuite avorter **tous** les appels suivants : ECS bloquée sans limite de durée. D7 masque le blocage (`applied` lu sur l'ACK précédent). | Observé le 2026-11-22 (§13) |

**Rectificatif.** Lors du diagnostic initial (2026-11-04), il a été affirmé que le retry ECS « ne
peut s'exécuter sur aucun chemin ». C'est **inexact** : il peut aller au bout sur les chemins boost
(D3) et watchdog (D4), avec une valeur fausse. Le défaut est donc plus grave qu'un rattrapage
inopérant : une correction partielle, ou le statu quo, laisse actif un chemin dangereux.

---

## 3. Exigences de l'opérateur (2026-11-04)

Validées : ouverture de C59 ; principe de la correction globale **A + B + C**, jugée indissociable.
**Non validée : l'implémentation.**

| Réf | Exigence |
|---|---|
| **EX-A1** | La persistance d'une consigne ne vaut jamais autorisation de l'exécuter. |
| **EX-A2** | À l'expiration, le retry vérifie que la décision reste valide, que son exécution est autorisée et qu'aucune transaction plus récente ne l'a rendue obsolète. |
| **EX-A3** | Vérifier explicitement la compatibilité avec le §6 et le §11.10 du contrat de retry. |
| **EX-B1** | Attente bornée du cycle avant de conclure à l'échec. |
| **EX-B2** | Preuve de succès fiable, y compris en cas d'ACK `applied` tardif ou lorsqu'une nouvelle transaction « n'est pas nécessaire ». |
| **EX-B3** | Le cycle ne reprend que sur une confirmation cohérente avec sa décision courante. |
| **EX-C1** | Nettoyage systématique, notamment à la fermeture de session. |
| **EX-C2** | Toute tentative aboutit à un état terminal explicite : succès, échec, annulation ou expiration. |
| **EX-C3** | Aucun chemin ne laisse `retry_count`, `retry_pending` ou les identifiants transactionnels incohérents. |
| **EX-C4** | Distinguer l'annulation du retry dans HA de l'exécution tardive d'une commande déjà acceptée par la chaudière. |
| **EX-T** | Tests couvrant au minimum les dix scénarios du §8 (T01–T10). |
| **EX-G** | Le gardien conserve intégralement son rôle et ses invariants de sécurité. |

---

## 4. Architecture cible

### 4.1 Vue d'ensemble

```
cycle / boost ──(target, contexte)──► confirmee ──écrit──► intention { id, v, ctx, etat=emise, ts }
                                         │
                                         ├─► bridge (T1) ──retour──► { resultat, request_id, commandable }
                                         │
                                         └──écrit──► intention { …, etat=<resultat>, rid, cmd }
                                                          │ etat == timeout
                                                          ▼
                              orchestrateur de retry : armement → (timer 30 s) → déclenchement
                                   │ revalide la décision, puis bridge (T2) avec la valeur courante
                                   ▼
                              retry_etat ∈ { succes, echec, annule, expire, non_eligible }
                                                          ▲
cycle / boost ── sur timeout ── attendre l'issue (≤ 90 s) ┘ ── poursuit uniquement sur `succes`
```

Trois changements indissociables :

- **A — Intention** : la valeur du retry vient d'une décision publiée et revalidée, plus de la session.
- **B — Attente** : le cycle attend l'issue terminale du retry de *sa* décision avant de conclure.
- **C — Clôture** : chaque épisode de retry se termine dans un état terminal explicite et cohérent.

### 4.2 A — L'intention de consigne

**Entité.** `input_text.ecs_intention_consigne` (nouveau, `max: 255`, sans `initial`). Contenu :
un objet JSON écrit **atomiquement** (une seule écriture par transition, donc aucun état
intermédiaire visible) :

| Champ | Sens |
|---|---|
| `id` | identifiant unique de l'intention (8 hexadécimaux, nouveau à chaque appel) |
| `v` | consigne décidée (°C, entier) |
| `ctx` | contexte transmis par l'appelant (`consigne_haute`, `boost`, `retour_basse`, …) |
| `etat` | `emise` puis le résultat terminal T1 : `applied` / `rejected` / `timeout` / `aborted` |
| `rid` | `request_id` de T1, renseigné à la conclusion |
| `cmd` | commandabilité du rôle à la clôture de T1 (`on` / `off`) — exigée par `script_executif.md` §10 |
| `ts` | instant UTC de l'émission |

**Écrivain unique** : `script.ecs_appliquer_consigne_confirmee`, deux écritures par appel
(avant l'appel au bridge, puis à sa conclusion). C'est déjà l'unique chemin d'application
utilisé par le cycle et le boost. **Les gardiens ne l'utilisent pas et ne sont pas modifiés** (EX-G).

**Lecteurs** : l'orchestrateur de retry et le script d'attente (§4.4). **Aucun automatisme ne
déclenche une action à partir de l'intention.** La seule réaction est l'armement, qui exige une
conclusion `timeout` *et* l'éligibilité complète du §4.3. L'intention est un enregistrement, pas
une commande (EX-A1).

**Périmètre du retry ECS (arbitrage AR-1).** Seules les intentions émises **par un cycle vivant** sont
retryables : contextes `consigne_haute`, `boost` ou `retour_basse`, **et**
`script.chauffage_ecs_cycle` en cours, **et** `ecs_cycle_en_cours = on`. Les retours à 10 °C hors
cycle (gardien hors cycle, gardien post-prélèvement, watchdog, sortie de panne) en sont exclus.
Ils disposent déjà de leur propre redondance : double tentative, détection persistante du gardien
hors cycle, alerte. La sortie de panne utilise `contexte = retour_basse` hors cycle : c'est le
critère « cycle vivant », pas le contexte, qui l'exclut.

### 4.3 L'orchestrateur de retry et sa machine d'états

**État d'épisode.** `input_select.ecs_retry_etat` (nouveau, sans `initial`) :

| Classe | Valeurs |
|---|---|
| repos | `inactif` (jamais armé depuis la création) |
| en cours | `arme`, `attente_commandabilite`, `emis` |
| terminales | `succes`, `echec`, `annule`, `expire`, `non_eligible` |

Compléments : `input_text.ecs_retry_intention_id` (intention servie par l'épisode) et
`input_text.ecs_retry_motif` (motif de l'état terminal, vocabulaire fermé, §6.1 annexe).
`retry_pending`, `retry_count`, `timer.ecs_retry`, `attempt1_id` et `attempt2_id` sont conservés
(contrat §8, checker T16).

**Invariant de cohérence (EX-C3), vrai hors des instants d'écriture :**

- `retry_pending = on` ⇔ `retry_etat ∈ {arme, attente_commandabilite}` ;
- `timer.ecs_retry` actif ⇒ `retry_etat = arme` ;
- `retry_count = 1` ⇔ `retry_etat = emis` ;
- `retry_etat` terminal ⇒ `retry_pending = off`, `retry_count = 0`, timer inactif.

Ordre d'écriture : `ecs_retry_intention_id` d'abord, `ecs_retry_etat` **en dernier**. Un lecteur qui
voit un état terminal voit donc un épisode entièrement refermé.

**Transitions (écrivain = l'automatisation indiquée ; ensembles de valeurs disjoints).**

| De | Événement | Garde | Vers | Écrivain |
|---|---|---|---|---|
| repos / terminal | intention passe à `etat = timeout` | éligibilité E1–E5 vraie, `cmd = on` | `arme` (timer 30 s) | armement |
| repos / terminal | idem | éligibilité vraie, `cmd = off` | `attente_commandabilite` | armement |
| repos / terminal | idem | une garde E1–E5 fausse | `non_eligible` (+ motif) | armement |
| `attente_commandabilite` | commandabilité → `on` | — | `arme` (timer 30 s) | reprise |
| `arme` | fin du timer | validité V1–V6 vraie | `emis` → appel bridge T2 | déclenchement |
| `arme` | fin du timer | V1 ou V2 ou V5 fausse | `annule` (+ motif) | déclenchement |
| `arme` | fin du timer | V3 fausse | `expire` | déclenchement |
| `arme` | fin du timer | V4 fausse (rôle non commandable) | `attente_commandabilite` | déclenchement |
| `emis` | retour du bridge T2 | `applied` | `succes` | déclenchement |
| `emis` | retour du bridge T2 | `rejected` / `timeout` / `aborted` | `echec` (+ motif) | déclenchement |
| `arme` / `attente_commandabilite` | nouvelle écriture non vide du helper de requête | — | `annule` / `nouvelle_execution` | état |
| `arme` / `attente_commandabilite` | `ecs_cycle_en_cours` → `off` | — | `annule` / `cycle_ferme` | état |
| tout état en cours | démarrage de Home Assistant | — | `annule` / `redemarrage` | état |

**Éligibilité à l'armement (E1–E5)** : E1 `etat = timeout` ; E2 `ctx ∈ {consigne_haute, boost,
retour_basse}` ; E3 `script.chauffage_ecs_cycle = on` et `ecs_cycle_en_cours = on` ; E4 aucun épisode
en cours ; E5 `retry_count = 0`. Les conclusions `rejected` et `aborted` n'arment jamais
(contrat §3, interdictions absolues).

**Validité à l'expiration (V1–V6), dans cet ordre (EX-A2)** :

- **décision toujours valide** :
  - V1 : l'intention est lisible et son `id` est égal à `ecs_retry_intention_id`, donc aucune décision plus récente ;
  - V2 : `script.chauffage_ecs_cycle = on` et `ecs_cycle_en_cours = on`, donc le décideur est vivant et la consigne ne peut pas être haute hors cycle ;
  - V3 : l'âge de l'intention est d'au plus 120 s ;
- **exécution autorisée** :
  - V4 : `binary_sensor.boiler_commandable_dhw_setpoint = on` ;
  - V6 : `retry_count = 0` ;
- **aucune transaction plus récente** :
  - V5 : le helper de requête est vide, **et** le dernier `request_id` d'ACK observé vaut `attempt1_id` ou est absent.

**Valeur émise en T2** : `intention.v`, lue à l'expiration après V1–V6. Ce n'est jamais la
consigne de session, et jamais un payload rejoué : nouveau `request_id`, nouveaux `ts` et `expires_at`.

### 4.4 B — L'attente du cycle et la preuve de succès

Dans le cycle (consigne haute, retour basse) et dans le boost, lorsque l'exécuteur rend `timeout`,
l'appelant invoque **`script.ecs_attendre_issue_retry`** (nouveau, lecture seule) avec l'`id` de son
intention. Ce script attend au plus **90 s** (arbitrage AR-3) que `ecs_retry_intention_id` vaille
cet `id` **et** que `ecs_retry_etat` soit terminal. Il rend l'issue, ou `delai_depasse`.

- **Cycle, consigne haute ou retour basse** : poursuite **uniquement** si l'issue est `succes` ;
  sinon fermeture de session et arrêt, comme aujourd'hui.
- **Boost** : l'issue est journalisée ; le boost reste non bloquant, comme aujourd'hui.

Pendant l'attente, la session reste ouverte et `ecs_cycle_en_cours = on` : le gardien hors cycle
reste inhibé, comme pendant tout cycle. Les invariants du gardien sont inchangés (EX-G). Le
cycle étant bloqué, sa décision ne peut pas changer : l'intention reste sa décision courante.

**Ce qui vaut preuve de succès (EX-B2, EX-B3).** Exclusivement `retry_etat = succes`, qui n'est
écrit que lorsque le bridge rend `applied` pour T2. Cet `applied` est corrélé par construction :
le bridge conclut sur `status` ∧ `request_id`. T2 porte en outre la valeur de l'intention attendue
par le cycle, émise après revalidation V1–V6.

**Ce qui ne vaut pas preuve, et pourquoi :**

- **La consigne observée égale à la consigne visée.** C'est une validation par télémétrie,
  interdite par `mqtt_ack_ha.md` §10.2 et §11.1. Le critère évoqué au premier diagnostic est
  **abandonné**.
- **Un `applied` tardif de T1.** Un ACK reçu après la clôture locale est ignoré strictement
  (`script_executif.md` §11, `mqtt_ack_ha.md` §7). Le cas est couvert sans le consommer : T2 réécrit
  la même valeur, et c'est son ACK corrélé qui prouve.
- **« Pas besoin de nouvelle transaction »** (consigne déjà conforme). Aucun ACK n'existe alors, donc
  aucune preuve n'est possible. La cible fait que **T2 est toujours une vraie transaction** :
  suppression du no-op local du bridge, arbitrage AR-2. Le cas « déjà conforme » devient un cas
  nominal, prouvé par l'ACK de T2.

### 4.5 C — Clôture, annulation et exécution tardive

- Chaque épisode se termine dans l'un des cinq états terminaux, avec un motif (EX-C2). Les chemins
  qui, aujourd'hui, ne produisent pas de transaction (no-op, arrêt en précheck) rendent désormais un
  résultat explicite du bridge. Le déclenchement le reçoit et referme l'épisode (corrige D5, D6).
- **Fermeture de session.** `ecs_cycle_session_close` **n'est pas modifié**. C'est l'orchestrateur
  qui réagit au passage `ecs_cycle_en_cours → off` et annule l'épisode en cours (EX-C1). Les états
  du retry gardent ainsi un écrivain unique, et le contrat de fermeture de session (« ne modifier
  aucune autre entité ») reste intact.
- **Annulation ≠ rétractation (EX-C4).** Annuler un retry signifie seulement : *HA n'émettra plus
  de T2*. Cela ne retire **jamais** une commande déjà acceptée par l'écrivain souverain (T1, ou T2
  déjà émise). Son exécution tardive reste possible, comme le 2026-11-04. Elle est couverte :
  - hors cycle, par le gardien hors cycle (inchangé) ;
  - dans un cycle, par les étapes suivantes du cycle (retour basse final).
  
  Le motif d'annulation et `attempt1_id` / `attempt2_id`, conservés pour le post-mortem, permettent
  de relier une chauffe tardive à sa transaction d'origine.
- **Redémarrage.** Les scripts ne survivent pas à un redémarrage : aucune décision de cycle ne peut
  donc rester valide. Au démarrage, tout épisode en cours passe à `annule` / `redemarrage`. C'est
  vrai aussi pour `emis` : l'issue de T2 est alors inconnue, et le motif le dit. Aucun T2 n'est émis
  après un redémarrage.

### 4.6 Compatibilité avec le contrat de retry (EX-A3)

- **§6 — « valeur décidée au moment du retry, jamais la valeur de la tentative 1 ».** La cible lit, à
  l'expiration, la décision **publiée par la couche décision**, et la **revalide** (V1–V3). Le payload
  de T1 n'est jamais rejoué : nouveau `request_id`, nouvelle échéance. La valeur de T2 est égale à
  celle de T1 parce que la décision est inchangée (le cycle est bloqué dans son attente), pas parce
  que T1 est rejouée. Toute nouvelle décision produit une nouvelle intention, qui invalide le retry
  (V1). C'est le modèle déjà appliqué par le chauffage, qui lit `sensor.chauffage_mode_commande` à
  l'expiration.
  
  **Écart de lettre** : le §6 dit « relance le chemin décisionnel amont ». Une lecture de la décision
  revalidée n'est pas une relance. Un amendement de clarification est proposé (§6.1 annexe, A-RT-2) :
  il ne retire aucune garantie.
- **§11.10 — « toute nouvelle exécution amont met `retry_pending` à `false` et annule le timer ».**
  Couvert par trois défenses :
  1. par événement : toute écriture non vide du helper de requête pendant `arme` ou
     `attente_commandabilite` donne `annule` (règle existante, conservée) ;
  2. par état, à l'expiration : V1 (aucune intention plus récente) et V5 (aucun ACK d'une autre
     transaction) ;
  3. par cycle de vie : fermeture du cycle et redémarrage.
  
  La troisième défense ajoute l'annulation par **disparition du décideur**, que le contrat ne
  prévoyait pas : c'est un durcissement, pas un écart.
- **Divergence signalée, non tranchée par C59.** `script_executif.md` §10 interdit le retry après
  un timeout « bridge passé offline pendant `pending` ». Le contrat de retry §5.3 l'autorise après
  retour en ligne et stabilisation. Le runtime suit aujourd'hui le §5.3 (attente de
  commandabilité). La cible ne change rien à ce comportement. En pratique, l'attente bornée du cycle
  (90 s) annule l'épisode bien avant un retour en ligne lointain.

---

## 5. Arbitrages requis

| Réf | Question | Recommandation |
|---|---|---|
| **AR-1** | Restreindre le retry ECS asynchrone aux intentions d'un **cycle vivant** (haute, boost, retour basse) et en exclure les retours à 10 °C hors cycle ? | **Oui.** Les gardiens ont déjà leur redondance ; le retry ne les sert pas aujourd'hui (D9) ; cela supprime le chemin D4. |
| **AR-2** | **Supprimer le no-op local** du bridge, pour que toute application soit une transaction prouvée par ACK ? | **Oui.** Sans cela, les cas « déjà conforme » et « application tardive » n'ont aucune preuve recevable (§4.4). Coût : une écriture chaudière supplémentaire lorsque la valeur est déjà en place (≈ 1 par cycle, au retour post-prélèvement). **À vérifier en L4** : le comportement de l'écrivain souverain sur une valeur identique (attendu : `applied`). Alternative non recommandée : conserver le no-op hors retry via un paramètre `transaction_obligatoire` (deux régimes de preuve dans un même exécuteur). |
| **AR-3** | Borne d'attente du cycle : **90 s** ? Âge maximal d'une intention : **120 s** ? | **Oui** : 30 s de timer + 15 s d'attente ACK + marge. À relire si la réserve TTL/ACK (AR-5) est tranchée. |
| **AR-4** | Divergence `script_executif.md` §10 / `retry_transactionnel.md` §5.3 (timeout bridge hors ligne). | **Hors C59** : signalée, comportement inchangé. |
| **AR-5** | Réserve existante `application_consigne.md` : 15 s / 15 s au runtime contre 30 s / 20 s au contrat (cause probable n°1 de l'incident). | **Hors C59** : à instruire séparément ; C59 n'y touche pas. |
| **AR-6** | Autoriser un **test provoqué** sur le terrain (timeout réel) ? | **Non par défaut.** Les dix scénarios sont prouvés en CI (§8). Le timeout réel reste une **réserve opportuniste**, non bloquante (§9). Provoquer un timeout exigerait d'agir sur la chaîne de l'écrivain souverain (R-VERROU-2). |
| **AR-7** | Historiser `input_select.ecs_retry_etat` et `input_text.ecs_retry_motif` (faible fréquence) ? | **Oui**, conformément au contrat recorder (`architecture/01_recorder/contrat.md`, fiche de décision) : c'est la condition d'une preuve L3/L4 (§9). Les ACK restent exclus (Population B). |

### 5.1 Arbitrages rendus par l'opérateur (2026-11-04)

Ces arbitrages **priment** sur les recommandations du tableau ci-dessus. Les textes du §6 restent
des propositions : leur validation est **en attente**, après relecture des formulations exactes.

| Réf | Décision | Suite à donner avant la relecture architecturale |
|---|---|---|
| **AR-1** | **Validé.** Le retry ECS est limité aux décisions émises par un cycle toujours actif. Les retours à 10 °C hors cycle restent sous la responsabilité des gardiens. | **EX-R1** : vérifier explicitement la robustesse du retour bas après l'échec d'un cycle, c'est-à-dire la chaîne fermeture de session → gardien hors cycle, y compris lorsque `ecs_pipeline_en_cours` n'est pas libéré. |
| **AR-2** | **Validation conditionnelle.** Validé : la tentative 2 est toujours une vraie transaction, conclue par un `applied` corrélé. **Non validé à ce stade : la suppression globale du no-op.** | **EX-N1** : recenser les consommateurs du no-op local. **EX-N2** : établir si la modification peut être limitée au chemin transactionnel du retry. **EX-N3** : confirmer le comportement réel de la chaudière sur une consigne identique. Indice préliminaire (L3, à confirmer) : le 2026-11-04, la seconde tentative du gardien hors cycle a émis 10 °C peu après un `applied` à 10 °C, et a reçu `applied` en ~7 s. |
| **AR-3** | **Accord de principe** : 90 s d'attente maximale, 120 s de validité de l'intention. | **EX-D2** : préciser l'événement de départ de chaque délai, et vérifier leur cohérence avec `timer.ecs_retry` (30 s), l'attente ACK du bridge (15 s), le TTL des commandes (15 s) et le watchdog (30 min). |
| **AR-6** | **Validé.** Aucun test de défaillance provoquée sur l'installation réelle. Modèle et contrôles structurels acceptés pour la qualification préalable ; un incident réel complétera la validation terrain. | — (§9, P5 inchangée : réserve opportuniste) |
| **AR-7** | **Validé.** Historisation du retry avec ce qu'il faut pour le reconstituer : états, motifs de terminaison, horodatages, éléments de corrélation. **Sans journalisation excessive.** | Arrêter, au Lot 2, la liste minimale des entités historisées, avec leur fréquence d'écriture attendue. |

**Exigences complémentaires (2026-11-04) :**

- **EX-S1** — Vérifier le scénario d'une **commande haute appliquée tardivement après la
  confirmation du retour à 10 °C**. La sécurité doit rester garantie **indépendamment du retry**.
- **EX-D1** — Examiner l'incidence de l'attente supplémentaire sur la **durée maximale des cycles**,
  notamment en désinfection, et sur le **watchdog de 30 minutes**. Cela rejoint l'observation déjà
  signalée au §11.

**Autorisations en vigueur** : publication de la branche et PR du Lot 0, **sans fusion**. Aucune
modification des contrats normatifs, du runtime, des checkers ni des tests.

---

## 6. Amendements contractuels proposés — NON APPLIQUÉS

Les textes ci-dessous sont **soumis à validation**. Aucun fichier de contrat n'est modifié par
l'ouverture de C59. Après validation, ils sont reportés tels quels (Lot 1, §7) dans les contrats
propriétaires, chacun sous un bloc d'amendement daté, selon l'usage du dépôt.

### 6.1 `contrats/boiler/retry_transactionnel.md` → v1.3 (la v1.2 est celle du §14)

- **A-RT-1 — ajout d'un §14 « Déclinaison ECS (C59) »**, sans modifier les §1–§13 applicables au chauffage :

> **§14.1 Périmètre ECS.** Est retryable une consigne `dhw_setpoint` dont l'intention a été émise
> par un cycle ECS vivant (`script.chauffage_ecs_cycle` en cours et `input_boolean.ecs_cycle_en_cours
> = on`), dans l'un des contextes `consigne_haute`, `boost`, `retour_basse`. Tout autre appelant
> ECS est hors périmètre : son timeout n'arme aucun retry.
>
> **§14.2 Source de la valeur.** La couche décision publie sa décision dans
> `input_text.ecs_intention_consigne` (écrivain unique : `script.ecs_appliquer_consigne_confirmee`).
> À l'expiration, l'orchestrateur lit cette intention et la revalide : identité, décideur vivant,
> âge ≤ 120 s, commandabilité, absence de transaction plus récente, compteur. Il n'émet que si toutes
> ces conditions sont vraies. **Une intention persistée n'autorise jamais, à elle seule, une
> émission.**
>
> **§14.3 États terminaux.** Tout épisode de retry ECS se termine dans exactement un état parmi
> `succes`, `echec`, `annule`, `expire`, `non_eligible`, porté par `input_select.ecs_retry_etat`, avec
> un motif pris dans un vocabulaire fermé :
> - `t2_applied`, `t2_rejected`, `t2_timeout`, `t2_aborted` ;
> - `nouvelle_execution`, `decision_perimee`, `decideur_absent`, `cycle_ferme`, `redemarrage` ;
> - `age_depasse` ;
> - `hors_perimetre`, `conclusion_non_timeout`, `episode_en_cours`, `retry_deja_consomme`,
>   `intention_illisible`.
>
> À l'entrée dans un état terminal : `retry_pending = off`, `retry_count = 0`, timer inactif ;
> `attempt1_id` et `attempt2_id` sont conservés pour le post-mortem.
>
> **§14.4 Sources d'annulation.** Nouvelle exécution amont (§11.10) ; décision plus récente ;
> fermeture du cycle ; disparition du décideur ; redémarrage de Home Assistant.
>
> **§14.5 Annulation et exécution tardive.** L'annulation d'un retry interrompt les émissions
> futures de HA ; elle ne rétracte aucune commande déjà acceptée par l'écrivain souverain.
> L'exécution tardive d'une commande acceptée reste possible ; sa correction relève du gardien hors
> cycle ou des étapes suivantes du cycle, jamais de l'orchestrateur.
>
> **§14.6 Preuve.** Seul un `applied` corrélé à la transaction T2 conclut un épisode en `succes`. Un
> ACK tardif de T1 n'est jamais consommé. Aucune observation de télémétrie ne vaut succès.

- **A-RT-2 — clarification du §6**, ajout d'un alinéa :

> Lire, à l'expiration, la décision courante publiée par la couche décision, puis la revalider,
> constitue une relance conforme du chemin décisionnel. La valeur peut alors égaler celle de la
> tentative 1 lorsque la décision est inchangée. Ce qui est interdit, c'est de rejouer la valeur ou
> le payload de la tentative 1 **sans** revalidation de la décision.

- **A-RT-3 — §8, helpers** : ajouter pour l'ECS `input_select.ecs_retry_etat`,
  `input_text.ecs_retry_intention_id`, `input_text.ecs_retry_motif` (renvoi au §14).

### 6.2 `contrats/ecs/application_consigne.md` (bridge) → V2

- **A-AC-1 — résultat rendu à l'appelant.** Le script rend, par `response_variable`, un objet
  `{resultat, request_id, commandable, motif}` :
  - `resultat` ∈ `applied` | `rejected` | `timeout` | `aborted` (ensemble de `script_executif.md` §5) ;
  - `commandable` = état du rôle à la clôture (§10 du même contrat).
  
  Toute sortie, y compris chaque arrêt en précheck, rend un résultat. Le « Contrat de sortie »
  (« Le script ne retourne pas de valeur ») est remplacé. La lecture conjointe des capteurs reste
  valable pour tout consommateur qui n'utilise pas le retour.
- **A-AC-2 (selon AR-2) — suppression du no-op local.** Toute invocation valide produit une
  transaction. Le comportement est aujourd'hui non documenté (D8) : il sort du runtime au lieu
  d'entrer au contrat.
- **A-AC-3 — garanties** : « toute sortie rend un résultat explicite » ; aucune entrée nouvelle
  (`target_temp` reste l'unique paramètre).

### 6.3 `contrats/ecs/ecs_appliquer_consigne_confirmee.md` → v2

- **A-CF-1 — écrivain unique de l'intention** (`input_text.ecs_intention_consigne`) : écriture
  `etat = emise` avant l'appel au bridge, puis écriture de la conclusion (`etat`, `rid`, `cmd`).
  Aucune autre entité n'écrit l'intention.
- **A-CF-2 — conclusion sur le résultat rendu par le bridge**, corrélé par construction. La lecture
  directe et non corrélée de `sensor.boiler_ack_dhw_set_setpoint_status` est supprimée (corrige D7).
- **A-CF-3 — valeurs de `ecs_cycle_last_action_status`** : `applied` | `rejected` | `timeout` |
  **`aborted`** (ajout ; les appelants testent `!= applied`, leur sémantique est inchangée).
- **Interdictions inchangées** : pas de `wait_template`, pas de décision, pas de `stop`, pas
  d'écriture de `ecs_target_temp_session`.

### 6.4 `contrats/ecs/ecs_pipeline_global_cycle.md` (§4.2, §4.6) et `ecs_cycle_boost_si_necessaire.md` (§4)

- **A-PC-1** — après une application qui rend `timeout`, le cycle invoque
  `script.ecs_attendre_issue_retry` avec l'identifiant de son intention. Il ne poursuit que sur
  l'issue `succes`. Toute autre issue, y compris `delai_depasse`, conduit à la fermeture de session
  et à l'arrêt.
- **A-PC-2** — invariant ajouté au §6 : « Le cycle ne poursuit jamais sur une confirmation qui ne
  porte pas l'identifiant de sa décision courante. »
- **A-BO-1** — boost : même attente sur `timeout` ; l'issue est journalisée ; le boost reste non bloquant.

### 6.5 Nouveau contrat `contrats/ecs/ecs_attendre_issue_retry.md`

- **A-AI-1** — rôle : attendre, en lecture seule et au plus 90 s, l'issue terminale de l'épisode
  de retry associé à une intention donnée, et la rendre.
- Interdictions : n'écrire aucune entité ; ne publier aucune commande ; ne fermer aucune session ;
  ne décider de rien.
- Effet de bord : `docs_ci_contract_counts` (dossier `contrats/ecs/`, 31 → 32) et index des
  contrats, à mettre à jour dans le même commit.

### 6.6 `contrats/ecs/10_resilience_et_defaillances.md` §4

- **A-RS-1** — ajout : « tout épisode de retry ECS non terminal est annulé au démarrage (motif
  `redemarrage`) ; aucune commande n'est émise au titre d'une décision antérieure au redémarrage ».

### 6.7 Contrats non modifiés (vérifié)

`ecs_cycle_session_close.md` (la réaction à la fermeture vit dans l'orchestrateur) ;
`07_gardiens_et_securite_active.md` et les trois gardiens (EX-G) ; `script_executif.md` ;
`mqtt_ack_ha.md` ; `consommation_ack.md` ; tout le domaine chauffage.

---

## 7. Plan d'intervention

| Lot | Contenu | Fichiers | Gate |
|---|---|---|---|
| **0** | Ouverture : présent document, ligne registre, index. | ce document, `REGISTRE_CHANTIERS.md`, `audits/index.md` | `check_registre_chantiers`, `docs_lint` |
| **1** | Report des amendements validés (§6) dans les contrats propriétaires. | 6 contrats + 1 nouveau, `contrats/index.md` | `docs_lint`, `docs_ci_contract_counts` |
| **2** | Oracle comportemental + tests, puis runtime, dans **une même PR** (les assertions structurelles portent sur le YAML cible). | voir ci-dessous | tous les checkers ECS et boiler + pytest `arsenal_ci` |
| **3** | Déploiement sur GO : mise à jour du clone runtime, rechargement des helpers, scripts et automatisations. Vérification avant geste : aucun cycle ni épisode de retry en cours. | — | GO opérateur |
| **4** | Vérification terrain (§9). | analyses hors dépôt | — |
| **5** | Clôture (§10). | ce document, registre | — |

**Lot 2 — fichiers touchés (cible) :**

- **helpers nouveaux** :
  - `04_input_texts/ecs/intention_consigne.yaml` ;
  - `06_input_selects/ecs/retry_etat.yaml` ;
  - `04_input_texts/ecs/retry/retry_intention_id.yaml` ;
  - `04_input_texts/ecs/retry/retry_motif.yaml` ;
  - restauration conforme à `restauration_etat_helpers.md` : pas d'`initial` ;
- **exécution** :
  - `10_scripts/ecs/appliquer_consigne_bridge.yaml` (résultat rendu ; no-op retiré selon AR-2) ;
  - `10_scripts/ecs/appliquer_consigne_confirmee.yaml` (intention, conclusion corrélée) ;
- **cycle** :
  - `10_scripts/ecs/cycle.yaml` (étapes 5 et 8) ;
  - `10_scripts/ecs/cycle_boost_si_necessaire.yaml` ;
  - nouveau `10_scripts/ecs/attendre_issue_retry.yaml` ;
- **orchestrateur** : les 4 fichiers de `11_automations/ecs/retry_transactionnel/`, avec leurs
  identifiants conservés (`10250000000028` à `…031`) :
  - armement : déclencheur → intention ;
  - déclenchement : validité V1–V6 et conclusion T2 ;
  - état : annulations et démarrage ; suppression du CAS 2, devenu sans objet ;
  - reprise ;
- **instrumentation** : `recorder.yaml`, selon AR-7 ;
- **CI** :
  - nouvel oracle `tools/arsenal_ci/behavior/ecs_retry_transactionnel.py` ;
  - `tools/arsenal_ci/tests/test_c59_retry_transactionnel_ecs.py` ;
  - extension de `check_boiler_transactionnel_contracts.py` (T16 : nouveaux helpers) ;
  - **déclenchement CI** : les tests `arsenal_ci` ne tournent aujourd'hui que sur les chemins
    chauffage et outil. Ajouter `10_scripts/ecs/**` et `11_automations/ecs/**` aux chemins du
    workflow qui les exécute, sans quoi une PR ECS seule ne les lancerait pas.

**Hors Lot 2 (explicitement non touché)** : gardien hors cycle, gardien post-prélèvement, watchdog,
`ecs_cycle_session_close`, sortie de panne, tout le chauffage.

---

## 8. Plan de tests

**Méthode.** Deux niveaux, selon le précédent du dépôt (`test_lot_1b2_cycle_temperature_gates.py`) :

- **M — modèle comportemental** : un oracle Python de la machine d'états du §4.3 rejoue chaque
  scénario sous forme d'une suite d'événements. Après **chaque** événement, il vérifie les invariants
  transverses :
  - I1 : l'invariant de cohérence du §4.3 ;
  - I2 : aucune émission de consigne quand le cycle n'est pas vivant ;
  - I3 : toute émission T2 porte la valeur de l'intention courante ;
  - I4 : au plus une T2 par intention ;
  - I5 : le cycle ne poursuit que sur `succes` avec son identifiant ;
  - I6 : tout épisode commencé finit dans un état terminal.
- **S — structure** : des assertions sur le YAML cible lient le modèle au runtime (déclencheurs,
  gardes V1–V6 présentes, écrivain unique de l'intention, aucune lecture de
  `ecs_target_temp_session` par l'orchestrateur, gardiens inchangés).

Frontière de preuve assumée : ce n'est pas une exécution du moteur Home Assistant.

| # | Scénario (exigé : T01–T10) | Attendu | Preuve |
|---|---|---|---|
| T01 | Timeout sur consigne haute | `arme` → `emis` → `succes` ; le cycle poursuit ; aucune fermeture de session | M + S |
| T02 | Timeout sur boost | T2 émet **la valeur du boost** (pas la consigne de session) ; boost non bloquant ; le cycle attend l'issue avant son étape suivante | M + S |
| T03 | Timeout sur retour basse à 10 °C | T2 émet **10** ; en cas d'échec, fermeture de session, puis le gardien hors cycle prend le relais | M + S |
| T04 | Timeout du gardien hors cycle | aucun épisode armé (pas d'intention) ; gardien inchangé, deuxième tentative comprise ; aucun journal « retry bloqué » | M + S |
| T05 | Application tardive de T1 | ACK tardif de T1 ignoré ; V5 l'admet (`request_id` = `attempt1_id`) ; T2 émise ; `succes` sur l'ACK de T2 | M |
| T06 | Retry alors que la consigne est déjà conforme | T2 est une vraie transaction (no-op retiré) ; `succes` sur l'ACK de T2 ; aucune lecture de télémétrie comme preuve | M + S |
| T07 | Abandon du bridge avant publication (précheck) | résultat `aborted` rendu ; `echec` / `t2_aborted` ; compteur à 0 ; sur T1 `aborted`, aucun armement | M + S |
| T08 | Fermeture du cycle pendant un retry | `arme` ou `attente` → `annule` / `cycle_ferme`, sans T2 ; si `emis`, l'issue est enregistrée, sans nouvelle émission | M |
| T09 | Décision plus récente | écriture d'une nouvelle transaction pendant `arme` → `annule` / `nouvelle_execution` ; intention changée à l'expiration → `annule` / `decision_perimee` | M |
| T10 | Redémarrage HA pendant un retry | tout état en cours → `annule` / `redemarrage` ; aucune T2 après le démarrage ; compteur et `pending` cohérents | M + S |
| T11 | Chemin watchdog (D4) | aucun épisode ne peut s'armer ; aucune consigne haute hors cycle | M + S |
| T12 | Rôle non commandable à la clôture de T1 | `attente_commandabilite` ; reprise → `arme` ; ou `annule` à la fermeture du cycle | M |
| T13 | Intention illisible (JSON invalide) | `non_eligible` ou `annule` / `intention_illisible` ; jamais d'émission | M |
| T14 | Deux timeouts dans le même cycle (haute, puis retour basse) | deux épisodes successifs, chacun terminal, identifiants distincts | M |
| T15 | Watchdog pendant `emis` | appel du watchdog ignoré par le bridge occupé (comportement actuel) ; l'issue de T2 est enregistrée ; le gardien hors cycle couvre | M |
| T16 | Non-régression nominale (T1 `applied`) | aucun épisode ; aucune attente ; parcours du cycle inchangé | M + S |

Checkers existants à exécuter et garder verts :

- `check_ecs_fondations`, `check_ecs_cycle`, `check_ecs_securite` ;
- `check_boiler_transactionnel_contracts` (`--selftest` compris) ;
- `check_initial_key_contracts`, `docs_lint`, `check_registre_chantiers` ;
- la suite pytest `arsenal_ci` entière.

---

## 9. Preuves de clôture — qualification (doctrine `solvabilite_probatoire.md`)

| Preuve | Niveau | Producteur / conservation | Qualification |
|---|---|---|---|
| P1 — CI verte sur T01–T16 et les checkers listés | — | CI | **Verrou actif solvable** |
| P2 — Après déploiement, ≥ 10 cycles ECS réels sans épisode parasite (`ecs_retry_etat` reste `inactif` ou terminal, aucune transition en cours résiduelle) | L3 → L4 | `input_select.ecs_retry_etat` historisé (AR-7) | **Verrou actif solvable** ; fenêtre ≈ 5 jours ; réévaluation proposée au 2026-11-20 (à confirmer à la date de déploiement) |
| P3 — Transaction réelle sur valeur identique : l'écrivain souverain rend `applied` (validation d'AR-2) | L3 | trace du bridge (5 dernières) + logbook ; relevé hors dépôt | **Verrou actif solvable** (survient à chaque retour post-prélèvement) |
| P4 — Redémarrage de HA réel : aucun épisode en cours au démarrage, ou annulation `redemarrage` journalisée | L3 | historique de `ecs_retry_etat` | **Réserve opportuniste** (redémarrage non provoqué) |
| P5 — Timeout réel rattrapé (`succes` après `arme`) | L3 | historique + traces | **Réserve opportuniste**, non bloquante (AR-6) ; critère de levée proposé : première occurrence, ou requalification à la clôture si aucune occurrence avant le 2027-02-28 |

---

## 10. Critères de clôture

1. Les amendements validés (§6) sont reportés dans les contrats propriétaires (Lot 1).
2. Le runtime implémente §4 ; les défauts D1–D9 sont corrigés ou devenus sans objet, chacun avec
   sa justification écrite.
3. P1, P2 et P3 sont acquises ; P4 et P5 sont soit acquises, soit qualifiées à la clôture.
4. Les gardiens, `ecs_cycle_session_close` et le domaine chauffage sont **inchangés** (diff vide).
5. Aucun état incohérent de l'orchestrateur n'est observé sur la fenêtre P2.

---

## 11. État et prochaine action

- **Fait (Lot 0)** : ouverture, constats D1–D9, architecture cible, amendements proposés, plan de
  correction et de tests.
- **Arbitrages rendus (2026-11-04)** : AR-1, AR-6 et AR-7 validés ; AR-2 validé sous condition ;
  AR-3 en accord de principe (§5.1).
- **Instruits le 2026-11-04 (§12)** : EX-S1, EX-R1, EX-N1 à EX-N3, EX-D1, EX-D2. Par lecture du dépôt
  et des traces déjà relevées ; quatre relevés runtime restent **à faire** (§12.6).
- **Nouveaux arbitrages soumis** :
  - AR-8 : fermer W7 (watchdog pendant la tentative 2) ;
  - AR-9 : second correcteur après un échec de cycle ;
  - AR-10 : défauts des gardiens et du watchdog, **hors C59** ;
  - pour AR-2, la recommandation passe à N-2 (no-op contourné seulement sur le chemin
    transactionnel du cycle et du retry).
- **Attendu ensuite de l'opérateur** : relecture et validation des textes du §6, puis GO du Lot 1
  (contrats), puis du Lot 2 (runtime et tests).
- **Lot 0-bis (2026-11-22, §13)** : correctif ciblé de D10 appliqué sur demande de l'opérateur
  (publication non bloquante du bridge). Fusionné (#884), déployé le 2026-11-22, chemin nominal
  validé en L4 ; chemin d'erreur non établi (réserve opportuniste). D7 et le reste de l'architecture cible restent soumis au
  GO des Lots 1 et 2.
- **Réparation du retry existant (2026-12-28, §14)** : trois modifications acceptées par le
  propriétaire. Correctif déployé et chargé le 2026-12-28, non constaté en conditions
  réelles. Les Lots 1 et 2 restent soumis à son accord.
- **Hors périmètre, signalé** :
  - AR-4 et AR-5 ;
  - la durée maximale des cycles face au watchdog : **instruite au §12.4** (EX-D1).

---

## 12. Instruction des points ouverts (2026-11-04)

**Méthode et limites.** L'instruction repose sur la lecture du dépôt à `origin/main` = `6a5c83c3`,
sur les contrats, et sur les traces Home Assistant déjà relevées pour l'incident (§1, niveau L3).
Aucune lecture runtime supplémentaire n'a été faite : l'accès à l'interface n'était pas disponible
dans des conditions acceptables pour l'opérateur. Les faits qui exigent HA sont listés comme
**à relever** (§12.6).

Légende :
- **[F]** fait démontré, avec sa référence ;
- **[L]** établi par lecture du code, non observé en fonctionnement ;
- **[H]** hypothèse, non démontrée.

**Aucune garantie matérielle n'est déduite de la lecture du code.**

### 12.1 EX-S1 et EX-R1 — Commande haute tardive, robustesse du retour à 10 °C

**Mécanismes de retour à 10 °C hors cycle, tels qu'ils existent :**

| Mécanisme | Référence | Quand il agit | Limites |
|---|---|---|---|
| Gardien hors cycle (`10250000000006`) | `11_automations/ecs/consigne_10/gardien_consigne_reduite.yaml` | `binary_sensor.ecs_consigne_hors_cycle_incoherente` passe à `on` et y reste 20 s ; ou `systeme_stable → on` | deux tentatives espacées de 10 s, **une seule fois par passage à `on`** ; aucune notification |
| Capteur d'incohérence | `12_template_sensors/ecs/consigne_incoherente.yaml` | `systeme_stable = on` ∧ `ecs_cycle_en_cours = off` ∧ `ecs_pipeline_en_cours = off` ∧ télémétrie numérique ≠ 10 | aveugle si la télémétrie n'est pas numérique, ou si `ecs_pipeline_en_cours` reste à `on` |
| Gardien post-prélèvement (`10250000000005`) | `11_automations/ecs/consigne_10/applique_consigne_post_delai.yaml` | fin de `timer.ecs_gardien_post_prelevement` (25 / 12 / 45 min selon le mode) | armé **uniquement** à l'étape 9 du cycle (`10_scripts/ecs/cycle.yaml` l. 405), donc **jamais après un échec** ; deux tentatives, puis notification |
| Watchdog (`10250000000008`) | `11_automations/ecs/consigne_10/watchdog.yaml` | expiration de `timer.ecs_cycle_watchdog` (30 min après l'ouverture de session) | un seul appel au bridge, sans vérification ; éteint `ecs_cycle_en_cours` mais **pas** `ecs_pipeline_en_cours` |
| Alerte « chauffe sans demande » (`10250000000018`) | `11_automations/ecs/alerte_rebond.yaml` | `binary_sensor.ecs_chauffe_en_cours_local → on` plus de 8 min après le dernier lancement de cycle | **détecte et notifie, ne corrige pas** ; muette si la consigne était déjà ≠ 10 avant (pas de transition) |

**Faits et constats :**

- **[F]** Le capteur `binary_sensor.ecs_chauffe_en_cours_local` vaut « télémétrie de consigne ≠ 10 »
  (`12_template_sensors/ecs/chauffe_en_cours.yaml` l. 36-41). Ce n'est pas une mesure de chauffe.
- **[F]** Le 2026-11-04, la télémétrie est revenue à 10 environ 34 s après l'`applied` du gardien.
  C'est ce retard qui a provoqué sa seconde tentative (traces, §1).
- **[L]** La télémétrie `sensor.boiler_dhw_setpoint` est un capteur MQTT sans `expire_after`
  (`14_mqtt_sensors/boiler/boiler_telemetry.yaml` l. 101-108). Elle conserve indéfiniment sa
  dernière valeur. Le capteur d'incohérence ne vérifie pas sa fraîcheur, contrairement à la garde
  de commandabilité (`12_template_sensors/boiler/telemetry_status.yaml` l. 146-166).
- **[L]** Les sorties en échec du cycle **après** une émission de consigne haute (l. 264, 370, 399)
  ferment la session sans armer le gardien post-prélèvement. Après un échec du retour basse
  (l. 370) ou un retour basse non observé (l. 399), la consigne est vraisemblablement haute, et
  **le seul mécanisme correcteur restant est le gardien hors cycle**.
- **[H]** L'ordre d'exécution des commandes par l'écrivain souverain (une commande acceptée plus tôt
  peut-elle s'exécuter **après** une commande émise plus tard ?) n'est documenté nulle part dans le
  dépôt. Ses internes relèvent de l'axe B, externe, de C48. On ne peut donc ni exclure ni confirmer
  qu'une commande haute acceptée s'exécute après un retour à 10 °C confirmé.

**Fenêtres pendant lesquelles une consigne haute peut subsister hors cycle :**

| Réf | Fenêtre | Durée | Établi | Indépendante du retry ? |
|---|---|---|---|---|
| **W1** | Latence nominale de correction : retard de télémétrie + 20 s de confirmation + ACK | ~1 à 1,5 min ; le 2026-11-04, consigne haute hors cycle au plus de 15:40:15 à ~15:41:18 | [F] | oui |
| **W2** | **Double échec du gardien hors cycle** : l'incohérence reste à `on`, aucun nouveau passage à `on`, donc plus aucun déclenchement | **non bornée**, sans notification (sauf si la consigne haute est apparue plus de 8 min après le lancement) | [L] | oui |
| **W3** | **Télémétrie non numérique ou figée** : incohérence fausse ou valeur périmée | non bornée | [L] (le gel lui-même est [H]) | oui |
| **W4** | `panne_secteur_active = on` : gardien inhibé par contrat (`07` §3.2) | durée de l'épisode de panne | [F] (contrat) | oui ; dérogation assumée |
| **W5** | Après le watchdog : `ecs_pipeline_en_cours` reste à `on`, ce qui inhibe le gardien jusqu'à ce que le script de cycle ferme lui-même sa session ; le cycle peut réappliquer une consigne haute entre-temps (**ECS-WD-2**, comportement assumé par `audits/02_arbitrages/ecs/arbitrage_watchdog_ecs.md` §8) | jusqu'à la fin du script | [L] | oui |
| **W6** | Redémarrage pendant un cycle : `ecs_cycle_en_cours` et `ecs_pipeline_en_cours` sont restaurés à `on` ; `guard_pipeline_demarrage` ne purge rien si le cycle est `on` ; le watchdog restauré éteint seulement le verrou. Si son unique appel échoue, le gardien reste inhibé par `pipeline = on` | jusqu'au cycle suivant | [L] | oui |
| **W7** | **Propre à la cible C59** : le watchdog expire pendant une tentative 2 (`emis`). Son appel est ignoré par le bridge occupé (`mode: single`, `appliquer_consigne_bridge.yaml` l. 165) ; T2 peut ensuite appliquer une consigne haute alors que le verrou est libéré | jusqu'à la fermeture du cycle | [L] | **non : introduite par B si rien ne l'empêche** |

**Réponse à EX-S1.** Si une commande haute est appliquée tardivement après la confirmation du
retour à 10 °C :
- **hors cycle**, la correction est assurée **indépendamment du retry** par le gardien hors cycle,
  dans la fenêtre W1, **à condition** que la télémétrie soit fraîche (W3) et que le gardien
  réussisse au premier épisode (W2) ;
- **dans la cible C59**, le retry ne peut pas réémettre une consigne haute après un retour basse : le
  retour basse écrit une nouvelle intention, ce qui annule l'épisode par V1 et par le §11.10. Seule
  W7 est propre à la cible.

**Réponse à EX-R1.** Après l'échec d'un cycle, le retour à 10 °C repose **sur un seul mécanisme à
un coup** (W2), sans alerte. Ce point est antérieur à C59, et C59 le réduit sans le fermer : le
retour basse bénéficie d'une seconde tentative avant l'échec.

**Propositions d'arbitrage :**

| Réf | Proposition | Portée |
|---|---|---|
| **AR-8** | **Fermer W7 dans la cible** : le script d'attente ne rend `succes` que si `ecs_cycle_en_cours` est toujours à `on` ; sinon `annule` / `cycle_ferme`, et le cycle ferme sa session sans poursuivre. Le déclenchement revérifie aussi V2 **après** le retour de T2, et journalise une T2 conclue après la libération du verrou. Effet : C59 n'étend pas ECS-WD-2. | C59, sans toucher aux gardiens ni au watchdog |
| **AR-9** | **Réduire W2 après un échec de cycle** : sur les trois sorties en échec postérieures à une émission haute (l. 264, 370, 399), armer aussi le gardien post-prélèvement via le script existant `ecs_armer_gardien_post_prelevement`. Cela donne un second correcteur, différé, qui alerte en cas de double échec. Aucun gardien n'est modifié ; seul `cycle.yaml` l'est, et il fait déjà partie du Lot 2. | C59 (recommandé) |
| **AR-10** | W2 en régime général (réenclenchement du gardien hors cycle tant que l'incohérence persiste, alerte après échec), W3 (fraîcheur de la télémétrie dans le capteur d'incohérence), W5 et W6 (`ecs_pipeline_en_cours` non libéré par le watchdog). Tous touchent un gardien ou le watchdog, en dehors du périmètre arbitré pour C59 (EX-G ; arbitrage watchdog). | **Hors C59** : à ouvrir comme chantier distinct si l'opérateur le décide. La reprise de W2 est ouverte le 2026-12-28 sous [**C61**](c61_reprise_gardien_consigne_hors_cycle.md), dont relève la modification de `10250000000006` : le critère 4 (§10) s'apprécie sur les seules PR de C59 |

### 12.2 EX-N1 à EX-N3 — Le no-op local du bridge

**EX-N1 — Recensement des consommateurs.** Le no-op (`10_scripts/ecs/appliquer_consigne_bridge.yaml`
l. 217-227) arrête le script **avant** l'écriture du helper de requête, sans ACK et sans résultat
rendu. L'appelant lit ensuite `sensor.boiler_ack_dhw_set_setpoint_status`, qui décrit alors **la
transaction précédente**.

| Appelant | Référence | Peut-il atteindre le no-op ? | Effet aujourd'hui | Effet d'une suppression globale |
|---|---|---|---|---|
| Cycle : consigne haute (via confirmee) | `cycle.yaml` l. 253 | oui, si la télémétrie vaut déjà la cible (consigne restée haute) [L] | statut périmé : le cycle poursuit ou échoue selon la transaction précédente | une écriture réelle, conclusion corrélée |
| Boost (via confirmee) | `cycle_boost_si_necessaire.yaml` l. 98 | rare [L] | statut périmé, journalisé seulement | idem |
| Cycle : retour basse (via confirmee) | `cycle.yaml` l. 356 | oui, si la télémétrie vaut déjà 10 (watchdog passé, par exemple) [L] | statut périmé : faux échec possible, la session est fermée | idem |
| Sortie de panne (via confirmee, `retour_basse`) | `11_automations/panne/secteur/desactivation_mode_panne.yaml` l. 137 | oui, si déjà à 10 [L] | statut périmé | une écriture de plus |
| Gardien hors cycle, 1re et 2e tentative | `gardien_consigne_reduite.yaml` l. 112, 131 | **pratiquement non** : il n'agit que si la télémétrie est ≠ 10, et la seconde tentative exige que l'incohérence persiste [L] | — | aucun changement observable |
| **Gardien post-prélèvement** | `applique_consigne_post_delai.yaml` l. 86-96 | **oui, à chaque cycle réussi** : la télémétrie vaut déjà 10 [F, trace du bridge de 06:18:04 terminée en `sequence/2/then/0`] | conclut « confirmée par ACK » sur l'`applied` **périmé** du retour basse du cycle | **une écriture réelle par cycle** ; conclusion sur un ACK réel |
| Watchdog | `watchdog.yaml` l. 54 | oui, si déjà à 10 [L] | aucun contrôle du résultat | une écriture de plus |
| Retry, tentative 2 | `retry_transactionnel/declenchement.yaml` l. 107 | **oui** : application tardive de T1, ou consigne déjà conforme [L] | D6 : épisode bloqué, compteur à 1 | **nécessaire** pour une preuve corrélée (AR-2) |

**EX-N2 — Peut-on limiter la modification au chemin du retry ?** **Oui** [L]. Il suffit d'une
entrée optionnelle de l'exécuteur (nom indicatif `transaction_obligatoire`, valeur par défaut :
faux) qui saute le no-op. Les appelants qui ne la passent pas gardent un comportement inchangé à
l'identique. C'est un amendement de `application_consigne.md`, dont l'entrée unique est aujourd'hui
`target_temp` : le contrat réserve déjà une V2 pour des paramètres optionnels. La portée peut être :

- **N-1 — tentative 2 seulement.** Portée minimale. Mais une T1 du cycle qui tombe sur le no-op ne
  produit **aucun** résultat corrélé : la conclusion de confirmee (A-CF-2) resterait sans preuve
  dans ce cas.
- **N-2 — tentative 2 et appels via confirmee** (cycle, boost, sortie de panne). C'est le chemin
  transactionnel du cycle. Toute conclusion qui conditionne le cycle repose alors sur un ACK
  corrélé. Gardiens et watchdog sont inchangés. **Recommandé.** Effet sur la sortie de panne : au
  plus une écriture de plus, lorsque la consigne est déjà à 10.
- **N-3 — suppression globale.** Elle n'est **plus nécessaire** pour satisfaire C59. Elle changerait
  aussi le gardien post-prélèvement (une écriture par cycle), ce qui est hors du périmètre arbitré.

**EX-N3 — Ce qui est connu du comportement de la chaudière sur une écriture identique :**

- **[F]** Le 2026-11-04, l'écrivain souverain a acquitté `applied` (en ~7 s) une commande à 10 °C
  émise 10 s après une autre commande à 10 °C qu'il avait acquittée `applied` (en ~6 s). Traces :
  bridge `4ce76a…` puis `570724…`, relevé hors dépôt.
- **[F]** L'épreuve A-5 de la migration (`architecture/chauffage/migration_boiler_bridge_vers_boilerack.md`
  §12.1) a, elle aussi, enchaîné deux commandes du gardien à 10 °C. Le document ne consigne pas
  l'ACK de chaque tentative.
- **Non établi :**
  - ce que garantit `applied` côté matériel (écriture effective, relecture) ;
  - si l'écrivain souverain court-circuite une valeur identique ;
  - si une écriture répétée a un coût matériel (usure d'une mémoire non volatile, par exemple).
  
  Rien dans le dépôt ne le documente. Sur le seul fondement des faits ci-dessus, **la réponse
  `applied` à une écriture identique est observée, pas garantie**.
- **Proposition** : retenir N-2. Faire de P3 (§9) la preuve terrain de la réponse à une écriture
  identique, en requalifiant P3 : elle n'est plus « à chaque retour post-prélèvement », puisque sous
  N-2 ce chemin garde son no-op. P3 devient une **réserve opportuniste**, plus un verrou. Pour le
  coût matériel, interroger la documentation de l'écrivain souverain (hors dépôt, axe B de C48).
  Rien n'est conclu.

### 12.3 EX-D2 — Points de départ des délais et articulation

Notation : E0 = publication de T1 par le bridge.

| Instant | Événement | Référence | Établi |
|---|---|---|---|
| E0 − ε | confirmee écrit l'intention (`etat = emise`, `ts`) | cible A-CF-1 | cible |
| E0 | publication de T1 ; `expires_at = E0 + 15 s` | `appliquer_consigne_bridge.yaml` l. 242 | [L] |
| ≤ E0 + 15 s | clôture locale de T1, appelée **E1** (attente ACK de 15 s) | idem l. 290-296 | [L] |
| E1 + ε | armement : `timer.ecs_retry` (30 s) | `08_timers/ecs/retry.yaml` | [L] |
| E1 + ε | **départ des 90 s** : début de l'attente du cycle, au retour de confirmee | cible A-PC-1 | cible |
| E1 + 30 s ≈ E0 + 45 s | expiration du timer : contrôle V1–V6, avec âge de l'intention ≈ 45 s | cible §4.3 | cible |
| ≤ E0 + 60 s | clôture de T2 (attente ACK de 15 s) | bridge l. 290-296 | cible |
| E1 + 90 s ≈ E0 + 105 s | échéance de l'attente du cycle : fermeture de session si aucune issue | cible | cible |
| intention.`ts` + 120 s ≈ E0 + 120 s | **échéance de validité** de l'intention (V3) | cible | cible |
| ouverture de session + 30 min | expiration du watchdog, **indépendante** des délais ci-dessus | `08_timers/ecs/watchdog.yaml` ; `cycle_session_open.yaml` | [L] |

**Cohérence :**

- **Nominal** : la marge entre la clôture de T2 (≤ E0 + 60 s) et l'échéance du cycle (E0 + 105 s)
  est de 45 s.
- **Rôle non commandable** (`attente_commandabilite`) : T2 n'est possible que si la
  commandabilité revient avant E0 + 75 s environ. Au-delà, le cycle se ferme à E0 + 105 s, ce qui
  annule l'épisode (`cycle_ferme`) **avant** que la validité de 120 s soit atteinte. **V3 est donc
  une défense de second rang** : elle ne sert que si le cycle n'a pas fermé (anomalie). Une borne de
  120 s reste supérieure à 105 s, condition nécessaire pour ne jamais expirer une intention que le
  cycle attend encore.
- **Expirations des commandes** : `expires_at` borne seulement la **réception** par l'écrivain
  souverain (`mqtt_ack_ha.md` §4.3 : `expired` = « dépassé à la réception »).
  - **[F]** Le 2026-11-04, une commande acceptée avant son échéance a été exécutée, et rapportée par
    la télémétrie 52 s après l'émission.
  - **[H]** Rien ne borne, dans le dépôt, le délai d'exécution d'une commande acceptée.
  - Conséquence : l'expiration ne protège pas d'une exécution tardive. Seul le gardien le fait
    (§12.1).
- **ACK tardifs** : sans borne connue, un `applied` tardif de T1 peut arriver à tout moment. La
  cible l'ignore (§4.4). V5 l'admet comme compatible : son `request_id` est `attempt1_id`.
- **Réserve AR-5** : le contrat du bridge prévoit 30 s de TTL et 20 s d'attente ACK, le runtime
  15 s et 15 s. Si AR-5 aligne le runtime sur le contrat, la chronologie devient : E1 = E0 + 20 s,
  clôture de T2 ≤ E0 + 70 s, échéance du cycle à E0 + 110 s. Les deux bornes restent cohérentes
  (110 < 120), avec une marge plus faible.
- **Proposition** : ancrer **explicitement** les deux délais au contrat, comme ci-dessus : 90 s
  à partir du retour de confirmee (E1), 120 s à partir de `intention.ts` (≈ E0). Ajouter l'invariant
  de construction « validité de l'intention > attente ACK + attente du cycle », à revérifier à
  toute modification de ces délais.

### 12.4 EX-D1 — Durées maximales des cycles et watchdog de 30 minutes

**Durées bornées, par lecture de `10_scripts/ecs/cycle.yaml` et `cycle_boost_si_necessaire.yaml`
[L]** (chaque application de consigne ≤ 15 s) :

| Étape | Référence | Ponctuel / vaisselle | Désinfection |
|---|---|---|---|
| consigne haute | `cycle.yaml` l. 253 | 0:15 | 0:15 |
| attente de la signature thermique | l. 290-293 | 4:30 | 4:30 |
| boost 1 (conditionnel) : application + attente | l. 307 ; `boost` l. 98, 123-131 | 10:15 | 20:15 |
| attente d'atteinte | l. 318-329 | 20:00 | 40:00 |
| boost 2 (conditionnel) | l. 345 | 10:15 | 20:15 |
| retour basse + attente de télémétrie | l. 356, 375-381 | 1:45 | 1:45 |
| **total sans boost** | | **26:30** | **46:30** |
| **total avec les deux boosts** | | **47:00** | **87:00** |

**Constats :**

- **[L]** Un cycle ponctuel ou vaisselle **sans boost** tient dans les 30 min (26 min 30 au pire).
  **Un seul boost suffit à dépasser le watchdog.**
- **[L]** Un cycle de **désinfection** dépasse le watchdog **même sans boost**, dès que l'attente
  d'atteinte excède environ 23 min 30.
- **[F]** Ce dépassement est l'objet d'ECS-WD-2 : réapplication d'une consigne haute après la
  libération du verrou par le watchdog. L'arbitrage en vigueur l'**assume** (« conditionnée à une
  occurrence non observée », `arbitrage_watchdog_ecs.md` §8). C59 ne le rouvre pas.
- **Incidence de C59** :
  - aucune attente supplémentaire en régime nominal : sans timeout, le cycle n'attend rien ;
  - au pire, + 90 s par application en timeout, soit + 6 min pour quatre applications (haute,
    boost 1, boost 2, retour basse) ;
  - **effet indirect** : aujourd'hui, un timeout sur la consigne haute **abrège** le cycle (arrêt
    immédiat). Avec C59, le cycle rattrapé va à son terme et s'expose au watchdog comme un cycle
    normal.
  
  L'exposition à ECS-WD-2 augmente donc marginalement ; elle ne change pas de nature.
- **[L]** Si le watchdog expire **pendant** une attente C59, la cible annule l'épisode
  (`cycle_ferme`), et le cycle ferme sa session : c'est **plus sûr** qu'aujourd'hui. Le cas
  dangereux est W7 (watchdog pendant `emis`), que ferme AR-8.
- **À relever** (§12.6) : les durées réelles des cycles, et en particulier des désinfections, ainsi
  que l'existence ou non d'expirations réelles du watchdog. Sans ces relevés, la probabilité d'un
  dépassement **n'est pas établie**.
- **Propositions** : retenir AR-8, qui empêche C59 d'aggraver ECS-WD-2. Signaler à l'opérateur que
  la prémisse d'ECS-WD-2 (« occurrence non observée ») est **vérifiable** par le relevé du §12.6.
  Un éventuel réexamen de cet arbitrage reste **hors C59** et relève de sa seule décision.

### 12.5 Effets sur la cible et sur les arbitrages

- **AR-2** (validé sous condition) : l'instruction conduit à recommander **N-2**, sans suppression
  globale. Le texte A-AC-2 du §6.2 sera réécrit en ce sens à la relecture.
- **AR-3** (accord de principe) : ancrages précisés (§12.3). Pas de changement de valeur.
- **Nouveaux arbitrages proposés** : AR-8 (W7, dans C59), AR-9 (second correcteur après un échec
  de cycle, dans C59), AR-10 (W2 en régime général, W3, W5, W6 : hors C59).
- **Tests à ajouter au §8 si AR-8 et AR-9 sont retenus** :
  - T17 : watchdog pendant l'attente d'issue → fermeture, sans poursuite ;
  - T18 : watchdog pendant `emis` → aucune poursuite, T2 journalisée comme postérieure au verrou ;
  - T19 : échec du retour basse → gardien post-prélèvement armé.

### 12.6 À relever dans Home Assistant (lecture seule, quand l'accès sera disponible)

1. Historique de `sensor.ecs_consigne_chaudiere_securisee` (historisée) autour de l'incident :
   instants exacts des changements de consigne télémétrée.
2. Cadence de publication réelle de `sensor.boiler_dhw_setpoint` (attribut `last_reported`).
3. `last_triggered` et traces de `automation.ecs_watchdog_fin_de_cycle` (`10250000000008`) : le
   watchdog a-t-il déjà expiré en conditions réelles ?
4. Historique de `input_number.ecs_duree_dernier_cycle_figee` et de
   `input_text.ecs_resume_dernier_cycle_fige` (historisés) : durées réelles par mode, désinfection
   en tête.

---

## 13. Incident du 2026-11-22 — constat D10 et correctif ciblé (Lot 0-bis)

**Faits.** Traces et états relevés en lecture seule dans Home Assistant, consigne lue sur la
chaudière avec `vclient`. Détail horodaté hors dépôt :
`arsenal-runtime/analyses/c59_incident_ecs_20261122/traces_incident.md` (niveau **L3**).

1. Activation du mode vaisselle depuis un compte **non administrateur**. Le bridge écrit le helper,
   puis `mqtt.publish` lève `Unauthorized`. Le bridge, `ecs_appliquer_consigne_confirmee` et
   `ecs_vaisselle_lancer_si_ok` se terminent en erreur. La session n'est pas fermée.
2. Pendant 1 h 35, le helper reste occupé : trois appels du bridge s'arrêtent au précheck, sans
   publication. Deux d'entre eux sont conclus `applied` par `confirmee` (D7, ACK de la transaction
   de 16:01). La chaudière reste à 10 °C ; plus d'eau chaude.
3. Remédiation manuelle : helper vidé, cycle ponctuel relancé ; ACK corrélé `applied`, consigne
   46 °C confirmée sur la chaudière.
4. Mesure opérateur hors dépôt : le compte concerné est passé administrateur. Les comptes encore non
   administrateurs sont des comptes de service.

**Décision opérateur (2026-11-22).** « Applique les corrections nécessaires ». Interprétée comme
l'autorisation d'un correctif **ciblé** sur D10, **sans** anticiper les Lots 1 et 2, dont les textes
du §6 attendent toujours relecture.

**Correctif appliqué (Lot 0-bis).**

| Élément | Changement |
|---|---|
| `10_scripts/ecs/appliquer_consigne_bridge.yaml` | `continue_on_error: true` sur l'étape `mqtt.publish`. Sans ACK corrélé, l'attente expire, la conclusion est *timeout local HA*, le helper est libéré, l'erreur ne remonte plus. |
| `contrats/ecs/application_consigne.md` | V1.2 → **V1.3** : garantie ajoutée (publication non bloquante) ; réserve consignée sur la vérification d'occupation, que le runtime fait alors que le contrat la dit non implémentée. |
| `check_boiler_transactionnel_contracts.py` | **T17** : l'étape `mqtt.publish` du bridge ECS porte `continue_on_error: true`. Vérifié vert avec la garde, rouge sans elle. |

Même règle et même limite que la couche Exécution de la climatisation
(`contrats/climatisation/08_execution.md`) : `continue_on_error` ne retient que les
`HomeAssistantError`. `Unauthorized` en est une sous-classe **[L]** : lecture de Home Assistant,
non observée sur le correctif.

**Ce que le correctif ne règle pas.**

- **D7 reste ouvert.** Après une publication refusée, `confirmee` peut encore conclure `applied` sur
  un ACK antérieur. Le cycle se croit réussi, mais il se ferme normalement et le blocage ne persiste
  plus. Correction prévue par A-AC-1 et A-CF-2 (§6.2, §6.3), soumise au GO du Lot 1.
- **Autres interruptions du bridge** (arrêt de l'appelant, redémarrage de HA pendant une
  transaction) : le helper, restauré au démarrage, peut rester occupé et bloquer le précheck. Aucun
  gardien ne le libère. **[L]**, non observé. À traiter avec l'architecture cible ; proposé comme
  **AR-11**.
- **Scripts chauffage** (`10_scripts/chauffage/application_consigne.yaml`,
  `courbe_de_chauffe/application_parallele.yaml`, `courbe_de_chauffe/application_pente.yaml`) :
  même construction (helper écrit, puis `mqtt.publish` sans garde) **[L]**. Hors C59 (en-tête,
  « Dépendances »). Signalé comme **AR-12**, sans correctif.
- **Recorder — rectificatif.** Une première rédaction disait que le recorder ne restituait aucun
  historique. C'est **inexact** : l'historique vide concernait des entités absentes de la liste
  `include` de `recorder.yaml` (`sensor.boiler_dhw_temperature`, `sensor.boiler_dhw_setpoint`,
  helpers de requête), donc non historisées par conception. `sensor.ecs_consigne_chaudiere_securisee`
  est historisée : le relevé n° 1 du §12.6 reste faisable.

**Arbitrages proposés.**

| Réf | Question | Recommandation |
|---|---|---|
| **AR-11** | Libérer un helper de requête ECS orphelin (occupé alors que le bridge ne tourne pas), au démarrage de HA ou à l'ouverture de session ? | **Oui, dans l'architecture cible** (Lot 2) : sans cela, toute interruption autre qu'une erreur de publication bloque encore l'ECS. |
| **AR-12** | Appliquer la même garde aux trois scripts chauffage ? | **Oui, hors C59** : même défaut, autre domaine ; à ouvrir ou rattacher par l'opérateur. |

**Déploiement et preuves.**

| État | Fait (2026-11-22, heure locale) |
|---|---|
| Git | Fusionné sur `main` : `bd789f62` (#884). |
| Clone runtime | `/config` avancé de `6a5c83c3` à `bd789f62` par `git merge --ff-only origin/main`, à 22:0x. Les modifications locales préexistantes, sans rapport avec C59, n'ont pas été touchées. |
| Home Assistant | `check_config` = `valid`, puis `script.reload` à 22:16, hors cycle ECS et sans aucun script en cours. La configuration chargée de `script.ecs_appliquer_consigne_bridge` porte `continue_on_error: true` sur `mqtt.publish`. |
| Validation, chemin nominal | **L4**. 22:17:06 : appel manuel du bridge à 11 °C (sous la température du ballon, sans effet thermique). Trace `finished` jusqu'à l'étape 9, ACK `applied` corrélé (même `request_id`), helper vide, `getTempWWsoll` = 11 sur la chaudière. 22:18:16 et 22:18:32 : le gardien hors cycle (`10250000000006`) ramène la consigne à 10 °C par deux transactions `finished` ; dernier ACK `applied` corrélé ; `getTempWWsoll` = 10 sur la chaudière. |
| Validation, chemin d'erreur | **Non établie.** Une publication refusée qui conclut *timeout local HA* et laisse le helper vide n'est pas provoquée (même logique que AR-6). Elle reste une **réserve opportuniste**. |

---

## 14. Réparation du retry existant (2026-12-28)

**Décision du propriétaire (2026-12-28).** Accord pour réparer le retry existant, limité à trois
modifications : « retirer l'exclusion comme dans #915, renvoyer 10 °C et non la consigne haute quand
c'est le retour qui est perdu, et ne renvoyer que pendant un cycle ». Cet accord **ne vaut pas** GO
des Lots 1 et 2 : les textes du §6 restent non appliqués.

**Constat.** Quand le pont ne répond pas, les capteurs gardent l'accusé de la transaction
précédente, le plus souvent `applied`. L'armement en concluait qu'il n'y avait rien à renvoyer. Le
retry restait donc inactif dans le cas pour lequel il existe. Même défaut que celui corrigé pour le
chauffage par #915 (rapport d'audit du 2026-12-24, ARB-11).

**Aucun cas réel connu.** Le dépôt ne contient aucun cas de commande perdue dont le renvoi aurait été
bloqué par cette exclusion. Le 2026-11-04, l'accusé affiché était `accepted` ; le 2026-11-22, le
bridge s'arrêtait en erreur avant de conclure.

**Modifications.**

| Fichier | Changement |
|---|---|
| `retry_transactionnel/armement.yaml` | L'accusé d'une **autre** transaction ne conclut plus rien : exclusion retirée. |
| `retry_transactionnel/declenchement.yaml` | Le renvoi exige `input_boolean.ecs_cycle_en_cours` à `on`. |
| `10_scripts/ecs/cycle.yaml` | Étape 8 : la cible de session passe à 10 °C avant l'envoi du retour. |
| `contrats/boiler/retry_transactionnel.md` | v1.1 → **v1.2**, §3 et §6.1. Chauffage inchangé. |
| `contrats/ecs/ecs_pipeline_global_cycle.md` | §4.6 : une phrase. |
| `check_boiler_transactionnel_contracts.py` | **T18** étendu à l'ECS : qualification du timeout, cycle exigé, cible de session écrite avant la consigne haute et avant le retour. |

**Effet sur les constats** (simulation, automatisations et scripts réels) :

| Réf | Après correctif |
|---|---|
| **D1** | **Partiel.** Consigne haute renvoyée 30 s après l'échec quand le cycle continue, c'est-à-dire quand l'accusé affiché est `applied` (D7). S'il vaut autre chose, le cycle ferme la session avant le renvoi, comme le 2026-11-04 : **inchangé**. |
| **D2** | **Corrigé** quand le cycle continue : 10 °C est renvoyé, avant la fin du cycle. Sinon le gardien hors cycle s'en charge, comme avant. |
| **D3** | **Ouvert, et plus facile à atteindre.** Le renvoi d'un boost porte la consigne haute. Boost perdu : sans effet, elle est déjà en place. Boost appliqué dont l'accusé s'est perdu : le renvoi l'annule. |
| **D4** | **Corrigé.** Après le watchdog, la consigne haute ne repart plus. |
| **D5** | **Ouvert.** Un renvoi abandonné laisse `retry_pending` à `on` jusqu'à la commande suivante, qui l'efface. |
| **D6** | **Ouvert, et plus facile à atteindre.** Un renvoi sans transaction laisse le compteur à 1 ; la commande suivante, si elle se perd, n'est pas renvoyée. Elle ne l'était pas non plus avant. |
| **D7** | **Ouvert.** Non touché. Le bridge corrèle bien l'accusé à sa commande ; seule la relecture de `confirmee` ne le fait pas. Le renvoi en dépend : c'est elle qui laisse le cycle continuer. |
| **D8** | **Ouvert.** Non touché. |
| **D9** | **Ouvert, un peu plus de bruit.** Une commande de gardien restée sans réponse journalise « ECS retry bloque » même quand l'accusé affiché est `applied`. |
| **D10** | Déjà traité (§13). Une publication refusée au compte qui lance le cycle est maintenant renvoyée par l'automatisation, qui n'agit pas au nom de ce compte. |

**Deux cas moins bons qu'avant**, trouvés en simulation :

- **Boost appliqué, accusé perdu.** Le renvoi ramène 54 °C à 49 °C. Le ballon finit entre 49,0 et
  49,8 °C au lieu de 50 °C, et le cycle s'arrête au watchdog (30 min) au lieu de 25 min environ. Si
  le pont a répondu `accepted`, rien ne change : l'ancien retry faisait déjà ce renvoi.
- **Retour demandé pendant un renvoi resté sans réponse.** Le bridge ne traite qu'un appel à la fois
  (`mode: single`) : le retour est ignoré, le cycle se ferme, et le gardien hors cycle remet 10 °C
  environ 2 min plus tard, dont 20 s hors cycle. Il faut un boost sans accusé, un renvoi perdu et la
  cible atteinte dans les mêmes 15 s.

**Reste ouvert**, à traiter par les Lots 1 et 2 s'ils sont acceptés : D7 ; l'incident du 2026-11-04,
où le cycle ferme la session avant le renvoi ; le boost perdu (D3) ; le compteur figé (D6).

**Déploiement et preuves.**

| Preuve | Niveau | Qualification |
|---|---|---|
| CI verte, T18 comprise ; essais simulés `tools/banc_ha/tests/test_retry_ecs.py` | — | Acquise à la fusion |
| Après rechargement, la configuration chargée des automatisations `10250000000028` et `…030` et de `script.chauffage_ecs_cycle` porte les trois modifications | L3 | **Verrou actif solvable** |
| Sept jours de cycles sans renvoi parasite : `last_triggered` de `10250000000030` ne change pas sans « ECS timeout » au journal | L3 | **Verrou actif solvable** |
| Un renvoi réel qui aboutit pendant un cycle | L3 | **Réserve opportuniste** : aucune perte n'est provoquée (AR-6) |
