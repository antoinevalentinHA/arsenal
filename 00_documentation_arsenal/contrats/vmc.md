# 📜 CONTRAT ARSENAL — VMC (Humidité / CO₂)
# 📛 Domaine : Ventilation mécanique contrôlée (VMC)
# 🧠 Nature : Pilotage automatique contractuel
#
# Version : v2.10
# Statut  : Cible contractuelle validée — implémentation livrée et conforme
#
# Évolution v2.5 : introduction de l'autorité de domaine (régimes automatique /
# manuel), pilote du chantier C36 — voir §16.
# Évolution v2.6 : spécification des comportements de l'autorité de domaine
# (disponibilité stricte et anti-fallback de la décision exécutoire, transitions
# atomiques, récupération minimale après fail-safe, comportement au démarrage,
# conformité contre la décision exécutoire) — voir §16. Toujours au niveau des
# comportements attendus, sans figer type, nom d'entité ni identifiant runtime.
# Additive et orthogonale à la mise en conformité v2.4 en cours.
# Évolution v2.7 : veto sanitaire d'import — pollution particulaire extérieure
# (§17). En régime automatique, un indice PM10 ou PM2.5 courant « Mauvais » ou pire
# suspend la haute vitesse à la composition exécutoire (§16.2) ; les voies (§5, §6)
# et `binary_sensor.vmc_haute_vitesse_requise` (§3.1) restent inchangées.
# Implémentation livrée dans la même release (§17.10). Arbitrage propriétaire :
# `audits/04_chantiers/vmc/arbitrage_veto_pollution_vmc.md`.
# Évolution v2.8 : la durée minimale de descente (§8.2, §8.3) est restreinte au
# SEUL régime automatique. En régime manuel, la descente en basse vitesse est
# immédiate et inconditionnelle — la consigne de l'utilisateur reprend l'autorité
# (§16.1) et n'est ni différée ni bloquée par ce paramètre exécutif, au même titre
# que sa consigne surpasse le veto sanitaire (§17). Voir §8.3, §16.5. Arbitrage
# propriétaire : `audits/04_chantiers/vmc/arbitrage_descente_immediate_manuel_vmc.md`.
# Évolution v2.9 : la règle « durée minimale illisible → descente suspendue » est
# inscrite au §8.3. Elle était décidée depuis L7.7
# (`audits/04_chantiers/vmc/realisation_l77_ui_integrite_ci_vmc.md` §5) mais sans
# effet : la descente partait aussitôt, sans délai. Deux précisions l'accompagnent :
# la descente suspendue reprend au retour de la durée, pour le temps restant
# (§8.3) ; la descente manuelle est immédiate même si la décision valait déjà
# `OFF` (§16.5). Aucune autre règle modifiée.
# Évolution v2.10 : la décision courante est réappliquée au retour des relais
# (§8.4), et l'alerte persistante de non-conformité signale aussi une VMC à
# l'arrêt, deux relais ouverts (§13.10). Décision du propriétaire du 2026-12-28,
# par exception à l'arbitrage A12 de C60
# (`audits/04_chantiers/transverses/c60_commandabilite_zigbee2mqtt.md` §7.4).
#
# Ce document définit EXHAUSTIVEMENT le comportement attendu
# du système VMC automatisé, indépendamment de son implémentation
# technique dans Home Assistant.
#
# Aucun arbitrage métier n'est ouvert. Restent des paramètres
# à calibrer (§14) et des effets attendus à vérifier (§15).
#
# L'implémentation en vigueur satisfait la présente version. La mise
# en conformité au contrat (chantier C35) est close depuis le
# 2026-07-24 : les six écarts recensés sont résorbés en code et en CI.
# L'autorité de domaine est livrée et conforme (§16.6), le veto
# pollution également (§17.10).
#
# Deux réserves demeurent, et ne constituent pas un écart de
# conformité : les paramètres du §14 sont PROVISOIRES — leur
# calibration définitive et la vérification de l'effet §15.1 sont
# parquées, faute d'observabilité de la chaîne de décision.
# ==========================================================


## 1) Finalité et objectifs

### 1.1 Finalité

Le système VMC garantit un **renouvellement d'air efficace, pertinent et non
oscillant**, en pilotant la VMC selon deux régimes exclusifs :

- **Basse vitesse** : fonctionnement nominal
- **Haute vitesse** : extraction renforcée

Le système vise à :
- traiter les besoins d'extraction là où ils naissent,
- assurer une ventilation de sécurité en cas de CO₂ excessif,
- éviter toute sur-ventilation inutile ou instable,
- rester **lisible, explicable et auditable par un humain**.

### 1.2 Hiérarchie des objectifs

| Rang | Objectif |
|---|---|
| **O1 — prioritaire** | Limiter la condensation et l'humidité résiduelle dans la pièce humide |
| **O2 — prioritaire** | Évacuer la vapeur à la source, avant sa migration vers le reste du niveau |
| **O3 — secondaire** | Contribuer à l'assèchement global du logement |
| **O4 — accessoire** | Confort et odeurs, lorsqu'un besoin réel est identifié |

**Invariant de hiérarchie.** O3 **ne conditionne jamais** le traitement d'un
besoin local relevant de O1 ou O2. Un critère servant O3 ne peut donc pas être
employé comme condition d'autorisation d'une extraction locale.

### 1.3 Principe directeur de persistance

> **Un besoin établi ne disparaît pas sans preuve que sa condition de libération
> est satisfaite.**

Ce principe gouverne l'ensemble du contrat. Il fonde en particulier le
comportement au redémarrage (§9.1) et le comportement en cas de mesure
inexploitable (§4.4). Il interdit toute libération fondée sur une absence
d'information plutôt que sur une observation.

### 1.4 Cadre physique de référence

Le réseau est un **simple flux à moteur unique et deux régimes**. Les bouches
d'extraction desservent le séjour, les deux salles de bain et les toilettes de
l'étage.

Deux conséquences normatives :

- l'extraction agit **directement à la source** dans les pièces desservies ;
- **l'action est nécessairement globale** : il n'existe aucune extraction
  ciblée. Voir §7.


---

## 2) Architecture (invariants)

### 2.1 Séparation stricte des responsabilités

Le système est structuré selon trois niveaux **non fusionnables** :

1. **Décision métier**
   - Produit une vérité booléenne unique : *la haute vitesse est-elle requise ?*
   - Aucun effet de bord
   - **Aucune mémoire d'épisode**
   - **Aucun timer**
   - Aucun pilotage matériel
   - **Aucune dépendance à l'état physique de l'actionneur**

2. **Application de la décision**
   - Applique la décision telle quelle
   - Gère uniquement la temporalité d'exécution
   - Ne prend **aucune décision métier locale**

3. **Actionneurs**
   - Bascule de vitesse
   - Implémentation purement technique, sans logique métier

👉 **Aucun niveau ne doit répliquer la logique d'un autre niveau.**

### 2.2 Nature exacte de l'état décisionnel

> **Chaque besoin métier constitue une machine d'état hystérétique minimale.**
> Il peut dépendre de ses **mesures courantes** et de **son propre état booléen
> courant**, exclusivement pour appliquer ses frontières distinctes d'entrée et
> de libération (§6).

Cette dépendance est **nécessaire et suffisante** : une frontière d'entrée
distincte d'une frontière de libération constitue, par définition, un
comportement dépendant de l'état courant. Aucune fonction des seules mesures
instantanées ne peut la produire.

**Sont strictement interdits dans la décision :**

- mémoire d'épisode ;
- instant de début ;
- durée écoulée ;
- valeur de pic ;
- **historique de mesures**, sauf sous la forme strictement encadrée du §2.2 bis ;
- compteur ;
- timer ;
- dépendance à l'état physique de l'actionneur.

**Formulation normative à employer.** L'invariant ne doit **pas** être énoncé
comme « décision sans mémoire », formulation inexacte. Il s'énonce :

> **Décision sans mémoire d'épisode, avec état courant minimal nécessaire à
> l'hystérésis et, le cas échéant, observation glissante bornée d'entrée
> (§2.2 bis).**

### 2.2 bis Observation glissante bornée — condition d'entrée uniquement

> **Un besoin humidité peut utiliser une observation glissante récente, courte et
> strictement bornée, exclusivement pour constater une évolution locale de la
> mesure.**

**Motif de cette autorisation.** Reconnaître un épisode local dont le niveau
reste sous une frontière absolue élevée (§6.2) suppose de comparer la mesure
courante à une mesure antérieure. Aucune fonction des seules valeurs
instantanées ne peut le faire. Sans cette autorisation, l'obligation du §6.2
serait inapplicable.

#### Ce que cette observation est, et n'est pas

Cette observation :

- **n'est pas une mémoire d'épisode** ;
- ne mémorise **ni instant de début, ni valeur de pic, ni durée d'épisode** ;
- **n'est pas persistée au redémarrage** (§9.1 bis) ;
- **ne participe pas** au **maintien** du besoin (§6.3) ;
- **ne participe pas** à sa **libération** (§6.4) ;
- sert **uniquement** comme **condition possible d'entrée** dans le besoin ;
- **ne remplace pas** l'état booléen hystérétique par pièce (§2.3) ;
- **ne doit pas devenir une seconde mémoire de maintien**.

#### Frontière normative

> Une observation glissante est **bornée** : elle porte sur une profondeur
> temporelle fixe et courte, sans accumulation au-delà. Elle ne conserve aucune
> caractéristique d'un épisode — seulement de quoi établir une évolution entre
> une valeur de référence et la valeur courante.
>
> Dès lors qu'une grandeur dérivée de cette observation survit à l'entrée dans
> le besoin, ou influence son maintien ou sa libération, **la frontière est
> franchie** : il s'agit alors d'une mémoire d'épisode, prohibée.

#### Quatre objets distincts

