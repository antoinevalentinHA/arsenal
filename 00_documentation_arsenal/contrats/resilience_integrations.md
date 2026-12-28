# ARSENAL — Contrat de résilience des intégrations

**Composant :** `arsenal-ha`
**Version :** v3.12
**Scope :** Détection et relance automatique des intégrations critiques (gel des données, indisponibilité des entités, échec de configuration d'une entrée) ; pour Zigbee2MQTT, communication effective avec le pont (§7.1).
**Maille de couverture :** l'**entrée de configuration** (*config entry*) — voir §12.
**Mode d'application :** report-only — voir §10 et le registre.
**Dépendances :**
- `script.resilience_integration_recover` (action canon)
- `binary_sensor.panne_secteur_en_cours` (inhibition secteur)
- `binary_sensor.contexte_wan_indisponible` (inhibition WAN des intégrations cloud — voir §11)
- Contrat `pannes/internet/30` — contexte de remédiation réseau
- Contrat Notifications
- Doctrine [`gestion_du_temps.md`](../architecture/03_doctrines/gestion_du_temps.md) — réveil périodique de la couche observation (§13.3)
- Doctrine [`solvabilite_probatoire.md`](../architecture/03_doctrines/solvabilite_probatoire.md) — qualification des preuves et des réserves (§13.3, §14.1)
- Doctrine [`restauration_etat_helpers.md`](../architecture/03_doctrines/restauration_etat_helpers.md) — non-persistance du moyen d'essai (§7.1.7)
- Contrat [`architecture/01_recorder/contrat.md`](../architecture/01_recorder/contrat.md) — enregistrement de l'état N2 (§7.1.2, R-Z2M-3 bis)
- Registre : `scripts/arsenal_contracts/resilience_integrations_registre.yaml`

---

## 1. Principe fondamental

> Une intégration peut défaillir de trois manières orthogonales :
> ses données peuvent **vieillir** (fraîcheur), ses entités peuvent **disparaître** (disponibilité),
> ou l'une de ses **entrées de configuration** peut ne plus se charger (échec de configuration).
> Un détecteur de fraîcheur ne détecte pas une disparition.
> Ni l'un ni l'autre ne détecte une entrée qui échoue pendant qu'une entrée voisine reste saine.
> **Un âge figé bas ne vaut jamais preuve de santé. Un périmètre peuplé non plus.**

Les trois axes doivent exister **séparément**. Aucun ne peut servir de substitut à un autre.

---

## 2. Définitions opposables

| Terme | Définition |
|---|---|
| **Entrée de configuration** | Unité de chargement de Home Assistant (*config entry*), identifiée par son `entry_id`. C'est elle qui est chargée, qui échoue et qui se recharge. Un domaine d'intégration peut en porter **plusieurs, indépendantes**. **C'est la maille de couverture du présent contrat** (§12). |
| **Domaine d'intégration** | Nom technique de l'intégration (`homekit_controller`, `switchbot`, `ping`…). **N'est pas une unité de défaillance** : il regroupe des entrées qui défaillent séparément. |
| **Fraîcheur** | Âge des données, dérivé du `last_reported` le plus récent des membres exploitables du groupe source, plafonné. Mesure la *liveness* (l'intégration rapporte-t-elle encore ?), pas la stabilité de la valeur. `last_reported` se rafraîchit à chaque écriture du coordinateur même valeur identique ; `last_updated`/`last_changed` ne bougent qu'au changement de valeur et feraient passer une intégration saine mais « calme » pour gelée. |
| **Disponibilité** | Présence d'au moins un membre exploitable du groupe source. L'**indisponibilité franche** = « 0 membre exploitable » maintenu sur une temporisation. Mesure la disparition. |
| **Échec de configuration** | État de l'**entrée** elle-même : elle n'est pas chargée et ne se charge pas. Porte sur l'entrée, jamais sur ses entités (§13). |
| **Recovery** | Procédure de relance déléguée au script canon `resilience_integration_recover` (attempt / reprise / reset ; blocage au plafond intégré depuis la v3.5), bornée par backoff et plafond, inhibée en panne secteur ou WAN — une tentative inhibée est **reportée**, jamais perdue (R-RECOV-8). |
| **Épisode de recovery** | Séquence ouverte à la première tentative, **faite ou reportée** (R-RECOV-8), et fermée par un **retour constaté**. Un épisode reste ouvert tant que le backoff tourne **ou** que le compteur de tentatives est non nul. **N'est pas** synonyme de « backoff actif » : l'expiration du backoff est un événement *interne* à l'épisode (§4.1). |
| **Chaîne complète** | Entrée possédant tous les maillons des couches diagnostic, décision, action, UI (§4), câblant **les trois** axes applicables à son mode. |
| **Chaîne orpheline** | Infrastructure de diagnostic et/ou d'action présente, mais **aucune automation de décision** ne la consomme. L'incident est diagnostiqué, jamais traité. **Non conforme.** |
| **Chaîne aveugle** | Automation de décision présente mais ne déclenchant que sur **un seul** axe (typiquement la fraîcheur), ignorant les autres axes applicables. **Non conforme.** |
| **Chaîne mal ancrée** | Chaîne dont le périmètre de détection contient des entités **n'appartenant pas** à l'entrée que son action répare. Elle observe ce qu'elle ne répare pas et répare ce qu'elle n'observe pas. **Non conforme** — et plus dangereuse que les deux précédentes, car elle produit un signal vert (§12.3). |
| **Entrée non couverte** | Entrée de configuration existante qu'aucune chaîne ne déclare ni n'observe. **Écart**, jamais un silence légitime (§12.2). |
| **Exception documentée** | Intégration dérogeant légitimement au canon d'âge, inscrite au registre avec motif (ex. disponibilité native + action propre). |

---

## 3. Les trois axes — règle de non-substitution

- L'axe **fraîcheur** repose sur un capteur d'âge et un binaire de gel avéré (seuil numérique, débouncé).
- L'axe **disponibilité** repose sur un comptage de membres exploitables du groupe source et un binaire d'indisponibilité franche (débouncé).
- L'axe **échec de configuration** repose sur l'état de l'entrée de configuration et un binaire d'échec avéré (débouncé) — voir §13.
- **Interdit :** utiliser l'âge comme preuve de disponibilité. Lorsque tous les membres deviennent indisponibles, l'âge peut se figer sur une dernière valeur basse ; le binaire de gel reste alors `off` et ne déclenche aucune relance. Cet état est couvert par l'axe disponibilité.
- **Interdit :** utiliser la fraîcheur ou la disponibilité comme preuve de chargement. Lorsqu'une entrée d'un domaine multi-entrées échoue, le périmètre agrégé du domaine reste frais et peuplé par les entrées saines ; les deux premiers binaires restent `off`. Cet état n'est couvert que par l'axe échec de configuration.

> Les deux règles ci-dessus ont la même forme : **un axe qui reste `off` n'est une preuve de santé que pour ce qu'il observe.**

### 3.1 Condition d'applicabilité de l'axe fraîcheur

L'axe fraîcheur repose sur une hypothèse qui n'est **pas universelle** : que le
coordinateur de l'intégration **écrive périodiquement**, même à valeur inchangée.
C'est le cas des intégrations en *polling*. Ce n'est **pas** le cas des entités
en *push* pur, qui ne rapportent qu'au changement d'état : `last_reported` y
reste figé tant que rien ne bouge, et l'âge croît linéairement **sur un
périmètre parfaitement sain**.

> **R-AXE1-1 (opposable).** Avant de câbler l'axe fraîcheur sur un périmètre,
> il faut avoir **constaté** que ses entités rapportent périodiquement hors
> changement d'état. À défaut, l'axe est **inapplicable** : il doit être déclaré
> `non_applicable` au registre, **jamais** simplement doté d'un seuil plus élevé.
>
> Relever le seuil ne corrige rien : l'âge d'une entité en push n'est pas borné.
> Un seuil, quel qu'il soit, finit par être franchi. Le défaut n'est pas un
> mauvais réglage, c'est une **absence de grandeur mesurable**.

> **R-AXE1-2.** Une entrée dont l'axe fraîcheur est inapplicable n'est pas pour
> autant sous-couverte : les axes disponibilité et échec de configuration
> suffisent à constituer une chaîne complète. Le mode déclaré au registre doit
> alors énoncer exactement les axes câblés.

> **R-AXE1-4 (constat récurrent).** À la date du 2026-08-24, l'axe fraîcheur
> s'est révélé **inapplicable trois fois sur quatre périmètres examinés** :
> `cover.*` d'un pont HomeKit, Meters SwitchBot BLE — tous en **push sur
> changement** — et il était **artificiellement maintenu applicable** sur le
> périmètre HomeKit historique par deux façades à tick périodique.
>
> Le cas nominal du canon d'âge — un coordinateur qui écrit périodiquement —
> décrit donc une **minorité** des périmètres d'Arsenal. En conséquence :
> l'applicabilité se **constate à chaque câblage**, jamais par analogie avec
> une autre chaîne. Un seuil repris d'un périmètre voisin n'est pas un
> réglage : c'est une hypothèse non vérifiée.

> **R-AXE1-3 (câblage).** L'inapplicabilité se déclare au script canon par le
> paramètre **`axe_fraicheur: false`**, qui retire le terme d'âge de la condition
> d'incident **et** de la condition de succès. Le script exige alors au moins un
> axe de substitution (`unavail_entity` ou `fail_entity`) : sans lui, la condition
> de succès serait vide et le script conclurait au retour sans rien constater.
> Cette exigence ne porte que sur les tentatives (`attempt`, `reprise`). Un
> `reset` ne lit aucun axe : le retour est déjà constaté par l'appelant.
> Neutraliser l'axe par un seuil sentinelle est **interdit** — c'est un
> contournement, pas une déclaration.

---

## 4. Anatomie d'une chaîne complète

**Diagnostic** — groupe source **restreint à une entrée** (§12.3) ; capteur d'âge ; binaire gel avéré ; binaire indisponibilité franche ; binaire échec de configuration ; binaire retour OK ; binaire recovery en cours.
**Décision** — automation déclenchant sur gel **et** indisponibilité **et** échec de configuration **et** fin de backoff **et** retour OK, sous garde `input_boolean.systeme_stable = on`, en `mode: single`, sans `time_pattern`.
**Action** — délégation à `script.resilience_integration_recover`, par appel direct de l'automatisation de la chaîne, appelant authentifié (R-RECOV-7) ; timer de backoff dédié ; compteur de tentatives dédié ; entrées **résolues à l'exécution** depuis le périmètre observé (§12.5.3) et rechargées une à une par `entry_id`.
**UI** — exposition non trompeuse de l'état des axes et du recovery, à la maille de l'entrée (§12.6).

### 4.1 Cycle de vie d'un épisode de recovery

Un épisode s'ouvre à la première tentative, faite ou reportée (R-RECOV-8), et
ne se ferme que d'une seule façon : un **retour constaté**. Entre les deux, le backoff démarre et expire
autant de fois qu'il y a de tentatives — ces expirations sont **internes** à
l'épisode, elles ne le referment pas.

> **R-RECOV-1 (opposable).** Le binaire « recovery en cours » décrit
> l'**ouverture d'un épisode**, jamais l'état d'un timer. Le définir sur le seul
> backoff actif en fait une **dent de scie** : le binaire retombe à chaque
> expiration, alors que l'épisode, lui, continue.
>
> Conséquence observée (§15) : le retour OK, débouncé, peut voir sa
> temporisation **coupée par une expiration de backoff**. Le retour n'est alors
> jamais prononcé, le compteur jamais remis à zéro, et l'épisode reste
> ouvert indéfiniment.

> **R-RECOV-2 (opposable).** Un **retour constaté referme l'épisode et réarme la
> chaîne**, y compris après un blocage au plafond. Un blocage n'est pas un état
> terminal : il borne les *relances*, il ne condamne pas l'intégration. Une
> intégration qui revient d'elle-même doit pouvoir bénéficier d'un budget de
> tentatives neuf au prochain incident.
>
> Le réarmement **DOIT** être notifié : le blocage l'ayant été (invariant 9), sa
> levée est une information de même nature.
>
> **Aucune garde n'arrête un `reset`**, hors refus d'un appel mal formé ou non
> authentifié (R-RECOV-7). Un retour constaté mais refusé laisse le compteur
> ouvert : les incidents suivants, même distincts et espacés, s'y ajoutent
> jusqu'au plafond.
>
> **Un retour trop bref n'est pas un retour constaté.** Sur une chaîne à
> `axe_fraicheur: false`, le binaire « retour OK » exige qu'au moins un membre
> du groupe source réponde, sans interruption, pendant toute sa temporisation.
> Lire le seul binaire d'indisponibilité ne suffit pas : sa temporisation est
> plus longue, il reste donc à `off` après une nouvelle disparition. L'épisode
> se refermerait équipement absent, avec un budget neuf à chaque clignotement.
>
> Une limite connue : sur toutes les chaînes, un retour pendant l'attente qui
> suit un rechargement (3 minutes) vaut succès de la tentative, même s'il est bref.

> **R-RECOV-3.** La fermeture d'un épisode ayant comporté au moins une tentative
> infructueuse **DOIT** être notifiée. Un épisode ouvert par une notification
> d'échec ne peut pas se refermer en silence — c'est l'exigence de l'invariant 9
> sur le « retour OK », qui doit être effectivement câblée et non seulement
> déclarée.

> **R-RECOV-4 (opposable) — bail.** Le timer de backoff est armé **avant** toute
> action de recovery. Tout chemin terminal d'une tentative laisse un timer actif,
> un compteur à zéro, un blocage notifié ou un refus notifié. Une interruption
> (erreur d'appel, redémarrage, rechargement des scripts) laisse donc toujours
> un timer, restauré par Home Assistant, qui provoquera une nouvelle tentative.
> La durée minimale du bail excède la durée maximale de la boucle de
> rechargement augmentée du délai d'attente.

> **R-RECOV-5 (opposable) — reprise.** À la stabilisation après démarrage
> (`input_boolean.systeme_stable` → `on`), chaque chaîne se réévalue : un retour
> déjà constaté referme l'épisode ; sinon, une chaîne en incident confirmé, sans
> timer actif et sous plafond, est traitée comme une tentative. Un timer actif
> n'est jamais préempté.
>
> Motif : les binaires d'axe à `delay_on` **restaurent** leur état au démarrage,
> sans transition ; une expiration de backoff survenue pendant l'arrêt est
> émise avant l'armement des déclencheurs, donc perdue. Sans reprise, un
> épisode en cours au redémarrage n'est plus jamais relancé.

> **R-RECOV-6 (opposable) — deux blocages.** Le **blocage par épuisement** est
> un état **mémorisé** de l'épisode : au **5ᵉ échec**, le compteur porte cinq
> tentatives réellement faites, le timer est arrêté et le blocage est notifié
> immédiatement. Le **blocage pour anomalie de domaine** est un **prédicat
> recalculé** sur la configuration (R-ANCRAGE-11) : il ne modifie **jamais** le
> compteur, arrête le timer et se notifie à chaque évaluation qui le constate.
> Les deux sont distincts dans les notifications et dans le journal. Le premier
> se lève par retour constaté (R-RECOV-2) ; le second par correction du
> périmètre, la relance étant alors déclenchée par l'opérateur (déclenchement de
> l'automatisation de la chaîne) ou par la reprise au démarrage.

> **R-RECOV-7 (opposable) — exclusivité par chaîne.** Le script canon refuse
> tout appel qui n'émane pas de l'exécution **en cours** de l'automatisation de
> la chaîne : le contexte de l'appel doit être égal au contexte de l'état de
> l'automatisation appelante, transmise par `appelant`. Chaque exécution
> d'automatisation crée un contexte neuf et l'écrit dans son état à son
> démarrage ; elle seule le détient. Avec `mode: single` sur l'automatisation et
> l'arrêt en cascade du script quand l'automatisation est interrompue, deux
> exécutions du script ne peuvent jamais manipuler simultanément le compteur et
> le timer d'une même chaîne. Démonstration : chantier C55 §5.6. Hypothèse
> unique : aucun code ne fabrique un objet contexte portant l'identifiant de
> celui d'une automatisation — hors du modèle de menace de la configuration.
>
> Le mode du script canon (`parallel`) n'est **pas** ce qui garantit
> l'exclusivité : il garantit seulement qu'une chaîne ne bloque pas les
> tentatives des autres.

> **R-RECOV-8 (opposable) — report d'une tentative inhibée.** Une tentative
> arrêtée par une garde d'inhibition (invariants 8 et 11) est **reportée sous
> bail** : le timer de backoff de la chaîne est armé pour **10 minutes**, puis le
> script s'arrête. À l'expiration, l'incident est réévalué ; la garde tenant
> toujours, la tentative est reportée de nouveau. La chaîne reprend donc sans
> intervention au plus tard 10 minutes après la levée de la garde.
>
> 1. **Seule une tentative qui aurait eu lieu est reportée** : l'inhibition
>    s'évalue après le plafond et après la confirmation de l'incident, avant tout
>    effet. Une chaîne bloquée ou sans incident n'arme rien.
> 2. **Un report n'est pas une tentative** : aucune action, compteur inchangé
>    (R-RECOV-6), aucune notification — le KO est attendu.
> 3. **Un timer actif n'est jamais prolongé** par un report.
> 4. Un retour constaté pendant l'inhibition referme l'épisode normalement
>    (`reset` n'est jamais inhibé), en silence si aucune tentative n'a été faite.
>
> Motif : l'axe en incident reste `on`, donc **sans nouvelle transition**, et
> rien d'autre ne réveille la chaîne à la levée de la garde. Avant v3.9, trois
> tentatives se perdaient ainsi jusqu'au redémarrage suivant : l'expiration d'un
> backoff sous garde, un incident né sous la garde, la reprise au démarrage
> (R-RECOV-5) quand l'épisode secteur est encore latché.
>
> L'échéance peut tomber juste après la levée de la garde : ce délai ne laisse
> donc pas à l'équipement le temps de revenir seul. Cette marge vient de l'épisode
> secteur, refermé 5 minutes après le retour du courant.

---

## 5. Invariants obligatoires

1. **Fraîcheur** — capteur d'âge dérivé de `last_reported` (liveness), plafonné. Usage de `last_updated`/`last_changed` proscrit ici : ils mesurent la stabilité de valeur, pas la liveness, et génèrent de faux gels sur intégration saine mais calme. **Cet axe présuppose une écriture périodique du coordinateur** — voir la condition d'applicabilité en §3.1, qui est une condition d'existence de l'axe, pas un réglage.
2. **Disponibilité** — binaire d'indisponibilité distinct de l'âge, fondé sur comptage de membres exploitables (« 0 membre exploitable » maintenu = indisponibilité confirmée).
3. **Non-substitution** — l'âge ne prouve pas la disponibilité ; ni l'un ni l'autre ne prouve le chargement de l'entrée (§3).
4. **Recovery** — convergence vers le script canon unique, jamais une seconde chaîne d'action.
5. **Retour OK** — détecté explicitement, conditionné à un **épisode de recovery ouvert** (§4.1, R-RECOV-1) — et non au seul backoff actif —, débouncé, et **notifié** (R-RECOV-3). Il se fonde sur la **présence** : au moins un membre du groupe source répond, sans interruption, pendant toute la temporisation. Ni le binaire d'indisponibilité à `off` ni un âge bas ne la prouvent (§3) : le premier attend 5 minutes avant de signaler une nouvelle disparition, le second se fige quand tous les membres ont disparu.
6. **Backoff** — borné par un cap.
7. **Plafond tentatives** — au 5ᵉ échec, blocage immédiat et notifié, arrêt des relances (R-RECOV-6). Le blocage borne les relances **sans être terminal** : un retour constaté referme l'épisode, réarme la chaîne et le notifie (R-RECOV-2).
8. **Inhibition panne secteur** — aucune tentative pendant `panne_secteur_en_cours = on` : elle est **reportée** (R-RECOV-8) ; le reset reste autorisé.
9. **Observabilité** — état des axes, compteur, backoff exposables ; notifications **effectivement émises** sur échec, blocage par épuisement, refus pour anomalie de domaine et retour OK ; une ligne de journal par issue (§13.3).
10. **Absence de boucle agressive** — `mode: single`, `max_exceeded: silent`, déclenchement sur transition, garde `systeme_stable`. **En couche décision uniquement** : le réveil périodique de la couche observation autorisé par R-AXE3-5 ne déroge pas à cet invariant (§13.3).
11. **Support WAN disponible** — une intégration de classe `cloud_wan` ne tente aucun recovery (`op` `attempt` ou `reprise`) tant que le contexte WAN est indisponible (`binary_sensor.contexte_wan_indisponible = on`). Cette inhibition ne concerne **que** les intégrations `cloud_wan` ; les intégrations `local_lan` n'y sont jamais soumises. Comme pour l'inhibition panne secteur (invariant 8), seules les tentatives (`attempt`, `reprise`) sont inhibées, et **reportées** (R-RECOV-8) ; `reset` reste autorisé.
12. **Maille entrée de configuration** — la couverture se déclare, se câble et se vérifie **par entrée**, jamais par domaine ni par nom commercial (§12).
13. **Ancrage détection ↔ action** — le périmètre observé appartient à l'entrée que l'action répare (§12.3).
14. **Axe échec de configuration** — troisième axe, observé sur l'état de l'entrée, débouncé, soumis aux gardes communes (§13).
15. **Honnêteté de l'indicateur** — aucun indicateur ne peut afficher sain un domaine dont une entrée est en échec ou non couverte (§12.6).
16. **Exclusivité par chaîne** — jamais deux exécutions simultanées du script canon pour une même chaîne : appel direct et bloquant par la seule automatisation de la chaîne, en `mode: single`, appelant authentifié (R-RECOV-7).
17. **Séparation dans l'action** — dans une tentative, le **plan** (résolution, exclusions, refus), le **résultat technique** (appels émis), l'**observation** (état des entrées après rechargement) et la **décision** (axes seuls) restent distincts ; aucune condition de décision ne lit les trois premiers (§9).

---

## 6. Interdictions absolues

- Relance non bornée (sans backoff ni plafond).
- Reload pendant une panne secteur active.
- Déclenchement sur un seul axe quand plusieurs sont requis (chaîne aveugle).
- Infrastructure de diagnostic sans automation consommatrice (chaîne orpheline).
- Appel direct à `homeassistant.reload_config_entry` ou `hassio.addon_restart` **hors** du script canon, **sauf exception inscrite au registre** (§7).
- Tenter un recovery d'une intégration `cloud_wan` pendant un contexte WAN indisponible ou un contexte de remédiation réseau actif (cf. `pannes/internet/30`).
- Coder `binary_sensor.contexte_wan_indisponible` en dur dans une garde globale du script canon : la garde WAN est **paramétrée** (`wan_entity`), pour qu'une intégration `local_lan` ne puisse jamais être inhibée par effet de bord.
- Inhiber une intégration `local_lan` (Airstage, HomeKit, SwitchBot, Synology, Zigbee2MQTT) sur un signal WAN.
- **Déclarer une couverture au nom d'un domaine** lorsque celui-ci porte plusieurs entrées : c'est une couverture partielle silencieuse (§12.2).
- **Ancrer la détection** d'une chaîne sur des entités n'appartenant pas à l'entrée que son action recharge (§12.3).
- **Substituer** l'axe fraîcheur ou l'axe disponibilité à l'axe échec de configuration (§3).
- **Traiter comme un incident** une entrée volontairement désactivée (`disabled_by` renseigné) (§13.2).
- **Déclencher un recovery sur `setup_retry` sans débounce**, en concurrence avec le réessai natif de Home Assistant (§13.2).
- **Exposer un indicateur de santé agrégé** calculé sur un sous-ensemble des entrées d'un domaine (§12.5).
- **Énumérer les entrées par balayage runtime** des entités : l'énumération est déclarative, elle vient du registre (§13.3).
- **Recharger une entrée par cible** (`target`, `entity_id`, `device_id`, `area_id`, `floor_id`, `label_id`) : mécanisme déprécié, retiré en Home Assistant 2027.4 ; `entry_id` obligatoire (§12.5.3).
- **Appeler le script canon** autrement que par l'exécution en cours de l'automatisation de la chaîne : appel manuel, appel d'une autre automatisation, `script.turn_on`, auto-appel (R-RECOV-7).
- **Exécuter partiellement** une action dont le périmètre résout une entrée hors du domaine attendu (R-ANCRAGE-11).
- **Fonder une décision** de succès ou d'échec sur le plan, le résultat technique ou l'observation de l'état des entrées (invariant 17).
- **Porter le compteur de tentatives** à une valeur qui ne correspond pas à des tentatives réellement faites (R-RECOV-6).

---

## 7. Exceptions documentées

Une intégration peut déroger au canon d'âge si elle dispose d'un signal de disponibilité natif et d'une action propre, **à condition d'être inscrite au registre** avec son motif. L'exception ne dispense pas des invariants 6 à 10, ni des invariants 12, 13 et 15.

**Zigbee2MQTT** est une exception documentée légitime : disponibilité native via `binary_sensor.zigbee2mqtt_bridge_connection_state`, action `hassio.addon_restart`, backoff et garde anti-boucle maintenus. Le canon d'âge ne s'applique pas. Cette intégration ne doit pas être normalisée dans le canon d'âge. Depuis la v3.6, cette exception porte un **second axe**, la communication effective avec le pont, défini au §7.1 ; depuis la v3.12, le §7.2 fixe les règles de son axe N1.

### 7.1 Zigbee2MQTT — communication effective avec le pont (v3.6, amendé en v3.7 et v3.8, chantier C60)

**Motif.** Les 2026-11-24→26 et 2026-12-02→03, Zigbee2MQTT a cessé de recevoir les requêtes MQTT tout en continuant à publier les états des appareils. `binary_sensor.zigbee2mqtt_bridge_connection_state` est resté `on`, les entités sont restées disponibles et à jour, et les commandes de Home Assistant ont été perdues sans erreur. Aucun des axes de ce contrat ne pouvait voir ce défaut. Détail et preuves : [chantier C60](../audits/04_chantiers/transverses/c60_commandabilite_zigbee2mqtt.md).

#### 7.1.1 Trois niveaux

| Niveau | Ce qui est prouvé | Observable |
|---|---|---|
| **N1 — Disponibilité déclarée** | Le pont est connecté au broker et se déclare en ligne | `binary_sensor.zigbee2mqtt_bridge_connection_state` ; disponibilité des entités |
| **N2 — Communication effective avec le pont** | Une requête publiée par HA atteint Zigbee2MQTT, y est traitée, et la réponse corrélée revient | Réponse à `zigbee2mqtt/bridge/request/health_check` portant la `transaction` émise |
| **N3 — Commandabilité d'un équipement** | Une commande donnée à un appareil est exécutée, et l'appareil en rapporte l'effet | Convergence de l'état rapporté par l'appareil vers l'état commandé par le domaine |

> **R-Z2M-1 (opposable).** N1 ne prouve pas N2 ; N2 ne prouve pas N3. Une réponse au `health_check` établit la communication avec le pont, **jamais** la commandabilité d'un équipement. Aucun indicateur, aucune notification, aucune ligne de journal ne présente le rétablissement de N2 comme celui de N3. Ce contrat observe et rétablit N1 et N2 ; **N3 relève exclusivement des contrats de domaine** (R-Z2M-9).

#### 7.1.2 Observation

> **R-Z2M-2 (opposable) — sonde.** La couche observation publie `zigbee2mqtt/bridge/request/health_check` **toutes les 60 s**, avec une `transaction` propre à Arsenal, et attend la réponse sur `zigbee2mqtt/bridge/response/health_check` pendant **10 s**. Seule une réponse portant la transaction émise compte ; une réponse non corrélée est ignorée. La sonde est suspendue pendant un redémarrage provoqué par la chaîne. Elle ne déclenche aucune action (R-AXE3-5).
>
> **Dérogation de cadence à R-AXE3-5, motivée.** R-AXE3-5 exige une cadence grossière. La sonde N2 y déroge à 60 s pour deux raisons, propres à cet axe : l'absence de livraison d'un message ne produit **aucun événement** observable, seule une requête active la révèle ; et la latence de détection borne directement la perte des décisions métier. La dérogation ne s'étend à aucun autre capteur. Elle reste dans le champ de la doctrine [`gestion_du_temps.md`](../architecture/03_doctrines/gestion_du_temps.md), qui n'interdit que les boucles à la seconde ou sous la minute ; son coût a été examiné au chantier C60 §5.2. Seul l'état N2 est enregistré en base, et une sonde réussie n'y écrit rien (R-Z2M-3 bis).

> **R-Z2M-3 (opposable) — état N2 à trois valeurs, jamais prouvé par restauration.** Une sonde est **concluante** si elle reçoit une réponse corrélée, ou si elle constitue le **deuxième échec consécutif**. Un échec isolé n'est pas concluant. L'état N2 prend l'une de trois valeurs :
> - **`verifiee`** : la dernière sonde concluante depuis le dernier démarrage ou le dernier rechargement des modèles est une réponse corrélée ;
> - **`perdue`** : la dernière sonde concluante depuis le dernier démarrage ou rechargement des modèles est un deuxième échec consécutif ;
> - **`indeterminee`** : aucune sonde concluante depuis le dernier démarrage ou rechargement des modèles.
>
> Un **échec isolé ne change pas l'état** : il est compté et journalisé (R-Z2M-10). En particulier, il ne fait pas quitter `verifiee` : sinon la sonde réussie suivante produirait une transition vers `verifiee`, qui réveillerait les domaines (R-Z2M-9) sans qu'aucune perte ait été qualifiée. `indeterminee` n'est donc atteint que par forçage.
>
> Au démarrage de Home Assistant et au rechargement des modèles (`event_template_reloaded`, R-OBS-1), l'état est **forcé à `indeterminee`**. Une valeur restaurée n'est **jamais** une preuve : la restauration conserve un résultat, pas sa fraîcheur. Seule une sonde postérieure fait passer l'état à `verifiee` ou à `perdue`. L'horodatage de la dernière réponse corrélée est exposé pour la lecture en direct. Dans l'historique, le début d'un incident se date par la ligne de journal du premier échec et par la transition de N2 vers `perdue`.
>
> *Précision v3.8.* La rédaction v3.6 définissait `verifiee` par l'absence de tout échec depuis la dernière réponse corrélée, sans dire quel état prendre après un échec isolé : aucune des trois définitions ne couvrait ce cas. La notion de sonde concluante le résout, conformément à l'arbitrage A2 du chantier C60 (incident qualifié après deux échecs consécutifs).

> **R-Z2M-3 bis (opposable) — historique et volatil séparés.** L'état N2 est **enregistré au recorder** (Population B) : il permet de dater et de dénombrer les pertes de communication. Il ne porte que des attributs à faible fréquence de changement : le nombre d'échecs consécutifs, **plafonné au seuil de deux**, et la qualification d'essai (R-Z2M-11). **Une sonde réussie n'y produit aucune écriture.** Les informations actualisées à chaque sonde, à savoir la dernière réponse reçue et l'horodatage de la dernière réponse corrélée, sont portées par des **entités distinctes, non enregistrées**. Aucune information volatile n'est ajoutée à l'entité enregistrée.

#### 7.1.3 Décision et action

> **R-Z2M-4 (opposable) — déclenchement et reprise.** La décision se déclenche sur la transition de l'état N2 vers `perdue`, jamais sur le tick de la sonde (invariant 10). Une transition survenue pendant un rechargement des automatisations n'a pas d'auditeur et une exécution en cours est interrompue par ce rechargement : la chaîne se réévalue donc, outre `input_boolean.systeme_stable` → `on` (R-RECOV-5), sur l'événement **`automation_reloaded`**. Une chaîne en incident confirmé, sans timer actif et sous plafond, est alors traitée comme une tentative ; un timer actif n'est jamais préempté.

> **R-Z2M-5 (opposable) — échelle.** Une chaîne unique, l'actuelle chaîne Zigbee2MQTT étendue, porte les deux axes : aucune seconde chaîne n'agit sur le même pont. Sur N2 `perdue` :
> 1. **Discrimination** : une boucle HA → broker → HA (message de contrôle publié et relu par HA) vérifie que le broker accepte et livre les publications de HA. En cas d'échec, la chaîne journalise et notifie, sans redémarrer d'add-on.
> 2. **E1** : redémarrage de l'add-on Mosquitto, **au plus une fois par heure**, toutes causes confondues.
> 3. **E2** : si N2 n'est pas `verifiee` après E1, redémarrage de l'add-on Zigbee2MQTT.
> 4. **Blocage** au plafond de la chaîne (invariant 7, R-RECOV-6), levé par retour constaté (R-RECOV-2).
>
> Le **retour constaté** est la transition de N2 vers `verifiee`, jamais l'exécution d'une action : un redémarrage ne prouve rien. Le bail est armé avant chaque action (R-RECOV-4). Les slugs des add-ons ciblés sont ceux du runtime, inscrits au registre.

> **R-Z2M-6 (opposable) — remédier n'est pas diagnostiquer.** L'efficacité constatée d'un échelon ne vaut pas identification de la cause racine. Aucun document, journal ou notification ne présente la cause comme établie du seul fait qu'un échelon a rétabli N2.

#### 7.1.4 Gardes : sécurité et convenance

> **R-Z2M-7 (opposable).** Les gardes de la chaîne se répartissent en deux classes, déclarées au registre :
>
> | Classe | Exemples | Effet |
> |---|---|---|
> | **Sécurité** | Panne secteur (invariant 8) ; démarrage (`systeme_stable`) ; bornes anti-boucle (backoff, plafond, un redémarrage de Mosquitto par heure) ; toute garde qu'un contrat de domaine qualifie comme telle | **Opposable sans limite de durée.** Aucune temporisation, aucun report forcé ne la lève |
> | **Convenance** | Transaction de consigne chauffage ou ECS en vol | **Report borné à 5 min**, puis exécution de l'échelon et journalisation du report forcé |
>
> Le délai de 5 min ne s'applique **qu'aux gardes de convenance**. Il ne constitue **pas** une dérogation générale aux protections d'Arsenal. Une garde non classée est traitée comme une garde de sécurité.

> **R-Z2M-8 (opposable) — reprise à la levée d'une garde.** Une tentative arrêtée par une garde de sécurité, ou reportée par une garde de convenance, **est reprise à la levée de la garde ou à l'échéance du report**. Elle ne dépend ni d'une nouvelle transition de N2, ni de l'expiration d'un backoff qui n'a pas été réarmé. Ce défaut est celui de la dette [C56](../audits/04_chantiers/transverses/c56_dette_inhibition_tentative_sans_reprise.md) pour les chaînes du script canon : R-Z2M-8 l'exclut pour la chaîne Zigbee2MQTT, sans modifier le script canon ni le périmètre de C56. Pour les chaînes du script canon, il est corrigé par R-RECOV-8 (v3.9).

#### 7.1.5 Convergence des domaines

> **R-Z2M-9 (opposable) — support de convergence et non-rejeu.** Le support de la convergence métier est l'**état N2**, non un événement :
> - un domaine qui se réévalue au rétablissement de la communication le fait sur la transition de N2 **vers `verifiee`, depuis toute autre valeur** ;
> - il se réconcilie aussi sur `automation_reloaded`, **sous condition N2 = `verifiee`**, la transition ayant pu survenir hors de toute écoute. Le contrat du domaine **peut borner ce rattrapage dans le temps** après le passage de N2 à `verifiee`, pour ne pas réaligner ses actionneurs à chaque rechargement ordinaire. Une telle borne est un **compromis** entre convergence et souveraineté de l'UI, et **non une garantie de rattrapage exhaustif** : une transition manquée hors de la borne n'est rattrapée qu'au point de resynchronisation suivant du domaine ;
> - **au démarrage**, N2 est forcé à `indeterminee` (R-Z2M-3) : la réconciliation post-démarrage sous N2 vérifiée est portée par la transition `indeterminee → verifiee`, qui est un cas du premier alinéa. Une **resynchronisation post-démarrage préexistante** du domaine (`input_boolean.systeme_stable` → `on`), idempotente, **reste admise sans condition sur N2** : elle ne s'appuie pas sur la communication avec le pont, et une commande qu'elle émettrait sans effet est reprise par la transition `indeterminee → verifiee` ;
> - la réévaluation **réutilise les automatisations de décision existantes du domaine**, qui gagnent un déclencheur sans dupliquer de règle métier ; elle converge dans les deux sens et est **idempotente**, sans commande si l'état est déjà conforme ;
> - seuls les domaines à **maintien conditionnel** se réévaluent ; une impulsion ou une commande ponctuelle n'est **jamais** rejouée ;
> - la chaîne de remédiation **n'écrit jamais un actionneur de domaine**.
>
> Le classement de chaque domaine et sa vérification de N3 (comparaison de l'état constaté à la **décision métier courante au moment de la vérification**) appartiennent à son contrat. Une conformité constatée sans qu'aucune commande ait été émise **ne démontre pas** la commandabilité de l'équipement (R-Z2M-1) : seule une commande émise, suivie de la convergence de l'état rapporté, l'établit pour cette commande.
>
> À la clôture d'un épisode par retour constaté, la chaîne émet un **événement dédié**, trace de l'épisode (échelon efficace, durée, issue). **Aucun domaine ne fonde sa convergence sur cet événement.**

#### 7.1.6 Journal et notifications

> **R-Z2M-10 (opposable).** Une ligne `logbook.log` sans `entity_id` (§13.3) est écrite pour : chaque sonde en échec, simulée ou non (R-Z2M-11) ; chaque transition de N1 ou de N2 ; chaque qualification, report (avec son motif), report forcé, inhibition et levée d'inhibition ; chaque échelon et son issue ; le blocage ; le retour constaté ; l'émission de l'événement. Les sondes réussies ne sont pas journalisées une à une : leur continuité est attestée par l'horodatage de la dernière réponse corrélée.
>
> Les notifications satisfont l'invariant 9 et restent proportionnées. Une **notification persistante** suit l'épisode, de son ouverture à sa clôture. Une **notification téléphonique** est émise seulement pour :
> - la clôture après remédiation automatique (synthèse rappelant que la cause n'est pas établie, R-Z2M-6) ;
> - le blocage ;
> - la récidive, à partir de deux épisodes en 24 h.

#### 7.1.7 Moyen d'essai (v3.8)

> **R-Z2M-11 (opposable) — moyen d'essai de la sonde.** L'échec de la sonde ne peut être provoqué, pour les essais, que par ce moyen :
> 1. **Mécanisme** : pendant l'essai, la sonde publie une transaction **volontairement non corrélée**. Elle ne compte pas comme une réponse corrélée : l'échec emprunte le chemin réel de corrélation (R-Z2M-2). La sonde attend en revanche l'**écho** de cette transaction. Écho reçu : la communication réelle est établie et l'échec est **simulé**. Pas d'écho : l'échec est **réel**, même pendant l'essai. Désactiver la sonde, écrire directement l'état N2 ou arrêter un add-on ne sont pas des moyens d'essai.
> 2. **Non persistant** : l'indicateur d'essai ne survit ni à un redémarrage de Home Assistant, ni à un rechargement des modèles ; il y est forcé à inactif. Il n'est pas porté par un `input_boolean` à `initial`, que la doctrine de restauration des helpers interdit (HINIT-002).
> 3. **Expiration automatique** : l'essai dure au plus **8 minutes**, durée fixe, non réglable depuis l'UI. L'indicateur porte lui-même l'expiration, et la sonde la vérifie à nouveau : elle ne simule jamais d'échec au-delà de l'échéance.
> 4. **Aucun réarmement automatique** : seul un geste de l'opérateur arme l'essai. Ce geste est refusé si un essai est déjà actif (aucune prolongation), si N2 n'est pas `verifiee` (aucune superposition à un incident réel) ou si `input_boolean.systeme_stable` n'est pas `on`.
> 5. **Qualification explicite** : `essai=oui` qualifie seulement un échec **prouvé simulé** (écho reçu). Une telle ligne de journal porte un nom marqué `[ESSAI]`, et l'état N2 porte l'attribut `essai`, qui suit la dernière sonde. Un échec sans écho pendant un essai est journalisé `essai=non`, avec la mention que la communication réelle est sans réponse. Une perte qualifiée sous essai puis prolongée par un échec réel est journalisée comme **requalifiée en perte réelle**. Le début de l'essai, sa fin et la cause de la fin (opérateur, expiration, démarrage, rechargement) sont journalisés. Toute notification d'un épisode survenu sous essai, comme l'événement de clôture, le qualifie de simulé.
> 6. **Aucune dérogation** : un essai ne lève aucune garde de sécurité, ne raccourcit aucun report et ne réinitialise aucune borne (backoff, plafond, un redémarrage de Mosquitto par heure, compte de récidive). Un épisode simulé suit l'échelle et les bornes de R-Z2M-5 à R-Z2M-8 comme un épisode réel. **Les échelons qu'il provoque sont réels.**
> 7. **Fin de la simulation ≠ fin de l'incident.** L'essai s'arrête à son échéance, quel que soit l'état de la communication réelle. Seul le retour de N2 à `verifiee` clôt une perte : la fin de l'essai n'est jamais présentée comme la fin d'un incident, et la fin d'un incident ne se déduit jamais de la fin de l'essai. Une panne réelle survenue pendant ou après un essai est qualifiée de réelle dès sa première sonde sans écho, et l'épisode se poursuit sous les règles d'un épisode réel.
> 8. **La sûreté ne repose pas sur les seules temporisations.** Elle tient d'abord à trois propriétés indépendantes de la communication réelle : la simulation est bornée (point 3), elle ne se réarme jamais seule (point 4), et les bornes de la chaîne s'appliquent **quelle que soit la cause** des échecs (point 6). La superposition d'un essai et d'une panne réelle ne produit donc jamais plus de redémarrages que ces bornes n'en permettent. S'y ajoute une garantie temporelle, **valable seulement si la communication réelle fonctionne** : une perte n'est qualifiée qu'au moins 70 s après le début de l'essai, et la chaîne n'enchaîne pas deux tentatives à moins d'un backoff minimal de 10 min. N2 est alors rétabli au plus tard 8 min + 70 s après le début de l'essai, avant toute deuxième tentative, possible au plus tôt 70 s + 10 min après ce début : un essai oublié produit au plus **un épisode simulé**. Une modification de la durée d'essai, de la cadence de la sonde ou du backoff qui romprait cette inégalité est **interdite**. L'échelle elle-même (E1, puis E2 si N2 n'est pas rétabli) est dimensionnée au lot 3b de C60 pour qu'un essai provoque au plus un E1 et un E2.

### 7.2 Zigbee2MQTT — pont déclaré hors ligne (N1, v3.12)

L'exception du §7 dispense du canon d'âge et du script canon, pas des bornes ni de la reprise. La chaîne `10120000000010` porte donc elle-même, sur l'axe N1, l'équivalent de R-RECOV-2 à R-RECOV-6.

> **R-Z2M-12 (opposable) — chaîne N1.** Sur `binary_sensor.zigbee2mqtt_bridge_connection_state` :
> 1. **Détection à l'état.** L'incident est « pont `off` ou `unavailable` **et** `input_boolean.systeme_stable` à `on` », tenu **5 min**. Un pont déjà hors ligne au démarrage est donc détecté 5 min après la stabilisation.
> 2. **Bail.** Le timer de backoff est armé **avant** `hassio.addon_restart`, pour une durée supérieure à l'attente du retour (3 min). Une erreur de l'appel compte comme un échec et n'interrompt pas la chaîne.
> 3. **Reprise.** La chaîne se réévalue après la stabilisation (point 1) et sur `automation_reloaded`. Dans les deux cas, l'incident est **reconfirmé pendant 5 min**. Un timer actif n'est **jamais préempté**, ni raccourci, ni doublé.
> 4. **Retour constaté.** Seul un pont `on` tenu **2 min** clôt l'épisode : timer arrêté, compteur à zéro. Il est notifié une seule fois s'il y a eu au moins une relance, en distinguant la clôture de l'épisode et la levée d'un blocage.
> 5. **Un retour plus bref ne clôt rien**, y compris juste après une relance : ni le compteur ni le timer ne changent. Si le pont retombe, la série continue à la fin du délai déjà armé (ou 5 min après la perte, si ce délai est passé), jusqu'au plafond.
> 6. **Blocage.** Après 5 relances sans retour constaté, plus aucune relance. Le blocage est notifié dès que l'attente de la 5ᵉ (3 min) expire, ou à la fin de son délai si le pont est revenu brièvement entre-temps. Chaque réévaluation d'une chaîne bloquée le notifie de nouveau, sans relance.
>
> Cette règle ne porte que sur N1. Elle ne modifie ni l'axe N2, ni son échelle, ni ses gardes (R-Z2M-1 à R-Z2M-11).

**Limites connues de la v3.12**

- **Panne secteur.** L'invariant 8 n'est pas encore appliqué par cette chaîne : une coupure pendant une série consomme les relances et peut mener au blocage. Si le pont ne revient pas avec le courant, il n'est plus relancé. À faire au lot 3b de C60 (R-Z2M-7, R-Z2M-8).
- **Journal et barème de notifications** (invariant 9, R-Z2M-10) : non appliqués à N1, lot 3b.
- **État `unknown`** : non traité. Un pont durablement `unknown` ne provoque ni relance ni message.
- **Retour pendant un arrêt de Home Assistant**, ou moins de 2 min avant un arrêt ou un rechargement de l'automatisation : il peut ne pas être constaté, même après une relance réussie. Aucun message ne clôt alors l'épisode. Le compteur garde sa valeur, et l'incident suivant dispose d'autant moins de relances, aucune si la chaîne était bloquée.
- **Pont instable, chaîne bloquée** : le blocage est notifié à chaque nouvelle perte de 5 min.

---

## 8. Chaînes orphelines à arbitrer

**Audi** et **Withings** disposent d'une infrastructure partielle (groupe, capteur d'âge, binaires gel/retour OK/recovery, timer de backoff) mais **sans automation de décision ni compteur de tentatives**. Ce sont des chaînes orphelines, **non conformes**, inscrites au registre comme dettes temporaires à arbitrer. Aucun runtime n'est ajouté pour ces intégrations tant qu'un ID d'automatisation n'est pas fourni : compléter ou décommissionner relève d'un arbitrage ultérieur.

---

## 9. Séparation des couches (mapping dépôt)

| Couche | Emplacement |
|---|---|
| Diagnostic | `02_groups/integrations/`, `12_template_sensors/system/integrations/` |
| Décision | `11_automations/system/reload_integrations/` |
| Action | `10_scripts/system/resilience_integration_recover.yaml` — en interne : plan, appels, observation, décision (invariant 17) ; journal `logbook.log` |
| UI | `18_lovelace/` |

### 9.1 Réveil au déploiement — la couche observation doit parler quand on déploie

Un capteur à déclencheurs **ne rend rien** tant qu'aucun de ses déclencheurs n'a
tiré : il reste `unknown`. Or un **rechargement des modèles** — le geste de
déploiement standard d'Arsenal — ne déclenche **ni** `homeassistant: start`,
**ni** un tick périodique, **ni** un changement d'état sur des sources stables.

Le capteur est donc muet exactement au moment où on le regarde pour savoir si le
déploiement a produit ce qu'on attendait.

> **R-OBS-1 (opposable).** Tout capteur de la **couche observation de la
> résilience** implémenté en template à déclencheurs **DOIT** inclure
> `event_template_reloaded` parmi ses déclencheurs. Les autres réveils —
> `homeassistant: start`, tick périodique, changements d'état des sources —
> restent des **filets de sécurité** ; aucun ne le remplace.

**Pourquoi cette règle est nécessaire alors que la plupart des capteurs s'en
passent.** Un capteur dont les sources tiquent souvent se répare tout seul en
quelques secondes après un rechargement. Ce n'est pas une propriété, c'est un
**accident de câblage** : il ne tient que tant que les sources bougent. Les
capteurs de résilience sont précisément ceux dont les sources **ne bougent pas
en fonctionnement normal** — un contrôle d'ancrage ne change qu'au déploiement,
une indisponibilité franche ne change que pendant un incident. Chez eux, la
fenêtre aveugle n'est pas de quelques secondes : elle dure **jusqu'au prochain
incident**.

**Le mode de défaillance est un faux gris, pas une erreur.** Rien ne casse,
aucun log ne se plaint : la carte affiche un indicateur indisponible,
indiscernable d'une panne réelle — et une couleur de santé peut passer de gris à
rouge **sans jamais être passée par vert**. C'est la même famille de mensonge que
R-UI-1/2 interdit à l'affichage.

**Portée.** La règle est bornée à la couche observation de la résilience, pas
étendue à l'ensemble des templates du dépôt : y ajouter un réveil de masse serait
un changement sans rapport avec un besoin constaté. Le contrôle CI (**R17**)
porte sur les fichiers énumérés de cette couche.

**Constaté deux fois avant d'être écrit** — 2026-08-24, `ancrage.yaml` d'abord
(corrigé au coup par coup), puis `couleur_sante_switchbot_ble`, dont les deux
sources ne bougent QUE pendant un incident. La leçon n'avait pas été généralisée
la première fois ; c'est l'objet de cette section.

---

## 10. Conformité CI et statut d'application

La conformité est vérifiée par `scripts/arsenal_contracts/check_resilience_integrations_contracts.py`, dont la source d'autorité est le registre `resilience_integrations_registre.yaml`. Le checker raisonne par registre, **jamais** par nom de fichier (rappel : `fujitsu.yaml` porte l'intégration Airstage).

Le contrôle **R22-presence** (v3.11) rend le binaire « retour OK » réel de chaque chaîne à axe fraîcheur : jamais de retour si aucun membre du groupe ne répond, même avec un âge bas ; un seul membre suffit ; temporisation présente (invariant 5).

Le registre type chaque maillon par un statut fermé : `present`, `absent_non_conforme_temporaire` (dette tolérée en report-only via les exceptions du registre), ou `non_applicable` (hors périmètre pour le mode de l'intégration, jamais une dette). Une dérogation légitime n'est pas un statut de maillon mais un bloc `exception_documentee` au niveau de l'intégration. Le checker lit ces statuts tels quels, sans inférence.

La règle **R20** (v3.5) vérifie l'action canon : aucun rechargement par cible dans le runtime ; rechargement par `entry_id` dans une boucle aux erreurs isolées ; pas de `mode: single` ni d'auto-appel ; `max` suffisant pour toutes les chaînes ; garde d'appelant en première étape ; décision sans lecture du plan, du résultat technique ni de l'observation ; journal sans `entity_id` ; reprise câblée ; tentative inhibée reportée sous bail, après le plafond et la confirmation de l'incident (R-RECOV-8, v3.9) ; tout champ du script que l'un au moins des appels ne transmet pas, lu sous `| default(` avant tout autre filtre (R20-champs) ; et, par chaîne, appelant transmis, compteur et timer propres, domaine attendu égal au registre, périmètre plat, script canon cité par les seules chaînes. Son `--selftest` prouve par mutation que chaque contrôle détecte l'écart qu'il vise.

La règle **R23** (v3.12) rejoue l'automatisation Zigbee2MQTT réelle sur l'axe N1, un déclencheur à la fois : détection à l'état, bail armé avant la relance, reprise, timer actif jamais préempté, retour bref sans effet sur le compteur ni le timer, blocage et retour notifiés (R-Z2M-12).

Le contrat s'applique en **mode report-only** : les écarts connus inscrits au registre n'échouent pas la CI ; tout écart **nouveau ou non documenté** échoue dès `STRICT_ON_NEW=1`.  La résorption d'une dette se traduit par la suppression de sa ligne d'exception au registre.

Le contrôle **R20-reset** (v3.10) rejoue le script canon avec les données de chaque appel `op: reset` : compteur remis à zéro et timer arrêté, quel que soit l'état des gardes (R-RECOV-2).

Le contrôle **R22-retour** (v3.10) rend le binaire « retour OK » réel des chaînes à `axe_fraicheur: false` : jamais de retour si aucun membre du groupe ne répond, un seul membre suffit, temporisation présente (R-RECOV-2).

### 10.1 Dette de migration vers la maille « entrée » (v2.0)

Le registre et le checker **implémentent encore la maille v1.1** : une ligne par intégration, désignée par un nom commercial. Ils ne connaissent ni les `entry_id`, ni la règle d'ancrage (R-ANCRAGE-1), ni l'axe échec de configuration.

> **Dette déclarée, ouverte à la date de gel du présent contrat.** Elle porte sur trois points :
> 1. le registre énumère les **entrées** (couple domaine + `entry_id`), non les intégrations ;
> 2. le checker vérifie l'**ancrage** — les membres du groupe source appartiennent-ils tous à l'entrée que l'action recharge (§12.4) ;
> 3. le checker vérifie l'existence du **maillon axe 3** pour les entrées qui le requièrent.

**Résorption (v2.5).** Les trois points sont traités, dans les limites de ce qu'une analyse statique peut établir :
1. le registre énumère les **entrées** — chaque chaîne déclare `maille`, `domaine_integration`, `entree_libelle` et `entry_ref` (référence de la clé `secrets.yaml`, l'identifiant lui-même n'étant jamais publié). Un domaine portant plusieurs chaînes est désormais **lisible en direct** ;
2. l'**ancrage** est contrôlé par R-ANCRAGE-3 (§12.4) — volet statique en CI (R15), volet runtime par capteur dédié. La CI ne peut pas porter le volet runtime, et le contrat le dit plutôt que de le laisser croire ;
3. le maillon **axe 3** est vérifié depuis la v2.2 (R7 multi-axes).

S'ajoute **R16** : champs de maille obligatoires, et interdiction de mutualiser un groupe source, un timer de backoff ou un compteur entre deux chaînes.

**Ce qui reste hors de portée d'un contrôle**, et doit être dit : ni la CI ni le capteur runtime ne détectent une entrée **qui n'est déclarée nulle part**. Énumérer les entrées réellement présentes suppose de parcourir le registre de configuration de Home Assistant ; le contrôle actuel vérifie la cohérence de ce qui est déclaré, pas l'exhaustivité de la déclaration.

### 10.2 Ce que « couverture » signifie — arbitré

Une cartographie runtime du 2026-08-24 a comparé, pour chaque domaine, les entrées
**présentes** aux entrées **couvertes** par les périmètres déclarés. Elle a mis au
jour un écart — quatre entrées `switchbot` couvertes sur sept — et, ce faisant, une
question que le contrat ne tranchait pas : **une chaîne doit-elle couvrir tout son
domaine, ou seulement ce qu'elle déclare ?**

La question n'est pas « faut-il tout remédier ». Elle est : **un trou de couverture
peut-il être silencieux ?**

L'incident fondateur du 2026-08-23 y répond de lui-même. Une entrée non couverte y
était, au regard du contrat d'alors, parfaitement conforme : Arsenal était **correct
pendant les vingt-cinq heures où il était aveugle**. Un modèle dans lequel « non
couvert » est un silence légitime reproduit la panne d'origine.

> **R-COUVERTURE-1 (opposable — modèle de couverture).** Arsenal retient la
> **couverture exhaustive bornée, avec dérogations déclarées**.
>
> **Périmètre d'application.** La règle s'applique à tout **domaine d'intégration
> portant au moins une chaîne**. Arsenal ne prétend pas couvrir l'intégralité de
> Home Assistant : un domaine sans chaîne est hors sujet, pas en écart.
>
> **Règle.** Dans un domaine sous couverture, toute entrée active est **soit
> couverte** par le périmètre d'une chaîne, **soit inscrite au registre comme
> dérogation motivée**. Une entrée **ni couverte ni dérogée** est un **écart**.
>
> **Ce que la règle n'exige pas.** Elle n'impose pas de remédier à tout. Une entrée
> peut légitimement n'appeler aucune remédiation automatique — un actionneur, un
> appareil non critique, un équipement dont la panne se traite à la main. Elle
> impose seulement que **ce choix soit écrit**.

> **R-COUVERTURE-2 (contenu d'une dérogation).** Une dérogation de couverture porte
> au minimum : l'**entrée** concernée (libellé lisible), le **motif**, et le
> **critère qui la ferait tomber**. Une dérogation sans critère de levée est
> interdite — c'est la transposition de R-QUALIF-3 de
> [`solvabilite_probatoire.md`](../architecture/03_doctrines/solvabilite_probatoire.md)
> au domaine de la couverture : sans critère, elle est perpétuelle par construction.

> **R-COUVERTURE-4 (opposable — clé d'une dérogation).** Une dérogation se déclare
> par **entité témoin**, jamais par titre d'entrée (R-ANCRAGE-9) ni par motif de
> nommage. Le témoin est une entité de l'entrée, écrite en clair, qui **résout**
> l'entrée à l'exécution via `config_entry_id()`.
>
> Ce que chaque option coûte :
>
> | Clé | Défaillance |
> |---|---|
> | **Titre** | Deux entrées d'un même domaine peuvent le partager — les deux stations HomeKit s'appellent « Weather Station ». Une dérogation en dérobe **deux**, en silence. |
> | **Motif** (`switch.bot_*`) | Auto-déroge toute entrée future que personne n'a examinée, **et** manque celles qui ne suivent pas la convention — `switch.deshumidificateur` n'a pas le préfixe. Se trompe dans les deux sens. |
> | **Témoin** | Une entité n'appartient qu'à une entrée : la dérogation ne peut pas déborder. |
>
> **Le mode de défaillance du témoin doit rester bruyant.** Si le témoin
> disparaît, il ne résout plus, l'entrée cesse d'être dérogée et **redevient un
> écart visible** — une dérogation périmée se signale au lieu de survivre. Le
> détail du contrôle doit en outre **nommer le témoin mort** : sans cela on
> chercherait une entrée nouvelle là où il n'y a qu'un témoin obsolète, deux
> diagnostics très différents.

> **R-COUVERTURE-3 (contrôle).** Le contrôle de couverture est **runtime** — les
> entrées présentes n'existent que dans Home Assistant. Il s'alimente à
> `integration_entities(domaine)`, **jamais** à un balayage de `states` : le second
> établirait une souscription à tous les changements d'état du système (R-AXE3-6),
> le premier n'établit **aucune souscription** — vérifié le 2026-08-24.
>
> Comme toute lecture non réactive, il exige des **déclencheurs explicites**
> (R-AXE3-4).

**Deux limites, à ne pas perdre de vue en relisant un résultat vert.**

1. **Entrées sans entité.** Le contrôle ne voit que les entrées ayant au moins une
   entité. Une entrée n'en ayant aucune y est invisible. Le contrôle **trouve des
   trous** ; il ne **prouve pas** l'exhaustivité. Retenir le modèle exhaustif
   n'efface pas cette limite — il la rend opposable là où elle est mesurable.
2. **Chaînes sans périmètre.** Une chaîne en `disponibilite_native` (Zigbee2MQTT)
   ne possède pas de groupe source : son domaine est couvert par un mécanisme que
   le contrôle, fondé sur les périmètres, ne sait pas constater. Ces domaines sont
   déclarés comme tels, et leur absence du décompte est un **fait documenté**, pas
   un trou.

---

## 11. Garde réseau WAN (intégrations cloud)

### 11.1 Principe

Une intégration dont le support transite par Internet (**`cloud_wan`**) devient légitimement `unavailable` pendant une panne WAN ou une campagne de remédiation réseau. Dans ce cas, son indisponibilité est un **KO attendu**, pas un dysfonctionnement d'intégration : un recovery (reload de config entry) serait **futile** — le support distant est inatteignable — et consommerait tentatives, backoff et notifications jusqu'au blocage.

Par symétrie stricte avec l'inhibition panne secteur (invariant 8), le recovery des intégrations `cloud_wan` est inhibé tant que le support WAN n'est pas disponible et stabilisé.

### 11.2 Conformité à `pannes/internet/30`

Le contrat `pannes/internet/30` (Contexte de remédiation réseau) impose à tout composant **réseau-dépendant** de bloquer toute action corrective fondée sur une observation réseau pendant un contexte de remédiation actif. L'axe disponibilité des intégrations `cloud_wan` est un tel composant.

**Déclaration explicite (exigée par `pannes/internet/30`) :** pendant un contexte de remédiation réseau, une indisponibilité WAN, ou un retour WAN non encore stabilisé, les recoveries des intégrations `cloud_wan` sont **inhibés**. Les diagnostics (axes fraîcheur/disponibilité/échec de configuration) continuent d'observer ; seule l'action de recovery est suspendue.

### 11.3 Signal canon

Le contexte WAN est porté par un binaire diagnostic unique :

> **`binary_sensor.contexte_wan_indisponible`** (`unique_id: contexte_wan_indisponible`)

Il est `on` si une campagne de remédiation réseau est active (`input_boolean.reboot_box_en_cours = on`) **ou** si l'accès externe n'est pas disponible (`binary_sensor.acces_externe != on`, donc `off`/`unknown`/`unavailable`). Il ne repasse `off` qu'après stabilisation du retour WAN (cf. son `delay_off`). Ce binaire décrit un **état système WAN** ; il ne lit ni ne modifie `binary_sensor.panne_secteur_en_cours`, et n'évoque aucune action de recovery. La garde secteur (invariant 8) et la garde WAN sont **complémentaires et indépendantes**.

### 11.4 Contrat de câblage

| Élément | Rôle |
|---|---|
| `meta.inhibition_wan` (registre) | nom canonique du signal WAN : `binary_sensor.contexte_wan_indisponible`. Déclaré **une seule fois**. |
| `classe_reseau` (registre, par entrée) | `cloud_wan` ou `local_lan`. **Seule clé de vérité** ; aucune clé `garde_wan` concurrente. |
| `wan_entity` (paramètre du script canon) | optionnel. Transmis par les appels `op: attempt` et `op: reprise` d'une intégration `cloud_wan`, jamais par une `local_lan`. |

**Règles de câblage :**

- Pour une intégration **`cloud_wan`** avec automation active, l'appel `op: attempt` à `script.resilience_integration_recover` transmet `wan_entity: binary_sensor.contexte_wan_indisponible`.
- Pour une intégration **`local_lan`**, l'appel `op: attempt` ne transmet **jamais** `wan_entity`.
- Dans le script canon, la garde WAN est **optionnelle et paramétrée** : elle ne s'arme que si `wan_entity` est défini, ne concerne que les tentatives (`attempt`, `reprise`), les reporte si l'entité transmise est `on` (R-RECOV-8), et ne bloque jamais `reset`. Elle ne code jamais le binaire en dur.

**Classification :**

| Classe | Intégrations |
|---|---|
| `cloud_wan` | Netatmo, Overkiz, Audi, Withings |
| `local_lan` | Airstage / Fujitsu, HomeKit, SwitchBot, Synology, Zigbee2MQTT |

Câblage runtime immédiat : Netatmo et Overkiz (cloud actives). Audi et Withings sont `cloud_wan` mais orphelines (§8) — leur classe est enregistrée pour le jour de leur câblage, sans appel à garder aujourd'hui.

### 11.5 Réserve — gardes locales hors périmètre

Cet invariant couvre **exclusivement** le support WAN. Les intégrations `local_lan` ne sont **jamais** inhibées par une panne WAN : Airstage (équipement joignable sur le LAN via `binary_sensor.climatiseur`), HomeKit (pont local), SwitchBot (BLE via proxys ESP32), Synology (NAS LAN) et Zigbee2MQTT (bridge MQTT) conservent un recovery pleinement actif même Internet coupé.

Une éventuelle garde « support **local/LAN** disponible » — qui inhiberait le recovery d'une intégration locale pendant un KO LAN attendu — relèverait d'un **invariant distinct**, non traité ici. Elle utiliserait d'autres signaux (LAN, non WAN) et un autre périmètre d'intégrations. Sa mention ici vaut **réserve explicite**, pas ouverture de chantier.

---

## 12. La maille de couverture — l'entrée de configuration

### 12.1 Principe

Une intégration n'est pas une unité de défaillance. L'unité de défaillance est l'**entrée de configuration** : c'est elle qui est chargée, qui échoue, qui se recharge. Un domaine (`homekit_controller`, `ping`, `switchbot`…) peut en porter une ou plusieurs, **indépendantes entre elles**.

> **R-MAILLE-1 (opposable).** La couverture de résilience se déclare, se câble et se vérifie **par entrée de configuration**, jamais par domaine ni par nom commercial d'intégration.
> Le nom d'une intégration au registre est une **étiquette de lecture**, pas une identité. L'identité opposable est le couple **(domaine, `entry_id`)**.

### 12.2 Conséquences directes

- Une entrée existante qu'aucune chaîne ne déclare est une **entrée non couverte** — un **écart**, jamais un silence légitime.
- Un domaine à N entrées exige **N chaînes**, ou une chaîne explicitement déclarée multi-entrées dont le périmètre de détection couvre l'union des N entrées **et** dont l'action sait laquelle recharger.
- Un `entry_id` unique en paramètre d'action ne peut couvrir qu'une entrée. Le déclarer au nom d'un domaine multi-entrées constitue une **couverture partielle silencieuse** : la chaîne paraît complète au registre, elle ne couvre qu'une fraction du domaine.

> **R-MAILLE-2.** Le nombre d'entrées d'un domaine n'est pas une constante. L'ajout d'une entrée à un domaine déjà couvert crée mécaniquement une entrée non couverte. La couverture est donc **une propriété à revérifier**, pas un acquis.

### 12.3 Ancrage détection ↔ action

> **R-ANCRAGE-1 (opposable).** Le périmètre de détection d'une chaîne **DOIT** être composé exclusivement d'entités appartenant à l'entrée que son action répare.

Une chaîne dont le groupe source contient des entités d'une autre entrée est **mal ancrée** : elle observe un périmètre qu'elle ne répare pas, et répare un périmètre qu'elle n'observe pas. Deux défaillances en découlent, et elles sont symétriques :

- **faux négatif** — l'entrée réparée tombe, mais le périmètre observé (peuplé par une autre entrée) reste sain : aucune relance n'est déclenchée ;
- **remédiation mal ciblée** — le périmètre observé tombe, et la relance vise une entrée qui n'y est pour rien.

Une chaîne mal ancrée est **non conforme**, au même titre qu'une chaîne orpheline ou aveugle. Elle est **plus dangereuse que les deux** : une chaîne orpheline ne dit rien, une chaîne aveugle ne voit qu'un axe, mais une chaîne mal ancrée **produit un signal vert** sur un périmètre en panne.

> **R-ANCRAGE-2 (opposable).** Le périmètre de détection ne contient que des
> entités **produites directement par l'entrée**. Y placer une entité **dérivée**
> — template, consolidation, façade, valeur stabilisée — est **interdit**.
>
> Une entité dérivée porte sa **propre cadence de rafraîchissement** et sa
> **propre logique de disponibilité**, toutes deux découplées de l'intégration
> observée. Elle peut donc maintenir le périmètre « frais » et « peuplé » alors
> que l'intégration est morte — et neutraliser **les deux axes à la fois**.
>
> Le cas est aggravé si la dérivée est **inter-intégrations** : elle reste alors
> vivante grâce à une *autre* intégration, et le périmètre ne peut plus jamais
> se vider. Voir la leçon terrain du §15.
>
> Test de recevabilité : une entité est admissible au périmètre si et seulement
> si `config_entry_id()` retourne l'entrée observée. Toute entité sans entrée de
> configuration est **de facto** dérivée ou étrangère, donc irrecevable.

### 12.4 Vérifiabilité — deux moitiés, aucune ne remplace l'autre

L'ancrage est mécaniquement vérifiable, mais **pas au même endroit** selon ce qu'on vérifie.

> **R-ANCRAGE-3 (opposable).** Le contrôle d'ancrage se décompose en deux volets,
> et **aucun des deux ne suffit seul** :
>
> | Volet | Ce qu'il vérifie | Où |
> |---|---|---|
> | **Statique** | Aucun membre du périmètre n'est une entité **produite par les templates du dépôt** — donc dérivée par construction (R-ANCRAGE-2) | CI, règle **R15** |
> | **Runtime** | Les membres appartiennent tous à **une seule et même entrée** (R-ANCRAGE-1) | `binary_sensor.ancrage_chaines_resilience_non_conforme` |
>
> Le volet runtime **ne peut pas** être porté par la CI : l'appartenance d'une
> entité à une entrée n'existe que dans le registre d'entités de Home Assistant
> et se lit par `config_entry_id()`, une fonction de template. Aucune analyse
> statique du dépôt n'y a accès.
>
> Prétendre le contraire serait plus dangereux que l'absence de contrôle : une
> CI verte serait lue comme une preuve d'ancrage qu'elle n'a pas produite.

Le volet statique n'est pas un lot de consolation : c'est lui qui capte le cas le
plus dangereux — une entité dérivée qui, portant sa propre cadence et sa propre
disponibilité, **neutralise les deux axes** sans qu'aucun maillon soit manquant
(§15, quatrième enseignement).

### 12.5 Domaines dont les entrées sont des appareils

Certains domaines créent **une entrée par appareil** — le périmètre métier utile
couvre alors naturellement plusieurs entrées.

Cette configuration ne rend pas la maille caduque : chaque entrée charge et
échoue toujours indépendamment. Elle déplace la question sur l'**action** :

> **R-ANCRAGE-4.** Lorsqu'un périmètre couvre légitimement plusieurs entrées d'un
> même domaine, l'action de recovery **DOIT** couvrir **toutes** ces entrées, ou
> l'écart **DOIT** être inscrit au registre comme arbitrage ouvert, avec ce qu'il
> coûte. Recharger une entrée sur N en réponse à une panne qui les concerne
> toutes est une **remédiation partielle silencieuse** — la chaîne se déclare
> réparée alors qu'elle n'a traité qu'une fraction du périmètre.

**Moyen canonique de la satisfaire.** Le script canon accepte, en alternative
exclusive à `entry_id`, un paramètre **`reload_target`** : l'action **dérive du
périmètre lui-même**. Depuis la v3.5, les entrées sont résolues à l'exécution
depuis la liste déclarée du groupe, puis rechargées une à une par `entry_id`
(§12.5.3). Le principe — l'action dérive du périmètre — est inchangé ; seul le
moyen a changé, le ciblage Home Assistant par `target` étant retiré en 2027.4.

> **R-ANCRAGE-5.** Quand l'action cible le périmètre, elle en **dérive** — elle ne
> peut donc plus en diverger. R-ANCRAGE-1 cesse d'être une règle qu'on vérifie
> pour devenir une propriété structurelle, **pour cette chaîne**.
>
> Corollaire de contrôle : un périmètre multi-entrées n'est pas fautif en soi. Il
> l'est lorsque l'action ne couvre qu'une entrée. Le contrôle runtime doit donc
> distinguer les deux familles — périmètres à action mono-entrée (multi-entrées
> interdit) et périmètres à action ciblée (multi-entrées légitime) — et non
> signaler indistinctement toute cardinalité supérieure à 1.
>
> **Déclarer un périmètre comme « à action ciblée » sans que son automation
> transmette réellement `reload_target` revient à faire taire un écart réel.**
> La déclaration de contrôle et le câblage de l'action doivent bouger ensemble.

*Preuve historique de l'ancien moyen (ciblage HA), 2026-08-24 : un appel ciblé
sur un groupe de 24 entités réparties sur 6 entrées a rechargé les 6, constaté
par le saut simultané de leurs horodatages. Elle ne vaut pas preuve du moyen
v3.5 (§12.5.3), dont la preuve terrain reste à produire (chantier C55).*

> **R-ANCRAGE-6 (opposable — condition d'éligibilité au ciblage).** Une chaîne ne
> peut cibler son périmètre que si ce périmètre est **fermé sur son domaine
> d'intégration** : toutes les entrées qu'il résout appartiennent au domaine
> déclaré au registre.
>
> **Avec un ciblage, le groupe cesse d'être un ensemble de surveillance pour
> devenir une ACL d'action** : sa composition décide de ce qui sera rechargé.
> Une entité étrangère n'y dilue plus seulement un axe — elle **étend la
> réparation à une intégration tierce**.
>
> Symétriquement, retirer la dernière entité représentant une entrée **retire
> cette entrée de la réparation**, sans qu'aucun axe ne s'en aperçoive. Les deux
> dérives, élargissement et rétrécissement, sont des écarts.

**Leçon terrain — 2026-08-24, ciblage retiré après coup.** La première
application de R-ANCRAGE-5 a dû être annulée le jour même. `group.switchbot_capteurs`
n'était pas fermé sur son domaine : il résolvait des entrées de `switchbot`,
`switchbot_cloud` **et `mqtt`**. Un déclenchement de la chaîne aurait rechargé
l'entrée du broker MQTT, avec cascade vers la chaîne Zigbee2MQTT — perte des
entités MQTT, bascule du bridge, redémarrage de l'add-on.

Le défaut de composition **préexistait** ; il ne diluait qu'un axe. Le ciblage l'a
transformé en danger d'action. D'où R-ANCRAGE-6 : **la fermeture du périmètre est
une condition d'éligibilité au ciblage, pas une conséquence.**

### 12.5.2 Ciblage par défaut — arbitrage du 2026-08-24

Jusqu'ici, `reload_target` était présenté comme le **moyen de satisfaire
R-ANCRAGE-4** sur un périmètre multi-entrées. La question restait ouverte pour
les périmètres **mono-entrée**, où `entry_id` semblait suffire. L'arbitrage la
ferme.

> **R-ANCRAGE-8 (opposable).** Sur un périmètre éligible au ciblage
> (R-ANCRAGE-6), l'action **DOIT** cibler le périmètre. `entry_id` n'est retenu
> que pour une chaîne dont la **détection** exige déjà un `entry_id` déclaré —
> aujourd'hui, le seul axe échec de configuration (§13). Ailleurs, nommer
> l'entrée n'apporte rien et coûte un couplage invérifiable.

**Pourquoi le mono-entrée ne justifiait pas `entry_id`.** L'argument implicite
était : « une seule entrée, donc nommer ou cibler revient au même ». C'est faux
sur un point décisif — **ce qui garantit l'équivalence n'est vérifiable par
personne**. Un `entry_id` vit dans `secrets.yaml` ; aucun contrôle du dépôt ni du
runtime ne peut lire un secret et confirmer qu'il désigne bien l'entrée que le
périmètre résout. La chaîne pouvait donc observer une entrée et en réparer une
autre **indéfiniment, sans qu'aucun vert ne bouge**.

La Passe 0 du 2026-08-24 a rendu la chose tangible : les libellés portés au
registre ne sont pas les titres réels des entrées — « Netatmo » est en réalité
« Home Assistant Cloud », « Synology DSM » est le nom d'hôte du NAS, et les **deux**
stations HomeKit s'appellent « Weather Station ». Rien, dans ce que le dépôt
écrit, ne permettait de retrouver l'entrée visée.

> **R-ANCRAGE-9 (opposable).** Le **titre d'une entrée de configuration n'est ni
> stable ni unique**. Il est choisi par l'intégration, souvent dérivé d'un compte
> ou d'un identifiant matériel, et deux entrées d'un même domaine peuvent porter
> le **même** titre — constaté sur les deux stations HomeKit. Aucun contrôle ne
> doit indexer, apparier ou déroger **par titre** : il confondrait deux entrées
> sans le dire. Un titre sert à l'affichage, jamais de clé.

**Ce que le ciblage change concrètement.** L'entrée réparée est **dérivée** du
périmètre observé. Le couplage n'est plus une affirmation à croire, il est une
propriété du câblage — et les dérives qui restent possibles (élargissement,
rétrécissement) sont précisément celles que le contrôle d'ancrage sait voir.

**Réserve levée — « une entrée sans entité est intargetable ».** L'objection
était qu'une entrée non représentée dans le registre d'entités ne peut pas être
ciblée, l'action échouant alors silencieusement. Elle est **bornée**, et sur deux
points mesurés :

1. Une entité `unavailable` reste **parfaitement ciblable** : `config_entry_id()`
   la résout. Vérifié le 2026-08-24 sur quatre entités indisponibles d'un
   périmètre, toutes rattachées à leur entrée.
2. Le cas résiduel — une entrée n'ayant **plus aucune** entité — vide son
   périmètre, et le **contrôle d'ancrage le signale déjà** (« groupe vide »).

La condition dangereuse est donc **observable**, ce qui suffit. Elle ne l'est pas
pour `entry_id`, dont la justesse n'est observable par rien.

**Conformité CI.** La règle **R18** du checker vérifie, par chaîne : jamais
`entry_id` et `reload_target` ensemble ; un `reload_target` égal au périmètre
déclaré au registre ; et la cohérence avec `entry_ref`.

### 12.5.1 Comment un périmètre dérive sans qu'une ligne ne change

L'origine de cet écart mérite d'être retenue, car elle est **structurellement
invisible** à toute vérification du dépôt.

Un capteur physique a été remplacé — un SwitchBot par un Zigbee — en **conservant
les mêmes `entity_id`**. La composition textuelle du groupe n'a jamais bougé :
mêmes noms, même fichier, aucun commit. Mais l'**intégration d'appartenance**, elle,
est passée de `switchbot` à `mqtt`.

> **R-ANCRAGE-7.** L'appartenance d'un périmètre à son domaine est une propriété
> **du runtime**, pas du dépôt. Un remplacement de matériel réutilisant un
> `entity_id` la modifie sans qu'aucun fichier ne change, donc sans qu'aucune
> revue ni aucun contrôle statique ne puisse s'en apercevoir.
>
> C'est la justification première du contrôle runtime de fermeture de domaine :
> il n'existe pas pour rattraper une erreur d'écriture, mais pour détecter une
> **dérive du réel sous un code correct**.

Corollaire opérationnel : tout remplacement d'appareil doit être suivi d'une
relecture du contrôle d'ancrage. Le système ne peut pas deviner qu'un objet a
changé de nature derrière un nom stable — mais il peut le constater.

### 12.5.3 Résolution à l'exécution — Home Assistant 2027.4

Home Assistant a déprécié le rechargement d'une entrée **par cible** ; il cesse
de fonctionner en 2027.4. Le service n'accepte, à la place, qu'**un** `entry_id`
par appel. Le moyen de R-ANCRAGE-5 devient donc une résolution faite par le
script canon lui-même.

> **R-ANCRAGE-10 (opposable) — équivalence.** Les entrées d'un périmètre ciblé
> sont résolues en lisant la **liste déclarée** du groupe (attribut `entity_id`,
> membres configurés, indisponibles compris), puis l'entrée de chaque membre au
> **registre des entités** (`config_entry_id`). C'est exactement la résolution
> que Home Assistant appliquait à un appel ciblé sur un groupe plat. Les groupes
> de périmètre **DOIVENT** être plats (aucun membre `group.*`) : la résolution
> ne les développe pas.

> **R-ANCRAGE-11 (opposable) — refus.** Chaque chaîne transmet son
> `domaine_attendu`, égal au `domaine_integration` du registre. Si une entrée
> résolue appartient à un autre domaine, l'action **entière** est refusée —
> jamais exécutée partiellement : une incohérence de configuration ne doit pas
> être masquée. Le refus ne modifie pas le compteur (R-RECOV-6).

> **R-ANCRAGE-12 (opposable) — indépendance du contrôle.** Le contrôle runtime
> d'ancrage ne réutilise pas le chemin de résolution de l'action : il lit les
> membres présents dans l'état (`expand`), les compare à la liste déclarée, et
> vérifie le domaine résolu contre le domaine attendu déclaré en clair et
> recoupé en CI avec le registre. Une erreur commune à l'action et à son
> contrôle ne peut donc pas valider un mauvais ciblage.

**Exclusions techniques**, journalisées mais non contractuelles : entrée
inconnue du registre, entrée désactivée (§13.2), entrée dans un état que Home
Assistant refuse de recharger (`migration_error`, `failed_unload`,
`setup_in_progress`, `unload_in_progress`). Si plus aucune entrée ne reste à
recharger, la tentative est comptée en échec, sans appel.

**Rechargement séquentiel.** Les entrées sont rechargées une à une ; une
exception sur l'une n'empêche pas les suivantes. Le pire cas est borné par
l'attente d'annonce des appareils à l'installation (30 s par entrée SwitchBot) ;
la durée minimale du bail l'excède (R-RECOV-4).

**Ce que l'action affirme.** Les appels sont « émis », jamais « réussis » :
l'exception éventuelle d'un appel n'est pas lisible par le script (elle reste
dans la trace et le journal système). La récupération n'est constatée que par
les axes (invariant 17).

### 12.6 Honnêteté de l'indicateur

> **R-UI-1 (opposable).** Un indicateur de santé **ne doit jamais** afficher sain un domaine dont une entrée est en échec ou non couverte.

Un indicateur calculé sur un sous-ensemble des entrées d'un domaine, mais **étiqueté au nom du domaine**, est trompeur : il transforme une couverture partielle en affirmation de santé globale. C'est l'inverse de ce qu'exige l'invariant 9.

Deux formes conformes, au choix :

- **un indicateur par entrée**, chacun étiqueté de manière à ne pas laisser croire qu'il couvre le domaine ;
- **un indicateur agrégé** dont l'état se dégrade dès qu'**une** entrée du domaine se dégrade ou n'est pas couverte.

> **R-UI-2.** Un indicateur vert calculé sur un périmètre incomplet est **pire qu'une absence d'indicateur** : l'absence appelle la vérification, le vert la décourage.

---

## 13. Troisième axe — l'échec de configuration

### 13.1 Pourquoi un axe distinct

Les axes fraîcheur et disponibilité observent tous deux les **entités** d'un périmètre. Ils sont structurellement aveugles à une entrée qui échoue pendant qu'une autre entrée du même domaine reste saine : le périmètre agrégé demeure frais et peuplé, les deux binaires restent `off`.

> **R-AXE3-1.** L'axe échec de configuration observe l'**état de l'entrée**, pas ses entités. Il ne se déduit ni de la fraîcheur ni de la disponibilité, et ne les remplace pas.

Cet axe est également le seul à voir une entrée qui n'a **jamais** réussi à se charger : elle n'a alors ni données à vieillir, ni entités à disparaître.

### 13.2 États d'entrée et qualification

| État de l'entrée | Qualification | Constitue un incident |
|---|---|---|
| `loaded` | nominal | non |
| `setup_retry` | échec **avec réessai natif** de Home Assistant | **seulement après persistance** (§13.4) |
| `setup_error` / `migration_error` | échec **terminal** — Home Assistant ne réessaie pas | oui |
| `not_loaded` | non chargée | **seulement si `disabled_by` est nul** |
| `setup_in_progress` / `failed_unload` | transitoire | non |

> **R-AXE3-2 (opposable).** `setup_retry` signifie que **Home Assistant réessaie déjà**, avec son propre backoff. Un recovery Arsenal déclenché sans délai entrerait en concurrence avec ce réessai natif — deux boucles de relance sur la même entrée, sans coordination. L'incident n'est constitué qu'après **persistance** de l'état. Le débounce est **obligatoire**, jamais facultatif.

> **R-AXE3-3.** Une entrée `not_loaded` dont `disabled_by` est renseigné est **désactivée par décision**, pas en panne. La traiter comme un incident est interdit : la remédiation lutterait contre une intention explicite.

### 13.3 Solvabilité probatoire et contrainte de réactivité

La preuve est l'état de l'entrée, lu par `config_entry_attr(entry_id, 'state')`.

**Productibilité vérifiée** sur l'installation le 2026-08-24 (§15) : la fonction restitue l'état et les attributs `title`, `domain`, `disabled_by`, `source`. Niveau **L1** au sens de [`solvabilite_probatoire.md`](../architecture/03_doctrines/solvabilite_probatoire.md) §1 — la preuve est produite par le runtime.

> **R-AXE3-4 (contrainte d'implémentation, opposable).** Cette fonction **n'est pas réactive** : elle n'émet aucun événement de changement d'état et ne provoque aucune réévaluation. Un capteur d'état d'entrée **DOIT** donc être un capteur à **déclencheurs explicites** — `event_template_reloaded` (R-OBS-1, §9.1) **plus** réveil périodique grossier **plus** `homeassistant: start`. Un template sans trigger est **interdit** ici : il n'aurait aucune garantie de réévaluation et figerait la valeur lue au démarrage, produisant exactement le faux vert que cet axe existe pour supprimer.
>
> La formulation initiale de cette règle n'exigeait que les deux derniers réveils. Elle était **incomplète** : aucun des deux ne tire au rechargement des modèles, si bien qu'un capteur conforme à la lettre restait `unknown` après chaque déploiement. C'est ce trou que R-OBS-1 ferme, pour l'axe 3 comme pour le reste de la couche observation.

> **R-AXE3-5.** Ce réveil périodique appartient à la **couche observation**. Il ne déclenche aucune action : la couche décision continue de se déclencher sur la **transition d'état du binaire**, jamais sur le tick. L'invariant 10 (« pas de `time_pattern` en couche décision ») demeure donc **intact**.
> Cet usage est celui explicitement autorisé par [`gestion_du_temps.md`](../architecture/03_doctrines/gestion_du_temps.md) — rubrique « surveillance et résilience système », et règle « tick pour déclencher l'évaluation quand le seuil est atteint sans événement ». La fréquence doit rester **grossière** ; une cadence fine serait du polling déguisé. **Seule dérogation** : la sonde de communication effective de Zigbee2MQTT (60 s), motivée au §7.1.2 (R-Z2M-2).

> **R-AXE3-6.** Est **interdit** un capteur qui énumérerait les entrées par balayage de l'ensemble des entités du système : un tel capteur s'abonne à **tous** les changements d'état, ce qui est un coût permanent injustifiable pour une observation rare. **L'énumération des entrées à surveiller est déclarative** : elle vient du registre (§12.1), jamais d'un balayage runtime.

**Journal de l'action canon (v3.5).** Chaque issue d'une tentative (succès,
échec, blocage par épuisement, refus pour anomalie de domaine, clôture) écrit
une ligne `logbook.log` **sans `entity_id`** : avec un `entity_id` hors de la
liste blanche du recorder, l'événement ne serait pas enregistré. Valeur
probatoire **non présumée** : enregistrable en base (L2 conditionnel) pendant
`purge_keep_days` (30 jours, L3), puis seulement en sauvegarde (L4), **à
démontrer** par le constat d'une ligne en base après déploiement. C'est une
**déclaration du script** : elle ne prouve ni le rechargement, ni la
récupération, qui restent constatés par les axes. Elle ne cite jamais un
`entry_id`.

### 13.4 Débounce, gardes et bornes

- **Débounce sur `setup_retry`** — jamais inférieur au délai de gel de référence du registre. Il confirme que le réessai natif de Home Assistant ne converge pas.
- **Échec terminal** (`setup_error`, `migration_error`) — pas de débounce requis : Home Assistant ne réessaiera pas de lui-même.
- **Gardes communes inchangées** — `input_boolean.systeme_stable = on` (garde de démarrage), inhibition panne secteur (invariant 8), garde WAN pour les entrées `cloud_wan` (invariant 11).
- **Bornes inchangées** — backoff plafonné, plafond de tentatives, blocage au 5ᵉ échec (R-RECOV-6). Cet axe n'ouvre **aucun régime dérogatoire** : il alimente le script canon comme les deux autres.

---

## 14. Frontières de propriété — ce que ce contrat ne possède pas

### 14.1 Remédiation physique (power-cycle)

Ce contrat possède la remédiation **logicielle** : reload d'entrée de configuration, redémarrage d'add-on. Il ne possède **pas** la remédiation par l'alimentation.

Le précédent propriétaire dans le corpus est [`homekit_diagnostic.md`](homekit_diagnostic.md) §9.1 : la politique de power-cycle d'une station Netatmo y vit dans le **contrat de domaine**, bornée (tir unique), ciblée (une prise par station) et gardée. Ce positionnement est délibéré : une remédiation physique engage un équipement, une topologie d'alimentation et une commandabilité qui sont des faits de domaine, pas des faits d'intégration.

> **R-FRONTIERE-2.** Toute escalade vers un power-cycle relève d'un **contrat de domaine** qui la définit explicitement — cible, débounce, tir unique, gardes, plafond. Le présent contrat ne l'autorise ni ne l'interdit ; il déclare qu'elle **n'est pas de son ressort**.

**Réserve qualifiée** au sens de [`solvabilite_probatoire.md`](../architecture/03_doctrines/solvabilite_probatoire.md) §3 :

| Champ | Valeur |
|---|---|
| **Objet** | Escalade reload d'entrée → power-cycle, pour un pont matériel dont le reload seul ne suffit pas |
| **Qualification** | **Réserve différée solvable** — **non bloquante** |
| **Propriétaire** | Contrat de domaine du pont concerné |
| **Critère de levée** | Rédaction dudit contrat de domaine, **ou** preuve terrain qu'un reload d'entrée suffit seul |
| **Statut** | ✅ **LEVÉE le 2026-08-24** — critère rempli par la rédaction de [`pont_idiamant.md`](pont_idiamant.md) v1.0 |

**Levée (v2.1).** Le premier contrat de domaine consommant cette frontière est
[`pont_idiamant.md`](pont_idiamant.md) : il définit une escalade bornée à deux échelons
(reload, puis power-cycle unique au seuil de 2 tentatives), ses gardes, et son anti-boucle.
Il confirme R-FRONTIERE-2 par l'usage : la remédiation physique vit bien dans le contrat de
domaine, jamais ici.

La frontière du §14.1 reste **pleinement en vigueur** pour tout autre équipement : la levée
concerne le pont iDiamant, pas la règle. Tout nouveau besoin d'escalade physique exige son
propre contrat de domaine.

### 14.2 Ping et santé applicative

Le ping d'un hôte ne prouve que sa **joignabilité réseau**. Les propriétaires de ce sujet sont [`ping_lan_synthese.md`](ping_lan_synthese.md) pour la supervision réseau, et [`architecture/volets.md`](../architecture/volets.md) §7 pour le mode de défaillance « répond au ping tout en étant planté applicativement ».

Le présent contrat ne redéfinit ni l'un ni l'autre, et pose une seule règle à sa frontière :

> **R-FRONTIERE-3.** Un ping n'est **jamais** admis comme preuve de santé d'une entrée de configuration, ni comme substitut à l'un des trois axes.

---

## 15. Leçon terrain — 2026-08-23 / 2026-08-24

### Cas observé

Le domaine `homekit_controller` porte **trois** entrées de configuration : deux stations météo (`Weather Station`, chargées) et un pont de volets (`Prise Control`, passerelle Bubendorff). L'entrée du pont est passée en `setup_retry` le **2026-08-23 à 12:57 UTC** sur une erreur de connexion à l'accessoire. Les quatre `cover.*` qu'elle porte sont devenus `unavailable` et le sont restés **plus de 24 heures**.

Pendant tout cet épisode :

- le capteur d'âge du domaine indiquait **2 minutes** — il dérivait des capteurs des deux stations, saines ;
- les binaires de gel et d'indisponibilité franche étaient **`off`** — le périmètre observé était peuplé et frais ;
- l'automation de relance ne s'était **pas déclenchée** ; son dernier déclenchement remontait au 2026-05-06 ;
- l'indicateur « HomeKit » du dashboard système affichait **vert** ;
- le ping du pont répondait **`on`** ;
- aucune notification n'a été émise.

La remédiation efficace connue de l'opérateur était un **power-cycle de la prise du pont** — non exécuté volontairement, afin de constater le comportement autonome du système.

### Ce que le cas a rendu visible

La chaîne HomeKit était **conforme au contrat v1.1** et **verte en CI**. Elle était pourtant **mal ancrée** sur les trois entrées : son périmètre de détection mélangeait les capteurs de deux entrées, et son action ne pouvait recharger qu'une seule entrée sur trois. Le défaut n'était pas une non-conformité — c'était une **question que le contrat ne posait pas**.

### Conclusions verrouillées

```
1. une intégration n'est pas une unité de défaillance ; l'entrée de configuration l'est
2. un axe agrégé sur un périmètre multi-entrées masque l'entrée en panne au lieu de la révéler
3. un indicateur vert calculé sur un sous-ensemble est pire qu'une absence d'indicateur
4. l'échec de configuration est un mode de panne que ni la fraîcheur ni la disponibilité ne voient
5. la conformité à un contrat ne vaut couverture que dans les limites de ce que ce contrat interroge
```

La cinquième conclusion est la plus générale, et la raison d'être de la v2.0 : le contrat v1.1 était respecté à la lettre. Il ne demandait simplement jamais *combien d'entrées* portait une intégration.

### Suite — 2026-08-24, second enseignement

Après remise en service du pont, la cadence de report de ses `cover.*` a été
mesurée : **`last_reported` identique et figé pour les quatre volets pendant
22 minutes**, sur un périmètre pleinement sain. Ces entités sont en **push pur**.

Le seuil de gel de 45 minutes, aligné par mimétisme sur les autres intégrations
`local_lan`, aurait donc produit un **faux incident toutes les ~50 minutes**. Le
registre portait pourtant déjà la mention `a_confirmer_runtime` sur ce point
précis — la réserve était juste, elle n'a simplement pas été traitée comme
bloquante avant câblage.

D'où R-AXE1-1 (§3.1) : l'applicabilité de l'axe fraîcheur est une **condition
d'existence**, à constater avant câblage, et non un paramètre à ajuster après
coup.

### Troisième enseignement — la course entre retour OK et backoff

Le 2026-08-24, la reprise du pont est survenue à **11:26:30** ; le backoff
expirait à **11:27:57**. Le retour OK, débouncé sur 2 minutes, a vu sa
temporisation **coupée à environ 90 secondes** par la retombée du binaire
« recovery en cours », alors défini sur le seul timer.

Résultat : retour jamais prononcé, compteur resté à 1 sur un épisode pourtant
clos. Défaut **partagé par les sept chaînes**, invisible jusqu'à ce qu'une
escalade vienne consommer ce compteur.

Deux conséquences, corrigées en v2.3 :

1. « recovery en cours » décrit désormais un **épisode ouvert** (R-RECOV-1) ;
2. la fermeture d'un épisode est **notifiée** (R-RECOV-3), et un blocage au
   plafond cesse d'être terminal (R-RECOV-2) — auparavant, une chaîne bloquée le
   restait indéfiniment même si l'intégration revenait d'elle-même, puisque le
   retour OK ne pouvait plus jamais se déclencher.

Le second point n'avait été demandé par personne : il est apparu en corrigeant
le premier. Une chaîne bloquée à vie est un mode de défaillance silencieux que
le contrat n'avait jamais nommé.

### Quatrième enseignement — une dérivée dans un périmètre neutralise les deux axes

La scission des deux stations HomeKit (2026-08-24) a mis au jour, dans le groupe
source historique, **deux façades Arsenal** :
`sensor.temperature_petite_maison` et `sensor.humidite_relative_petite_maison`.

Ce ne sont pas des entités HomeKit. Ce sont des **consolidations
inter-intégrations** — source HomeKit `_1` **et** source SwitchBot `_2` —
adossées à un capteur stabilisé **à mémoire** (TTL 1800 s, 7200 s post-boot),
rafraîchi par un tick `/5`.

Effet mesuré :

- **axe fraîcheur, mort en permanence** : le tick `/5` rafraîchissait
  `last_reported` quoi qu'il arrive à HomeKit. L'âge du groupe, pris sur le
  membre le plus frais, ne pouvait jamais dépasser ~5 min — donc un seuil de gel
  à 45 min était **structurellement inatteignable** ;
- **axe disponibilité, aveuglé** : mémoire et source SwitchBot vivante
  maintenaient des membres exploitables jusqu'à **30 minutes** (2 h post-boot)
  après la mort réelle de la station.

La chaîne HomeKit était donc **aveugle avant même** le défaut de maille du §15 —
et l'était depuis l'ajout de ces façades au groupe. Aucun contrôle ne pouvait le
voir : le registre déclarait tous les maillons `present`, et ils l'étaient.

D'où **R-ANCRAGE-2** (§12.3) : la composition du périmètre est aussi normative
que son ancrage. Une chaîne peut être ancrée sur la bonne entrée **et** rendue
aveugle par un seul membre dérivé.

Mesure de contrôle après scission : âge réel de **3,8 min** et **3,9 min** pour
les deux stations, en variation continue — l'axe fraîcheur y est applicable, et
c'est désormais constaté (R-AXE1-1) et non supposé.

### Ce que ce cas n'établit pas

Cette leçon **ne désigne aucune remédiation** pour le pont concerné. Elle établit un défaut de **détection** et de **maille**, pas l'efficacité d'une action. Le choix entre reload d'entrée seul et escalade vers un power-cycle relève de la réserve du §14.1, et exige sa propre preuve.

---

## 16. Historique de version

- **v3.12** — **Zigbee2MQTT, pont déclaré hors ligne** (chantier C60, décision du propriétaire du 2026-12-28, par exception à l'ordre des lots). Ajout du **§7.2** et de **R-Z2M-12**. La chaîne `10120000000010` ne relançait pas un pont déjà hors ligne au démarrage, ne reprenait pas une tentative interrompue par un arrêt ou un rechargement, s'arrêtait sans message sur une erreur du superviseur, n'annonçait le blocage que 50 min après le 5ᵉ échec, et n'annonçait pas le retour. Elle prenait aussi un retour bref pour un succès, ce qui remettait le compteur à zéro et contournait le plafond : seul un retour tenu 2 min clôt désormais l'épisode. Règle CI **R23**. Inchangés : R-Z2M-1 à R-Z2M-11, seuils, délais et plafond. L'inhibition pendant une panne secteur reste à faire au lot 3b.
- **v3.11** — **Un retour bref n'est pas un retour constaté.** Le binaire « retour OK » lisait l'indisponibilité franche, qui attend 5 minutes, et l'âge des données, qui se fige bas. Un retour d'une seconde refermait donc l'épisode 2 minutes plus tard, intégration absente, avec une notification de clôture et un budget de relances neuf. Les sept chaînes à axe fraîcheur (Netatmo, Airstage, Overkiz, les deux stations HomeKit, SwitchBot Cloud, Synology) lisent désormais leurs membres. Invariant 5 précisé, contrôle **R22-presence** ajouté. Aucun seuil, délai ni plafond ne change.
- **v3.10** — **Un retour constaté referme l'épisode sur toutes les chaînes.** La garde de cohérence des axes, introduite avec `axe_fraicheur: false` (v2.3), arrêtait aussi `op: reset`. SwitchBot BLE et le pont iDiamant, seules chaînes concernées, ne remettaient leur compteur à zéro que si le retour survenait dans le délai d'attente d'une tentative. Le reset étant désormais accepté, le retour OK de ces deux chaînes exige aussi qu'un membre réponde pendant toute la temporisation : un retour d'une seconde ne referme plus rien. R-RECOV-2 et R-AXE1-3 précisés, contrôles **R20-reset** et **R22-retour** ajoutés. Aucun seuil, délai ni plafond ne change.
- **v3.9** — **Report d'une tentative inhibée** (chantier C56). Ajout de **R-RECOV-8** : une garde d'inhibition (panne secteur, WAN) arme le timer de backoff de la chaîne au lieu d'arrêter la tentative sans suite ; §2, invariants 8 et 11, §11.4 et R20 alignés. Les bornes ne changent pas : même backoff, même plafond, aucune action sous garde. La chaîne Zigbee2MQTT, hors script canon, n'est pas concernée (R-Z2M-8, chantier C60).
- **v3.8** — **Observation N2 : précisions et moyen d'essai** (chantier C60, lot 3a). R-Z2M-3 : la notion de **sonde concluante** comble un manque normatif de la v3.6 (aucun état n'était défini après un échec isolé suivant une réponse corrélée) : un échec isolé ne change pas l'état, `indeterminee` n'est atteint que par forçage. **R-Z2M-3 bis** : l'état N2 est enregistré au recorder, avec des attributs à faible fréquence de changement seulement ; les informations écrites à chaque sonde (dernière réponse, horodatage de la dernière réponse corrélée) sont portées par des entités non enregistrées. **R-Z2M-11** (§7.1.7) : moyen d'essai unique (transaction volontairement non corrélée), non persistant, expirant à 8 min, sans réarmement automatique, qualifié dans les journaux, sans aucune dérogation aux gardes et aux bornes ; l'écho de la transaction non corrélée distingue un échec simulé d'un échec réel, si bien que la fin de la simulation n'est jamais confondue avec la fin d'un incident ; la sûreté repose sur la borne, l'absence de réarmement et des bornes indépendantes de la cause, la garantie temporelle (un essai oublié produit au plus un épisode simulé) ne valant que si la communication réelle fonctionne. R-Z2M-10 : les échecs simulés sont journalisés comme tels. Runtime livré avec cette version : couche observation seule (sonde, état N2, journal, moyen d'essai, carte de diagnostic) ; la chaîne `10120000000010` reste conforme à son seul axe N1 jusqu'au lot 3b.
- **v3.7** — **Cohérence avec les contrats de domaine** (chantier C60, lot 2 ; contrat bouclage v2.4.0). R-Z2M-9 : la réconciliation post-démarrage sous N2 vérifiée est portée par la transition `indeterminee → verifiee` (N2 étant forcé à `indeterminee` au démarrage, R-Z2M-3, la condition `verifiee` sur `systeme_stable` était inopérante) ; une resynchronisation post-démarrage préexistante et idempotente reste admise sans condition sur N2. Le contrat de domaine peut borner dans le temps le rattrapage sur `automation_reloaded` ; la borne est un compromis, non une garantie de rattrapage exhaustif. Une conformité constatée sans commande émise ne démontre pas la commandabilité (N3). Aucun changement de runtime.
- **v3.6** — **Communication effective avec le pont Zigbee2MQTT** (chantier C60, lot 1). Ajout du **§7.1** et des règles **R-Z2M-1 à R-Z2M-10**. Les incidents du 2026-11-24→26 et du 2026-12-02→03 ont montré un pont déclaré en ligne qui ne recevait plus aucune requête : les commandes étaient perdues sans erreur, et aucun axe du contrat ne pouvait le voir. Le contrat distingue désormais disponibilité déclarée (N1), communication effective avec le pont (N2) et commandabilité d'un équipement (N3), et ne prend en charge que N1 et N2 ; N3 relève des contrats de domaine. Il définit une sonde `health_check` corrélée toutes les 60 s, seule dérogation motivée à la cadence grossière de R-AXE3-5 ; un état N2 à trois valeurs, jamais prouvé par restauration ; une reprise sur `automation_reloaded` ; une échelle unique (Mosquitto, puis Zigbee2MQTT) qui remédie sans prétendre diagnostiquer ; des gardes de sécurité opposables, distinctes des gardes de convenance reportables au plus 5 min ; la reprise à la levée d'une garde, qui exclut pour cette chaîne le défaut de la dette C56 ; et une convergence des domaines fondée sur l'état N2, l'événement dédié n'étant qu'une trace d'épisode. Il fixe aussi le journal exhaustif et des notifications proportionnées. **Aucun runtime n'est modifié par cette version** : la chaîne actuelle reste conforme à son seul axe N1 jusqu'au lot 3 de C60.
- **v3.5** — **Rechargement par `entry_id` (Home Assistant 2027.4) et défauts de résilience liés** (chantier C55). Le ciblage HA par `target`, prescrit par R-ANCRAGE-5/8, est déprécié et cesse de fonctionner en 2027.4 : l'action de 8 chaînes sur 10 serait devenue inopérante en silence. Ajout du **§12.5.3** — **R-ANCRAGE-10** (résolution à l'exécution sur la liste déclarée, équivalente au ciblage sur groupe plat), **R-ANCRAGE-11** (refus entier pour entrée hors domaine attendu), **R-ANCRAGE-12** (contrôle d'ancrage sur un chemin de résolution distinct). R-ANCRAGE-5 distingue désormais le principe du moyen ; la preuve terrain du 2026-08-24 est requalifiée en preuve historique. Ajout de **R-RECOV-4** (bail), **R-RECOV-5** (reprise après stabilisation), **R-RECOV-6** (deux blocages, compteur jamais détourné), **R-RECOV-7** (exclusivité par chaîne, appelant authentifié par contexte). Invariants 7, 9 et 11 amendés (blocage au 5ᵉ échec, notifications effectivement émises — le blocage au plafond passait par un auto-appel refusé par HA et n'était jamais notifié) ; ajout des invariants **16** (exclusivité) et **17** (séparation plan / résultat technique / observation / décision). Cinq interdictions ajoutées (§6). Journal `logbook.log` qualifié au §13.3, sans niveau probatoire présumé. Ajout de **R20** au checker. *Complément du 2026-10-11 (C55, #868), sans changement de règle* : contrôle **R20-champs**, ajouté après une `UndefinedError` constatée en production sur `seuil_minutes`, champ non transmis par les chaînes à `axe_fraicheur: false`.
- **v3.4** — Ajout de **R-COUVERTURE-4** (§10.2) : une dérogation de couverture se déclare par **entité témoin**, jamais par titre ni par motif de nommage. Conséquence directe de R-ANCRAGE-9 (v3.3) — le contrôle de couverture indexait encore par titre, alors que les deux stations HomeKit prouvent qu'un titre n'est pas une clé ; une dérogation pouvait en dérober deux en silence. Un motif aurait été pire : il auto-dérogerait les entrées futures **et** manquerait celles hors convention. Le mode de défaillance d'un témoin est bruyant par construction — un témoin disparu rend l'entrée non couverte, donc visible — et le détail du contrôle nomme désormais le témoin mort.
- **v3.3** — **Ciblage par défaut.** Ajout de **R-ANCRAGE-8** (§12.5.2) : sur un périmètre éligible, l'action DOIT cibler le périmètre ; `entry_id` n'est retenu que là où la **détection** en exige déjà un — aujourd'hui l'axe échec de configuration seul. Motif décisif : la justesse d'un `entry_id` n'est **vérifiable par personne**, aucun contrôle ne pouvant lire `secrets.yaml` ; une chaîne pouvait observer une entrée et en réparer une autre sans qu'un seul indicateur bouge. Ajout de **R-ANCRAGE-9** : le titre d'une entrée n'est ni stable ni unique — les deux stations HomeKit portent le même — et ne doit jamais servir de clé. Réserve « entrée sans entité intargetable » **levée et bornée** : une entité `unavailable` reste ciblable (mesuré), et le seul cas dangereux vide le périmètre, que le contrôle d'ancrage signale déjà. Six chaînes migrées ; ajout de **R18** au checker. Le classement des familles de périmètres passe du mécanisme à l'**invariant** : migrer au ciblage ne fait pas sortir de `mono`.
- **v3.2** — Ajout du **§9.1** et de **R-OBS-1** : tout capteur de la couche observation de la résilience doit inclure `event_template_reloaded`. Un rechargement des modèles ne déclenche ni `homeassistant: start` ni un tick, et les sources d'un capteur de résilience ne bougent pas en fonctionnement normal — le capteur restait donc `unknown` jusqu'au prochain incident, affichant un gris indiscernable d'une panne. **R-AXE3-4 est amendée** : sa formulation d'origine, qui n'exigeait que le tick et le démarrage, était incomplète et a produit le défaut deux fois. Ajout de **R17** au checker, borné aux fichiers énumérés de cette couche — la règle n'est **pas** étendue aux ~700 blocs à déclencheurs du dépôt, dont les sources tiquent assez pour que la fenêtre aveugle se referme seule.
- **v1.0** — Contrat initial. Deux axes orthogonaux (fraîcheur / disponibilité), script canon de recovery, registre CI, mode report-only.
- **v1.1** — Ajout de l'invariant 11 et du §11 : garde réseau WAN pour les intégrations `cloud_wan`, garde paramétrée (`wan_entity`) et jamais codée en dur, classification `cloud_wan` / `local_lan`. Conformité déclarée à `pannes/internet/30`.
- **v1.1 (révision)** — Définition de la fraîcheur fondée sur `last_reported` (liveness) ; invariant 1 reformulé ; usage de `last_updated`/`last_changed` proscrit sur cet axe.
- **v3.1** — Ajout de **R-AXE1-4** (§3.1) : constat récurrent, l'axe fraîcheur s'est révélé inapplicable sur la majorité des périmètres examinés le 2026-08-24 — entités en **push sur changement**, ou applicabilité artificiellement maintenue par des entités dérivées à tick périodique. Le cas nominal du canon d'âge décrit une **minorité** des périmètres d'Arsenal ; l'applicabilité se constate à chaque câblage, jamais par analogie. Première application : la scission SwitchBot BLE / Cloud, où les deux moitiés n'appellent pas les mêmes axes — ce qui rendait tout réglage commun faux.
- **v3.0** — **Modèle de couverture arbitré.** §10.2 réécrit : Arsenal retient la **couverture exhaustive bornée avec dérogations déclarées** (R-COUVERTURE-1). Dans un domaine portant au moins une chaîne, toute entrée active est couverte ou dérogée ; ni l'un ni l'autre est un écart. La règle n'impose pas de tout remédier — elle impose que le choix soit **écrit**. Ajout de R-COUVERTURE-2 (contenu d'une dérogation, critère de levée obligatoire, transposition de R-QUALIF-3) et R-COUVERTURE-3 (contrôle runtime alimenté par `integration_entities()`, qui n'établit aucune souscription, et non par un balayage de `states`). Les deux limites — entrées sans entité, chaînes sans périmètre — sont énoncées à l'endroit où un résultat vert se relit.
- **v2.9** — Ajout du **§10.2** et de **R-COUVERTURE-1** : le contrat ne définissait pas ce qu'une chaîne **doit** couvrir. Deux modèles s'excluent — couverture volontaire ou exhaustive — et tant que le choix n'est pas fait, un écart de couverture est **indécidable** plutôt que conforme ou non conforme. Réserve qualifiée non bloquante, avec critère de levée. Cartographie runtime du 2026-08-24 consignée au registre, avec sa limite : elle trouve des trous, elle ne prouve pas l'exhaustivité.
- **v2.8** — Ajout de **R-ANCRAGE-7** (§12.5.1) : l'appartenance d'un périmètre à son domaine est une propriété du **runtime**, pas du dépôt. Un remplacement de matériel réutilisant un `entity_id` la modifie sans qu'aucun fichier ne change — origine constatée de l'écart SwitchBot. Justification première du contrôle runtime de fermeture de domaine : détecter une **dérive du réel sous un code correct**.
- **v2.7** — Ajout de **R-ANCRAGE-6** (§12.5) : la **fermeture du périmètre sur son domaine** est une **condition d'éligibilité au ciblage**. Sous ciblage, le groupe devient une ACL d'action — une entité étrangère étend la réparation à une intégration tierce, et le retrait de la dernière entité d'une entrée l'en exclut silencieusement. Leçon terrain : la première application de R-ANCRAGE-5 (SwitchBot) a été **annulée le jour même**, le périmètre résolvant des entrées `switchbot`, `switchbot_cloud` et `mqtt`. Le contrôle runtime détecte désormais la non-fermeture de domaine.
- **v2.6** — Ajout de **R-ANCRAGE-5** (§12.5) : moyen canonique de satisfaire R-ANCRAGE-4 — le paramètre `reload_target` du script canon fait **cibler le périmètre** par l'action, qui en dérive et ne peut donc plus en diverger. Corollaire : un périmètre multi-entrées n'est fautif que si l'action ne couvre qu'une entrée ; le contrôle runtime distingue désormais les deux familles. Comportement vérifié en terrain. Première application : SwitchBot, dont l'arbitrage ouvert de la v2.5 est **résolu**.
- **v2.5** — **Contrôle d'ancrage effectif.** Ajout de **R-ANCRAGE-3** (§12.4) : le contrôle se décompose en un volet **statique** (CI, règle R15 — aucune entité dérivée dans un périmètre) et un volet **runtime** (capteur dédié — appartenance réelle à une entrée unique) ; aucun ne remplace l'autre, et la CI **ne peut pas** porter le second, `config_entry_id()` étant une fonction de template. Ajout de **R-ANCRAGE-4** (§12.5) : un périmètre couvrant légitimement plusieurs entrées exige une action couvrant **toutes** ces entrées, ou l'inscription de l'écart au registre — recharger une entrée sur N est une remédiation partielle silencieuse. Ajout de **R16** au checker (champs de maille obligatoires, mutualisation interdite). Registre migré à la maille entrée. Dette §10.1 résorbée, avec énoncé explicite de ce qui reste hors de portée d'un contrôle. Ancien §12.5 renuméroté §12.6.
- **v2.4** — Ajout de **R-ANCRAGE-2** (§12.3) : le périmètre de détection ne contient que des entités **produites directement par l'entrée** ; toute entité dérivée (template, consolidation, façade, valeur stabilisée) est interdite, car elle porte sa propre cadence et sa propre disponibilité et peut neutraliser les deux axes simultanément. Test de recevabilité par `config_entry_id()`. Quatrième enseignement terrain en §15 : deux façades inter-intégrations rendaient la chaîne HomeKit aveugle sur ses deux axes, sans qu'aucun maillon soit manquant.
- **v2.3** — **Cycle de vie de l'épisode de recovery** (§4.1, R-RECOV-1/2/3). « Recovery en cours » décrit l'ouverture d'un épisode et non l'état du backoff : la définition précédente, en dent de scie, pouvait couper la temporisation du retour OK et laisser un épisode ouvert indéfiniment. Un blocage au plafond cesse d'être terminal — un retour constaté referme l'épisode, réarme la chaîne et le notifie. La notification de « retour OK », exigée par l'invariant 9 mais jamais câblée, est ajoutée au script canon. Invariants 5 et 7 amendés. Ajout de R-AXE1-3 : l'inapplicabilité de l'axe fraîcheur se déclare par `axe_fraicheur: false`, jamais par un seuil sentinelle. Troisième enseignement terrain en §15.
- **v2.2** — Ajout de la **condition d'applicabilité de l'axe fraîcheur** (§3.1, R-AXE1-1/2) : cet axe présuppose une écriture périodique du coordinateur ; sur des entités en push pur, il est **inapplicable** et doit être déclaré `non_applicable`, jamais re-seuillé. Invariant 1 amendé en conséquence. Résorption partielle de la dette §10.1 : le checker modélise désormais l'axe 3 (R7 généralisée au multi-axes) et traite `non_applicable` conformément au vocabulaire du registre. Second enseignement terrain du 2026-08-24 consigné en §15.
- **v2.1** — Levée de la réserve §14.1 : le contrat de domaine attendu existe ([`pont_idiamant.md`](pont_idiamant.md) v1.0, 2026-08-24). R-FRONTIERE-2 est confirmée par l'usage — la remédiation physique vit dans le contrat de domaine. La frontière elle-même est inchangée et reste opposable pour tout autre équipement. Aucun invariant, aucun axe, aucune règle d'ancrage modifiés.
- **v2.0** — **Changement de maille.** La couverture se déclare et se vérifie par **entrée de configuration** et non plus par intégration (§12, invariant 12, R-MAILLE-1/2). Ajout de la règle d'**ancrage détection ↔ action** et de la notion de **chaîne mal ancrée** (§12.3, invariant 13, R-ANCRAGE-1). Ajout d'un **troisième axe — échec de configuration** (§13, invariant 14), avec qualification des états d'entrée, débounce obligatoire sur `setup_retry`, exclusion des entrées désactivées, et contrainte de réactivité (R-AXE3-4/5/6) articulée avec `gestion_du_temps.md` sans déroger à l'invariant 10. Ajout de l'invariant 15 et du §12.5 sur l'**honnêteté de l'indicateur** (R-UI-1/2). Ajout du §14, **frontières de propriété** : la remédiation physique reste au contrat de domaine (R-FRONTIERE-2, réserve qualifiée), le ping n'est jamais preuve de santé d'entrée (R-FRONTIERE-3). Ajout du §10.1, **dette de migration** du registre et du checker, qualifiée non bloquante. Ajout du §15, leçon terrain 2026-08-23. Les §1 à §11 conservent leur numérotation ; aucun invariant existant n'est supprimé ni affaibli.

---

*Arsenal — document contractuel · résilience des intégrations · maille entrée de configuration · v3.12*
