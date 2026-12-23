# ARSENAL — CONTRAT : Référentiel BSSID Maison

## 1. Rôle

Ce contrat définit le référentiel canonique des BSSID Wi-Fi de la maison, utilisé pour :

- qualifier la présence Wi-Fi locale
- fiabiliser les décisions de sécurité
- éviter toute dépendance à des SSID (non fiables)

---

## 2. Nature du référentiel

Le référentiel BSSID est :

- **dynamique** → enrichi automatiquement
- **persistant** → conservé entre redémarrages
- **déterministe** → sans ambiguïté de format, sérialisation triée stable
- **non ordonné** → ensemble logique (set) — l'ordre n'a pas de sens métier

---

## 3. Support de stockage

**Support actuel (imposé)**

```
input_text.bssid_maison
```

**Contraintes structurelles**

- longueur maximale effective : **255 caractères** (limite HA, non contournable)
- stockage sous forme de chaîne plate
- séparation par virgule

---

## 4. Format canonique d'un BSSID

Un BSSID est stocké sous la forme :

```
xxxxxxxxxxxx
```

| Propriété | Valeur |
|-----------|--------|
| longueur | 12 caractères |
| alphabet | `[0-9a-f]` |
| casse | minuscules uniquement |
| séparateurs | aucun (ni `:` ni `-`) |

**Exemple** (valeur fictive)

```
a1b2c3d4e5f6
```

---

## 5. Format du référentiel

```
bssid1, bssid2, bssid3
```

**Règles**

- séparateur : `,`
- espaces autorisés mais ignorés à la lecture
- unicité obligatoire
- ordre non significatif

---

## 6. Normalisation obligatoire

Toute donnée manipulée doit être normalisée avant usage.

**Transformation canonique**

```
| lower
| replace(':', '')
| replace('-', '')
| trim
```

**Champ d'application** : apprentissage, lecture, comparaison.

---

## 7. Principe de cohérence source ↔ personne

Ce principe est **fondateur** du mécanisme d'apprentissage. Il prévaut sur toute autre logique d'autorisation.

### 7.1 Énoncé

Un BSSID ne peut être intégré au référentiel **que si** la personne associée à la source qui l'observe est elle-même présente dans la zone `'Maison securite'` au moment de l'apprentissage.

### 7.2 Couplage canonique source / personne

| Source d'observation | Personne associée |
|----------------------|-------------------|
| `sensor.telephone_parent_1_bssid_dynamic` | `person.parent_1` |
| `sensor.telephone_parent_2_bssid_dynamic` | `person.parent_2` |

Ce couplage est **strict, unidirectionnel et non substituable**. Il constitue un invariant du contrat.

### 7.3 Règle d'exclusion absolue

Un BSSID observé par la source d'une personne A **ne peut jamais** être appris au seul motif qu'une personne B est présente dans `'Maison securite'`.

La présence d'un tiers — même adulte, même titulaire de la condition de garde — **ne légitime aucun apprentissage** sur une source qui ne lui est pas couplée.

### 7.4 Indépendance des sources

Chaque source est évaluée **indépendamment** des autres :

- une source dont la personne associée est absente est **inerte**
- une source dont la personne associée est présente est **éligible**
- l'éligibilité d'une source n'a aucun effet sur les autres sources
- la fusion des candidats issus de plusieurs sources éligibles est autorisée mais s'effectue source par source

### 7.5 Justification architecturale

La condition de présence globale précédente (« un adulte dans `'Maison securite'` ») était insuffisante : elle créait une asymétrie entre la **localisation autorisante** et la **localisation observante**. Un BSSID externe observé par le téléphone d'une personne en déplacement pouvait être validé par la simple présence d'une autre personne au domicile, polluant le référentiel.

Le principe de cohérence source ↔ personne supprime cette asymétrie en rendant l'autorisation d'apprentissage **locale à la source**.

---

## 8. Apprentissage

### 8.1 Conditions d'éligibilité par source

Pour chaque source `S` couplée à la personne `P` (cf. §7.2), la source est **éligible** si et seulement si :

- `P.state == 'Maison securite'`
- `S.state` est défini, non vide, distinct de `unknown` / `unavailable` / `None`
- la configuration du téléphone de `P` est **cohérente** : `binary_sensor.telephone_incoherent_parent_*`
  vaut **explicitement** `off` (§11.2) ; un diagnostic `on`, indisponible ou inconnu rend la source inerte