Le contrat distingue, et interdit de confondre :

| # | Objet | Nature |
|---|---|---|
| 1 | **État booléen du besoin**, par pièce | Persistant, hystérétique (§2.3, §9.1) |
| 2 | **Critère dynamique d'entrée** | Dérivé de l'observation glissante ; **jamais** un état de besoin |
| 3 | **Mesure courante** | Instantanée |
| 4 | **Profondeur temporelle disponible** | Caractéristique de l'observation, **non une mesure métier** |

> **Le critère dynamique ne devient jamais l'état du besoin.** Il peut l'ouvrir ;
> il ne le porte pas.

#### Absence de garantie de faisabilité

Le présent article rend cette famille de solutions **contractuellement
admissible**. Il **n'affirme pas** qu'elle soit calibrable avec l'instrumentation
disponible.

> Si aucune formule admissible ne s'avérait exploitable avec les mesures
> réellement disponibles, **l'obligation du §6.2 devrait être réexaminée
> explicitement**. Aucun seuil, aucune durée et aucun paramètre ne doit être
> inventé pour éviter ce constat.

### 2.3 Localisation de l'état — granularité obligatoire

L'état booléen minimal est détenu :

| Porteur | État propre |
|---|---|
| **Besoin humidité d'une pièce** | **Oui** — un état booléen par pièce surveillée |
| **Besoin CO₂** | **Oui** — un état booléen |
| Voie humidité (agrégation des pièces) | **Non** — dérivée (§6.5) |
| Composition globale | **Non** — dérivée (§6.7) |

> **L'état humidité est conservé par pièce, et non au seul niveau de la voie ou
> de la composition.** Cette granularité est une obligation contractuelle : elle
> seule préserve l'identité de la **pièce à l'origine du besoin**, requise par
> le maintien (§6.3), la libération (§6.4) et l'exposition (§10.2).

### 2.4 Pureté des niveaux d'agrégation

La **voie humidité** et la **composition globale** sont **pures** : elles sont
des fonctions des seuls états courants de leurs contributeurs, sans état propre,
sans mémoire et sans temporalité.

> `voie humidité active = au moins un besoin de pièce actif`
> `haute vitesse requise = voie humidité active OU besoin CO₂ actif`

L'état minimal admis au §2.2 réside **exclusivement** dans les besoins
élémentaires énumérés au §2.3. Aucun niveau d'agrégation n'en détient.


---

## 3) Vérité métier centrale

### 3.1 Capteur décisionnel

L'unique source de vérité métier est :

- `binary_sensor.vmc_haute_vitesse_requise`

Ce capteur exprime **l'intention absolue du système** :

- `ON`  → la VMC **doit** être en haute vitesse
- `OFF` → la VMC **peut** être en basse vitesse

Il ne décrit ni l'état réel de la VMC, ni l'action en cours, ni une promesse
temporelle. Il décrit uniquement **la nécessité métier instantanée**.

Il est la **composition** définie au §6.7. Il ne porte lui-même **aucun critère
propre** et **aucun état propre** (§2.4).

> **Titularité (§16).** Ce capteur porte la décision du **régime automatique**.
> Il demeure **calculé en permanence dans les deux régimes** ; en **régime
> manuel**, il n'est **pas exécutoire** — il vaut information (décision théorique
> d'Arsenal), l'autorité étant alors détenue par l'utilisateur.


---

## 4) Entrées métier

### 4.1 Humidité relative — mesures par pièce

Pièces surveillées :
- Salle de bain parents
- Salle de bain enfants
- Séjour

Chaque pièce est surveillée **individuellement**. Aucune agrégation, moyenne ou
valeur de synthèse ne peut se substituer à la mesure d'une pièce pour établir un
besoin local.

> **Paramètre ouvert §14.1.**

### 4.2 CO₂

Capteur : CO₂ séjour.

Frontières :
- **Entrée : 1000 ppm**
- **Libération : 800 ppm**

Ces deux valeurs sont des **décisions métier en vigueur**. Elles ne sont pas des
paramètres ouverts.

> **Note d'application.** Ces frontières préexistaient à la présente révision et
> traduisent une intention métier stable. Leur effet n'avait toutefois jamais été
> exercé, la frontière de libération n'étant pas consommée. La présente version
> les rend **effectivement opérantes**. L'effet attendu est consigné au §15.1.

### 4.3 Contexte d'aération — usage non décisionnel

`binary_sensor.aeration_preferable_etage` est une **évaluation composite de
l'opportunité d'une aération naturelle**, produite par un domaine distinct et
régie par son propre contrat.

**Il ne constitue une entrée décisionnelle d'aucun besoin de la VMC.** Il
n'intervient ni dans l'entrée d'un besoin, ni dans son maintien, ni dans sa
libération, ni dans sa reconstruction au redémarrage.

**Motif.** Ce capteur évalue l'opportunité d'ouvrir des fenêtres, à l'échelle
d'un volume et sur une échelle de temps longue. Il relève de O3. Le subordonner
à O1 et O2 contreviendrait à l'invariant de hiérarchie du §1.2.

Son affichage à titre d'information contextuelle reste admis (§10.5), sans
qu'aucune conséquence décisionnelle puisse en découler.

### 4.4 Mesure inexploitable — règles complètes

Une mesure **non exploitable** ne doit **jamais** être assimilée à une valeur
numérique de repli, ni produire silencieusement une libération.

> **Fondement (§1.3).** Une mesure inexploitable **ne prouve pas** que la
> condition de libération est satisfaite. Libérer un besoin sur une absence de
> mesure reviendrait à assimiler silencieusement `unknown` ou `unavailable` à
> `false`.

**Règles normatives :**

| # | Situation | Comportement |
|---|---|---|
| **1** | Mesure inexploitable, **besoin inactif** | Le besoin **reste inactif**. Aucun besoin n'est créé |
| **2** | Mesure inexploitable, **besoin actif** | Le besoin **reste actif**, **sans borne temporelle**, jusqu'au retour d'une mesure exploitable |
| **3** | **Retour** d'une mesure exploitable | Le besoin est **libéré si sa condition de libération est satisfaite** ; il **reste actif** dans le cas contraire |

**Invariants associés :**

- l'indisponibilité **ne vaut ni confirmation du besoin, ni preuve de sa
  disparition** ;
- l'indisponibilité **ne crée jamais** un besoin ;
- une autre voie, et une autre pièce, restent **évaluées indépendamment** : une
  pièce indisponible ne bloque pas l'évaluation des autres pièces ;
- l'indisponibilité doit être **exposée distinctement de l'état métier actif**
  (§10.2) : un besoin maintenu faute de mesure ne doit pas être présenté comme un
  besoin observé.

### 4.4 bis Profondeur temporelle insuffisante — situation distincte

> **Une profondeur temporelle insuffisante n'est pas une mesure inexploitable.**
> Les confondre est une non-conformité (§12.3).

Trois situations doivent être distinguées et ne jamais être traitées de la même
manière :

| # | Situation | Nature | Effet |
|---|---|---|---|
| **A** | **Mesure métier indisponible** | La grandeur elle-même est inexploitable | §4.4 s'applique intégralement |
| **B** | **Profondeur temporelle insuffisante** | La mesure est exploitable, mais l'observation glissante (§2.2 bis) n'a pas encore la profondeur requise | Le **critère dynamique** est **non calculable** ; le critère de niveau reste opérant |
| **C** | **Critère calculable mais non satisfait** | Tout est disponible ; l'évolution n'atteint pas la frontière | Le besoin n'est simplement pas déclenché par cette voie |

**Règles pour la situation B :**

- le critère dynamique **ne peut pas créer** de besoin tant que la profondeur est
  insuffisante ;
- il **ne révoque jamais** un besoin déjà actif — le maintien et la libération ne
  dépendent pas de lui (§2.2 bis) ;
- le **critère de niveau**, s'il est satisfait, **reste immédiatement opérant** ;
- l'état « non calculable faute de profondeur » doit être **explicable** (§10.2),
  et **distinct** de « calculable mais non satisfait » ;
- **aucune valeur inventée, aucun faux zéro, aucun repli silencieux** n'est
  autorisé pour combler l'absence de profondeur.

> Une profondeur insuffisante est une **incapacité temporaire à conclure sur une
> voie d'entrée**, jamais une information sur le besoin.

### 4.5 Contrepartie explicitement assumée

> **Une panne durable du capteur ayant établi un besoin peut maintenir la VMC en
> haute vitesse jusqu'au rétablissement d'une mesure exploitable.**

Cette contrepartie est **assumée**. Elle est la conséquence directe du principe
du §1.3, et elle est jugée préférable à une libération silencieuse fondée sur
une absence d'information.

Aucun dispositif de sortie de cette situation — borne temporelle, notification,
capteur de substitution, logique de repli — n'est introduit par le présent
contrat. Voir §12.4.

### 4.6 État sûr et retour en basse vitesse — distinction obligatoire

> **L'« état sûr » au sens de l'exécution physique (§13.6) et le retour en basse
> vitesse ne sont pas la même notion. Les confondre est une non-conformité
> (§12.3).**

- Le **fail-safe physique** (§13.6) répond à un **état de l'actionneur** invalide
  ou incertain. Il relève de la couche d'exécution et ne consulte aucun besoin.
- Une **perte de mesure** est une insuffisance d'**information métier**. Elle ne
  constitue **jamais**, en soi, un motif de retour en basse vitesse (§4.4).


---

## 5) Voies et besoins autonomes

### 5.1 Notion de besoin

Un **besoin** est une demande d'extraction élémentaire, caractérisée par :

- un **objet** propre ;
- une **frontière d'entrée** propre ;
- une **condition de maintien** propre ;
- une **frontière de libération** propre ;
- un **état booléen courant** propre (§2.2, §2.3) ;
- une capacité d'**exposition** propre (§10).

