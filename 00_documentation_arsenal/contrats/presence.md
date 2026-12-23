# 🧠 ARSENAL — CONTRAT MÉTIER · Présence maison

## 📌 Statut
- **Contrat normatif et opposable**
- Domaine : **Transversal / Contexte global**
- Chemin : `00_documentation_arsenal/contrats/presence.md`

---

## 🎯 Objet du contrat

Ce contrat définit **la notion de "présence maison" dans Arsenal**,
ainsi que son **autorité**, sa **sémantique canonique** et
ses **modalités d'usage par domaine**.

Il établit :
- les **signaux de présence reconnus**,
- leur **portée normative**,
- leur **affectation par domaine fonctionnel**,
- les **invariants absolus** associés.

Ce contrat est **indépendant de toute implémentation technique**
et prime sur toute logique métier consommatrice.

---

## 🧱 Périmètre

Ce contrat couvre exclusivement :

- la **définition normative de la présence** dans Arsenal,
- la **distinction structurelle des usages de présence**,
- l'**autorité des signaux de présence par domaine**,
- les **interdictions de redéfinition locale**.

Il ne couvre pas :

- les mécanismes techniques de détection (GPS, Wi-Fi, helpers),
- les règles métier des domaines consommateurs,
- les implémentations YAML ou UI,
- les stratégies d'optimisation ou d'anticipation.

---

## 🧠 Principe fondamental

La **présence** est un **signal structurant de contexte**.

Elle :
- n'est **jamais décidée localement** par un domaine métier,
- n'est **jamais interprétée** "dans l'esprit",
- est **consommée telle quelle**, selon son domaine d'autorité.

La présence **ne décrit pas une intention**,
elle décrit **un état canonique exploitable**.

---

## 🧭 Présences canoniques reconnues

Le contrat reconnaît **deux présences canoniques distinctes**,
chacune ayant une **autorité exclusive par domaine**.

### 🔐 Présence Sécurité

- **Finalité** : protection des personnes et des biens
- **Domaine consommateur exclusif** :
  - sécurité
  - alarme
  - éclairage
  - surveillance périmétrique
- **Nature** :
  - détection stricte,
  - tolérance minimale aux faux positifs,
  - confirmation explicite de l'absence.
- **Rôle** :
  - décider si la maison est considérée **occupée ou non**
    du point de vue sécuritaire.

👉 La présence sécurité est **la seule autorité valide**
pour toute logique liée à la sécurité.

---

### 🌡️ Présence Confort (présence unifiée)

- **Finalité** : confort thermique, énergétique et d'usage
- **Domaines consommateurs** :
  - chauffage
  - climatisation
  - confort global
- **Nature** :
  - signal **stabilisé**,
  - tolérant aux fluctuations,
  - orienté expérience et sobriété.
- **Rôle** :
  - indiquer si le confort doit être maintenu ou réduit.

👉 La présence confort est **la seule autorité valide**
pour toute logique de confort.

### ⏱️ Temporalité et réactivité

La présence confort est un signal **stabilisé mais réactif**.

- Elle peut utiliser des temporisations courtes (quelques secondes),
  dès lors que l'architecture garantit :
    • absence d'écriture matérielle directe,
    • décisions centralisées et filtrées,
    • anti-redondance systématique.

- La présence confort peut donc être exploitée comme :
    • signal quasi temps réel de contexte,
    • sans risque d'oscillation thermique,
    • sans yoyo logique ou matériel.

👉 La réactivité de la présence confort est un **choix d'architecture validé**,
conditionné par :
  - séparation stricte décision / écriture,
  - pipelines idempotents,
  - matériel local ou fiabilisé.

La présence confort **ne devient pas un déclencheur** :
elle reste un **signal de contexte pur**, même à haute réactivité.

---

## 🧩 Séparation structurelle des usages