L'éligibilité est évaluée **indépendamment** pour chaque source, à chaque déclenchement de l'automation d'apprentissage.

### 8.2 Construction de l'ensemble candidat

L'ensemble des candidats à l'apprentissage est construit comme l'**union** des BSSID issus des seules sources éligibles, après normalisation (§6) et validation (§8.4).

Formellement :

```
candidats = ⋃ { normalize(S.state) | S éligible ∧ valide(S.state) }
```

Aucun BSSID issu d'une source non éligible ne peut figurer dans cet ensemble, indépendamment de la présence d'autres personnes.

### 8.3 Détection des nouveaux BSSID

`binary_sensor.wifi_nouveau_bssid` est `on` si et seulement si :

```
candidats \ référentiel ≠ ∅
```

c'est-à-dire s'il existe au moins un BSSID candidat (issu d'une source éligible) absent du référentiel actuel.

### 8.4 Validation des candidats

Avant intégration, chaque candidat doit :

- être converti en chaîne
- être normalisé (§6)
- avoir exactement 12 caractères
- ne contenir que des caractères `[0-9a-f]`

Tout candidat ne respectant pas ces conditions est **ignoré sans écriture**. Les valeurs `unknown`, `unavailable`, `None`, vide ou mal formées sont concernées.

### 8.5 Règles d'intégration

- seuls les BSSID normalisés et validés sont intégrés
- aucun doublon autorisé
- fusion via ensemble logique (set)
- la fusion respecte la sérialisation déterministe (§13)

### 8.6 Garde résiduelle (défense en profondeur)

L'automation d'apprentissage ré-évalue, **au moment de l'écriture**, la cohérence source ↔ personne pour chaque candidat retenu. Tout candidat dont la source est devenue non éligible entre la détection et l'écriture est **rejeté**.

Cette garde couvre les cas de transition (cf. §10) où l'état d'une personne change pendant la fenêtre de traitement.
Elle ré-évalue aussi la cohérence du téléphone (§8.1).

### 8.7 Fraîcheur et stabilité du candidat

Un BSSID observé par une source éligible n'est candidat que s'il satisfait **les deux** conditions :

- **fraîcheur** : le capteur BSSID Companion (lu par l'indirection `input_text.telephone_*_wifi_bssid`,
  comme en §11.1) a changé **strictement après** l'entrée de la personne couplée dans `'Maison securite'`
  (`last_changed` de `person.*`) ;
- **stabilité** : ce capteur n'a pas changé depuis **2 minutes**.

Un BSSID publié **avant** l'arrivée — valeur figée d'un téléphone muet, transition perdue (§11.1), réseau
quitté hors du domicile — n'est donc **jamais** appris. Un BSSID de passage (roaming, réseau voisin capté
quelques secondes) non plus.

> **Origine (C58 L7, incident de 2026-12).** Après un changement de téléphone, les helpers désignaient
> l'ancien appareil, muet, dont le capteur était figé sur un réseau extérieur. À chaque entrée de la
> personne dans la zone, ce BSSID figé a été appris : §7 était respecté, l'invariant §13 ne l'était pas.

**Conséquence assumée** : un téléphone connecté au Wi-Fi domestique **avant** d'entrer dans la zone de
40 m ne fait pas apprendre ce BSSID à l'arrivée. Une borne nouvelle est apprise au premier changement de
borne survenu à l'intérieur de la zone. Le référentiel étant stable (§9.1), ce délai est sans effet pratique.

---

## 9. Contraintes fortes

### 9.1 Limite de capacité

```
longueur totale <= 255 caractères
```

**Capacité opérationnelle maximale : 16 BSSID**

Calcul : 1 BSSID = 12 car. + 2 car. de séparateur `, ` = 14 car. par entrée.
`255 / 14 ≈ 18.2` — avec marge de sécurité et dernier élément sans séparateur : **16 BSSID maximum fiable**.

**Seuil d'alerte métier : 14 BSSID**

L'infrastructure Wi-Fi de la maison comprend environ 10 BSSID attendus (~5 bornes Deco × 2 BSSID par borne).
Tout dépassement du seuil de 14 BSSID est considéré comme **anormal** et doit déclencher un audit manuel.
Il ne s'agit pas d'un cas de saturation normale à gérer automatiquement.