Une **voie** regroupe les besoins de même objet.

### 5.2 Invariants

- Les voies sont **autonomes** : aucune voie n'autorise, ne conditionne ni ne
  bloque une autre.
- Les besoins d'une même voie sont **autonomes entre eux** : un besoin de pièce
  n'en conditionne aucun autre.
- Les voies peuvent avoir des **critères internes différents**.
- Les voies produisent **la même action** : il n'existe qu'un régime renforcé.
- Aucune voie n'est **prioritaire** sur une autre. Le terme est proscrit : avec
  deux régimes seulement, il ne correspondrait à aucun effet opérant.
- L'état courant d'un besoin est **interne à ce besoin** et n'est lu par aucun
  autre besoin.

### 5.3 Voies définies

| Voie | Besoins élémentaires | État propre |
|---|---|---|
| **Humidité** | Un besoin **par pièce surveillée** | Un état booléen **par pièce** |
| **CO₂** | Un besoin unique (séjour) | Un état booléen |


---

## 6) Règles de décision

### 6.1 Principe général

Chaque besoin détermine, à chaque instant, s'il est **actif** ou **inactif**,
à partir de ses mesures courantes et de son état courant, selon les règles
ci-dessous et sous réserve du §4.4 lorsque la mesure est inexploitable.

### 6.2 Besoin humidité d'une pièce — entrée

Le besoin devient actif lorsque la pièce présente :

- un **niveau d'humidité élevé**,
- **et/ou** une **évolution locale significative** compatible avec une
  production rapide de vapeur.

**Obligations contractuelles :**

- un épisode local significatif **ne doit pas rester invisible** au seul motif
  que le niveau d'humidité reste sous une frontière fixe élevée ;
- la reconnaissance s'effectue **sur la mesure de la pièce**, jamais sur une
  agrégation ;
- la frontière d'entrée est **configurable** ;
- les conditions d'entrée doivent être **exposables** (§10.2).

**Critère d'évolution.** Lorsqu'une évolution locale est retenue comme condition
d'entrée, elle s'appuie sur l'observation glissante bornée du **§2.2 bis** et en
respecte toutes les limites. Elle **ouvre** le besoin ; elle ne le maintient ni
ne le libère (§6.3, §6.4). Si sa profondeur temporelle est insuffisante, le
**§4.4 bis** s'applique.

> **Paramètres ouverts §14.2.**

### 6.3 Besoin humidité d'une pièce — maintien

Le besoin **reste actif** tant que la pièce **n'est pas revenue à un état
suffisamment assaini**.

**Obligations contractuelles :**

- le maintien est une **condition d'état réévaluée en continu**, appliquée à
  partir de l'état courant du besoin (§2.2) ;
- il ne repose **ni sur une durée**, ni sur un instant de début, ni sur une
  valeur de pic, ni sur aucun historique de mesures ;
- il est rapporté à la **pièce concernée**, dont l'identité est préservée par la
  granularité d'état du §2.3 ;
- il ne dépend d'**aucun contexte d'aération globale** ;
- une durée d'exécution ne peut en aucun cas en tenir lieu (§8.3).

> **Paramètre ouvert §14.2** — la définition de « suffisamment assaini »
> conditionne conjointement le maintien et la libération.

### 6.4 Besoin humidité d'une pièce — libération

Le besoin est libéré lorsque la pièce est revenue à un état suffisamment
assaini, selon une frontière **distincte de celle de l'entrée**.

**Obligations contractuelles :**

- **bande morte obligatoire** : la frontière de libération est strictement moins
  exigeante que la frontière d'entrée, de sorte qu'aucun battement ne puisse
  résulter du bruit de mesure au voisinage d'une frontière unique ;
- la frontière de libération est **configurable** et **effectivement
  consommée** ; un paramètre de libération exposé mais non consommé constitue
  une non-conformité (§12.3) ;
- la libération dépend **exclusivement de la mesure de la pièce**, dans les
  termes précisés ci-dessous ;
- elle ne dépend d'**aucun contexte d'aération globale** ;
- elle exige une **mesure exploitable** (§4.4) ;
- elle est **distincte** de la temporisation d'exécution (§8.3).

#### Mesure comparée et point de comparaison

> La libération porte **exclusivement sur la mesure de la pièce** : c'est elle,
> et elle seule, qui est **comparée** à la frontière. La **valeur de la
> frontière** peut en revanche être **paramétrée** par une **mesure physique
> instantanée extérieure au logement**, dans les limites du **§7.4 bis**.

Cette faculté ne vaut que pour une **mesure physique brute**. Elle ne s'étend :

- **ni à la mesure d'une autre pièce** — ce serait une agrégation, prohibée par
  le §2.4 ;
- **ni à un verdict composite** relevant d'un objectif secondaire, dont le §4.3
  écarte nommément l'usage décisionnel.

**Ce que cette faculté ne change pas.** La grandeur comparée demeure la seule
mesure de la pièce. Le point de comparaison n'est pas une seconde condition :
c'est un paramètre. Aucune mémoire n'est introduite — le §2.2 n'est pas concerné.

> **Paramètre ouvert §14.2** — la largeur de la bande morte n'est pas arrêtée.
> **Paramètre ouvert §14.3** — aucun modulateur n'est retenu.

### 6.5 Voie humidité — agrégation

> **La voie humidité est active si au moins un besoin de pièce est actif.**

Cette agrégation est **pure** (§2.4) : elle ne détient aucun état et n'applique
aucune frontière propre.

### 6.6 Besoin CO₂ — entrée, maintien, libération

- **Entrée** : le besoin devient actif lorsque le CO₂ atteint ou dépasse
  **1000 ppm**.
- **Maintien** : le besoin reste actif tant que le CO₂ n'est pas repassé sous la
  frontière de libération.
- **Libération** : le besoin est libéré lorsque le CO₂ repasse strictement sous
  **800 ppm**, sur mesure exploitable.

Les deux frontières sont **effectivement consommées**. La bande morte du §6.4 et
les règles d'indisponibilité du §4.4 s'appliquent dans les mêmes termes.

### 6.7 Composition globale

> **La haute vitesse est requise si la voie humidité est active OU si le besoin
> CO₂ est actif.**

**Invariants de composition :**

- la composition est **pure** (§2.4) ;
- le retour en basse vitesse n'est requis que lorsque **plus aucune pièce et plus
  aucune voie** ne portent un besoin actif ;
- la composition est **explicable** : lorsque plusieurs besoins sont actifs, le
  système doit pouvoir restituer lesquels (§10.2).


---

## 7) Portée et contrepartie globale

### 7.1 Évaluation locale

Le besoin humidité est évalué, maintenu et libéré **par pièce**.

### 7.2 Action globale

Le moteur étant unique, **l'action porte sur l'ensemble du réseau**. Il n'existe
aucune extraction ciblée.

### 7.3 Contrepartie assumée

> **Une décision prise localement produit une action globale.** Servir un besoin
> constaté dans une seule pièce impose un régime renforcé à toutes les bouches,
> avec les contreparties acoustiques, thermiques et énergétiques associées.

Cette contrepartie est **explicitement assumée**. Elle est le prix de la
hiérarchie posée au §1.2, et ne peut être invoquée pour réintroduire une
condition d'autorisation contraire à cette hiérarchie.

### 7.4 Modulateurs admissibles et interdiction déguisée

Des contraintes thermiques, acoustiques ou énergétiques **peuvent** être admises
comme **informations** ou comme **modulateurs** d'une frontière.

> Un modulateur qui, dans une plage de conditions durables — une saison, une
> plage horaire récurrente, un régime météorologique courant — rendrait la voie
> humidité **inopérante**, constitue une **interdiction déguisée** et est
> contractuellement interdit.

Tout modulateur retenu doit être **borné** : il peut rendre le déclenchement plus
exigeant, jamais impossible.

> **Paramètre ouvert §14.3** — aucun modulateur n'est retenu à ce stade.

### 7.4 bis Modulateur de la frontière de libération

> **Une frontière de libération peut être modulée par une mesure physique
> instantanée extérieure au logement.**

**Motif.** Le régime ambiant d'une pièce humide dérive au cours de l'année. Une
frontière de libération fixe n'y conserve pas une signification constante : trop
basse, elle n'est jamais atteinte une partie de l'année ; assez haute pour être
atteinte, elle rend la voie humidité inopérante dans un autre régime — ce que le
§7.4 qualifie d'interdiction déguisée.

**Quatre conditions cumulatives :**

| # | Condition |
|---|---|
| **1** | **Bornage à double sens** — la frontière modulée demeure comprise entre deux valeurs fixes, **configurables** et **exposables** |
| **2** | **Ni immédiate, ni impossible** — le mécanisme ne doit, dans **aucune plage de conditions durables**, rendre la libération immédiate ni impossible |
| **3** | **Explicabilité** — la valeur courante de la frontière, la grandeur modulante et sa valeur courante sont **exposables** (§10.2) |
| **4** | **Indisponibilité** — si la grandeur modulante est inexploitable, la frontière est **non calculable** : le besoin actif est **maintenu** (§4.4), et la situation est **exposable** |

**Symétrie de l'interdiction déguisée.** Le §7.4 proscrit un modulateur qui
rendrait la voie humidité inopérante dans une plage de conditions durables. Le
contrôle vaut **dans les deux sens** :

- une libération **rendue immédiate** viderait le besoin de sa substance : il
  serait ouvert puis refermé sans qu'aucun assainissement ait eu lieu ;
- une libération **rendue impossible** immobiliserait le besoin.

> **Les deux constituent une interdiction déguisée** au sens du §7.4, et sont
> contractuellement interdites.

**Garde d'indisponibilité durable.** Une garde de libération **peut** être
définie pour une indisponibilité durable de la grandeur modulante. Elle **ne
peut pas** prendre la forme d'une temporisation tenant lieu de condition métier,
ce que le §8.3 interdit.