- La présence sécurité et la présence confort :
  - **ne sont pas interchangeables**,
  - **ne se substituent jamais l'une à l'autre**,
  - **ne se corrigent pas mutuellement**.

Un domaine :
- **consomme un signal de présence unique**,
- **ne choisit pas** entre plusieurs présences,
- **n'en redéfinit jamais la sémantique**.

---

## 🌍 Dépendance au modèle spatial

La présence canonique repose sur des états techniques
issus du modèle spatial (`zone`).
Ces états constituent des **projections techniques**
d'un même état canonique (`présent`).

### 🧠 Principe

Toute évolution du modèle spatial (création, modification,
suppression d'une zone) impacte potentiellement :
- les capteurs de présence,
- les vérités de présence canoniques,
- les signaux consommés par les domaines.

### ⚖️ Obligation

Toute modification du modèle spatial impose
une **revue explicite et exhaustive** de :
- toutes les vérités de présence amont,
- toutes les vérités de présence canoniques,
- tous les capteurs utilisant des états de type `person.*`.

Aucune évolution spatiale ne peut être considérée
comme terminée sans validation de cohérence
sur les signaux de présence.

### 🛑 Interdiction

Il est interdit de :
- supposer une hiérarchie implicite entre zones,
- considérer qu'un état spatial couvre automatiquement un autre,
- introduire une nouvelle zone sans analyser son impact
  sur la sémantique de présence.

### 📌 Rappel technique

Home Assistant ne gère pas de hiérarchie de zones.
Chaque état de `person` est évalué littéralement.

---

## 🧭 Zones reconnues comme présence

Le système distingue :
- les zones de présence (valides pour état `présent`)
- les zones non contributives

### ⚖️ Règle

Une zone n'est considérée comme présence
que si elle est explicitement reconnue comme telle
dans la logique de présence.

### 🛑 Interdiction

Il est interdit de :
- considérer qu'une zone est implicitement une présence,
- dériver la présence à partir d'une relation géométrique,
- étendre automatiquement la notion de présence
  lors de l'ajout d'une zone.

### 📌 Conséquence

Toute nouvelle zone doit être :
- soit explicitement intégrée à la présence,
- soit explicitement exclue.

Toute zone reconnue comme contributrice à la présence
doit être explicitement intégrée dans les listes de projections
définies au § "États techniques de projection reconnus".

---

## 🧾 États techniques de projection reconnus

Les états suivants constituent les **projections techniques valides**
de l'état canonique `présent`, par présence.

Ces listes sont **normatives** :
tout état absent de la liste est **non valide** pour la présence concernée,
quelles que soient ses propriétés géométriques ou sémantiques.

Tout état `person.*` non explicitement listé,
y compris `not_home`, est considéré comme `absent`.

### 🔐 Présence Sécurité — projections valides

La présence sécurité **ne consomme aucune projection `person.*`**.
Elle est calculée exclusivement à partir de la **distance GPS explicite**
(trackers téléphone via helpers `input_text.telephone_*_tracker`),
du **WiFi/BSSID** (`binary_sensor.presence_wifi_maison` — comparaison normalisée des deux côtés, règle de fraîcheur et cohérence de la source, [`bssid.md`](bssid.md) §11, §11.1 et §11.2 ; le Wi-Fi seul suffit, sans confirmation GPS simultanée),
de la **présence enfants** (`binary_sensor.presence_enfants`)
et de la **présence visiteur** (`input_boolean.presence_visiteur`).

> **Divergence connue, à trancher (C58, D4 — 2026-10-13).** Le runtime
> (`12_template_sensors/presence/securite/presence.yaml`) teste aussi
> `person.parent_* == 'Maison securite'`, ce que le paragraphe ci-dessus et le
> tableau ci-dessous excluent. Tant que l'arbitrage n'est pas rendu (aligner le
> contrat sur le code, ou retirer ce terme du code), ce paragraphe décrit
> l'intention contractuelle et non le runtime.

En conséquence, **aucun état `person.*` n'est une projection valide
de la présence sécurité** :

| État `person.*`       | Valide ? | Motif                                          |
|-----------------------|----------|------------------------------------------------|
| `Maison – Sécurité`   | ❌ non   | présence sécurité non dérivée de `person.*`    |
| `home`                | ❌ non   | périmètre trop large, non contrôlé             |
| `Approche – Sécurité` | ❌ non   | infra uniquement, hors périmètre sécurité      |

### 🌡️ Présence Confort — projections valides

| État `person.*`       | Valide ? | Motif                              |
|-----------------------|----------|------------------------------------|
| `home`                | ✅ oui   | périmètre domestique général       |
| `Maison – Sécurité`   | ✅ oui   | inclus dans le périmètre confort   |
| `Approche – Sécurité` | ✅ oui   | approche intégrée au confort       |

### 🛑 Interdiction croisée

`Approche – Sécurité` est valide pour le confort
et **explicitement invalide** pour la sécurité.

Cette asymétrie est **intentionnelle et non négociable**.
Elle ne constitue pas une incohérence :
elle reflète des périmètres contractuellement distincts.

### ⚖️ Obligation de maintenance

Toute modification de ces listes :
- est une **évolution contractuelle**,
- impose une revue des capteurs de présence concernés,
- fait l'objet d'une entrée de changelog Arsenal.

---

## 🔌 Projection technique canonique

Chaque présence canonique est matérialisée
par **une entité unique**, point d'accès exclusif
pour les domaines consommateurs.

Cette section est une **référence technique courante**.
Elle est opposable dans l'état où elle se trouve,
et doit être mise à jour à chaque renommage ou restructuration.

### Entités canoniques en vigueur

| Présence canonique | Entité référente                          |
|--------------------|-------------------------------------------|
| Sécurité           | `binary_sensor.presence_famille_securite` |
| Confort            | `binary_sensor.presence_famille_unifiee`  |

### ⚖️ Règle d'usage

- Un domaine consommateur **ne consulte que l'entité canonique**
  qui lui est attribuée par ce contrat.
- Aucune logique métier ne peut lire directement
  un état `person.*` pour en dériver une présence.
- Toute duplication ou recalcul parallèle
  de la vérité de présence est **interdite**.

### Déclencheurs sur `person.*`

Une entité `person.*` publie ses **attributs de localisation** (latitude,
longitude, précision GPS…) à **chaque mise à jour** du tracker qui la
porte, sans que son **état** (`home`, `not_home`, zone) change. Un
déclencheur d'état **nu** sur `person.*` (sans `from:`, `to:`, `not_from:`,
`not_to:` ni `attribute:`) rejoue donc l'automation à chaque position.