### 9.2 Stratégie en cas de dépassement

| Condition | Action |
|-----------|--------|
| longueur projetée > 255 | ❌ aucune écriture dans `input_text` |
| | ⚠️ journalisation obligatoire (`warning`) |
| | ⛔ ajout rejeté pour cette tentative |
| count > 14 | 🔴 signal d'anomalie — audit manuel obligatoire |

**Aucune purge automatique.** Le référentiel ne doit pas atteindre ce seuil dans des conditions normales d'exploitation. Un dépassement révèle une pollution ou une dérive à investiguer, pas un cas à absorber silencieusement.

---

## 10. Cas limites

### 10.1 Latence d'état

Les états de `person.*` et des sources `sensor.*_bssid_dynamic` ne sont pas synchronisés instantanément. Une transition de zone peut précéder ou suivre la mise à jour du BSSID observé de plusieurs secondes.

**Règle** : l'éligibilité est évaluée sur l'**état courant** au moment du déclenchement. La garde résiduelle (§8.6) absorbe les transitions intervenant pendant le traitement. La latence ne peut plus faire apprendre un BSSID antérieur à l'arrivée : la règle de fraîcheur (§8.7) l'exclut.

### 10.2 Transition Wi-Fi

Lors d'un changement de borne Deco (roaming), la source publie successivement plusieurs BSSID en quelques secondes. Chaque transition déclenche une réévaluation indépendante de l'éligibilité et de la validation.

**Règle** : aucun lissage, aucune mémorisation inter-transition. Chaque BSSID observé est traité comme un événement indépendant.

### 10.3 Démarrage / redémarrage

Au boot, les entités `person.*` et `sensor.*_bssid_dynamic` peuvent transiter par `unknown` / `unavailable` avant de se stabiliser.

**Règles** :

- toute source en état non défini est **inerte** (cf. §8.1) → aucun apprentissage possible
- toute personne en état non défini est **non présente** au sens du contrat → la source couplée est inerte
- aucune écriture spéculative au démarrage
- au redémarrage, le capteur BSSID et la personne repartent avec le même `last_changed` : la fraîcheur
  stricte (§8.7) n'est pas satisfaite, aucun BSSID n'est appris sans nouvelle observation

### 10.4 Personne en transit

Une personne quittant ou rejoignant `'Maison securite'` produit, pendant la transition, des observations potentiellement incohérentes (BSSID maison perçu depuis l'extérieur immédiat, ou BSSID externe perçu depuis l'intérieur via réseau invité voisin).

**Règle** : la cohérence source ↔ personne ne lève pas ces ambiguïtés à elle seule. Elle garantit uniquement que la **personne couplée** est dans la zone autorisante. La validation §8.4 et l'invariant §13 (appartenance à l'infrastructure locale) restent les remparts contre la pollution résiduelle.

### 10.5 Sources désactivées ou supprimées

Si une source est physiquement supprimée (téléphone non remplacé, intégration déconnectée), son éligibilité est durablement à `false`. Aucun apprentissage n'a lieu via ce canal. Le couplage §7.2 doit être mis à jour explicitement par évolution de contrat.

---

## 11. Exploitation

Le référentiel est utilisé comme :

- source unique pour `binary_sensor.presence_wifi_maison`
- base de comparaison avec les BSSID observés

**Règle** : la comparaison doit se faire après normalisation des deux côtés.

> **Défaut constaté (2026-10-13, C58).** `binary_sensor.presence_wifi_maison` ne normalisait que le
> référentiel, pas la valeur observée. Le capteur Companion publie le format brut `aa:bb:cc:dd:ee:ff`,
> le référentiel est canonique (12 hex, §4) : la comparaison était **toujours fausse**. La branche Wi-Fi
> de la présence sécurité a été **inerte depuis le 2026-03-31** (passage du référentiel au format
> canonique) jusqu'au correctif. `binary_sensor.wifi_nouveau_bssid`, qui normalisait les deux côtés,
> n'était pas affecté. Contrôle : `check_bssid_contracts.py` T16.

### 11.1 Fraîcheur de la présence Wi-Fi

