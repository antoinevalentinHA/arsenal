# 🧠 ARSENAL — CONTRAT OUVERTURES
# Domaine :
#   Ouvertures (portes / fenêtres)
#
# Portée :
#   Détection, normalisation, agrégation, temporisation,
#   qualification de fait métier, restitution UI
#
# Nature :
#   Contrat NORMATIF — aucun pilotage, aucune décision
#
# Statut :
#   Clos et figé
# ==========================================================


## 1. 🎯 OBJET DU CONTRAT

Ce contrat définit **exhaustivement** le cadre Arsenal relatif
aux **ouvertures de la maison** (portes et fenêtres).

Il couvre :

- la détection physique,
- la normalisation structurelle,
- l’agrégation logique,
- les temporisations de grâce,
- la qualification explicite d’un fait métier,
- la restitution UI,
- les helpers nécessaires.

Il établit une séparation stricte entre :

- événement physique (N0),
- état normalisé (N1),
- état agrégé (N2),
- canon d’orchestration,
- fait métier qualifié,
- décision métier (**hors périmètre**),
- restitution UI.

Aucune interprétation métier n’est autorisée dans ce contrat.


---

# 🧱 2. ARCHITECTURE EN COUCHES

---

## 2.1 N0 — Détection physique (source brute)

Les capteurs matériels `binary_sensor.capteur_*` constituent :

> la source unique de vérité physique.

Caractéristiques :

- retour brut du matériel,
- potentiellement `unknown` / `unavailable`,
- sans logique,
- sans temporisation,
- sans qualification.

### Usage actuel

À ce jour, certaines entités N0 peuvent encore être
référencées directement dans d’autres domaines
(historique Arsenal).

### Cible architecturale

La cible contractuelle est :

> Toute consommation d’un capteur physique doit passer par N1.

Cette cible ne constitue pas une obligation rétroactive,
mais un principe directeur pour toute évolution future.


---

## 2.2 N1 — NORMALISATION (contact stable)

Les entités `binary_sensor.contact_*` constituent la couche N1.

Rôle :

- abstraction structurelle,
- encapsulation de l’indisponibilité,
- production d’un état **toujours évaluable**,
- suppression de toute dépendance directe aux capteurs bruts.

Invariants N1 :

- Dépend exclusivement de N0.
- État toujours `on` ou `off`.
- Si la source est indisponible → **maintien du dernier état valide connu** (`on`/`off`) ; `off` par défaut à froid (aucun état antérieur). Évite la fabrication d'un front `off → on` lors de la reconnexion d'un ouvrant resté ouvert.
- L’indisponibilité est exposée uniquement en attribut.
- Aucun délai.
- Aucune qualification.
- Aucune décision.

Principe :

> N1 stabilise la structure, pas le temps.

---

### 2.2.1 — Redondance de détection (réconciliation N0)

Certains ouvrants critiques peuvent être équipés
de **plusieurs capteurs physiques redondants**.

Dans ce cas :

- plusieurs entités N0 existent pour un même ouvrant
- N1 réalise une **réconciliation structurelle** de ces sources

Cette réconciliation est définie par le contrat :

> ARSENAL — Ouvertures Zigbee — Capteurs réconciliés (redondance asymétrique)

Version actuelle :
**v1.1**

Principe :

- N1 reste la **source canonique unique**
- N2 ignore totalement la redondance physique
- la logique de réconciliation reste **strictement interne à N1**

Invariant :

> La redondance physique ne modifie jamais
> la structure contractuelle N0 → N1 → N2.

N1 continue donc de produire :

- un état toujours évaluable (`on` / `off`)
- indépendamment du nombre de capteurs physiques.

---

## 2.3 N2 — AGRÉGATION (OR logique)

Les entités `binary_sensor.contact_<zone>` constituent la couche N2.

Rôle :

- agrégation OR de N1,
- exposition par pièce, étage, maison,
- calcul instantané,
- sans trigger-based,
- sans temporisation,
- sans interprétation.

Invariants N2 :

- Dépend exclusivement de N1.
- État :
  - `on` si au moins un membre est `on`
  - sinon `off`
- Aucun délai.
- Aucune qualification.
- Indisponibilité exposée en attribut uniquement.

Principe :

> N2 agrège, n’interprète pas.


---

## 2.4 CANONS OUVERTURES (stabilisation locale)

Les canons (ex. `fenetres_maison_fermees_stable`) fournissent
des signaux robustes pour l’orchestration.

Rôle :

- stabilisation temporelle localisée,
- suppression des "OFF furtifs",
- prévention des guards dispersés.

Invariants :

- Dépend exclusivement de N2.
- Délai localisé (delay_on / delay_off).
- Aucune qualification métier.
- Aucun effet de bord.

Principe fondamental :

> La stabilisation appartient aux canons, pas aux pipelines.


---

# ⏱️ 3. TEMPORISATION — FENÊTRES DE GRÂCE

## 3.1 Timers

Les timers définissent exclusivement le temps.

Caractéristiques :

- rôle : cadre temporel,
- états : `active` / `idle`,
- restaurables,
- aucune action automatique à expiration.

⚠️ Clarification structurelle :