**Aucune mémoire.** La frontière modulée est une **fonction de l'état
instantané**. Elle n'introduit ni mémoire d'épisode, ni historique de mesures,
ni compteur, ni timer : le **§2.2 n'est pas concerné**.

> **Paramètre ouvert §14.3** — la grandeur modulante, la loi de modulation et
> ses bornes ne sont pas arrêtées.


---

## 8) Application de la décision

### 8.1 Déclenchement

Toute transition d'état du capteur décisionnel déclenche une réévaluation
immédiate de l'application.

### 8.2 Politique temporelle

- Passage en **haute vitesse** : immédiat
- Retour en **basse vitesse** : différé par une **durée minimale configurable**
  **en régime automatique** ; **immédiat en régime manuel** (§8.3, §16.5)

### 8.3 Nature exécutive de la durée minimale

> **La durée minimale est une règle d'exécution. Elle ne définit aucun besoin.**

Elle existe pour protéger le matériel et éviter les commutations rapprochées.

**Invariants :**

- elle peut **différer** un retour en basse vitesse ; elle ne peut jamais
  **prolonger un besoin** ni en **créer** un ;
- elle ne peut **ni remplacer, ni compenser, ni tenir lieu** de la condition
  métier de libération (§6.4) ;
- elle n'apparaît pas dans la décision métier ;
- toute nouvelle demande d'activation annule un retour différé en cours ;
- elle s'applique au **seul régime automatique** : elle protège la **boucle
  automatique** contre les commutations rapprochées. En **régime manuel**, la
  descente est **immédiate** (§16.5, §16.1) — la consigne de l'utilisateur, qui
  reprend l'autorité, n'est ni différée ni bloquée par ce paramètre ;
- une durée **illisible** n'est jamais remplacée par une valeur : en régime
  automatique, la descente est **suspendue** et la vitesse courante conservée.
  `binary_sensor.parametres_invalides_vmc` en expose la cause. La suspension
  prend fin dès que la durée **redevient lisible**, sans attendre une nouvelle
  transition de la décision ;
- la durée minimale est comptée **depuis la transition de la décision**. Quand
  elle redevient lisible, seul le **temps restant** est attendu : la descente est
  immédiate s'il est écoulé. Après un démarrage avec une durée illisible,
  l'instant de la transition est perdu : le compte repart du démarrage.

| Niveau | Question |
|---|---|
| Décision métier | Le besoin persiste-t-il ? |
| Exécution | La commutation est-elle autorisée, ou temporairement différée ? |

### 8.4 Correspondance décision / état physique

- décision `ON` → la VMC doit être en **haute vitesse**
- décision `OFF` → la VMC doit être en **basse vitesse**

Toute divergence doit être corrigée automatiquement, dans les limites de la
politique temporelle du §8.2. Un retour différé légitime n'est **pas** une
divergence.

**Retour des relais.** Une décision prise pendant que les relais sont
indisponibles n'a pas pu être appliquée. À leur retour, stable depuis 5 s, la
décision exécutoire **courante** est appliquée **une fois**, par le chemin
canonique (§16.2), dans les deux régimes. La montée est immédiate ; la descente
automatique attend le **temps restant** de la durée minimale (§8.3). Si cet ordre
se perd, le retour des relais ne le répète pas : l'état est signalé (§13.10).

> **Limite connue.** Si **un seul** des deux relais n'obéit plus, le fail-safe
> (§13.6) et la récupération (§16.5) prennent la suite, comme sur toute
> transition. En montée, ils peuvent alors se répondre sans fin, sans qu'aucun
> état dure assez pour être signalé. Ce comportement est antérieur à cette règle
> et n'est pas traité ici.

**Sens unique de la correspondance.** Cette correspondance décrit ce que
l'exécution doit produire à partir de la décision. Elle **n'autorise jamais** la
lecture inverse : l'état de l'actionneur ne peut alimenter la décision (§2.1,
§2.2).

> **Titularité (§16).** L'application applique la décision **exécutoire du
> titulaire courant**. En **régime automatique**, c'est la correspondance
> ci-dessus. En **régime manuel**, elle **s'abstient** d'appliquer la décision
> automatique : la commande exécutoire est celle de l'utilisateur, portée par le
> **même écrivain** (§13.1, §16.2). Comportement attendu, non conception runtime.


---

## 9) Résilience et déterminisme

### 9.1 Comportement au redémarrage et au rechargement

> **Après redémarrage ou rechargement, chaque besoin restaure son état minimal
> puis le confronte immédiatement aux mesures courantes. Hors de la bande morte,
> les mesures déterminent entièrement l'état ; dans la bande morte, l'état
> restauré est conservé.**

**Règles normatives :**

| # | Condition | État résultant |
|---|---|---|
| **1** | La mesure courante atteint ou dépasse la **frontière d'entrée** | Le besoin est **actif**, indépendamment de l'état restauré |
| **2** | La mesure courante satisfait la **frontière de libération** | Le besoin est **inactif**, indépendamment de l'état restauré |
| **3** | La mesure courante se situe **dans la bande morte** | Le besoin **conserve son état restauré** |
| **4** | **Aucun état valide ne peut être restauré** | Le besoin est **initialisé inactif**. L'exposition de cette origine est **conditionnée au porteur d'état** (§9.1 quater) |

**Invariants :**

- la restauration **ne constitue pas une mémoire d'épisode** : elle porte
  exclusivement sur l'**état booléen minimal** nécessaire à l'hystérésis (§2.2).
  Elle ne restaure ni instant, ni durée, ni valeur, ni historique ;
- la restauration **n'a jamais autorité contre une mesure courante située hors
  de la bande morte** — les cas 1 et 2 priment inconditionnellement. Une
  implémentation où l'état restauré l'emporterait sur une mesure déterminante
  constitue une non-conformité (§12.3) ;
- pour la voie humidité, l'état est restauré **par pièce** (§2.3), afin de
  préserver l'identité de la pièce à l'origine du besoin ;
- si la mesure est **inexploitable** au redémarrage, le §4.4 s'applique à partir
  de l'état restauré ;
- aucune restauration ne concerne les niveaux d'agrégation, qui n'ont pas d'état
  (§2.4).

#### 9.1 quater Origine d'un état initialisé inactif

> **Lorsqu'aucun état restaurable n'existe, le besoin est initialisé inactif.
> Si le porteur ne permet pas de distinguer cet état d'un état inactif restauré,
> cette origine peut rester non exposée. Aucune information de reconstruction ne
> doit être fabriquée ou inférée.**

**Ce que cette clause admet.** Un porteur booléen restauré nativement présente,
en l'absence d'état restaurable, la **même valeur** qu'un état inactif
légitimement restauré. L'origine du `inactif` n'est alors **pas observable**, et
le §10.2 exigence 10 ne peut pas être servi pour ce cas.

**Ce qu'elle n'admet pas.**

| Interdit | Motif |
|---|---|
| **Fabriquer** une information de reconstruction | un indicateur qui ne peut pas se déclencher affiche en permanence une absence **non établie** : c'est une affirmation, pas une exposition |
| **Inférer** l'origine à partir d'un délai, d'un compteur ou d'un historique | ce serait reconstituer une mémoire d'épisode, prohibée par le §2.2 |
| Étendre la dispense **au-delà de cette origine** | l'état du besoin, ses conditions et ses frontières demeurent exposables sans réserve (§10.2) |

> **La dispense porte sur une origine non observable, jamais sur une
> observation que l'on renoncerait à exposer.** Si un porteur rendant cette
> origine distinguable était retenu, l'exigence 10 redeviendrait pleinement
> applicable — la clause décrit une **limite du porteur**, non une tolérance de
> principe.

**Prescription inchangée.** Le comportement du §9.1 cas 4 — besoin **initialisé
inactif** — demeure obligatoire et n'est en rien assoupli.

#### 9.1 bis Observation glissante au redémarrage

> **L'observation glissante du §2.2 bis n'est pas persistée.** Aucun état
> calculé, aucune conclusion, aucun besoin dérivé d'elle ne survit au
> redémarrage.

**Ce qui est interdit, et ce qui ne l'est pas.** L'interdiction porte sur la
**persistance de l'observation elle-même** — reporter au-delà du redémarrage une
valeur de référence, une évolution calculée ou une conclusion. Elle ne porte pas
sur la **provenance** des mesures qui remplissent la fenêtre.

| Situation au redémarrage | Comportement |
|---|---|
| **Besoin restauré actif** | Conserve son état selon §9.1. Il reste gouverné par les règles de **maintien** (§6.3) et de **libération** (§6.4). **L'absence de profondeur ne le révoque pas** |
| **Besoin inactif** | Le **critère dynamique ne peut pas l'activer** tant que la profondeur est insuffisante (§4.4 bis, situation B) |
| **Critère de niveau satisfait** | Reste **immédiatement opérant**, indépendamment de la profondeur |

#### 9.1 ter Reconstitution de la fenêtre depuis l'historique enregistré

> **Une fenêtre glissante peut être reconstituée à partir de mesures déjà
> enregistrées.** Elle peut donc être **pleine dès le démarrage**, sans que cela
> constitue une persistance au sens du §9.1 bis.

Cette faculté est **admise sous quatre conditions cumulatives** :

| # | Condition |
|---|---|
| **1** | la reconstitution ne porte que sur des **mesures réellement enregistrées** de la **même grandeur** et de la **même pièce**. Aucune valeur n'est fabriquée, extrapolée ni substituée |
| **2** | elle demeure **bornée par la fenêtre nominale** du §2.2 bis. Une reconstitution excédant cette fenêtre serait un **historique**, prohibé par le §2.2 |
| **3** | la **profondeur temporelle réellement disponible** demeure exposée (§10.2, exigence 12), et le critère dynamique demeure **non calculable** tant qu'elle est insuffisante (§4.4 bis) |
| **4** | la fenêtre reconstituée **ne révoque aucun besoin restauré** et **ne crée aucun besoin** qu'une fenêtre remplie en fonctionnement n'aurait pas créé |