Le capteur BSSID Companion n'est publié qu'à un **changement d'état réseau** (et lors des mises à jour
périodiques, seulement si sa valeur a changé). Si une transition n'atteint pas Home Assistant
(application arrêtée, envoi perdu), la dernière valeur **reste figée sans expiration**. Un BSSID figé ne
doit pas établir indéfiniment une présence fictive.

**Règle** : pour chaque téléphone, le Wi-Fi ne compte plus pour `binary_sensor.presence_wifi_maison`
si le `device_tracker` **du même téléphone** (helper `input_text.telephone_*_tracker`) est à `not_home`
**et** que l'une de ces conditions est vraie :

- ce passage à `not_home` (`last_changed`) est **plus récent** que le dernier changement du capteur
  BSSID (`last_changed`) ;
- le GPS continue de rapporter des positions hors domicile (`last_updated`) **plus de 10 min** après le
  dernier changement du BSSID. Cette clause couvre le **redémarrage** de Home Assistant, qui remet les
  deux `last_changed` au même instant, alors qu'un téléphone resté `not_home` ne change plus d'état.

Autrement dit, **la source la plus récente l'emporte** :

| Situation | Wi-Fi compte ? | Motif |
|---|---|---|
| BSSID maison, GPS au domicile (`home`, `Approche securite`, `Maison securite`) | oui | cohérent |
| BSSID maison, GPS `not_home` **avant** la connexion Wi-Fi | oui | arrivée : le Wi-Fi est la donnée la plus fraîche |
| BSSID maison, GPS `not_home` **après** le dernier changement du BSSID | **non** | BSSID périmé, téléphone localisé hors du domicile |
| BSSID maison, GPS `unknown` / `unavailable` / absent | oui | un GPS muet ne retire jamais le Wi-Fi |
| Horodatages égaux (redémarrage, états restaurés) | oui, puis **non** si le GPS rapporte encore `not_home` au-delà de 10 min | contradiction établie par la durée |
| Arrivée : une position `not_home` livrée en retard, moins de 10 min après la connexion Wi-Fi | oui | retard de livraison GPS, état inchangé |

**Comparaison sur le capteur Companion lui-même**, via l'indirection `input_text.telephone_*_wifi_bssid`,
et non sur `sensor.telephone_*_bssid_dynamic` : le `last_changed` d'un capteur template est remis à zéro
par chaque rechargement des templates, ce qui ferait paraître frais un BSSID périmé.

**Seul `not_home` contredit le Wi-Fi.** Les états `home`, `Approche securite` et `Maison securite` ne le
retirent jamais : au domicile, la position GPS dérive régulièrement au-delà des 40 m de
`zone.maison_securite`, et retirer le Wi-Fi sur cette dérive créerait de fausses absences, donc des
armements avec occupants. Conséquence : un BSSID figé n'est pas contredit tant que le téléphone reste dans
le rayon de `zone.home`. En pratique, cette fenêtre est bornée quand l'application fonctionne : un envoi
de capteur échoué est renvoyé au passage périodique suivant (environ 15 min), ce qui corrige le BSSID.

**Limite assumée** : si le téléphone cesse **toute** transmission (éteint, application arrêtée), le GPS
est figé lui aussi. Aucune source ne contredit alors le Wi-Fi, et la présence reste établie jusqu'à la
reprise des transmissions. Aucune expiration temporelle n'est appliquée : un téléphone immobile au
domicile ne publie pas de battement régulier, et une expiration ferait tomber la présence d'occupants
endormis. Contrôle : `check_bssid_contracts.py` T17 ; comportement : `tools/arsenal_ci/tests/test_presence_wifi_maison.py`.

### 11.2 Cohérence de la source

Pour chaque téléphone, le Wi-Fi ne compte pas pour `binary_sensor.presence_wifi_maison` tant que
`binary_sensor.telephone_incoherent_parent_*` vaut `on`. Ce diagnostic (couche téléphones,
[`architecture/notifications_mobiles.md`](../architecture/notifications_mobiles.md)) vaut `on` si :

- le capteur BSSID ou le tracker désigné par les helpers n'existe pas au registre ;
- ils n'appartiennent pas au **même appareil** ;
- le tracker désigné ne figure pas parmi les trackers de `person.*` ;
- la personne publie une source de position qui n'est pas ce tracker.

