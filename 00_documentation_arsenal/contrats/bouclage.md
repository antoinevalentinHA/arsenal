# 🧠 ARSENAL — CONTRAT NORMATIF · ECS — BOUCLAGE

**Version :** 2.4.1  
**Statut :** Actif — § Rétablissement de la communication Zigbee2MQTT : contrat en avance sur le runtime, implémentation au lot 3 du chantier C60  
**Rupture :** Abandon des plages horaires au profit d'un maintien conditionnel opportuniste (AUTO) + cycle manuel borné par timer (5 min)  
**Migration :** `binary_sensor.bouclage_autorise` conservé — migrations sémantiques contrôlées :
- v1 → v2 : plage horaire + présence → disponibilité thermique + présence unifiée
- v2 → v3 : composante présence migrée de `presence_famille_unifiee` (périmètre confort, inclut l'approche/quartier) vers `presence_famille_securite OR input_boolean.presence_visiteur` (occupation maison stricte, foyer ou visiteur), et contractualisation de l'interrupteur utilisateur du sous-système AUTO (`input_boolean.bouclage_auto_active`).

---

## 🎯 OBJET DU CONTRAT

Ce contrat définit le **cadre normatif global** de conception,
d'implémentation et d'interprétation du **sous-système Bouclage ECS** dans Arsenal.

Il établit :

- la **sémantique officielle** du bouclage ECS,
- la **distinction stricte** entre qualification thermique, autorisation, état effectif, action et orchestration,
- la **machine d'état normative**,
- l'**arbitrage AUTO / cycle manuel**,
- les **invariants énergétiques**,
- les **règles inter-domaines** (ECS / UI).

Ce contrat constitue une **référence structurante** destinée à figer
définitivement la gouvernance du bouclage ECS.

---

## 🧱 PÉRIMÈTRE COUVERT

Le présent contrat couvre :

- l'**interrupteur utilisateur du sous-système AUTO** (kill-switch),
- le **bouclage automatique opportuniste** (modèle thermique + présence),
- le **cycle manuel de bouclage** (déclenchement explicite borné à 5 minutes),
- l'**arbitrage AUTO / cycle manuel**,
- l'orchestration post-cycle ECS,
- l'interaction avec les domaines :
  - UI directe.

Il ne couvre pas :

- le pilotage thermique ECS,
- la production d'eau chaude,
- les consignes ou offsets,
- l'optimisation énergétique future.

---

## 🧠 PRINCIPE FONDAMENTAL

Dans Arsenal :

> **Le bouclage ECS est un actionneur de confort opportuniste,
> actif uniquement lorsque l'utilisateur a activé le sous-système AUTO,
> que de l'eau chaude est réellement disponible
> et qu'un usage est probable.**

Il est :

- toujours **conditionné à l'activation utilisateur du sous-système AUTO**,
- toujours **conditionné à la disponibilité thermique réelle**,
- toujours **conditionné à une occupation maison stricte** (foyer ou visiteur),
- jamais basé sur une plage horaire,
- jamais auto-prolongé artificiellement,
- jamais soumis à une heuristique comportementale ou prédictive,
- jamais auto-corrigé inter-domaines.

En mode AUTO, l'actionneur est **maintenu actif tant que les conditions d'autorisation sont réunies**.
Il ne s'agit pas d'une impulsion déclenchée par un front — c'est un maintien conditionnel continu.
Ce maintien est passif : il résulte uniquement de la persistance des conditions d'autorisation, sans logique de maintien actif.

La thermique du ballon constitue la **borne naturelle** du bouclage :
lorsque le ballon se refroidit sous le seuil d'extinction, le bouclage s'arrête de lui-même.
Aucun timer n'est nécessaire en mode AUTO.

La température du ballon est interprétée comme un **signal de disponibilité d'usage ECS**,
et non comme un indicateur de stock thermique exploitable.

---

Occupation maison stricte :

La maison est considérée occupée si et seulement si :

- binary_sensor.presence_famille_securite == on
  (présence foyer au périmètre maison strict)

OU

- input_boolean.presence_visiteur == on
  (occupation explicite via mode Visite)

Aucune autre source ne peut qualifier une occupation maison stricte.

---

## 🧩 OBJETS STRUCTURANTS OFFICIELS

### 🔹 Interrupteur utilisateur du sous-système AUTO

- `input_boolean.bouclage_auto_active`

Rôle :
- Permettre à l'utilisateur d'**activer ou désactiver l'intégralité du sous-système AUTO** sans toucher aux autres conditions ni au cycle manuel.

Sémantique :
- `on` : le sous-système AUTO est armé. Le maintien conditionnel s'applique selon les autres composantes (thermique + occupation).
- `off` : le sous-système AUTO est désarmé. `binary_sensor.bouclage_autorise` est forcé à `off`, indépendamment de la thermique et de l'occupation.

Statut :
- **AUTORITÉ UTILISATEUR DU SOUS-SYSTÈME AUTO**
- composante de premier niveau de `binary_sensor.bouclage_autorise`
- ne pilote pas directement l'actionneur
- ne gouverne pas le cycle manuel — voir § Arbitrage AUTO / cycle manuel

Portée :
- **gouverne uniquement le mode AUTO**,
- **ne gouverne pas le cycle manuel** : un cycle manuel reste déclenchable et fonctionnel même lorsque `bouclage_auto_active == off`,
- **ne corrige jamais l'état physique** de `switch.prise_bouclage` directement : la transition à `off` agit via `bouclage_autorise` et l'automation 10260000000005 (front descendant), conformément à la doctrine de séparation autorité logique / actionneur.

---

### 🔹 Capteur de disponibilité thermique

- `binary_sensor.ecs_disponible`

Rôle :
- Indiquer si le ballon est dans une plage thermique exploitable pour le bouclage.

Seuils :
- Les bornes sont des paramètres **configurables**, portés par deux helpers structurants :
  - `input_number.bouclage_ecs_seuil_on` — borne d'activation
  - `input_number.bouclage_ecs_seuil_off` — borne d'extinction
- Valeurs courantes (à titre indicatif, non normatives) : `seuil_on = 45 °C`, `seuil_off = 39 °C` → hystérésis effective 6 °C.

Règles (hystérésis) :

| Condition | État |
|---|---|
| `ecs_disponible == off` ET `sensor.ecs_temperature_ballon_securisee` >= `seuil_on` | `on` |
| `ecs_disponible == on` ET `sensor.ecs_temperature_ballon_securisee` <= `seuil_off` | `off` |
| sources `none`/indisponibles, ou `seuil_off >= seuil_on` | `off` (fail-safe) |

Invariant gardé (cf. `binary_sensor.parametres_invalides_bouclage_ecs`) :

> `seuil_on > seuil_off`. Toute configuration `seuil_off >= seuil_on` est invalide et force `ecs_disponible = off`.

Statut :
- **CAPTEUR DE QUALIFICATION THERMIQUE**
- seuils paramétrables (helpers), non figés dans le contrat
- non décisionnel
- non actionneur

---

### 🔹 Capteur d'autorisation de bouclage AUTO

- `binary_sensor.bouclage_autorise`

> ⚠️ Migrations sémantiques successives :
> - v1 → v2 : sémantique temporelle (plage horaire + présence) remplacée par disponibilité thermique + présence.
> - v2 → v3 : composante présence migrée de `presence_famille_unifiee` (présence Confort, périmètre trop large incluant l'approche/quartier) vers une union stricte foyer + visiteur ; contractualisation de l'interrupteur utilisateur `bouclage_auto_active` comme composante de premier niveau (rattrapage d'un objet existant non documenté).
>
> Le nom de l'entité est conservé pour éviter toute rupture UI ou référence externe.

Définition normative v3 :

```
bouclage_autorise =
  input_boolean.bouclage_auto_active == on
  AND
  binary_sensor.ecs_disponible == on
  AND
  (
    binary_sensor.presence_famille_securite == on
    OR
    input_boolean.presence_visiteur == on
  )
```

Rôle :
- Autoriser le bouclage automatique lorsque l'utilisateur a armé le sous-système AUTO, que l'eau est exploitable **et** qu'un usage est probable au sens d'une occupation maison stricte (foyer présent au périmètre Sécurité, ou visiteur planifié actif).

Justification des composantes :

- `input_boolean.bouclage_auto_active` est l'interrupteur utilisateur du sous-système AUTO. Sa position en première composante (court-circuit logique) garantit que désarmer AUTO suffit à forcer `bouclage_autorise` à `off`, indépendamment de l'état thermique ou de l'occupation.
- `binary_sensor.presence_famille_securite` est la projection canonique stricte du foyer (zone "Maison – Sécurité"), excluant l'approche périmétrique. C'est la seule projection appropriée pour qualifier un usage ECS effectif — un membre du foyer en approche du quartier ne consomme pas d'ECS.
- `input_boolean.presence_visiteur` est la vérité d'occupation explicite portée par le domaine Visite (cf. contrat Visite, I8). Sa lecture par ECS couvre les cas d'occupation hors-foyer (femme de ménage, hôte planifié) qui consomment l'ECS sans qu'aucun `person.*` du foyer ne soit présent.
- L'union `OR` entre les deux présences est sémantiquement correcte : la maison est occupée dès lors que l'une **ou** l'autre des deux populations y est présente.

Statut :
- **AUTORITÉ LOGIQUE DU SOUS-SYSTÈME AUTO**
- ne pilote pas directement l'actionneur
- ne constitue pas un état actif — c'est une condition d'autorisation

---

### 🔹 Actionneur physique partagé

- `switch.prise_bouclage`

Rôle :
- Actionneur unique de la pompe de recirculation ECS.

Statut :
- **ACTIONNEUR PARTAGÉ MULTI-DOMAINES**

Règles :

- ne constitue jamais une source de vérité,
- peut être piloté par plusieurs domaines,
- n'est jamais corrigé automatiquement par ECS,
- peut diverger volontairement de l'état logique.

---

### 🔹 Timer de cycle manuel

- `timer.bouclage_ecs_5_minutes`

Rôle :
- Borner strictement la durée d'un cycle manuel à 5 minutes.

Propriétés :
- durée fixe : 5 minutes,
- restore: true,
- reboot-safe.

Invariant :

> Aucun cycle manuel ne peut dépasser 5 minutes.

Statut :
- **BORNE OBLIGATOIRE DU CYCLE MANUEL**
- absent du mode AUTO — interdit en mode AUTO

---

### 🔹 Flag d'état cycle manuel

- `input_boolean.bouclage_ecs_5_minutes_en_cours`

Rôle :
- Représenter l'état logique d'un cycle manuel actif (durée bornée par timer).

Statut :
- observabilité pure,
- anti-rebond,
- inter-automations.

Interdits :
- ne pilote rien,
- ne décide rien,
- ne corrige rien.

Invariant de non-survie :

> `input_boolean.bouclage_ecs_5_minutes_en_cours` ne peut jamais survivre à un timer idle.

Garanties obligatoires d'implémentation :

- `timer.bouclage_ecs_5_minutes` → `finished` : flag → `off` **inconditionnel**,
- `homeassistant.start` + timer idle + flag `on` → flag → `off` (**purge d'état logique incohérent — ne touche pas `switch.prise_bouclage`**),
- [optionnel] watchdog : timer idle + flag `on` depuis > 10 min → flag → `off`.

Conséquence normative :

> Un flag `on` avec timer idle est un état interdit. Il constitue un défaut d'implémentation, non un état légitime.

---

## 🔗 ÉCRIVAINS OFFICIELS DE L'ACTIONNEUR

### Domaine ECS (légitimes)

- `automation 10260000000004` — Bouclage AUTO : démarrage → ON  
  Déclencheur : front montant de `binary_sensor.bouclage_autorise`  
  Déclencheur secondaire : `input_boolean.systeme_stable → on` (re-synchronisation post-boot, sous condition `bouclage_autorise == on`)  
  Déclencheurs de réévaluation au rétablissement de la communication Zigbee2MQTT : RBC-1 et RBC-2 (§ Rétablissement, C60)  
  **Règle : ne teste jamais `input_boolean.bouclage_ecs_5_minutes_en_cours`. Le cycle manuel ne constitue pas un verrou d'entrée AUTO.**

- `automation 10260000000005` — Bouclage AUTO : extinction → OFF  
  Déclencheur : front descendant de `binary_sensor.bouclage_autorise`  
  Déclencheur secondaire : `input_boolean.systeme_stable → on` (re-synchronisation post-boot, sous condition `bouclage_autorise == off`)  
  Déclencheurs de réévaluation au rétablissement de la communication Zigbee2MQTT : RBC-1 et RBC-2, **sous condition supplémentaire qu'aucun cycle manuel ne soit en cours** (§ Rétablissement, C60)

- `script.bouclage_ecs_5_minutes` → ON + flag
  **Règle : indépendant de `input_boolean.bouclage_auto_active`. Un cycle manuel reste déclenchable même lorsque le sous-système AUTO est désarmé.**

- `automation 10260000000002` — Extinction bouclage manuel → flag OFF inconditionnel + switch OFF si `bouclage_autorise == off`  
  Déclencheur : fin de `timer.bouclage_ecs_5_minutes`

---

### Domaine ECS — automations du domaine **non écrivaines de l'actionneur**

Listées ici pour la traçabilité (rattachement ID ↔ rôle). Elles n'écrivent **jamais** `switch.prise_bouclage` :

- `automation 10260000000006` — Notification état réel : crée/efface la notification persistante selon l'état du switch.  
  Statut : **PROJECTION UI / OBSERVABILITÉ** — n'écrit jamais l'actionneur.

- `automation 10260000000007` — Purge flag manuel au démarrage : `systeme_stable → on` + timer idle + flag `on` → flag `off`.  
  Statut : **PURGE D'ÉTAT LOGIQUE (flag)** — ne touche jamais `switch.prise_bouclage`, conformément au § Flag.

- Vérification de convergence N3 (RBC-3, § Rétablissement ; identifiant attribué au lot 3 de C60).  
  Statut : **OBSERVABILITÉ** — compare, journalise et notifie ; n'écrit jamais l'actionneur.

> **Note de réconciliation post-boot.** Les automations AUTO (`…0004` / `…0005`) re-synchronisent l'actionneur sur `bouclage_autorise` au démarrage via le déclencheur `input_boolean.systeme_stable → on`. Ce mécanisme matérialise le maintien conditionnel après redémarrage ; il est distinct de la purge du flag (`…0007`), qui ne touche pas l'actionneur.

---

### UI directe

- Toggle brut dans `prises.yaml`

Statut :
- **COMMANDE UTILISATEUR NON GOUVERNÉE**

Règle :
- ECS ne corrige jamais une action UI directe.

---

## 🔒 RÈGLE INTER-DOMAINES

Principe normatif :

- UI est souveraine sur l'actionneur,
- ECS **ne corrige jamais** un état imposé par UI.

Conséquences :

- aucune lutte d'autorité,
- aucune oscillation corrective,
- aucune reprise de main automatique.

**Points de resynchronisation (exception bornée).** Le maintien conditionnel AUTO réaligne l'actionneur sur `binary_sensor.bouclage_autorise` en des points limitativement énumérés : le démarrage (`systeme_stable → on`, existant) et le rétablissement de la communication Zigbee2MQTT (RBC-1, avec son rattrapage RBC-2, § Rétablissement). En ces seuls points, un état imposé par l'UI peut être réaligné, comme il l'est déjà au démarrage. Hors de ces points, la règle ci-dessus est inchangée : ECS ne corrige jamais un état imposé par l'UI.

---

### Lecture passive du domaine Visite

ECS consomme `input_boolean.presence_visiteur` **en lecture seule** comme contribution à `binary_sensor.bouclage_autorise`.

Cette lecture :

- ne constitue pas une dépendance de pilotage — Visite n'écrit ni ne déclenche rien dans ECS,
- est cohérente avec le contrat Visite (I8) qui autorise explicitement l'exposition passive de `presence_visiteur` comme vérité d'occupation opposable consommable par d'autres domaines,
- ne crée aucune coupling d'écriture : la maintenance des deux contrats reste indépendante.

ECS ne doit jamais être utilisé pour inférer, corriger ou rétroagir sur l'état du domaine Visite.

---

## 🔄 MACHINE D'ÉTAT OFFICIELLE

États reconnus :

- **IDLE**
  Aucun bouclage actif. Sous-système AUTO désarmé, ballon froid, ou maison non occupée.

- **BOUCLAGE_AUTO**
  `binary_sensor.bouclage_autorise == on` (sous-système armé, ballon disponible, maison occupée).

- **CYCLE_MANUEL_5_MIN**
  Cycle explicitement déclenché et automatiquement borné à 5 minutes. Flag manuel actif. Ne constitue pas un état de maintien. Indépendant de `bouclage_auto_active`.

- **SUPERPOSITION**
  Cycle manuel déclenché pendant BOUCLAGE_AUTO.

---

### Transitions autorisées

| # | De | Vers | Condition |
|---|---|---|---|
| 1 | IDLE | BOUCLAGE_AUTO | `bouclage_autorise` devient `on` |
| 2 | IDLE | CYCLE_MANUEL_5_MIN | déclenchement `script.bouclage_ecs_5_minutes` |
| 3 | BOUCLAGE_AUTO | IDLE | `bouclage_autorise` devient `off` (cause indifférente : désarmement AUTO, refroidissement ballon, ou départ occupation) |
| 4 | CYCLE_MANUEL_5_MIN | IDLE | fin timer ET `bouclage_autorise == off` |
| 5 | CYCLE_MANUEL_5_MIN | SUPERPOSITION | `bouclage_autorise` devient `on` pendant cycle |
| 6 | SUPERPOSITION | BOUCLAGE_AUTO | fin timer (AUTO continue) |
| 7 | BOUCLAGE_AUTO | SUPERPOSITION | déclenchement `script.bouclage_ecs_5_minutes` pendant AUTO |

Note sur la transition 3 :

> Le désarmement du sous-système AUTO (`bouclage_auto_active : on → off`) provoque un front descendant de `bouclage_autorise`. L'automation 10260000000005 réagit à ce front et coupe `switch.prise_bouclage`. Comportement attendu et symétrique : armer AUTO autorise le maintien, le désarmer le retire.

---

## 🔒 ARBITRAGE AUTO / CYCLE MANUEL

Règle fondamentale :

> **Le cycle manuel est une impulsion indépendante, bornée par timer. Il ne constitue pas un mode.**

Implémentation normative :

- Le cycle manuel :
  - est une impulsion de 5 minutes,
  - ne constitue pas un état de maintien,
  - ne prolonge jamais AUTO,
  - ne bloque jamais AUTO,
  - ne peut jamais interrompre AUTO,
  - **est indépendant de `input_boolean.bouclage_auto_active`** : il reste déclenchable et fonctionnel même lorsque le sous-système AUTO est désarmé.

- Fin de timer pendant SUPERPOSITION :
  - éteint le flag manuel,
  - laisse l'actionneur sous gouverne AUTO.

Justification de l'indépendance du cycle manuel :

> `bouclage_auto_active` gouverne le **mode AUTO** uniquement. Le cycle manuel est une commande utilisateur ponctuelle, déjà bornée par timer 5 min, sans risque énergétique. La soumettre au kill-switch reviendrait à désactiver l'ensemble du sous-système Bouclage, ce qui n'est pas l'intention de l'interrupteur.

---

## 🔌 RÉTABLISSEMENT DE LA COMMUNICATION ZIGBEE2MQTT (C60)

**Origine.** Les 2026-11-24→26 et 2026-12-02→03, Zigbee2MQTT a cessé de recevoir les commandes de HA sans qu'aucun signal ne le révèle. Le bouclage AUTO agit sur front de `bouclage_autorise` : la commande émise pendant la perte était perdue, et la décision n'était plus jamais rejouée avant un nouveau front ou un redémarrage. Le contrat de résilience ([`resilience_integrations.md`](resilience_integrations.md) §7.1, R-Z2M-1 à R-Z2M-10) définit l'**état N2** (communication effective avec le pont : `verifiee`, `perdue`, `indeterminee`), et laisse au domaine son classement et sa vérification de N3 (R-Z2M-9).

**Implémentation : lot 3 du chantier [C60](../audits/04_chantiers/transverses/c60_commandabilite_zigbee2mqtt.md).** Jusque-là, le runtime ne porte ni RBC-1, ni RBC-2, ni RBC-3.

### Classement (R-Z2M-9)

| Objet | Classe | Au rétablissement de N2 |
|---|---|---|
| Bouclage AUTO (`binary_sensor.bouclage_autorise`) | **Maintien conditionnel** | Réévalué par `10260000000004` et `10260000000005` |
| Cycle manuel 5 min (`script.bouclage_ecs_5_minutes`) | **Impulsion bornée** | **Jamais rejoué** ; jamais interrompu par la réévaluation |
| Toggle UI brut | **Commande utilisateur directe** | **Jamais rejoué** |

### Réévaluation

> **RBC-1 — déclencheur de rétablissement.** La transition de l'état N2 **vers `verifiee`, depuis toute autre valeur**, est un déclencheur secondaire de `10260000000004` et de `10260000000005`, sur le patron exact de `systeme_stable → on`.

> **RBC-2 — rattrapage après rechargement.** L'événement `automation_reloaded` est un déclencheur secondaire des deux mêmes automatisations, **sous condition que l'état N2 soit `verifiee` et qu'il le soit devenu depuis moins de 2 minutes**. Un rechargement détruit et recrée les déclencheurs : une transition N2 survenue dans cette fenêtre n'a pas d'auditeur. La borne de 2 minutes est un **compromis borné entre convergence et souveraineté de l'UI**, et **non une garantie de rattrapage exhaustif** (R-Z2M-9) : elle couvre le cas d'un rechargement concomitant du rétablissement, et un rechargement ordinaire, loin de tout rétablissement, ne réaligne pas l'actionneur. Une transition manquée par un rechargement survenu plus de 2 minutes après le passage à `verifiee` n'est rattrapée qu'au point de resynchronisation suivant : prochain front de `bouclage_autorise`, prochain démarrage ou prochaine transition de N2.

Règles communes :

- la décision reste **exclusivement** `binary_sensor.bouclage_autorise` : aucune règle métier n'est ajoutée ni dupliquée ;
- les conditions existantes s'appliquent : `10260000000004` sous `bouclage_autorise == on`, `10260000000005` sous `bouclage_autorise == off` ;
- **idempotence** : l'actionneur n'est commandé que si son état diffère de la décision. Plusieurs réveils pour une même situation (RBC-1, RBC-2, `systeme_stable`) produisent au plus une commande effective ;
- `10260000000004` ne teste jamais le flag de cycle manuel (invariant inchangé) ;
- **sur RBC-1 et RBC-2, `10260000000005` ne coupe pas l'actionneur pendant un cycle manuel** : un cycle manuel ne s'achève qu'à la fin de son timer (machine d'état, transition 4). La garde porte sur `timer.bouclage_ecs_5_minutes` **et** sur `input_boolean.bouclage_ecs_5_minutes_en_cours`, et elle est évaluée **au moment de la commande**, dans la même condition que l'état de la prise, et non au déclenchement (voir *Concurrence avec le cycle manuel*) ;
- le déclencheur `systeme_stable → on` existant est la **resynchronisation post-démarrage préexistante** admise sans condition sur N2 par R-Z2M-9 (contrat de résilience v3.7). La réconciliation post-démarrage sous N2 vérifiée est portée par la transition `indeterminee → verifiee`, qui est un cas de RBC-1 ;
- la chaîne de remédiation **n'écrit jamais** `switch.prise_bouclage` ; l'événement de clôture d'épisode n'est **pas** un déclencheur du domaine (R-Z2M-9) ;
- chaque réévaluation provoquée par RBC-1 ou RBC-2 fait l'objet d'une ligne de journal (`logbook.log`), qui indique si une commande a été émise ;
- les comportements nominaux sont **inchangés** : front de `bouclage_autorise`, `systeme_stable`, cycle manuel et fin de cycle gardent leurs déclencheurs, leurs conditions et leurs actions. La garde du cycle manuel ne s'applique qu'aux déclencheurs RBC-1 et RBC-2.

**Concurrence avec le cycle manuel.** `script.bouclage_ecs_5_minutes` démarre le timer, puis lève le flag, puis allume la prise. Une prise allumée par le cycle manuel implique donc un timer déjà actif. Avec une garde évaluée au moment de la commande, sur la prise, le timer et le flag ensemble :

| Ordre d'exécution | Résultat |
|---|---|
| Cycle manuel lancé avant la réévaluation | Timer actif, garde fermée : aucune coupure |
| Réévaluation achevée avant le lancement du cycle | Coupure, puis allumage par le cycle : le cycle s'exécute |
| Réévaluation constatant une prise `off` | Aucune commande, quel que soit le cycle |
| Garde évaluée avant `timer.start`, coupure publiée après l'allumage du cycle | Seul entrelacement non couvert, de l'ordre de la milliseconde. Il n'est pas silencieux : RBC-3 attend `on` (cycle en cours) et constate la prise `off`, d'où journal et notification persistante |

`10260000000004` n'a pas de conflit avec le cycle manuel : tous deux veulent la prise `on`. La fin de cycle (`10260000000002`) ne coupe que sous `bouclage_autorise == off`, condition sous laquelle `10260000000004` n'agit pas.

### Vérification de convergence N3

> **RBC-3 — vérification, sans nouvelle tentative.** Après une réévaluation provoquée par RBC-1 ou RBC-2, le domaine attend **60 s**, puis compare l'état rapporté par `switch.prise_bouclage` à la **décision courante relue à cet instant**, jamais à celle qui a motivé la commande :
>
> - état attendu `on` si `bouclage_autorise == on` ou si un cycle manuel est en cours (`input_boolean.bouclage_ecs_5_minutes_en_cours == on`) ; `off` sinon ;
> - **conforme, après une commande émise par la réévaluation** : la convergence de l'état rapporté vers l'état commandé établit la commandabilité de la prise **pour cette commande** (N3). Ligne de journal ;
> - **conforme, sans commande émise** (la prise était déjà dans l'état attendu) : la conformité est constatée, mais elle **ne démontre pas** la commandabilité de la prise (R-Z2M-1, R-Z2M-9). Ligne de journal qui le dit ;
> - **non conforme**, y compris une prise `unavailable` ou `unknown` : une ligne de journal et une **notification persistante** dédiée, sans notification téléphonique, **sans nouvelle tentative automatique**. La notification est effacée dès que l'état rapporté rejoint la décision courante ;
> - si l'état N2 n'est plus `verifiee` au moment de la vérification, celle-ci est journalisée comme **non concluante**, sans notification : l'épisode relève alors de la chaîne de remédiation.
>
> La vérification **n'écrit jamais** l'actionneur. Un cycle manuel dont la commande a été perdue pendant la panne apparaît comme une non-convergence : c'est un constat, il n'est pas rejoué.

Une réponse au `health_check` établit N2, jamais N3 (R-Z2M-1). RBC-3 n'établit N3 que si la réévaluation a émis une commande et que l'état rapporté a convergé. Même alors, elle porte sur l'**état rapporté par la prise** (relais), pas sur la circulation effective de l'eau, qu'aucune mesure ne constate (la mesure de puissance de la prise actuelle n'est pas fiable).

**Limite connue — rechargement des automatisations pendant l'attente de 60 s.** Un rechargement des automatisations interrompt toute exécution en cours : une vérification RBC-3 en attente n'aboutit pas, et n'écrit ni journal ni notification. Ses conséquences, établies au lot 3a de C60 :

| Situation | Effet |
|---|---|
| Rechargement survenu **moins de 2 min** après le passage de N2 à `verifiee` | RBC-2 réévalue `…0004` / `…0005`, ce qui relance une vérification complète. Une non-conformité persistante reste constatée et signalée. Une vérification issue de RBC-1 est toujours dans ce cas, son attente s'achevant au plus 60 s après la transition, à quelques secondes près |
| Même cas, la réévaluation initiale avait **émis une commande** déjà suivie d'effet | La réévaluation relancée trouve la prise conforme et n'émet rien : la vérification conclut à une **conformité sans commande**. La preuve N3 de la première commande est perdue. La dégradation va dans le sens prudent : elle sous-affirme, elle ne présente jamais à tort une commande comme suivie d'effet |
| Même cas, la commande initiale **pas encore suivie d'effet** | La réévaluation relancée réémet la commande. C'est une nouvelle réévaluation de RBC-2, non une nouvelle tentative de la vérification |
| Rechargement survenu **plus de 2 min** après le passage à `verifiee`, pendant une vérification issue d'un premier rattrapage RBC-2 | **Vérification perdue, sans relance.** Une non-conformité n'est alors constatée qu'au point de resynchronisation suivant (front de `bouclage_autorise`, démarrage, transition de N2). Ce cas suppose deux rechargements des automatisations rapprochés pendant un rétablissement |
| Redémarrage de Home Assistant pendant l'attente | N2 est forcé à `indeterminee` (R-Z2M-3). La transition `indeterminee → verifiee` qui suit déclenche RBC-1, donc une nouvelle réévaluation et une nouvelle vérification |

Cette limite est **acceptée** dans l'état du contrat. Elle découle du choix d'une vérification portée par une exécution en attente. Le lot 3c de C60 peut la supprimer en portant la vérification attendue (échéance, commande émise ou non) dans un état persistant, relu à l'échéance. Ce choix relève de sa conception et sera soumis à l'opérateur avec elle.

---

## 🧠 ORCHESTRATION CLIENT

### Script client officiel

- `script.lancer_vaisselle_et_bouclage`

Statut :
- **ORCHESTRATEUR SÉQUENTIEL**

Rôle :
- lancer cycle ECS vaisselle,
- attendre fin moteur,
- déclencher un bouclage manuel standard.

Interdits :
- ne pilote aucun actionneur,
- ne modifie aucun état,
- ne décide aucune autorisation.

> **Client ECS — désinfection au retour.** `script.bouclage_ecs_5_minutes` peut aussi être appelé
> **une fois** par l'automation de finalisation `10250000000033` **sur le verdict `reussite`** de la
> désinfection de retour (circulation sanitaire de remise en service). Cet appel **réutilise
> intégralement** la primitive existante : **aucun nouvel écrivain** de `switch.prise_bouclage`, aucune
> nouvelle durée, aucune machine d'état, aucune vérité de bouclage propre à ECS. L'exécution reste
> rapportée par `input_boolean.bouclage_ecs_5_minutes_en_cours` ; la décision « circuler après
> réussite » est portée souverainement par ECS (`contrats/ecs/05` §3.3).

---

## 🔒 INVARIANTS STRUCTURANTS

- aucun bouclage AUTO si `bouclage_auto_active == off`,
- aucun bouclage AUTO si `ecs_disponible == off`,
- aucun bouclage AUTO si l'occupation maison stricte est `off`, c'est-à-dire si `presence_famille_securite == off` ET `input_boolean.presence_visiteur == off`,
- bouclage AUTO autorisé uniquement si l'occupation maison stricte est `on`, c'est-à-dire si `presence_famille_securite == on` OU `input_boolean.presence_visiteur == on`,
- `bouclage_auto_active == off` force `bouclage_autorise == off` indépendamment des autres composantes (court-circuit logique),
- le cycle manuel reste fonctionnel indépendamment de `bouclage_auto_active`,
- aucune prolongation artificielle du bouclage,
- aucune logique basée sur l'heure ou le jour,
- aucune heuristique comportementale ou prédictive,
- aucun helper ne pilote un actionneur,
- aucun script ne décide,
- aucun moteur ECS ne corrige un domaine externe,
- `input_boolean.bouclage_ecs_5_minutes_en_cours` ne peut jamais survivre à un timer idle,
- l'automation AUTO de démarrage ne teste jamais le flag de cycle manuel,
- le rétablissement de la communication Zigbee2MQTT réévalue le seul maintien conditionnel AUTO ; le cycle manuel et les commandes UI ne sont jamais rejoués (RBC-1, RBC-2),
- la réévaluation au rétablissement n'interrompt jamais un cycle manuel en cours,
- la vérification de convergence N3 n'écrit jamais l'actionneur et ne déclenche aucune nouvelle tentative ; une conformité sans commande émise n'est jamais présentée comme une preuve de commandabilité (RBC-3).

`binary_sensor.bouclage_autorise` ne pilote jamais directement l'actionneur.
Les écrivains habilités sur `switch.prise_bouclage` sont exclusivement :
- les automations du domaine bouclage (`11_automations/bouclage/`),
- `script.bouclage_ecs_5_minutes` (point d'entrée unique du cycle manuel).
Aucun autre script, helper ou binary_sensor ne peut écrire sur `switch.prise_bouclage`.

Le bouclage ECS ne doit jamais être utilisé pour influencer ou maintenir la température du ballon.
Toute interaction thermique est considérée comme un effet secondaire non exploité.

La température du ballon constitue la **borne naturelle et suffisante** du bouclage AUTO.
Aucun timer n'est requis ni autorisé en mode AUTO.

---

## 🚫 INTERDITS FORMELS

Sont strictement interdits :

- toute plage horaire comme condition de bouclage AUTO,
- tout timer comme borne du mode AUTO,
- utiliser l'état matériel `switch.prise_bouclage` comme vérité logique,
- corriger un état imposé par UI,
- créer une logique de prolongation automatique,
- utiliser le reboot pour corriger arbitrairement l'état physique de `switch.prise_bouclage`,
- tester `input_boolean.bouclage_ecs_5_minutes_en_cours` dans l'automation de démarrage AUTO,
- laisser subsister un flag `on` après expiration ou idle du timer,
- réintroduire `binary_sensor.presence_famille_unifiee` comme composante de `bouclage_autorise` — sa sémantique de périmètre Confort (incluant l'approche) est inappropriée pour qualifier un usage ECS,
- soumettre le cycle manuel à `input_boolean.bouclage_auto_active` — l'interrupteur ne gouverne que le mode AUTO,
- utiliser `input_boolean.bouclage_auto_active` pour piloter directement `switch.prise_bouclage` — sa propagation passe exclusivement par `bouclage_autorise` et l'automation 10260000000005,
- piloter `switch.prise_bouclage` depuis tout script autre que `script.bouclage_ecs_5_minutes`,
- rejouer un cycle manuel ou une commande UI au rétablissement de la communication Zigbee2MQTT,
- fonder la réévaluation sur l'événement de clôture d'épisode de la chaîne de remédiation plutôt que sur l'état N2,
- retenter automatiquement une commande après une non-convergence N3,
- réaligner l'actionneur sur `automation_reloaded` hors de la fenêtre de 2 minutes qui suit le passage de N2 à `verifiee`.

---

## ❌ SUPPRESSIONS STRUCTURELLES

### Rupture v1 → v2 (rappel)

Sont supprimés :

- `input_boolean.bouclage_plage_active` — clé d'activation plage horaire, devenue sans objet
- toute automation de bouclage AUTO basée sur plage horaire

### Rupture v2 → v3

Est retirée de la composition de `bouclage_autorise` :

- `binary_sensor.presence_famille_unifiee` — périmètre Confort (incluant l'approche/quartier) inadapté à la qualification d'usage ECS. L'entité reste valide pour ses domaines consommateurs légitimes (chauffage, climatisation), mais n'est plus consommée par ECS.

Est ajouté à la composition de `bouclage_autorise` :

- `input_boolean.bouclage_auto_active` — entité préexistante, non contractualisée jusqu'ici. Reconnue comme objet structurant officiel et placée en première composante (court-circuit logique).

### Conservés intacts

- `timer.bouclage_ecs_5_minutes` — borne obligatoire du cycle manuel
- `switch.prise_bouclage` — actionneur physique
- `input_boolean.bouclage_ecs_5_minutes_en_cours` — flag d'état cycle manuel

### Migrations sémantiques (nom conservé, logique remplacée)

- `binary_sensor.bouclage_autorise` :
  - v1 (plage horaire + présence) → v2 (disponibilité thermique + présence unifiée) → v3 (kill-switch utilisateur + disponibilité thermique + occupation maison stricte foyer ∪ visiteur)

---

## 📌 OBSERVABILITÉ & DIAGNOSTIC

Sources officielles :

| Entité | Rôle |
|---|---|
| `input_boolean.bouclage_auto_active` | Interrupteur utilisateur du sous-système AUTO |
| `sensor.ecs_temperature_ballon_securisee` | Température ballon (source physique) |
| `binary_sensor.ecs_disponible` | Qualification thermique |
| `input_number.bouclage_ecs_seuil_on` | Borne d'activation thermique (configurable) |
| `input_number.bouclage_ecs_seuil_off` | Borne d'extinction thermique (configurable) |
| `binary_sensor.parametres_invalides_bouclage_ecs` | Garde d'intégrité des seuils (`seuil_on > seuil_off`) |
| `binary_sensor.presence_famille_securite` | Présence foyer — projection stricte (zone Maison – Sécurité) |
| `input_boolean.presence_visiteur` | Occupation visiteur planifié (consommé en lecture, contrat Visite) |
| `binary_sensor.bouclage_autorise` | Autorisation AUTO effective |
| `timer.bouclage_ecs_5_minutes` | Borne temporelle du cycle manuel |
| `input_boolean.bouclage_ecs_5_minutes_en_cours` | État cycle manuel actif |
| `switch.prise_bouclage` | État physique actionneur |
| État N2 Zigbee2MQTT (entité définie au lot 3 de C60, contrat de résilience §7.1) | Communication effective avec le pont : support de RBC-1 et RBC-2 |
| Notification persistante de non-convergence N3 (lot 3 de C60) | Constat RBC-3 : prise non conforme à la décision courante |

Toute divergence entre état logique et état physique est :

- volontaire,
- inter-domaine,
- non corrigée, hors des points de resynchronisation énumérés au § Règle inter-domaines.

Une divergence constatée par RBC-3 après un rétablissement est **signalée**, jamais corrigée automatiquement.

---

## 📋 CHANGELOG

### v2.4.1
- **Origine** : chantier C60, lot 3a, arbitrage de l'opérateur du 2026-12-03 : identifier et documenter le comportement de RBC-3 en cas de rechargement des automatisations pendant l'attente de 60 s.
- **§ Rétablissement — Vérification de convergence N3** : ajout de la *limite connue* (tableau des situations). Le rechargement interrompt la vérification en attente. Moins de 2 min après le passage de N2 à `verifiee`, RBC-2 relance une vérification complète, mais la qualification peut se dégrader : une conformité sans commande est conclue là où une commande avait convergé. Au-delà, pendant une vérification issue d'un premier rattrapage RBC-2, la vérification est perdue sans relance. Après un redémarrage, RBC-1 couvre le cas. Limite acceptée ; sa suppression éventuelle relève de la conception du lot 3c.
- Aucune règle modifiée, aucun changement de runtime.

### v2.4.0
- **Origine** : chantier C60, lot 2 (commandabilité Zigbee2MQTT). Deux incidents (2026-11-24→26, 2026-12-02→03) ont privé le foyer du bouclage du matin : la commande AUTO émise pendant la perte de communication avec le pont était perdue, sans rejeu.
- **§ Rétablissement de la communication Zigbee2MQTT** (nouveau) : classement R-Z2M-9 (AUTO = maintien conditionnel ; cycle manuel = impulsion bornée ; UI = commande directe) ; **RBC-1** (transition N2 → `verifiee` comme déclencheur secondaire de `…0004` / `…0005`) ; **RBC-2** (rattrapage sur `automation_reloaded`, borné à 2 min après le passage à `verifiee` : compromis borné, non garantie de rattrapage exhaustif) ; garde du cycle manuel évaluée au moment de la commande, analyse de concurrence ; **RBC-3** (vérification à 60 s contre la décision courante ; une conformité sans commande émise ne démontre pas la commandabilité ; journal et notification persistante, sans nouvelle tentative). Cohérence normative assurée avec le contrat de résilience v3.7 (R-Z2M-9).
- **§ Écrivains officiels** : `…0004` et `…0005` gagnent RBC-1 et RBC-2 ; `…0005` ne coupe pas pendant un cycle manuel sur ces déclencheurs ; ajout de la vérification RBC-3 parmi les automatisations non écrivaines.
- **§ Règle inter-domaines** : énumération limitative des points de resynchronisation (démarrage, existant ; rétablissement de N2) où un état imposé par l'UI peut être réaligné. Hors de ces points, règle inchangée.
- **§ Invariants, § Interdits, § Observabilité** : compléments correspondants.
- **Statut** : contrat en avance sur le runtime ; implémentation au lot 3 de C60. Aucun changement de runtime dans cette révision.

### v2.3.1
- **Réalignement documentaire sur le runtime (R — aucun changement de comportement).** Le runtime est la référence ; seul le contrat est corrigé.
- **§ Écrivains officiels** : correction des IDs d'automation faussement attribués —
  `…0001 → …0004` (AUTO démarrage), `…0002 → …0005` (AUTO extinction, front descendant), `…0003 → …0002` (extinction cycle manuel). Les renvois du corps (§ Interrupteur, note transition 3, § Interdits) sont réalignés sur `…0005`.
- **§ Écrivains officiels** : rattachement à leur ID des automations du domaine non écrivaines de l'actionneur — `…0006` (notification, projection UI) et `…0007` (purge flag au boot). Ajout d'une note de réconciliation post-boot.
- **§ Capteur de disponibilité thermique** : les seuils ne sont plus documentés comme constantes `45 / 40 °C` (valeurs erronées et mutables) mais comme **helpers configurables** `input_number.bouclage_ecs_seuil_on` / `…_seuil_off` ; valeurs courantes indicatives `45 / 39 °C` (hystérésis 6 °C). Invariant d'intégrité `seuil_on > seuil_off` explicité.
- **§ Observabilité & Diagnostic** : ajout des deux helpers de seuil et de `binary_sensor.parametres_invalides_bouclage_ecs`.
- **§ Écrivains / changelog** : correction du nom de script résiduel `script.bouclage_ecs_manuel → script.bouclage_ecs_5_minutes`.
- **Origine** : rapport `audits/01_rapports/bouclage/audit_bouclage_ecs.md` (BCL-01, BCL-02, BCL-04, BCL-05, BCL-08a). Hors périmètre de cette révision documentaire : durcissement du checker (BCL-10) et observabilité recorder (BCL-06/07).

### v2.3.0
- **§ En-tête** : bump version, ligne `Migration` étendue avec la rupture v2 → v3 (présence + contractualisation du kill-switch).
- **§ Périmètre couvert** : ajout de l'interrupteur utilisateur du sous-système AUTO comme objet de premier niveau.
- **§ Principe fondamental** : la doctrine est triplement conditionnée — activation utilisateur AUTO + disponibilité thermique + occupation maison stricte (foyer ou visiteur).
- **§ Objets structurants officiels** : ajout de `input_boolean.bouclage_auto_active` comme objet structurant officiel de premier niveau (rattrapage d'un objet préexistant non documenté). Sémantique, statut et portée explicités. Indépendance vis-à-vis du cycle manuel formalisée.
- **§ Capteur d'autorisation de bouclage AUTO** : redéfinition normative de `binary_sensor.bouclage_autorise`. Ajout de `bouclage_auto_active` comme première composante (court-circuit logique). Composante présence migrée de `binary_sensor.presence_famille_unifiee` vers `binary_sensor.presence_famille_securite OR input_boolean.presence_visiteur`. Bloc de justification étendu aux trois composantes.
- **§ Écrivains officiels** : ajout d'une note explicite sur l'indépendance de `script.bouclage_ecs_5_minutes` vis-à-vis de `bouclage_auto_active`.
- **§ Règle inter-domaines** : ajout d'une sous-section *Lecture passive du domaine Visite*, formalisant que ECS consomme `presence_visiteur` en lecture seule, sans coupling d'écriture, en cohérence avec l'amendement I8 du contrat Visite (v1.1.0).
- **§ Machine d'état** : libellé IDLE étendu (sous-système AUTO désarmé inclus). État CYCLE_MANUEL_5_MIN explicité comme indépendant de `bouclage_auto_active`. Note ajoutée sur la transition 3 décrivant le désarmement AUTO comme cause légitime du retour à IDLE.
- **§ Arbitrage AUTO / cycle manuel** : ajout explicite de l'indépendance du cycle manuel vis-à-vis du kill-switch, avec justification.
- **§ Invariants structurants** : ajout de trois invariants — court-circuit logique du kill-switch, désarmement AUTO comme cause d'extinction, indépendance du cycle manuel. Invariant de présence reformulé pour refléter la nouvelle composition (ET sur les deux négations).
- **§ Interdits formels** : ajout de trois interdits — réintroduction de `presence_famille_unifiee` dans `bouclage_autorise`, soumission du cycle manuel au kill-switch, pilotage direct de `switch.prise_bouclage` par le kill-switch.
- **§ Suppressions structurelles** : section restructurée. `presence_famille_unifiee` retirée de la composition de `bouclage_autorise` (l'entité reste valide pour ses autres consommateurs). `input_boolean.bouclage_auto_active` ajouté comme nouvelle composante contractualisée.
- **§ Observabilité & Diagnostic** : table mise à jour — `bouclage_auto_active` ajouté en tête, `presence_famille_unifiee` retiré, `presence_famille_securite` et `presence_visiteur` ajoutés.
- **Motivation principale (présence)** : la présence Confort (`presence_famille_unifiee`) inclut la projection « Approche – Sécurité » (quartier proche), inadaptée à la qualification d'un usage ECS. Par ailleurs, elle ignore le mode Visiteur, ce qui empêchait le bouclage AUTO lorsqu'une femme de ménage ou un hôte planifié occupait seul la maison. La composition retenue (`presence_famille_securite OR presence_visiteur`) corrige les deux défauts simultanément, sans création d'entité intermédiaire.
- **Motivation secondaire (kill-switch)** : `input_boolean.bouclage_auto_active` existait déjà dans l'implémentation comme interrupteur utilisateur du sous-système AUTO, mais n'était documenté dans aucun contrat. Ce rattrapage normatif clôt la dette : l'entité est désormais reconnue comme objet structurant officiel, sa sémantique et sa portée sont fixées, et son indépendance vis-à-vis du cycle manuel est explicite.

### v2.2.1
- **§ Périmètre / Objet** : retrait de la référence Alarme / Visite.
- **§ Écrivains officiels** : suppression du bloc domaine ALARME / VISITE (`activation.yaml`, `securite_reboot.yaml`, `desactivation.yaml`) — domaine désormais hors périmètre.
- **§ Règle inter-domaines** : retrait de la souveraineté ALARME ; seule UI reste domaine externe reconnu.
- **§ Interdits formels** : remplacement de *"correction automatique post-reboot"* et *"corriger un état imposé par ALARME ou UI"* par formulations précises — le reset du flag au boot est **légitime** (purge d'état logique, sans toucher l'actionneur) ; seule la correction arbitraire de `switch.prise_bouclage` au reboot est interdite.
- **§ Flag — garanties** : clarification explicite que la purge reboot-safe ne concerne que le flag, jamais l'actionneur.

### v2.2.0
- **§ Flag d'état cycle manuel** : ajout invariant de non-survie + garanties obligatoires d'implémentation (timer.finished → flag off inconditionnel, reboot-safe reset, watchdog optionnel).
- **§ Écrivains officiels** : `automation 10260000000004` — ajout de la règle explicite interdisant tout test du flag dans AUTO démarrage.
- **§ Écrivains officiels** : `automation 10260000000002` — clarification : flag off **inconditionnel** à l'expiration, switch off conditionnel à `bouclage_autorise`.
- **§ Invariants structurants** : ajout des deux invariants manquants (non-survie du flag, absence de garde AUTO sur flag manuel).
- **§ Interdits formels** : ajout de deux interdits explicites (garde flag dans AUTO, flag orphelin post-timer).
- **Motivation** : bug production — flag `bouclage_ecs_5_minutes_en_cours` resté `on` après expiration timer → paralysie du mode AUTO.

### v2.1.2
- Version précédente (actif).

# ==========================================================