> **Pourquoi ce n'est pas une mémoire d'épisode.** Une fenêtre reconstituée ne
> restitue **ni instant de début, ni durée écoulée, ni valeur de pic, ni état
> antérieur du besoin**. Elle ne restitue que ce que le §2.2 bis autorise déjà à
> observer en fonctionnement : la **mesure de la pièce sur une durée bornée**.
> Le §2.2 n'est pas concerné.

**Effet sur les invariants du §9.1 bis.** Une fenêtre pleine au démarrage
**renforce** les deux premiers invariants plutôt qu'elle ne les affaiblit : elle
ne fait perdre aucun besoin restauré, et le risque qu'elle crée un faux besoin
est **borné par la condition 4**, la fenêtre étant identique à celle qu'un
fonctionnement continu aurait produite.

**Le tableau du §9.1 bis demeure applicable** : il décrit le comportement en
**profondeur insuffisante**, situation qui subsiste lorsque l'historique
enregistré ne couvre pas la fenêtre nominale.

**Invariants :**

- le remplissage de l'observation **ne fait perdre aucun besoin restauré** ;
- il **ne crée aucun faux besoin** ;
- l'indisponibilité temporaire du critère dynamique est **exposable** (§10.2) et
  ne se confond ni avec une mesure indisponible, ni avec un critère non satisfait
  (§4.4 bis) ;
- aucune valeur de remplissage n'est fabriquée pour accélérer la disponibilité du
  critère.

### 9.2 Déterminisme

À contexte identique — mesures courantes et états de besoins identiques — la
décision est identique et l'application converge vers le même état.

### 9.3 Absence d'état résiduel étranger

Aucun état ne survit à un rechargement en dehors des états booléens de besoin
définis au §2.3.

### 9.4 Régime d'autorité au redémarrage (renvoi §16)

Le **titulaire de l'autorité** (automatique ou manuel) relève de l'état
déterministe reconstruit au redémarrage : après reboot ou reload, le régime est
**conforme au titulaire précédemment établi**, **sans reprise silencieuse** par
Arsenal. Le **mécanisme technique de persistance n'est pas figé** par le présent
contrat.


---

## 10) Explicabilité, diagnostic et preuve

### 10.1 Principe

> Le remplacement d'un verdict composite unique par des besoins autonomes **ne
> doit pas produire plusieurs opacités à la place d'une**.

L'explicabilité est une **obligation contractuelle**, non un agrément.

### 10.2 Exigences d'exposition

Le système doit pouvoir exposer, au niveau métier ou diagnostique approprié :

| # | Élément | Portée |
|---|---|---|
| 1 | l'**état actuel** du besoin | par besoin |
| 2 | la **condition actuelle justifiant son entrée** | par besoin |
| 3 | la **condition actuelle justifiant son maintien** | par besoin |
| 4 | la **condition actuelle justifiant sa libération** | par besoin |
| 5 | les **valeurs mesurées** utilisées | par besoin |
| 6 | les **frontières réellement utilisées** | par besoin |
| 7 | la **pièce à l'origine** du besoin | voie humidité |
| 8 | l'état d'**indisponibilité ou d'abstention**, distinct de l'état métier actif | par besoin |
| 9 | la **composition globale** lorsque plusieurs besoins sont actifs | global |
| 10 | la **situation de reconstruction** lorsqu'aucun état n'a pu être restauré (§9.1, cas 4) — **sauf si le porteur d'état ne rend pas cette origine distinguable** (§9.1 quater) | par besoin |

**Exigences propres à l'observation glissante** (§2.2 bis), lorsqu'un critère
d'évolution est retenu. Le système doit pouvoir exposer ou rendre disponible au
diagnostic :

| # | Élément |
|---|---|
| 11 | **durée nominale** de la fenêtre |
| 12 | **profondeur temporelle réellement disponible** |
| 13 | **valeur courante** |
| 14 | **valeur de référence** utilisée |
| 15 | **évolution calculée**, si calculable |
| 16 | **frontière d'évolution** configurée |
| 17 | statut **calculable / non calculable** |
| 18 | condition dynamique **satisfaite / non satisfaite** |
| 19 | **raison de non-calculabilité**, le cas échéant |

> L'affichage de l'historique brut en UI n'est **pas** exigé. Ce qui est exigé,
> c'est que l'on puisse établir **pourquoi** le critère dynamique conclut, ou
> pourquoi il ne peut pas conclure.

**Exigences propres à un modulateur de la frontière de libération** (§7.4 bis),
lorsqu'un tel modulateur est retenu. Le système doit pouvoir exposer ou rendre
disponible au diagnostic :

| # | Élément |
|---|---|
| 20 | la **grandeur modulante** employée |
| 21 | sa **valeur courante** |
| 22 | la **valeur courante de la frontière** de libération qui en résulte |
| 23 | les **bornes** entre lesquelles cette frontière demeure |
| 24 | le statut **calculable / non calculable** de la frontière, et sa raison |

> Un besoin **maintenu parce que la frontière n'est pas calculable** (§7.4 bis,
> condition 4) doit être distinguable d'un besoin dont la condition de
> libération est **calculée et non satisfaite**. Les confondre dans l'exposition
> est une non-conformité (§12.3).

La répartition entre niveau métier et niveau diagnostique relève de
l'architecture et n'est pas fixée ici.

**Exigence 8 — précision.** Un besoin **maintenu faute de mesure exploitable**
(§4.4, cas 2) doit être distinguable d'un besoin **observé**. Les deux sont
`actif`, mais l'un repose sur une observation et l'autre sur l'absence de preuve
de libération. Les confondre dans l'exposition est une non-conformité (§12.3).

### 10.3 Nature des motifs

> **Un motif décrit une condition d'état actuellement satisfaite. Il ne raconte
> pas un événement passé.**

Un motif formulé comme un récit — ce qui s'est produit, quand, pendant combien de
temps — réintroduirait une mémoire d'épisode prohibée par §2.2.

**Cas de l'état de besoin.** L'état courant d'un besoin peut être **exposé** en
tant qu'état (exigence 1). Il ne doit pas être présenté comme un **motif** :
« le besoin était actif » n'est pas une condition, c'est un récit. En revanche,
« la mesure se situe dans la bande morte et l'état est conservé » **est** une
condition actuellement satisfaite, et constitue un motif recevable.

### 10.4 Fidélité des frontières exposées

> Toute frontière exposée à l'utilisateur, sous forme de réglage ou d'affichage,
> doit être **celle que le système consomme effectivement**.

Un réglage affiché, validé ou modifiable sans effet sur le comportement
constitue une **non-conformité contractuelle**, y compris lorsque la valeur
elle-même traduit une intention métier légitime.

### 10.5 Restitution du contexte non décisionnel

Une information contextuelle sans rôle décisionnel — dont le contexte d'aération
(§4.3) — peut être affichée, à condition d'être **présentée comme telle** et de
ne pouvoir être confondue avec une condition d'autorisation.

### 10.6 Observabilité du non-déclenchement

Le système doit permettre de comprendre **pourquoi la haute vitesse n'est pas
requise** à un instant donné, au même titre que pourquoi elle l'est. Une inaction
inexplicable est une non-conformité au §10.1.


---

## 11) Capteur d'intention (diagnostic humain)

### 11.1 Rôle

`sensor.vmc_intention` fournit une **traduction sémantique lisible** de la
décision métier, destinée à l'UI, au diagnostic et à la compréhension humaine.

Il ne décide rien, n'influence rien, et ne constitue pas une source de vérité.

### 11.2 Contenu

Il expose une intention synthétique et une **cause dominante** exprimée selon
§10.3.

**Invariant de non-divergence.** Toute cause exposée doit être **calculée à
partir des mêmes grandeurs, des mêmes frontières et des mêmes états que la
décision**. Une approximation retenue pour la lisibilité, susceptible de diverger
de la décision réelle, est **interdite** : elle produirait une explication fausse
d'un comportement correct.


---

## 12) Périmètre exclu

### 12.1 Exclusions permanentes

- apprentissage ou auto-ajustement des frontières,
- contrôle de panne moteur,
- action corrective automatique sur divergence d'état réel,
- pilotage multi-vitesses (> 2),
- logique prédictive.

### 12.2 Précision sur la logique prédictive

L'exclusion vise l'**anticipation d'un besoin non constaté** — extrapolation,
modèle, apprentissage.

Elle **ne vise pas** la reconnaissance d'une **évolution mesurée** au sens du
§6.2 : constater qu'une grandeur mesurée évolue est une observation du présent,
non une prédiction.

### 12.3 Non-conformités caractérisées

- une frontière de libération exposée mais non consommée (§6.4, §10.4) ;
- une mesure inexploitable traitée comme une valeur numérique (§4.4) ;
- la libération d'un besoin actif sur mesure inexploitable (§4.4, cas 2) ;
- la confusion entre état sûr physique et retour en basse vitesse sur perte de
  mesure (§4.6) ;
- un état restauré l'emportant sur une mesure courante hors bande morte (§9.1) ;
- un état humidité conservé au seul niveau de la voie ou de la composition, sans
  granularité par pièce (§2.3) ;
- un état détenu par un niveau d'agrégation (§2.4) ;
- un besoin maintenu faute de mesure présenté comme un besoin observé (§10.2) ;
- une observation glissante dont une **conclusion, une valeur de référence ou
  une évolution calculée** est **persistée au redémarrage** (§9.1 bis) ;
- une fenêtre **reconstituée au-delà de la fenêtre nominale**, ou remplie de
  **valeurs fabriquées**, extrapolées ou substituées (§9.1 ter) ;