Seul `on` coupe : un diagnostic indisponible (démarrage, rechargement) ne retire pas le Wi-Fi, pour ne pas
créer de fausse absence. L'apprentissage, lui, exige `off` (§8.1). Le GPS reste la source de présence de la
personne pendant l'incohérence. L'état est restitué par une notification persistante (automatisation
`10120000000035`).

> **Origine (C58 L7).** Le BSSID figé de l'ancien téléphone, appris (§8.7), maintenait la présence Wi-Fi
> partout ; la règle §11.1 ne le contredisait pas, car l'ancien tracker était figé lui aussi. La coupure
> par cohérence ferme ce cas sans dépendre d'aucun horodatage.

`binary_sensor.presence_wifi_maison` est le **seul point d'accès décisionnel** au référentiel pour la qualification de présence.

La lecture directe de `input_text.bssid_maison` n'est autorisée que pour :

- le mécanisme d'apprentissage du référentiel
- les capteurs ou scripts explicitement dédiés à sa normalisation, validation ou diagnostic

Toute autre lecture directe constitue une violation de ce contrat.

---

## 12. Interdictions

- ❌ stocker des BSSID avec `:` ou `-`
- ❌ dépendre du format brut des intégrations
- ❌ écrire sans contrôle de capacité
- ❌ utiliser plusieurs helpers pour un même référentiel
- ❌ lire `input_text.bssid_maison` hors des contextes autorisés par §11
- ❌ apprendre un BSSID issu d'une source dont la personne couplée n'est pas dans `'Maison securite'`
- ❌ utiliser la présence d'une personne pour autoriser l'apprentissage sur la source d'une autre personne
- ❌ fusionner les candidats avant filtrage par éligibilité de source
- ❌ apprendre un BSSID antérieur à l'entrée de la personne dans `'Maison securite'`, ou instable (§8.7)
- ❌ apprendre ou compter le Wi-Fi d'un téléphone dont la configuration est incohérente (§8.1, §11.2)

---

## 13. Invariants

- unicité des BSSID dans le référentiel
- format canonique respecté à l'écriture
- référentiel directement exploitable après simple découpage par virgule et normalisation élémentaire
- sérialisation déterministe : lors de toute écriture, les BSSID sont triés selon un ordre stable explicite (tri lexicographique)
- aucune dépendance à l'ordre pour les décisions métier
- tous les BSSID du référentiel appartiennent à l'infrastructure Wi-Fi locale contrôlée (bornes Deco de la maison, y compris les BSSID explicitement admis de cette infrastructure) ; tout BSSID d'origine extérieure ou non autorisée constitue une pollution
- **cohérence source ↔ personne** : tout BSSID intégré au référentiel a été observé par une source dont la personne couplée était dans `'Maison securite'` au moment de l'apprentissage
- **étanchéité inter-sources** : aucune source ne peut tirer parti de l'éligibilité d'une autre source
- **fraîcheur d'apprentissage** : tout BSSID intégré a été publié après l'entrée de la personne dans la zone et y est resté stable 2 minutes (§8.7)
- **cohérence de la source** : le capteur BSSID lu pour une personne appartient à l'appareil qui la localise (§11.2)

---

## 14. Limites connues