L’état `idle` d’un timer est ambigu.

Il peut résulter :

- soit d’une expiration naturelle (`timer.finished`),
- soit d’une annulation explicite (`timer.cancel`),
- soit d’un redémarrage système.

En conséquence :

> L’état `idle` ne constitue jamais une preuve de fin de grâce.

Seul l’événement `timer.finished` peut être utilisé
pour matérialiser contractuellement la fin d’une temporisation.

Invariant fondamental :

> Le timer définit le temps.  
> L’interprétation est externe et explicite.

## 3.2 Scripts de temporisation

Les scripts :

- démarrent / redémarrent les timers,
- lisent les durées via helpers,
- n’embarquent aucune logique métier.

Ils sont des middlewares techniques.

## 3.3 Automatisations de temporisation

Les automatisations :

- déclenchent les scripts,
- annulent les timers à fermeture complète,
- ne prennent aucune décision métier.

Toute temporisation :

- est déclenchée explicitement,
- est levée explicitement,
- est immédiatement réversible.

### Reprise après un redémarrage

Au démarrage de Home Assistant, les marqueurs de grâce échue sont remis à `off`
(§5.2), et une fenêtre restée ouverte ne produit aucun passage `off → on`.

Au passage de `input_boolean.systeme_stable` à `on`, une grâce **complète** est
relancée pour le séjour et pour la chambre parents si :

- la fenêtre est ouverte,
- son timer de grâce est `idle`,
- son marqueur de grâce échue est `off`.

L'état `idle` n'est pas lu comme une fin de grâce (§3.1). L'ouverture n'est de
nouveau qualifiée qu'après `timer.finished`. Jusque-là, elle ne l'est pas.

Évolution demandée par le propriétaire le 2026-12-28 (§9). Aucune notification
n'est émise.


---

# 🧠 4. QUALIFICATION DE FAIT MÉTIER

## 4.1 Principe fondamental

Un fait métier :

- n’est jamais implicite,
- n’est jamais déduit,
- n’est jamais supposé.

Il est posé explicitement.

## 4.2 Aération confirmée

`aeration_confirmee` :

- déclenché après timer de grâce,
- conditionné à stabilité,
- sans déclencher aucune action métier.

Invariant :

> Un fait métier est posé explicitement,  
> sans effet de bord.


---

# 🧩 5. HELPERS

## 5.1 Helpers temporels

- `input_number`
- définissent des durées
- lus dynamiquement
- ne déclenchent rien

## 5.2 Helpers de qualification

- `input_boolean`
- matérialisent un fait métier
- ne décident rien

Deux catégories existent :

### 1️⃣ Faits métier

Exemple :
- `input_boolean.aeration_confirmee`

Caractéristiques :

- posés explicitement,
- writer unique,
- sans effet de bord.

### 2️⃣ Marqueurs de temporisation

Exemples :
- `input_boolean.sejour_grace_echue`
- `input_boolean.chambre_parents_grace_echue`

Rôle :

- matérialiser explicitement la fin naturelle
  d’un timer de grâce (`timer.finished`),
- lever l’ambiguïté structurelle de l’état `idle`,
- servir de condition contractuelle aux capteurs
  "avec délai".

Caractéristiques :

- activés exclusivement sur événement `timer.finished`,
- désactivés explicitement lors :
  - d’une fermeture complète,
  - d’un redémarrage de temporisation,
  - d’un redémarrage système si nécessaire,
- ne déclenchent aucune action métier.

Principe fondamental :

> La fin d’une temporisation est matérialisée
> par un marqueur explicite, jamais déduite
> d’un état implicite.

---

Invariant global :

> Les helpers sont des paramètres ou des marqueurs,  
> jamais des décideurs.

---

# 🖥️ 6. RESTITUTION UI

Principe :

- lecture seule,
- sans logique métier,
- sans correction,
- sans interprétation.

Dashboards couverts :

- carte synthétique Arsenal,
- dashboard Ouvertures,
- dashboard Réglages,
- dashboard Diagnostics.

La navigation est informative uniquement.


---

# 🔒 7. INVARIANTS CONTRACTUELS

- Aucune décision métier n’est prise ici.
- Aucune action matérielle.
- Les délais concernent uniquement l’ouverture.
- La fermeture est instantanée.
- N0 n’est jamais utilisé ailleurs.
- N1 stabilise la structure.
- N2 agrège sans interpréter.
- Les canons stabilisent localement.
- Les timers n’interprètent rien.
- Les scripts n’évaluent rien.
- L’UI ne décide rien.
- Tout fait métier est posé explicitement.


---

# 🚫 8. HORS PÉRIMÈTRE

Sont exclus :

- décision chauffage,
- décision clim,
- décision alarme,
- optimisation comportementale,
- inférence contextuelle,
- pilotage matériel.


---

# 🛑 9. CLAUSE DE STABILITÉ

Toute évolution :

- nécessite demande explicite,
- respecte les couches N0 / N1 / N2 / CANON,
- conserve les invariants.

Aucune extension implicite n’est autorisée.


# ==========================================================
# ✅ CONTRAT OUVERTURES — CLOS ET FIGÉ
# ==========================================================