- une frontière de libération modulée **non bornée**, ou rendant la libération
  **immédiate** ou **impossible** dans un régime durable (§7.4 bis) ;
- la libération d'un besoin actif alors que la **grandeur modulante** est
  inexploitable (§7.4 bis, condition 4) ;
- un besoin maintenu faute de **frontière calculable** présenté comme un besoin
  dont la condition de libération est calculée et non satisfaite (§10.2) ;
- une observation glissante participant au **maintien** ou à la **libération**
  d'un besoin (§2.2 bis) ;
- une grandeur dérivée de l'observation glissante **survivant à l'entrée** dans
  le besoin (§2.2 bis) ;
- une **profondeur temporelle insuffisante traitée comme une mesure
  inexploitable**, ou l'inverse (§4.4 bis) ;
- une **valeur fabriquée** pour combler une profondeur insuffisante (§4.4 bis) ;
- un besoin **révoqué** au motif que le critère dynamique est devenu non
  calculable (§9.1 bis) ;
- une information de **reconstruction fabriquée ou inférée**, notamment un
  indicateur qui ne peut pas se déclencher, ou une origine déduite d'un
  délai, d'un compteur ou d'un historique (§9.1 quater) ;
- un besoin subordonné à un critère relevant de O3 (§1.2, §4.3) ;
- une durée d'exécution tenant lieu de condition de libération (§8.3) ;
- une décision lisant l'état physique de l'actionneur (§2.1, §8.4) ;
- un état de besoin exposé comme motif (§10.3) ;
- un motif exposé divergent de la décision réelle (§11.2) ;
- une inaction non explicable (§10.6).

### 12.4 Dispositifs volontairement non traités à ce stade

Les dispositifs suivants **ne sont pas introduits** par le présent contrat :

- borne temporelle ou expiration d'un besoin maintenu faute de mesure ;
- notification liée à une indisponibilité prolongée ;
- capteur de substitution ;
- logique de repli sur une autre grandeur.

> Ces dispositifs ne sont **ni exclus par principe, ni requis**. Ils relèveront
> de l'analyse d'impact technique et devront être **justifiés séparément**, au
> regard de la contrepartie assumée au §4.5. Leur absence est un choix, non un
> oubli.

Cette sous-section se distingue du §12.1 : les exclusions permanentes y sont
définitives, celles-ci sont **différées**.


---

## 13) Exécution physique (invariants matériels)

### 13.1 Modèle physique

La VMC est pilotée via deux relais exclusifs :

- `switch.vmc_l1` : vitesse haute
- `switch.vmc_l2` : vitesse basse

Ces relais commandent directement le moteur de la VMC.

### 13.2 États physiques autorisés

- **Basse vitesse** : `vmc_l2 = ON`, `vmc_l1 = OFF`
- **Haute vitesse** : `vmc_l1 = ON`, `vmc_l2 = OFF`

### 13.3 États physiques interdits

- `vmc_l1 = ON` **ET** `vmc_l2 = ON` → conflit électrique potentiel
- `vmc_l1 = OFF` **ET** `vmc_l2 = OFF` → absence de ventilation non conforme

La VMC est un **sélecteur de régime permanent** :

> **Type : sélecteur binaire obligatoire**
> **Domaine : {basse, haute}**
> **Contrainte : fonctionnement permanent 24/7**

L'état « VMC éteinte » n'existe pas dans ce système.

> **Trois niveaux distincts (§16).** Ne pas amalgamer : (a) la **protection
> physique XOR** (jamais deux relais actifs) — impérative matérielle ; (b)
> l'**invariant fonctionnel de ventilation permanente** — le logement reste
> ventilé, **non tranché** comme simple politique négociable ; (c) la **politique
> de sélection basse / haute** — couche négociable où s'exerce l'autorité. La
> surface de commande, automatique comme manuelle, est le domaine `{basse,
> haute}` ; l'**arrêt n'y figure pas** et son admissibilité n'est pas tranchée
> (§16.3, §16.5).

### 13.4 Invariant physique

À tout instant : **exactement un relais actif** — `vmc_l1 XOR vmc_l2 = TRUE`.

### 13.5 Tolérance transitoire de bascule

Lors d'une transition, le système peut traverser un état transitoire très bref où
`vmc_l1 = OFF` et `vmc_l2 = OFF`, uniquement si :

- il résulte d'une bascule séquentielle normale entre deux états valides,
- sa durée est strictement bornée par le temps d'exécution des commandes,
- il ne constitue ni un état stable, ni un état de repos.

> **L'état `vmc_l1 = ON` et `vmc_l2 = ON` est strictement interdit à tout
> instant, y compris de manière transitoire.**

### 13.6 Politique de correction (fail-safe physique)

En cas d'état **physique** invalide ou incertain, le système force immédiatement
le retour en **basse vitesse**, considéré comme état sûr.

> Cette politique porte sur l'**état de l'actionneur**. Elle ne s'applique pas à
> une perte de mesure métier (§4.6), et ne consulte aucun besoin.

> **Statut (§16).** Ce fail-safe est une **protection impérative active dans les
> deux régimes** (automatique et manuel). Il borne l'espace des commandes
> exécutables ; il ne constitue **pas** une reprise d'autorité.

### 13.7 Source de vérité

Les relais ne constituent pas une source de vérité métier. L'état métier est
défini exclusivement par `binary_sensor.vmc_haute_vitesse_requise`. Les relais
sont des **effecteurs passifs**, sans autorité décisionnelle.

### 13.8 Idempotence d'exécution

L'application d'un état est idempotente.

### 13.9 Résilience au redémarrage

Après redémarrage ou perte d'état, la couche d'exécution converge automatiquement
vers un état physique valide, sans dépendre d'un état mémoire préalable. Cette
convergence est indépendante de la restauration décisionnelle du §9.1.

### 13.10 Observabilité minimale

Le système peut exposer un indicateur de cohérence entre l'état attendu et l'état
physique réel. Cet indicateur ne participe pas à la décision et ne déclenche
aucune action corrective.

Pendant une fenêtre de retour différé (§8.2), une divergence temporaire entre
décision `OFF` et état physique haute vitesse est **normale et attendue**.

**Alerte persistante.** Une même notification persistante signale l'un de ces
deux états quand il dure depuis 3 minutes, sans envoi mobile ni action
corrective :

- l'état physique ne suit pas la décision exécutoire, hors retour différé ;
- la VMC est **à l'arrêt** : ses deux relais sont ouverts (§13.3). Ce motif vaut
  dans les deux régimes, et même si la décision exécutoire est indisponible.

Elle disparaît avec l'état. Après un démarrage, un état toujours vrai est signalé
dès la stabilité du système. Un relais **illisible** n'est pas un arrêt (§16.2).
Deux relais **fermés** ne sont pas couverts par cette alerte, **par décision du
propriétaire du 2026-12-28** : Arsenal reste un système silencieux.


---

## 14) Paramètres restant à calibrer

Aucun arbitrage métier ne demeure ouvert. Les points ci-dessous sont des
**paramètres de calibration** : des valeurs ou des formules **non encore
arrêtées**, qui ne peuvent être tranchées implicitement par l'implémentation.

> **À ne pas confondre** avec les **effets attendus à vérifier** (§15), qui
> concernent des décisions **déjà prises** dont la conséquence observable reste
> à confirmer sur le terrain. Un effet à vérifier n'est pas un paramètre ouvert.

### 14.1 Périmètre des pièces surveillées

La liste du §4.1 reflète l'état actuel et doit être confirmée.

### 14.2 Voie humidité — formule et frontières

Ne sont **pas** arrêtés :
- la formule de reconnaissance du besoin ;
- la hauteur de la frontière de niveau ;
- les paramètres d'un éventuel critère d'évolution ;
- la **durée nominale de l'observation glissante** (§2.2 bis) ;
- la **frontière d'évolution** ;
- la **profondeur minimale** requise pour juger le critère calculable ;
- la combinaison entre niveau et évolution ;
- la définition de « suffisamment assaini » ;
- la largeur de la bande morte ;
- le caractère **commun ou différencié par pièce** de ces paramètres.

> **Interdiction explicite.** Les valeurs actuellement en vigueur dans
> l'implémentation ne valent pas décision. Elles ne doivent pas être reconduites
> par défaut au motif qu'elles existent.

**Conséquence du §9.1.** La largeur de la bande morte détermine directement la
fréquence des situations de conservation d'état au redémarrage : plus la bande
est large, plus souvent l'état restauré prévaudra.

### 14.3 Modulateurs

Aucun modulateur n'est retenu à ce stade. Tout modulateur ultérieur devra
respecter le §7.4.

**Modulateur de la frontière de libération.** Le §7.4 bis rend un tel modulateur
**admissible**. Ne sont **pas** arrêtés :

- la **grandeur modulante** ;
- la **loi de modulation** et ses coefficients ;
- les **bornes** entre lesquelles la frontière modulée demeure ;
- le comportement de la **garde d'indisponibilité durable**.

> **L'admissibilité n'est pas une obligation.** Aucun modulateur n'est retenu
> tant qu'aucun n'est calibré.

### 14.4 Durée minimale d'exécution

La valeur de la durée minimale (§8.2) devra être réexaminée une fois la condition
métier de libération définie, les deux ayant été jusqu'ici confondues dans les
faits.


---

## 15) Effets attendus à vérifier

Cette section ne contient **aucun paramètre ouvert**. Elle consigne les
conséquences observables de décisions **déjà arrêtées**, dont la vérification
relève de la validation runtime.

### 15.1 Exercice effectif des frontières CO₂

Les frontières du §4.2 sont **confirmées** et ne sont pas à recalibrer. Leur
exercice effectif produira toutefois un changement de comportement observable,
consigné ici comme **attendu** :