- capacité opérationnelle fiable : 16 BSSID maximum (seuil d'alerte métier : 14)
- limite de 255 caractères imposée par HA, non contournable via `max`
- dépendance au support `input_text`
- absence de TTL / purge automatique
- présence Wi-Fi d'un téléphone qui a cessé toute transmission : non expirée (§11.1, limite assumée)
- couplage source ↔ personne défini en dur dans le contrat ; toute évolution du parc téléphonique requiert une révision contractuelle
- la cohérence source ↔ personne ne couvre pas les pollutions par BSSID externe perçu depuis le domicile (cf. §10.4) ; ce vecteur reste couvert par la validation §8.4 et l'invariant d'appartenance §13
- le diagnostic de cohérence (§11.2) ne vérifie pas le service de notification (non lisible depuis un template)
- une personne suivie par plusieurs appareils actifs (tablette) peut publier pour source un autre appareil que son téléphone : le diagnostic le signale comme incohérence (§11.2)

---

## 15. Évolution future (hors périmètre)

- migration vers attribut de sensor
- stockage persistant externe
- gestion de vieillissement / purge
- élargissement du couplage à d'autres sources (tablettes, ordinateurs portables)

---

## 16. Structure d'attributs recommandée pour `binary_sensor.wifi_nouveau_bssid`

Le sensor expose, en plus de son état booléen, les attributs suivants. Cette structure est **normative** et constitue l'interface de diagnostic et d'apprentissage.

| Attribut | Type | Description |
|----------|------|-------------|
| `candidats` | `string` | Union CSV des BSSID candidats nouveaux, normalisés et validés, issus des seules sources éligibles. Tri lexicographique. Chaîne vide si aucun candidat. |
| `candidats_parent_1` | `string` | CSV des BSSID candidats issus de `sensor.telephone_parent_1_bssid_dynamic`, uniquement si `person.parent_1` est dans `'Maison securite'`. Chaîne vide sinon. |
| `candidats_parent_2` | `string` | CSV des BSSID candidats issus de `sensor.telephone_parent_2_bssid_dynamic`, uniquement si `person.parent_2` est dans `'Maison securite'`. Chaîne vide sinon. |
| `sources_eligibles` | `string` | CSV des sources actuellement éligibles (personne dans `'Maison securite'` **et** téléphone cohérent, §8.1) : `parent_1`, `parent_2`. |
| `sources_inertes` | `string` | CSV des sources actuellement inertes : `parent_1`, `parent_2`. |

**Règles** :

- les attributs sont recalculés à chaque évaluation du sensor
- `candidats` est l'union de `candidats_parent_1` et `candidats_parent_2`
- aucune source non éligible ne contribue à `candidats`, `candidats_parent_1` ou `candidats_parent_2`
- la sérialisation des chaînes CSV respecte l'ordre lexicographique stable (§13)

---

## 17. Entités du périmètre

Les entités suivantes sont gouvernées par ce contrat ou en constituent l'infrastructure directe.

### 17.1 Référentiel

| Entité | Rôle |
|--------|------|
| `input_text.bssid_maison` | Support de stockage du référentiel canonique |

### 17.2 Sources d'observation et couplage

| Entité | Personne couplée | Rôle |
|--------|------------------|------|
| `sensor.telephone_parent_1_bssid_dynamic` | `person.parent_1` | BSSID actuel du téléphone de Parent 1 — abstraction stable sur `input_text.telephone_parent_1_wifi_bssid` |
| `sensor.telephone_parent_2_bssid_dynamic` | `person.parent_2` | BSSID actuel du téléphone de Parent 2 — abstraction stable sur `input_text.telephone_parent_2_wifi_bssid` |

Le couplage source ↔ personne est **normatif** (cf. §7.2). Toute modification requiert une évolution de contrat.

### 17.3 Détection et apprentissage

| Entité | Rôle |
|--------|------|
| `binary_sensor.wifi_nouveau_bssid` | Détecte un BSSID inconnu du référentiel, frais et stable (§8.7), issu d'une source éligible — expose les candidats en CSV canonique, globalement et par source, via les attributs définis en §16 |
| `automation.10120000000016` | Enrichit le référentiel sur déclenchement métier, sous condition de cohérence source ↔ personne, avec garde résiduelle à l'écriture |

### 17.4 Exploitation

| Entité | Rôle |
|--------|------|
| `binary_sensor.presence_wifi_maison` | Seul point d'accès décisionnel au référentiel pour la qualification de présence Wi-Fi |

### 17.4 bis Cohérence des téléphones

| Entité | Rôle |
|---|---|
| `binary_sensor.telephone_incoherent_parent_1` | Diagnostic de cohérence du téléphone de Parent 1 (§11.2) — `on` = incohérent |
| `binary_sensor.telephone_incoherent_parent_2` | Diagnostic de cohérence du téléphone de Parent 2 (§11.2) — `on` = incohérent |
| `automation.10120000000035` | Notification persistante tant qu'un diagnostic vaut `on` |

### 17.5 Personnes du couplage

| Entité | Rôle |
|--------|------|
| `person.parent_1` | Parent 1 — sa présence dans `'Maison securite'` conditionne l'éligibilité de `sensor.telephone_parent_1_bssid_dynamic` |
| `person.parent_2` | Parent 2 — sa présence dans `'Maison securite'` conditionne l'éligibilité de `sensor.telephone_parent_2_bssid_dynamic` |