- Tout déclencheur `state` sur `person.*` **DOIT être borné** : `to: null`
  pour réagir à tout changement d'état en ignorant les mises à jour
  d'attributs seules, ou `from:` / `to:` / `not_from:` / `not_to:` explicites.
- Un déclencheur qui veut réagir à un **attribut** le nomme
  (`attribute:`) : ce choix est alors explicite et borné.

Constat d'origine (2026-10-12, `recorder_20261012.db`) : l'automation de
notification de présence (`10210000000001`), déclenchée nue, a émis
**162 343** créations et **52 621** suppressions de notification en
31 jours, soit 48 % des événements enregistrés par le Recorder sur la
période, pour un résultat identique. Contrôle : règle **R5** de
`scripts/arsenal_contracts/check_presence_contracts.py`.

### Symétrie des contributeurs (parent_1 / parent_2)

L'entité canonique de sécurité (`binary_sensor.presence_famille_securite`) est
alimentée par **exactement deux contributeurs de personne**
(`person.parent_1`, `person.parent_2`), traités par une **construction
strictement identique** (même test d'état, même zone, même position dans la
disjonction, même présence dans la liste des trackers GPS) — aucune branche
ne peut référencer l'un sans référencer l'autre selon le même patron.

Cette symétrie est la garantie qui permet à une **preuve d'établissement
observée sur un seul contributeur** (occurrence naturelle) de valoir preuve
de repli pour les deux : le mécanisme ne distingue pas les personnes, seule
l'occurrence diffère. Une preuve terrain par contributeur reste
préférable ; en son absence, la symétrie de code — ancrée par un contrôle CI
dédié — est la preuve retenue à défaut (arbitrage propriétaire, C33/L7,
2026-09-18).