- **moins d'épisodes** de haute vitesse, mais **plus longs** ;
- ordre de grandeur simulé sur 21 jours d'historique réel : passage d'environ
  25 heures à environ **58 heures** de haute vitesse, et de 19 à 8 épisodes.

> **Limites méthodologiques** : la simulation ne modélise ni la durée minimale
> d'exécution, ni les règles d'indisponibilité du §4.4, ni la restauration du
> §9.1. C'est un **ordre de grandeur**, non une prévision, établi sur un
> historique estival de 21 jours.

**Obligation de vérification.** Un écart substantiel entre le comportement
observé et cet ordre de grandeur devra être **expliqué avant clôture**. Un tel
écart ne remet pas en cause les frontières : il signale que le modèle d'impact
était incomplet, et doit être compris comme tel.

> **Vérification (2026-08-11) — obligation discharge.** L7.6 ayant historisé la
> chaîne de décision, l'effet a été mesuré hors ligne sur ~19 j postérieurs au
> déploiement (analyse `arsenal-runtime/analyses/c35_l8_l9_effet_20260811`) :
> régime observé **~25,6 h ramenées à 21 j, 13 épisodes**, contre les ~58 h / 8
> épisodes de l'ordre de grandeur ci-dessus. **Écart substantiel (−56 % d'heures,
> plus d'épisodes), expliqué** : le modèle de simulation **surestimait** — charge
> CO₂/humidité estivale faible et ventilation naturelle d'été écrêtant la demande ;
> la voie CO₂ séjour est bien le moteur dominant (8/13 montées). **Confirmation
> terrain opérateur** : la VMC répond désormais aux douches d'été, ce qu'elle ne
> faisait pas. Les **frontières du §4.2 sont maintenues** (l'écart ne les vise
> pas, conformément au paragraphe ci-dessus).


---

## 16) Autorité de domaine — régimes automatique et manuel (pilote C36)

> **Portée.** Cette section instancie pour la VMC la doctrine transverse
> [`autorite_de_domaine.md`](../architecture/03_doctrines/autorite_de_domaine.md).
> Elle définit des **vérités, responsabilités et comportements attendus** ; elle
> **ne conçoit aucun** helper, automation, UI ni détail d'implémentation, et **ne
> fige aucun type ni identifiant**. En cas de divergence sur la titularité, la
> doctrine fait foi. Cette évolution est **orthogonale** à la mise en conformité
> v2.4 (§14, §15) : elle porte sur la **titularité de l'autorité**, non sur la
> qualité de la décision automatique.

### 16.1 Principe et titulaires

À un instant donné, l'autorité décisionnelle de la VMC est détenue par **un seul
titulaire** :

- **Régime automatique** — le titulaire est **Arsenal** ;
- **Régime manuel** — le titulaire est l'**utilisateur**.

Formule directrice : **unicité de l'autorité, révocabilité de sa délégation**.
L'unicité porte sur le fait qu'**un seul titulaire décide** à chaque instant,
jamais sur son identité. Il n'existe **jamais** deux décideurs concurrents, ni de
priorité floue entre une décision Arsenal et une décision utilisateur.

### 16.2 Décision exécutoire, écrivain unique, chemin canonique

- Il existe, à chaque instant, **une seule décision exécutoire**.
- L'**écrivain unique** vers l'équipement est la **couche d'exécution existante**
  (`script.vmc_haute_vitesse` / `script.vmc_basse_vitesse`, §13.1, §8), **dans les
  deux régimes**. Aucune commande **directe** des relais (`switch.vmc_l1` /
  `switch.vmc_l2`) en parallèle de ce chemin canonique n'est admise.
- `binary_sensor.vmc_haute_vitesse_requise` (§3.1) demeure **calculé en
  permanence dans les deux régimes**. En **régime manuel** il est **non
  exécutoire** : il vaut **information** (décision théorique d'Arsenal) et **n'est
  pas consommé** par l'application (§8).
- **Veto pollution (§17).** En **régime automatique**, la décision exécutoire vaut
  *haute vitesse requise **ET NON** veto pollution*. En **régime manuel**, la
  consigne souveraine s'applique et le veto ne s'exerce pas (§17).

**Disponibilité stricte de la décision exécutoire — aucun fallback métier.** La
décision exécutoire n'est **valide** que si le **titulaire** porte une valeur
valide (`automatique` ou `manuel`) **et** que la source qu'il désigne est valide
(en automatique, la décision auto ; en manuel, la consigne). À défaut, la décision
exécutoire est **indisponible**. Un état `unknown`/`unavailable` **ne vaut** ni
`automatique`, ni `basse`, ni absence de besoin — aucune valeur n'est substituée.

- Lorsque la décision exécutoire est **indisponible**, l'application **s'abstient**
  (aucune commande) ; le physique **conserve son dernier régime valide**. La
  ventilation permanente (§16.5-b) est préservée par l'**inertie physique** et le
  **fail-safe XOR**, **jamais** par un repli métier vers la basse vitesse.
- La **cause d'indisponibilité** de la décision exécutoire (titulaire, consigne ou
  décision théorique) est **exposée** au diagnostic — **aucune cause muette**.
  L'**indisponibilité physique** des relais relève d'un autre porteur : elle est
  surfacée **directement sur les entités relais** (`switch.vmc_l1` /
  `switch.vmc_l2`) et par la **cohérence physique** (§13.4, §13.10), et **non** par
  une cause portée par la conformité — dont la disponibilité dépend précisément de
  la lisibilité des relais.

### 16.3 Surface de commande manuelle

- La surface de commande manuelle est **strictement** `{basse, haute}` — les deux
  régimes physiques valides du §13.2.
- L'**arrêt n'est pas exposé** en régime manuel. Son éventuelle admissibilité
  **n'est pas tranchée** par le présent pilote (voir §16.5, niveau b).

### 16.4 Transitions, restitution, redémarrage

**Principes.** Le **changement de titulaire** est **explicite, observable et
déterministe**. **Aucune reprise silencieuse** par Arsenal. Une **expiration** de
la délégation est **admise par la doctrine transverse** mais **n'est pas une
capacité requise** de ce pilote.

**Entrée en manuel — atomique et supervisée.** L'entrée en régime manuel est
portée par une **primitive backend supervisée**, jamais par une écriture
indépendante des vérités depuis l'UI. Elle procède **dans cet ordre** :

1. **valider** la consigne demandée (`basse` ou `haute`) — à défaut : abstention et
   cause exposée, aucune écriture ;
2. **écrire la consigne** ;
3. **transférer l'autorité** à l'utilisateur (titulaire → manuel) ;
4. **convergence** par la décision exécutoire unique.

L'écriture de la consigne **précède** le transfert d'autorité : à l'instant où le
titulaire devient manuel, la consigne porte **déjà** la valeur voulue — **aucune
consigne antérieure restaurée n'est exécutée transitoirement**. La primitive
**n'écrit aucun relais** (écrivain unique préservé, §16.2).

**Retour en automatique — explicite et tracé.** Le retour est porté par une
**primitive backend explicite et traçable** (titulaire → automatique) ; la consigne
est **laissée telle quelle** et **ignorée** tant que le régime est automatique. La
restitution est un **geste**, jamais un effet de bord.

**L'UI appelle ces primitives ; elle n'orchestre pas la transition.** Le sélecteur
d'autorité écrit un **porteur d'intention de surface** (`input_select.vmc_autorite_intention`,
sans `initial:`) — **jamais** le titulaire en direct. Une automation **traduit** cette intention en
primitive supervisée (`manuel` → entrée au régime auto courant ; `automatique` → restitution), **gardée
« n'agir que si l'intention diffère du titulaire réel »** ; une seconde automation **re-synchronise**
l'intention sur le titulaire réel (démarrage et transfert effectif). L'intention **ne transfère jamais
l'autorité** : elle passe toujours par l'**écrivain unique** du titulaire (§16.2). Cette médiation est
**anti-boucle** (synchro idempotente) et **anti-reprise silencieuse** (la traduction est gardée par le
gate de stabilité : au démarrage, la synchro réaligne l'intention sur le titulaire restauré **avant**
toute traduction).

**Redémarrage / rechargement.** Le comportement est **déterministe** et **conforme
au titulaire précédemment établi**, **sans reprise silencieuse** (renvoi §9.4) :

- **avant** la restauration des vérités **et** le franchissement du gate de
  stabilité, **aucune application** n'a lieu — l'application **attend** ;
- **aucune reprise implicite vers l'automatique** n'est admise ;
- **après** restauration et stabilité, l'application applique la décision exécutoire
  **du titulaire restauré**, **une seule fois**.

**Bootstrap ≠ fallback.** La valeur de **première création** d'un porteur d'autorité
ou de consigne (son état à la toute première initialisation, avant toute
restauration) est un **bootstrap** ; ce **n'est pas** un substitut d'un état
`unknown`/`unavailable`, lequel rend la décision exécutoire **indisponible**
(§16.2). Avant toute exécution en régime établi, l'**état valide** de ces porteurs
doit être **constaté**. Le **mécanisme technique de persistance n'est pas figé** ici
(doctrine [`restauration_etat_helpers.md`](../architecture/03_doctrines/restauration_etat_helpers.md) :
un porteur d'intention/override **n'utilise pas** `initial:`).

### 16.5 Protections impératives et distinction en trois niveaux

Trois niveaux **distincts**, à ne jamais amalgamer :

| Niveau | Nature | Rapport à l'autorité |
|---|---|---|
| **(a) Protection physique XOR** | Impérative matérielle : jamais deux relais actifs (§13.3, §13.5) | Prime dans les **deux régimes** ; borne les commandes, **n'est pas** une reprise d'autorité |
| **(b) Ventilation permanente** | **Invariant fonctionnel** du domaine — le logement reste ventilé | **Non tranché** comme simple politique négociable ; **préservé par construction** par la surface `{basse, haute}` ; l'admissibilité d'un arrêt **n'est pas décidée** |
| **(c) Sélection basse / haute** | Politique décisionnelle **négociable** | Couche **où s'exerce** l'autorité, automatique ou manuelle |

