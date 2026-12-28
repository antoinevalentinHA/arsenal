# CONTRAT ARSENAL — DÉSHUMIDIFICATEUR CAVE
## Autorité de domaine — régimes automatique et manuel

**Version contrat :** v1.2

| Champ | Valeur |
|---|---|
| **Statut** | **En vigueur — chantier C40 CLOS (terrain validé 2026-07-26).** Tout livré : échafaudage, bascule (application = consommateur exécutoire unique ; producteurs de décision ; retry souverain), UI « Autorité & reprise en main » (intention + médiation + affichage conditionnel), garde CI `R-CALL-DESHUM` (numerus clausus + anti-routage + interdiction d'appel direct), retrait physique switchbot (v2.1.0). |
| **Domaine** | Déshumidificateur cave. Actionneur **SwitchBot mécanique aveugle** (`switch.deshumidificateur` ; aucun retour API) ; état réel = `binary_sensor.deshumidificateur_actif` (`power > 100 W`). **Mono-appareil.** |
| **Instancie** | Doctrine transverse [`autorite_de_domaine.md`](../../architecture/03_doctrines/autorite_de_domaine.md). |
| **Patrons** | Pilotes VMC [`vmc.md`](../vmc.md) §16 · climatisation [`16_autorite_de_domaine_climatisation.md`](../climatisation/16_autorite_de_domaine_climatisation.md) §16 · chauffage [`85_autorite_de_domaine_chauffage.md`](../chauffage/85_autorite_de_domaine_chauffage.md) (tous clos, terrain validé). |
| **Origine** | Chantier **C40** ; cadrage [`cadrage_autorite_de_domaine_mode_manuel_deshumidificateur.md`](../../audits/02_conception/deshumidificateur/cadrage_autorite_de_domaine_mode_manuel_deshumidificateur.md) (décisions D1–D10). |

> **Portée.** Cette section **crée** pour le déshumidificateur la gouvernance d'autorité absente, en
> **instanciant** le patron transverse validé — non une invention libre. Elle définit des vérités,
> responsabilités et comportements attendus ; elle **ne conçoit aucun** helper, automation, UI ni
> détail d'implémentation, et **ne fige aucun identifiant**. En cas de divergence sur la titularité, la
> doctrine et le présent contrat font foi.

---

## 1. Principe et titulaires

À un instant donné, l'autorité décisionnelle du déshumidificateur est détenue par **un seul
titulaire** : **régime automatique** → Arsenal ; **régime manuel** → l'utilisateur. Formule
directrice : **unicité de l'autorité, révocabilité de sa délégation**. La **souveraineté d'observation**
du domaine ([`deshumidificateur.md`](deshumidificateur.md) : « un système non pilotable ne peut être
gouverné que par observation ») est **conservée dans son unicité** et **précisée dans sa titularité** :
Arsenal reste l'autorité *par défaut*, mais cette autorité est **délégable et révocable**.

---

## 2. Décision exécutoire, écrivain unique, chemin canonique

- Il existe, à chaque instant, **une seule décision exécutoire** — l'état `∈ {on, off}` réellement
  commandé, porté par une **décision exécutoire dérivée** (`sensor.deshumidificateur_etat_commande`,
  nom indicatif).
- L'**écrivain physique unique** est `script.set_deshumidificateur_state`, **dans les deux régimes**
  (déjà « autorité d'exécution unique » du domaine). Aucune commande directe de `switch.deshumidificateur`
  hors ce chemin.
- **Numerus clausus des appelants** (patron CH-4 chauffage) : les seuls invocateurs fonctionnels de
  `set_deshumidificateur_state` sont **l'automation d'application** (consommateur exécutoire unique) et
  le **retry** transactionnel (`retry_on`, `retry_off`). Tout autre appelant = rupture de souveraineté
  d'exécution ; ajout par amendement explicite, jamais runtime silencieux. **Garde CI** : `R-CALL-DESHUM`
  (`tools/arsenal_ci/execution/r_call_deshum.py`) — trois invariants : (1) miroir mécanique de l'allow-list
  ci-dessous, gardé par méta-test contrat↔constante ; (2) interdiction de tout routage déshum via
  l'exécuteur switchbot générique (`script.bot_transaction_execute`, cf. §9) ; (3) **interdiction d'appel
  direct** à `switch.deshumidificateur` (`switch.turn_on/off/toggle`) hors l'écrivain unique
  (`10_scripts/deshumidificateur/forcer_etat.yaml`) — invariant I1 **migré** du checker switchbot en C40.

  <!-- R-CALL-DESHUM:ALLOWLIST:BEGIN -->
  - `11_automations/deshumidificateur/application.yaml`
  - `11_automations/deshumidificateur/retry_on.yaml`
  - `11_automations/deshumidificateur/retry_off.yaml`
  <!-- R-CALL-DESHUM:ALLOWLIST:END -->
- La **décision automatique** (`binary_sensor.deshumidificateur_cave_demarrage_recommande`) demeure
  **calculée en permanence** ; en **régime manuel** elle est **non exécutoire** (information : décision
  théorique d'Arsenal).

**Disponibilité stricte — aucun fallback métier.** La décision exécutoire n'est **valide** que si le
titulaire porte une valeur valide (`automatique`/`manuel`) **et** que la source désignée est valide (en
auto, la décision automatique ; en manuel, la consigne). À défaut → **indisponible → abstention**
(aucune commande) ; l'état réel conserve sa dernière valeur ; la cause est exposée. Un
`unknown`/`unavailable` ne vaut ni un régime, ni « automatique » — aucune valeur substituée. La
validation d'exécution reste **transactionnelle** (guard borné + retry ; l'actionneur étant aveugle,
la confirmation passe par `binary_sensor.deshumidificateur_actif`).

---

## 3. Surface de commande manuelle

- La surface est **binaire `{marche, arrêt}`** (`{on, off}`). Le titulaire manuel **écrit l'état
  cible**, qui **devient** la décision exécutoire.
- **Portée mono-appareil (cave)** : un seul `switch.deshumidificateur`. Aucun mode/vitesse (l'appareil
  n'en a pas).

---

## 4. Transitions, restitution, redémarrage

**Principes.** Le changement de titulaire est **explicite, observable, déterministe** ; **aucune reprise
silencieuse**. **Entrée en manuel — atomique et supervisée** : (1) valider l'état demandé (`on`/`off`) —
à défaut abstention + cause ; (2) écrire la consigne ; (3) transférer l'autorité (titulaire → manuel) ;
(4) convergence par la décision exécutoire unique (§2). L'UI **appelle** ces primitives sans orchestrer.
**Médiation par intention** (patron clim/VMC/chauffage) : le sélecteur écrit un **porteur d'intention de
surface** (sans `initial:`) ; une automation le traduit en primitive supervisée, gardée « n'agir que si
l'intention diffère du titulaire réel » ; une seconde re-synchronise l'intention sur le titulaire réel.

**Retour en automatique — explicite et tracé** (primitive dédiée) ; la consigne manuelle est laissée
telle quelle et ignorée en automatique. La restitution est un **geste**.

**Durée — indéfini, restitution explicite SEULEMENT (1er périmètre).** Le régime manuel est **indéfini
jusqu'à restitution explicite**. **Aucune expiration** dans ce contrat : l'expiration volontaire
(INV-AUT-7) est une **extension future distincte, hors périmètre** — non intégrée implicitement.

**Redémarrage.** Déterministe, conforme au titulaire restauré, **sans reprise silencieuse** ; après le
gate de stabilité, application **unique** de la décision exécutoire du titulaire restauré (convergence
boot ordonnée). Bootstrap ≠ fallback ; porteurs sans `initial:`. La convergence attend **5 min après** ce
gate (v1.1), durée de stabilité déjà exigée du besoin ([`deshumidificateur.md`](deshumidificateur.md),
§ Activation différée) : un besoin restauré puis démenti par la première mesure ne lance aucun cycle.

**Réévaluation au démarrage (v1.2, décision du propriétaire du 2026-12-28).** En automatique, la
convergence au démarrage **réévalue** la décision, durées minimales de marche et d'arrêt comprises, comme au
retour de disponibilité : elle reprend une marche comme un **arrêt** en attente. Elle ne recopie plus l'état
réel, qui laissait tourner sans fin un appareil dont le besoin avait disparu juste avant ou pendant l'arrêt de
Home Assistant. Ce n'est pas une reprise silencieuse : l'autorité ne change pas de titulaire. Un redémarrage relance
l'application même après un échec déjà qualifié : le plafond de deux corrections vaut pour **chaque**
démarrage.

**Retour de disponibilité (v1.1), régime automatique seulement.** Une décision prise pendant que le
SwitchBot est absent n'émet aucune commande. Au retour du SwitchBot ou de la mesure, tenu 2 min, une
convergence **réévalue** la décision par le producteur, durées minimales de marche et d'arrêt comprises.
Elle n'agit que si le SwitchBot **et** la mesure sont disponibles, si aucune transaction n'est en cours, si
un écart est constaté (ou si un besoin tenu 5 min n'a reçu aucune décision) et si aucun échec n'est déjà
qualifié sur la même cible, même ancien. Elle ne rejoue aucune commande passée. **Un clignotement de
disponibilité ne rend jamais un budget de corrections.**

**Régime manuel : aucune reprise au retour (v1.1).** Rien ne distingue une consigne non appliquée d'un
appareil arrêté ou lancé à son propre bouton, et ce geste prime. **Une consigne donnée pendant que le
SwitchBot ou la mesure est absent peut donc rester sans effet**, comme celle qu'une coupure de courant a
interrompue ou qu'un redémarrage n'a pas pu appliquer. Pour l'appliquer : choisir l'autre état, puis de
nouveau l'état voulu. Le redémarrage suivant l'applique aussi, si les deux sont alors présents.

**Mesure absente (v1.2, décision du propriétaire du 2026-12-28).** Sans mesure lisible, l'état réel vaut
`off` (repli retenu, C34 vague 1, § 10.5) : une commande partirait à l'aveugle et épuiserait les deux
corrections. Ni la convergence ni l'écrivain n'agissent donc sans elle, dans les deux régimes : aucune mise
en marche, même manuelle, avant le retour de la prise. L'appareil reste utilisable à son propre bouton. Ce
retour reprend la décision en automatique ; en manuel, la consigne est à donner de nouveau.
**Limite :** ce refus n'écrit aucun verdict. `deshumidificateur_conformite_execution` garde donc le précédent,
même si la prise est en panne et que la cave reste humide ; seule la mesure affichée `unavailable` le montre.

---

## 5. Protections impératives et distinction en niveaux

| Niveau | Nature | Rapport à l'autorité |
|---|---|---|
| **(a) Commandabilité & intégrité d'exécution** | Guard transactionnel + conformité (`deshumidificateur_conformite_execution`) ; actionneur / vérité disponibles | Prime dans les **deux régimes** ; borne l'exécution, **n'est pas** une reprise d'autorité |
| **(b) — sans objet** | Aucun invariant de fonctionnement permanent (l'appareil a un arrêt légitime) | *néant* (doctrine §6) |
| **(c) Sélection marche/arrêt & politiques temporelles** | Politique décisionnelle négociable | Couche **où s'exerce** l'autorité |

- **Min-on & min-off — politiques d'usage, NON opposables au manuel (D5 / D5-bis).** `timer.deshumidificateur_cycle`
  (min-on) et `timer.deshumidificateur_blocage_redemarrage` (min-off) sont **contractuellement classés
  « politique d'usage — non invariante », « Autorité : aucune »**, réglables (jusqu'à 0). **Aucune
  protection matérielle démontrée.** Ils demeurent des **gardes de la décision automatique**
  (catégorie B) et **ne contraignent pas le titulaire manuel** :
  - une **commande manuelle d'arrêt pendant le cycle minimal de marche** est **exécutoire immédiatement**
    (le min-on ne maintient jamais l'appareil en marche contre une commande manuelle d'arrêt) ;
  - une **commande manuelle de marche** n'est pas différée par le min-off.
  > **Requalification future.** Si une contrainte matérielle du compresseur (min-off/min-on) est un jour
  > **démontrée** (datasheet / retour constructeur), elle deviendrait une **protection de catégorie A**
  > opposable aux **deux** régimes — via un amendement explicite, jamais par défaut.

---

## 6. Blocages / catégories A-B

- **Catégorie A (impératives, deux régimes)** : intégrité d'exécution (guard/conformité), commandabilité
  (actionneur / vérité disponibles). Non outrepassables.
- **Catégorie B (négociables, non opposables au manuel)** : min-on, min-off (politiques d'usage
  automatiques, §5). Restent **pleinement actives en automatique** ; **exposées** comme information.

---

## 7. Retry — souveraineté de la décision rejouée

Le retry (`retry_on`/`retry_off`) **relit la décision exécutoire courante avant toute réémission** :

- si la décision exécutoire a **changé** entre l'échec et la réémission → **annulation du retry périmé**
  (la commande échouée n'est plus souveraine ; l'automation d'application appliquera la nouvelle sur son
  propre déclencheur) ;
- sinon → réémission de la **valeur exécutoire courante** — **jamais** un payload historique.

**Prise ou SwitchBot absent au moment du retry (v1.2).** L'écrivain n'émettrait rien et n'écrirait aucun
verdict : la correction n'est pas consommée. En automatique, le retry **attend** que les deux soient revenus
depuis 2 min, puis fait réévaluer la décision par le producteur (§4) et n'agit que si elle tient toujours. En
manuel, il s'abstient : la consigne est à donner de nouveau (§4). Dans les deux cas, il ne se relance pas
lui-même.

**Invariant : aucune réémission d'une commande devenue non souveraine.**

---

## 8. Répartition décision / application (bascule)

- `binary_sensor.deshumidificateur_cave_demarrage_recommande` reste la **décision automatique** ; les
  automations `activation` / `desactivation` deviennent des **producteurs de décision auto** (elles
  conservent la discipline de timing auto — stabilité, min-on/min-off en catégorie B — et **publient**
  la décision auto, branche « auto » de la décision exécutoire) et **cessent d'appeler l'écrivain**.
- L'**automation d'application** est le **consommateur exécutoire unique** de la décision exécutoire et
  l'**unique appelant fonctionnel** de `set_deshumidificateur_state` (hors retry, §7). Elle réagit au changement
  d'**état** de cette décision, jamais à celui d'un attribut (besoin théorique, icône) : en manuel, une
  variation d'humidité ne défait pas un geste au bouton. `reconciliation_demarrage`
  est **absorbée** par la convergence boot de l'application.
- La **convergence** (démarrage et retour de disponibilité, §4) n'appelle pas l'écrivain : elle fait
  réévaluer la décision par le producteur, puis signale l'application.
- L'écrivain **conclut toujours** par le guard, y compris quand l'émission lève une erreur (v1.1). Sans
  verdict, l'échec resterait invisible et ne compterait pas dans les deux corrections.

---

## 9. Écrivain physique unique — pas de seconde primitive

L'écrivain canonique est **`set_deshumidificateur_state`**. La couche switchbot transactionnelle
**générique** `bot_transaction_execute` (`switchbot_transactionnel.md`) est **dormante** pour ce domaine
(le déshum figure à son registre mais **aucun appelant** ne l'invoque). Pour garantir **une seule
primitive physique légitime**, tout **routage déshum via cet exécuteur est interdit par garde CI**
(`R-CALL-DESHUM`, anti-routage §2) — **livré (bascule)**.

Le **retrait physique** du support déshumidificateur de `bot_transaction_execute` (branches
`is_deshumidificateur` + helpers dormants `input_boolean.bot_tx_lock_deshumidificateur`,
`timer.bot_tx_cooldown_deshumidificateur`, `counter.bot_tx_failures_deshumidificateur`, capteurs
diagnostic associés) est **livré (C40)** : branches et helpers supprimés (aucun appelant ne les
invoquait) ; agrégateur `bot_tx_running` réduit à `bot_chambre_parents` ; contrat partagé
[`switchbot_transactionnel.md`](../switchbot_transactionnel.md) révisé **v2.0.1 → v2.1.0** (déshum
hors registre §4 ; niveau B conservé comme capacité sans cible active) + son checker de-déshummisé.
L'invariant I1 « aucun appel direct à `switch.deshumidificateur` » est **migré** vers `R-CALL-DESHUM`
(§2). Résultat : **une seule primitive physique légitime**, gouvernée par le domaine.

---

## 10. Articulation avec les contrats voisins

- [`deshumidificateur.md`](deshumidificateur.md) — la souveraineté d'observation et l'écrivain d'exécution
  unique sont **conservés** ; le présent contrat **ajoute** la gouvernance d'autorité (titulaire,
  numerus clausus) et **précise** que la décision automatique est **non exécutoire** en régime manuel.
- [`guard.md`](guard.md) — inchangé : le guard reste transactionnel (borné, sans action, sans réémission).

---

## 11. État de l'implémentation

**Cible contractuelle — échafaudage + bascule livrés ; UI à venir.**

- **Livré (échafaudage)** : titulaire `input_select.deshumidificateur_titulaire_autorite` +
  consigne manuelle `input_select.deshumidificateur_consigne_manuelle` (`{on, off}`, sans `initial:`) ;
  primitives `script.deshumidificateur_entrer_mode_manuel` (atomique) / `…_revenir_mode_automatique`.
- **Livré (bascule)** :
  - **décision auto publiée** `input_select.deshumidificateur_decision_auto` (`{on, off}`, sans
    `initial:`) — branche « auto » de la décision exécutoire (§8) ;
  - décision exécutoire dérivée `sensor.deshumidificateur_etat_commande` **raffinée** : auto =
    `decision_auto` (publiée), manuel = consigne, anti-fallback via `availability` ; `demarrage_recommande`
    reste la décision **théorique** (`etat_theorique`) ;
  - `activation`/`desactivation` → **producteurs de décision auto** (publient `decision_auto`, n'appellent
    plus l'écrivain ; discipline de timing conservée) ;
  - **automation d'application** `deshumidificateur_application` — consommateur exécutoire unique
    (`mode: queued` sans perte, relecture live, abstention si invalide/conforme ; impulsion unique
    état-OU-événement) ;
  - **convergence au démarrage** `deshumidificateur_convergence_boot` + primitive `converger_auto`
    (producteur pur ; absorbe `reconciliation_demarrage`) ; restitution déterministe (§4). Elle part au
    **passage** de `input_boolean.systeme_stable` à `on`, tenu 5 min : cette entité étant restaurée à `on`,
    une attente lancée au démarrage passerait aussitôt. Elle part aussi 2 min après le retour de
    `switch.deshumidificateur` ou de `sensor.prise_deshumidificateur_power` (la prise peut d'abord
    republier sa dernière valeur) ;
  - **retry souverain** `retry_on`/`retry_off` (§7) ;
  - **garde CI** `R-CALL-DESHUM` : numerus clausus {application, retry_on, retry_off} + anti-routage
    switchbot (§2/§9).
- **Livré (retrait physique)** : support déshum retiré de `bot_transaction_execute` (branches + helpers
  dormants) ; `bot_tx_running` réduit à `bot_chambre_parents` ; `switchbot_transactionnel.md`
  v2.0.1 → v2.1.0 + checker de-déshummisé ; invariant I1 (appel direct) migré vers `R-CALL-DESHUM` (§9).
- **Livré (UI)** : section « Autorité & reprise en main » — porteur d'intention
  `input_select.deshumidificateur_autorite_intention` (`{automatique, manuel}`, sans `initial:`) +
  2 automations de médiation (exécution intention→primitive gardée `intention≠titulaire` + `systeme_stable` ;
  synchro intention←titulaire idempotente, boot + transfert) ; cartes `15_autorite/`
  (`carte_action_deshum_autorite`, `carte_action_deshum_mode`, `carte_deshum_decision_commandee`) ;
  dashboard `principal.yaml` avec affichage conditionnel sur le titulaire réel (manuel → sélecteur
  `{marche, arrêt}` + décision exécutoire + rappel décision théorique ; auto → Conditions + Décision).
  Reprise ET restitution par le même sélecteur (pas de bouton séparé) ; Mesures + Historique dans les
  deux régimes. L'UI n'écrit jamais le titulaire ni ne commande d'exécution.
- **Min-on / min-off** : politiques d'usage (dérogation, §5) — rien à durcir côté matériel sans
  démonstration.

---

*Contrat d'autorité de domaine — déshumidificateur cave. Instancie
[`autorite_de_domaine.md`](../../architecture/03_doctrines/autorite_de_domaine.md). En cas de divergence
sur la titularité de l'autorité, la doctrine et le présent contrat font foi.*