Toute divergence de traitement entre les deux contributeurs (branche ajoutée
pour l'un sans son miroir pour l'autre) est une **violation contractuelle**,
qu'elle soit ou non observable en régime nominal.

### Projections stabilisées réservées (domaine alarme)

Le domaine alarme matérialise la « confirmation explicite de l'absence »
(et symétriquement de la présence) par **deux projections stabilisées
de l'entité canonique sécurité**, réservées à son seul périmètre :

- `binary_sensor.presence_famille_securite_confirmee_alarme` — désarmement,
- `binary_sensor.presence_famille_securite_absence_confirmee_alarme` — armement.

Ces projections **ne modifient pas** l'entité canonique
`binary_sensor.presence_famille_securite` et **ne créent pas** une nouvelle
classe de présence : ce sont des **sous-états de projection** d'un même
état canonique, non consommables hors du domaine alarme.

---

## 🔒 Invariants absolus

Les invariants suivants sont **non négociables** :

- la présence n'est **jamais décidée** par un domaine consommateur,
- la présence est **binaire et canonique** (`présent` / `absent`),
- la présence canonique peut admettre **plusieurs états techniques de projection**
  représentant un même état (`présent`),
  sans créer de nouvelle classe de présence,

- tout état technique supplémentaire (ex : "Maison – Sécurité") :
  - est un **sous-état de projection**,
  - ne modifie PAS la binarité canonique,
  - ne crée PAS une nouvelle présence contractuelle,

- aucune logique métier ne peut :
  - recalculer la présence,
  - la corriger localement,
  - l'interpréter différemment selon le contexte,
- sécurité et confort utilisent **des présences distinctes**,
- toute ambiguïté de présence est traitée **avant consommation**,

- la présence peut être exploitée avec des temporisations courtes,
  à condition qu'aucune écriture matérielle ne soit déclenchée directement,
  et que toute décision soit filtrée par une gouvernance centrale.

Tout comportement qui viole un invariant
est **non conforme**, même s'il est fonctionnel.

---

## 🛑 Interdictions formelles

Il est strictement interdit :

- de fusionner présence sécurité et présence confort,
- d'utiliser une présence "par défaut" faute de mieux,
- de déclencher une logique de sécurité
  sur une présence de confort,
- de déclencher une logique de confort
  sur une présence de sécurité,
- de créer une présence locale à un domaine métier,
- de dégrader la sémantique de la présence pour "simplifier",
- de lire un état `person.*` directement
  depuis un domaine consommateur.

---

## 🧠 Principe Arsenal

> La présence est un **contrat de vérité contextuelle**.
>
> Un domaine ne choisit pas ce qui l'arrange :
> il consomme le signal qui lui est contractuellement attribué.

---

## 🔁 Évolution du contrat

Toute évolution de ce contrat :

- est **explicite**,
- est **documentée**,
- fait l'objet :
  - d'une modification contractuelle,
  - d'une entrée de changelog Arsenal,
  - d'une validation humaine consciente.

Aucune évolution implicite n'est autorisée.

---

## 📌 Clause finale

Ce contrat :

- prime sur toute implémentation existante,
- prime sur toute logique métier,
- prime sur toute intuition "raisonnable".

Toute production qui ne s'y conforme pas
est **INVALIDE**.