- Le **fail-safe physique** (§13.6) est une **protection impérative active dans
  les deux régimes**.
- **Watchdog XOR — incohérence réelle uniquement.** Le fail-safe ne force la basse
  vitesse que face à une **incohérence physique réelle** (deux relais réellement
  actifs, ou réellement inactifs), **jamais** pour remplacer une décision métier
  absente. En conséquence, une **indisponibilité** de la commande physique **ne
  vaut pas** incohérence : la cohérence physique (§13.4) est alors **indisponible**,
  et non « incohérente ».
- **Conformité comparée à la décision exécutoire.** La conformité fonctionnelle est
  évaluée entre l'état physique et la **décision exécutoire** (§16.2), **jamais**
  contre la seule décision automatique. Sous autorité manuelle, l'écart entre la
  décision automatique (théorique) et l'état physique est **légitime** : il est
  **exposé** comme information, **sans** constituer une non-conformité ni déclencher
  d'alerte.
- **Récupération après fail-safe — minimale.** Après une action du fail-safe, la
  décision de **l'autorité active** est **restituée** sur le **front stabilisé de
  retour à une cohérence physique valide** : **lecture unique** de la décision
  exécutoire, **application unique** par le chemin canonique (§16.2). **Aucun
  bornage** (compteur, temporisation de reprise) n'est ajouté tant qu'un risque de
  boucle ou de matraquage n'est **pas démontré** — un défaut matériel persistant ne
  produit aucun front de récupération, un défaut récurrent relève d'une **panne à
  surfacer**, non d'une boucle logicielle.
- **Durée minimale de descente.** La durée minimale de retour en basse vitesse
  (§8.2, §8.3) est une **règle exécutive** de protection contre les commutations
  rapprochées de la **boucle automatique** ; elle s'applique au **seul régime
  automatique** (montée immédiate, descente différée). En **régime manuel**, la
  descente est **immédiate et inconditionnelle** : la consigne de l'utilisateur,
  qui **reprend l'autorité** (§16.1), n'est ni différée ni bloquée par ce
  paramètre — au même titre que sa consigne **surpasse le veto** sanitaire (§17).
  Cela vaut aussi quand la décision valait **déjà** `OFF` au moment de la prise
  manuelle : une descente automatique différée ou suspendue devient immédiate.
  Elle n'est **pas** la protection impérative — celle-ci est le XOR (niveau a),
  **commun aux deux régimes**.

### 16.6 État de l'implémentation — livrée et conforme

Les **comportements** ci-dessus (§16.1–§16.5) sont **spécifiés et opposables** ;
leur implémentation est **livrée et conforme** (pilote VMC de C36, terrain validé
T0→I puis UI). Ce qui relevait d'une passe ultérieure est désormais en place :

- la **traduction runtime** des rôles — porteur du titulaire, porteur de la
  consigne, décision exécutoire dérivée, primitives d'entrée et de retour —
  **livrée** (échafaudage puis bascule L4+L6) ; type, nom d'entité et identifiant
  fixés ;
- le **câblage UI** appelant les primitives (`vmc_entrer_mode_manuel` /
  `vmc_revenir_mode_automatique`) — **livré** : l'UI observe et déclenche, elle ne
  décide ni n'orchestre (écrivain unique respecté) ;
- l'**exposition** de « qui décide », de la consigne et de la décision théorique,
  portée par la décision exécutoire et la conformité (§16.2, §16.5), **sans**
  capteur diagnostic agrégé supplémentaire — **livrée**.

**Refonte UI (2026-07-25) — alignée sur le pilote climatisation (C37).** La section
« Autorité & reprise en main » adopte l'information architecture validée en clim : **un sélecteur
d'autorité en tête** (deux segments `Automatique`/`Manuel`, `carte_action_vmc_autorite`, écrit le
porteur d'intention `input_select.vmc_autorite_intention`, confirmation modale) **et un contenu
conditionnel au titulaire réel** — **manuel** → sélecteur de vitesse `{basse, haute}`
(`carte_action_vmc_mode`, vitesse active surlignée) + **décision exécutoire** lecture seule
(anti-fallback « Indéterminée ») ; **automatique** → **décision d'Arsenal** + section **Conditions
actuelles** (humidité SDB, CO₂, air extérieur). Reprise **et** restitution passent par le même
sélecteur (plus de bouton de restitution séparé) ; l'Historique reste visible dans les deux régimes.
Médiation par **porteur d'intention** + deux automations (traduction gardée « intention ≠ titulaire »
+ gate de stabilité ; synchro idempotente) → anti-boucle, anti-reprise silencieuse ; l'UI n'écrit
jamais le titulaire. **Doctrine couleurs** : sélecteur d'autorité 🔵 bleu (auto) / 🟠 orange (manuel)
coloré par l'autorité réelle ; sélecteur de vitesse en usage binaire 🟢 vert (vitesse active en manuel)
/ ⚪ gris neutre.

**Recensement UI — résolu.** Les relais `switch.vmc_l1` / `switch.vmc_l2` affichés
au dashboard de diagnostic sont **rendus strictement non interactifs** (lecture
seule) : la double écriture est fermée, aucune commande directe hors chemin
canonique (§16.2) n'est possible depuis l'UI.


---

## 17) Veto sanitaire d'import — pollution particulaire extérieure

Le réseau est un simple flux **sans filtration** (§1.4) : la haute vitesse accroît
l'import d'air extérieur. En épisode de pollution particulaire extérieure
qualifiée, un **veto sanitaire explicite** suspend la haute vitesse. Le veto agit
**en aval** : il ne modifie ni les voies (§5, §6), ni `binary_sensor.vmc_haute_vitesse_requise`
(§3.1), ni une frontière ; il n'est ni une entrée de besoin (§4.3), ni un
modulateur (§7.4).

### 17.1 Principe

Le veto est une **suspension explicite**, non une entrée de besoin. Il ne crée
aucun état propre et ne consulte aucun besoin.

### 17.2 Signal

Indices **PM10 courant** ou **PM2.5 courant** de la zone (échelle ATMO discrète).
Les entités **J+1** et l'**indice global** sont **exclus** de l'autorité du veto
(indice global : affichage/diagnostic admis, §10.5).

### 17.3 Frontière

Veto **actif** si PM10 **ou** PM2.5 courant ∈ **{4, 5, 6, 7}** (« Mauvais » ou
pire ; `7 — Évènement` **inclus**). Entrée `≥ 4`, libération `< 4`, **sans
hystérésis** ni conservation d'état (indice = classe discrète journalière).

### 17.4 Donnée non exploitable

`0` (« Indisponible », **aussi** la valeur forcée en cas d'échec de la source),
`unknown`, `unavailable`, valeur non numérique : **aucun veto n'est déduit** —
« **absence de preuve permettant d'appliquer le veto** », jamais « air extérieur
bon ». L'indisponibilité est **exposée** au diagnostic, distincte d'un veto actif
et d'un veto inactif.

### 17.5 Effet

En **régime automatique** : `haute vitesse commandée = haute vitesse requise ET
NON veto` (§16.2). La VMC reste en **basse vitesse**, état toujours valide ; la
**ventilation permanente** (§13.3) est préservée. `…_requise` et les voies restent
**calculées et lisibles** — seul le régime **commandé** est suspendu.

### 17.6 Autorité

Veto **actif en automatique uniquement**. En **manuel**, l'occupant **reprend
l'autorité** (§16.1) : sa consigne souveraine **surpasse le veto** — parce que le
titulaire a changé, non parce que le veto serait mineur.

### 17.7 Explicabilité et exposition (§10.6)

L'état du veto est exposé au diagnostic en **trois valeurs distinctes** — actif,
inactif, indisponible (§17.4) — accompagné des **valeurs PM courantes** réellement
consommées. Une haute vitesse **requise mais suspendue par le veto** est restituée
comme telle, distincte d'une « non requise ».

### 17.8 Contrepartie assumée

Pendant un veto, un besoin CO₂ ou humidité actif **n'est pas servi** par la haute
vitesse ; le niveau intérieur peut monter. Levier résiduel : la prise de main
manuelle. Arbitrage assumé du propriétaire.

### 17.9 Hors périmètre

Hystérésis, conservation temporisée, garde de panne durable, filtration, usage des
J+1 / indice global comme autorité, veto pollution de l'aération naturelle
(domaine distinct), et **historisation Recorder** du veto.

### 17.10 État de l'implémentation — livrée

Les comportements §17.1 à §17.7 sont **spécifiés, opposables et livrés** :

- le veto est **composé en ligne** dans la décision exécutoire
  (`binary_sensor.vmc_haute_vitesse_commandee`), branche **automatique** seule,
  sur `sensor.atmo_france_pm10_bordeaux` et `sensor.atmo_france_pm25_bordeaux` ;
  aucun helper ni porteur de veto distinct n'est créé ;
- la **disponibilité** de la décision exécutoire est **inchangée** (§16.2) : le
  veto ne la rend jamais indisponible ;
- l'**exposition** (§17.7) est portée par les attributs de cette même décision —
  état du veto en trois valeurs, indices PM courants, et distinction « requise
  mais suspendue » ;
- l'**UI** restitue cette distinction sans reconstruire aucune logique métier.

Aucune entité n'est historisée au Recorder au titre du veto (§17.9).


# ==========================================================
# FIN DU CONTRAT — VMC
# Version v2.10 — cible contractuelle validée
# Implémentation livrée et conforme (pilote VMC de C36 ; veto pollution §17 ;
# descente immédiate en régime manuel §8.3 / §16.5)
# ==========================================================
