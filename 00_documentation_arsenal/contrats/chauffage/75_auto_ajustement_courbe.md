# 🧠 ARSENAL — CONTRAT NORMATIF DE DOMAINE · CHAUFFAGE — AUTO-AJUSTEMENT DE LA COURBE DE CHAUFFE (V3 PRO)
#
# 📌 STATUT :
#   CONTRAT NORMATIF DE DOMAINE — CALIBRATION THERMIQUE SUPERVISÉE
#
# 📋 VERSION : 3.0
# 📅 MISE À JOUR : 2026-12-23 (alignement sur le runtime — voir §16)
#
# 🔒 AUTORITÉ :
#   Ce document définit le comportement normatif du mécanisme
#   d'**auto-ajustement de la courbe de chauffe** du sous-système Chauffage Arsenal.
#
#   Il formalise la gouvernance officielle de la calibration thermique :
#     • pente de courbe,
#     • parallèle de courbe,
#     • conditions d'apprentissage,
#     • frontières décision / exécution / diagnostic.
#
#   Il est OPPOSABLE à toute implémentation :
#     • capteurs de suggestion,
#     • automations décisionnelles,
#     • scripts d'application,
#     • UI de réglage,
#     • mécanismes d'apprentissage.
#
#   Subordonné à :
#     [/00_documentation_arsenal/contrats/chauffage/00_gouvernance_chauffage.md](00_gouvernance_chauffage.md)
#
#   Utilisé directement par :
#     [/00_documentation_arsenal/contrats/chauffage/30_decision_centrale.md](30_decision_centrale.md)
#
# ==========================================================


# ----------------------------------------------------------
# 🎯 1. OBJET DU CONTRAT
# ----------------------------------------------------------

Ce contrat définit le comportement normatif du mécanisme
d'**auto-ajustement de la courbe de chauffe**.

Il formalise :

- la finalité réelle de la calibration thermique,
- les conditions légitimes d'apprentissage,
- la séparation stricte proposition / décision / exécution,
- les garde-fous d'immunité thermique,
- les interdictions absolues,
- la distinction entre domaine physique et domaine d'auto-ajustement.

Ce mécanisme constitue une **calibration supervisée lente**,  
et non un pilotage adaptatif autonome.

---

# ----------------------------------------------------------
# 🧠 2. FINALITÉ RÉELLE DE L'AUTO-AJUSTEMENT
# ----------------------------------------------------------

L'auto-ajustement ne vise PAS :

- une régulation adaptative en boucle fermée,
- une optimisation temps réel,
- une compensation automatique d'erreur instantanée,
- une décision thermique autonome,
- un pilotage direct de la chaudière.

Il vise exclusivement :

- corriger lentement la loi de chauffe globale,
- stabiliser la qualité de confort long terme,
- réduire les dérives structurelles de réglage,
- assister le réglage utilisateur de manière objective.

Objectif fondamental :

> 🧠 **Améliorer durablement la loi de chauffe  
> sans jamais créer de boucle thermique autonome.**

---

# ----------------------------------------------------------
# 🧱 3. POSITIONNEMENT ARCHITECTURAL
# ----------------------------------------------------------

L'auto-ajustement :

- est hors décision centrale,
- ne modifie jamais un mode thermique,
- ne produit jamais une autorisation,
- ne pilote jamais directement un service.

Il agit exclusivement sur :

- `input_number.chauffage_pente_consigne`
- `input_number.chauffage_parallele_consigne`

via une chaîne stricte à six étapes — détaillée au §6 :

1. **Qualification du signal** (représentativité thermique)
2. **Capteurs diagnostiques gouvernés**
3. **Capteurs de proposition (`*_suggeree`)**
4. **Automation décisionnelle supervisée** (dont l'immunité poêle, asymétrique — §9)
5. **Écriture helpers consigne → Scripts d'application**
6. **Journalisation événementielle**

Il est :

- post-décisionnel
- non critique temps réel
- strictement supervisé

---

# ----------------------------------------------------------
# 🧠 4. GRANDEURS CANONIQUES UTILISÉES
# ----------------------------------------------------------

Grandeurs de base autorisées :

- écart consigne instantané (régime doux / froid)
- moyenne glissante 24 h de l'écart
- moyennes spécialisées doux / froid
- température extérieure locale
- température intérieure minimale gouvernée

Grandeurs interdites :

- présence
- géolocalisation
- puissance chaudière
- durée de marche
- états cloud instables
- capteurs non gouvernés

Principe :

> ⚠️ Toute calibration doit être fondée exclusivement  
> sur des écarts thermiques mesurés gouvernés.

Grandeurs effectivement consommées par les capteurs de proposition :

- pente : `sensor.ecart_consigne_stats_froid` (§5.2)
- parallèle : `sensor.ecart_consigne_moyenne_24h` (§5.1)

Les autres grandeurs autorisées ci-dessus interviennent en amont, dans la
production de ces écarts (contrat
[`15_capteurs/06_capteurs_auto_ajustement_calibration.md`](15_capteurs/06_capteurs_auto_ajustement_calibration.md)),
jamais directement dans la suggestion ni dans la décision.

---

# ----------------------------------------------------------
# 🧠 5. SÉMANTIQUE DES PARAMÈTRES DE COURBE
# ----------------------------------------------------------

## 5.1 Parallèle de courbe (offset)

Rôle :

- corriger un biais thermique global
- agir principalement en régime doux
- déplacer verticalement la loi de chauffe

Grandeur de référence (seule consommée par la proposition) :

- `sensor.ecart_consigne_moyenne_24h`

`sensor.ecart_consigne_moyenne_doux` reste un indicateur diagnostique ;
il n'est pas consommé par la chaîne de calibration active.

Effet autorisé :

- translation lente de la courbe
- correction fine de confort stationnaire

---

## 5.2 Pente de courbe

Rôle :

- corriger la réponse thermique en régime froid
- ajuster la sensibilité extérieure / intérieure
- stabiliser le comportement hivernal

Grandeur de référence (seule consommée par la proposition) :

- `sensor.ecart_consigne_stats_froid` — moyenne glissante 24 h (plateforme
  `statistics`) de `sensor.ecart_consigne_instantane_froid`

`sensor.ecart_consigne_moyenne_froid` est un indicateur d'observabilité UI ;
il n'est pas consommé par la chaîne de calibration active (décision
d'architecture assumée, cf. contrat `06_capteurs_auto_ajustement_calibration.md`).

Effet autorisé :

- modification lente de la loi de chauffe globale
- correction structurelle en conditions sévères

---

## 5.3 Distinction normative — Domaine physique vs auto-ajustement

Deux domaines distincts sont définis :

### Domaine physique chaudière (référence absolue)

Correspond aux capacités réelles du système thermique :

- pente : **0.2 → 3.5**, pas **0.1**
- parallèle : **-13 → 40**, pas **1**

Ces bornes :

- sont définies par le constructeur (source : [`contrats/boiler/script_executif.md`](../boiler/script_executif.md) §18)
- sont utilisées par :
  - le bridge MQTT
  - les scripts d'exécution
  - les helpers `input_number`
- constituent la **frontière d'exécution matérielle**

---

### Domaine d'auto-ajustement Arsenal (politique)

Correspond à la zone dans laquelle le système est autorisé à apprendre :

- pente : **1.0 → 2.2**
- parallèle : **-8 → 8**

Ces bornes :

- sont définies par la gouvernance Arsenal
- sont utilisées exclusivement par :
  - les capteurs de suggestion
  - la logique d'apprentissage
- sont volontairement plus restrictives que le domaine physique

---

Principe fondamental :

> ⚠️ L'auto-ajustement n'a PAS le droit d'explorer l'ensemble du domaine physique.

---

Conséquences :

- une consigne peut exister hors domaine d'auto-ajustement (réglage manuel, migration)
- mais aucune suggestion ne doit en sortir
- aucune logique d'apprentissage ne doit franchir cette frontière

**Règle normative — consigne hors domaine d'auto-ajustement :**

Si la consigne courante est hors domaine d'auto-ajustement Arsenal :

- aucune suggestion ne doit être produite
- le capteur de suggestion DOIT retourner la valeur courante inchangée
- aucun mouvement de retour progressif n'est autorisé

> ⚠️ Un retour progressif vers le domaine d'auto-ajustement constitue une violation.
> Il produit des suggestions implicites non gouvernées, indétectables par la couche décision.

---

## 5.4 Politique de suggestion en vigueur

Les capteurs de proposition sont des capteurs template **déclenchés** par
leur écart source et par leur consigne ; ils ne lisent rien d'autre.

| | Pente | Parallèle |
|---|---|---|
| Capteur | `sensor.chauffage_pente_suggeree` | `sensor.chauffage_parallele_suggeree` |
| Écart source | `sensor.ecart_consigne_stats_froid` | `sensor.ecart_consigne_moyenne_24h` |
| Sous-chauffe (hausse) | écart < −0,5 → +0,1 | écart < −0,4 → +1 |
| Surchauffe (baisse) | écart > +0,5 → −0,1 | écart > +0,4 → −1 |
| Bande morte | −0,5 ≤ écart ≤ +0,5 → inchangée | −0,4 ≤ écart ≤ +0,4 → inchangé |
| Bornes de la proposition | [1,0 ; 2,2] (saturation) | [−8 ; +8] (saturation) |

Règles :

- **un seul pas par évaluation** : la proposition ne s'écarte jamais de plus
  d'un pas de la consigne courante ;
- un pas qui sortirait du domaine d'auto-ajustement est **saturé à la borne** ;
- consigne hors domaine → valeur courante inchangée (§5.3) ;
- **consigne indisponible** → le capteur propage l'état natif
  (`unknown` / `unavailable`) : absence de base de calcul ;
- **écart indisponible ou non numérique** → le capteur retourne la consigne
  courante inchangée : pas de nouvelle proposition, mais consigne connue.

Aucun faux zéro, aucune valeur de repli ambiguë.

---

# ----------------------------------------------------------
# 🧠 6. CHAÎNE NORMATIVE D'AUTO-AJUSTEMENT
# ----------------------------------------------------------

Chaîne obligatoire :

1. **Qualification du signal**
   - évaluation de la représentativité thermique (`input_select.chauffage_representativite_thermique`, §8)
   - un état non représentatif interrompt le cycle — aucune écriture n'est faite (le cycle reste tracé, §11)
   - l'immunité poêle n'est **pas** évaluée à cette étape : elle n'interdit que la
     baisse, paramètre par paramètre, au sein de la décision (étape 4, §9)

2. **Capteurs diagnostiques gouvernés**
   - calcul des écarts thermiques gouvernés
   - production des grandeurs consommées : `sensor.ecart_consigne_stats_froid`
     et `sensor.ecart_consigne_moyenne_24h` (§5)

3. **Capteurs de proposition (`*_suggeree`)**
   - production d'une proposition à un pas, saturée au domaine d'auto-ajustement Arsenal (§5.4)
   - aucune valeur **nouvelle** hors domaine d'auto-ajustement ne peut être produite
     à cette étape ; une consigne déjà hors domaine est seulement recopiée (§5.3)

4. **Automation décisionnelle supervisée**
   - `11_automations/chauffage/courbe_de_chauffe/auto_ajustement.yaml`
     (« Chauffage – Décision auto-ajustement courbe »)
   - vérification des conditions d'autorisation (§7), puis de l'immunité poêle par paramètre (§9)
   - décision unique, centralisée
   - aucun calcul de suggestion ici

5. **Écriture helpers consigne → Scripts d'application**
   - l'automation écrit `input_number.chauffage_pente_consigne` et/ou `input_number.chauffage_parallele_consigne`
   - l'automation réactive « Chauffage – Appliquer pente ou parallèle » détecte
     la modification du helper — quelle qu'en soit l'origine, réglage manuel
     compris — et appelle le script du rôle concerné, si et seulement si
     `binary_sensor.boiler_commandable_<rôle>` est `on`
   - les scripts d'application (`script.chauffage_appliquer_pente`,
     `script.chauffage_appliquer_parallele`) lisent ces helpers et appliquent
     la commande via MQTT, dans un modèle transactionnel à ACK corrélé
   - au démarrage (`input_boolean.systeme_stable` → `on`), l'automation
     « Chauffage – Réappliquer courbe au démarrage » réaffirme les deux
     consignes locales par les mêmes scripts, rôle par rôle ; elle ne décide rien
   - les scripts d'application **DOIVENT** garantir la conformité au domaine physique chaudière
     avant toute émission MQTT — cette vérification est obligatoire et non délégable
   - toute émission hors domaine physique constitue une **violation du contrat**
   - aucun script ne décide une valeur

6. **Journalisation événementielle**
   - production obligatoire d'un événement traçable
   - entrée logbook explicite
   - voir §11 pour les champs normatifs

Interdictions absolues :

- aucun capteur n'écrit directement un paramètre
- aucune automation ne calcule une suggestion
- aucun script ne décide une valeur
- aucune boucle fermée n'est autorisée
- aucune suggestion ne peut sortir du domaine d'auto-ajustement Arsenal

Principe cardinal :

> 🔒 **La décision est unique, centralisée et supervisée.**

---

# ----------------------------------------------------------
# 🛑 7. CONDITIONS D'AUTORISATION LÉGITIMES
# ----------------------------------------------------------

Un cycle de décision est **actionnable** uniquement si toutes les conditions
suivantes sont satisfaites, dans l'ordre d'évaluation indiqué :

1. **état de représentativité thermique = REPRESENTATIF** ← précondition prioritaire (§8)
2. auto-ajustement activé explicitement (`input_boolean.chauffage_reglages_auto` = `on`)
3. régime maison = Normal (`input_select.mode_maison`)
4. les deux suggestions disponibles (ni `unknown`, ni `unavailable`, ni vide)
5. au moins une suggestion différente de la consigne courante

La première condition non satisfaite donne la raison du cycle
(`non_representatif`, `auto_desactive`, `hors_mode_normal`,
`suggestion_indisponible`, `suggestion_identique` — §11) ; les conditions
suivantes ne sont pas examinées. Un cycle non actionnable n'écrit rien.

Un cycle actionnable applique ensuite, **paramètre par paramètre**, la règle
d'écriture suivante :

- suggestion = consigne → aucune écriture (`suggestion_identique`) ;
- suggestion > consigne (hausse) → écriture permise ;
- suggestion < consigne (baisse) → écriture permise seulement hors influence
  poêle (§9), sinon refus `baisse_bloquee_poele`.

Les deux paramètres sont décidés indépendamment : un refus sur l'un
n'empêche pas l'écriture de l'autre.

Interdictions et protections :

- jamais en Vacances — garanti par la condition 3 ;
- jamais une baisse sous influence poêle — garanti par la règle d'écriture (§9) ;
- jamais hors domaine d'auto-ajustement Arsenal — garanti par les capteurs de proposition (§5.3, §5.4) ;
- absence, reprise, post-aération, fenêtre ouverte : protection **indirecte**.
  Ces contextes font sortir la consigne appliquée du confort, et les écarts
  calibrants cessent alors d'échantillonner. Le domaine ne possède pas cette
  protection : elle reste révocable par une évolution distante (sujet différé
  D-1 du [backlog du domaine](../../audits/04_chantiers/chauffage/backlog_auto_ajustement_courbe.md)).

---

# ----------------------------------------------------------
# 🧠 8. REPRÉSENTATIVITÉ THERMIQUE — ÉLIGIBILITÉ D'APPRENTISSAGE
# ----------------------------------------------------------

## Principe

L'auto-ajustement de la courbe de chauffe est autorisé uniquement si
la période d'observation est **thermiquement représentative**.

Ce mécanisme constitue un **verrou de qualité de signal**.

Il ne participe pas au calcul de la correction.
Il conditionne uniquement le droit d'apprentissage.

Il est évalué en premier, avant toute autre condition d'autorisation.

---

## Indicateur canonique

`sensor.pourcentage_consigne_eco_24h_proxy`

Sémantique :

Plus la valeur est élevée, plus la période récente a été
peu sollicitée thermiquement, donc moins elle est représentative.

---

## Définition de l'état

L'état de représentativité thermique est un **état système stable**,
déterminé avec hystérésis.

Il ne reflète pas une valeur instantanée mais une position mémorisée.

Règles de transition :

- valeur > 55 % → NON_REPRESENTATIF
- valeur < 40 % → REPRESENTATIF
- 40 % ≤ valeur ≤ 55 % → état conservé

État initial :

- NON_REPRESENTATIF (conservatoire)

---

## Support d'état

L'état de représentativité thermique est porté exclusivement par :

`input_select.chauffage_representativite_thermique`

Toute modification de cet état doit être réalisée exclusivement
par le mécanisme d'évaluation de la représentativité thermique :
l'automation « Chauffage – Représentativité thermique – Évaluation hystérésis »
(`11_automations/chauffage/representativite_thermique.yaml`).

Elle est évaluée à chaque changement du proxy et à la reprise
(`input_boolean.systeme_stable` → `on`), seulement si le proxy est
disponible et numérique. Elle n'écrit jamais l'état déjà courant.

Toute écriture externe constitue une violation du contrat.

---

## Usage contractuel

- état = REPRESENTATIF → précondition satisfaite
- état = NON_REPRESENTATIF → auto-ajustement interdit, chaîne interrompue

Toute décision d'ajustement produite hors état REPRESENTATIF est :

→ contractuellement nulle

---

## Interdictions normatives

- Ce critère ne pondère jamais une correction
- Il ne modifie aucune grandeur thermique
- Il ne peut pas être contourné par une logique décisionnelle
- Il ne peut pas être forcé sans mécanisme explicite documenté

---

## Traçabilité

Toute transition d'état doit produire :

- un événement traçable : `chauffage_representativite_thermique_transition`
  (champs `before`, `after`, `proxy`, `trigger_id`) ;
- un historique d'état conservé : `input_select.chauffage_representativite_thermique`
  est inclus au recorder.

Aucune entrée logbook n'est exigée : le helper n'est pas inclus au logbook
et l'évaluation n'appelle pas `logbook.log`. L'état de représentativité est
par ailleurs porté par chaque événement de cycle (§11).

Principe :

> 🧠 Une invalidation d'apprentissage doit être observable et explicable.

---

# ----------------------------------------------------------
# 🔒 9. IMMUNITÉ THERMIQUE & PROTECTIONS
# ----------------------------------------------------------

Frontière d'immunité thermique — seul capteur lu par la décision :

- `binary_sensor.poele_en_fonction_stable`, `on` si le poêle est détecté en
  fonction (`binary_sensor.poele_en_fonction`) **ou** s'il l'a été dans les
  24 dernières heures (mémoire `input_boolean.poele_recent`, réarmée à
  chaque `binary_sensor.signature_thermique_poele` → `on`).

`binary_sensor.signature_thermique_poele` alimente cette chaîne en amont ;
il n'est jamais lu directement par la décision. Son usage mono-source pour
la mémoire de calibration est encadré par
[`40_blocages__amendement.md`](40_blocages__amendement.md) A5 (D-POELE-CALIB).

Principe — immunité **asymétrique** :

Un apport poêle peut créer une **fausse surchauffe** : l'écart mesuré pousse
alors à tort vers une baisse de courbe. À l'inverse, une **sous-chauffe malgré
le poêle** reste significative : la chaudière est réellement insuffisante.

En conséquence, sous influence poêle (`poele_en_fonction_stable` = `on`) :

- toute **baisse** de pente ou de parallèle est interdite (refus `baisse_bloquee_poele`) ;
- toute **hausse** reste permise ;
- la règle s'applique à chaque paramètre indépendamment.

> ⚠️ Une suspension totale de la calibration sous influence poêle serait
> une régression : elle masquerait une sous-chauffe réelle (sujet rejeté R-2
> du backlog du domaine).

Ce mécanisme est indépendant :

- du domaine physique chaudière
- du domaine d'auto-ajustement Arsenal

Il agit exclusivement comme **verrou d'apprentissage** strictement
conservateur : il ne peut que figer un paramètre, jamais en assouplir un.

Il est évalué dans la décision, après les conditions d'actionnabilité du
cycle (§7) ; il ne qualifie pas le cycle, il qualifie chaque écriture.

---

# ----------------------------------------------------------
# 🔁 10. TEMPORALITÉ & RYTHME
# ----------------------------------------------------------

Règles temporelles :

- exécution planifiée lente : un cycle par jour, à 10:00 (mode `single`)
- une décision maximum par cycle, d'au plus un pas par paramètre (§5.4)
- les capteurs de proposition sont réactifs ; seule la décision est cadencée
- pas de rafale
- pas de recalcul rapide
- pas de dépendance événementielle temps réel

Objectifs :

- éviter oscillations lentes
- garantir stabilité longue
- préserver lisibilité utilisateur

La temporalité s'applique :

- uniquement au domaine d'auto-ajustement
- jamais à la couche d'exécution physique

---

# ----------------------------------------------------------
# 🧩 11. TRAÇABILITÉ OBLIGATOIRE
# ----------------------------------------------------------

La traçabilité repose sur deux événements, rattachés par un même
`decision_id` (horodatage ISO 8601 local du début du cycle) :

1. **`chauffage_courbe_cycle_evalue`** — à **chaque** cycle, quelle qu'en soit
   l'issue (abstention comprise). C'est le fait de cycle exigé par
   [`76_observabilite_auto_ajustement_courbe.md`](76_observabilite_auto_ajustement_courbe.md) §5.
   Il porte la raison et le contexte.
2. **`chauffage_adjustment`** — seulement pour un cycle **actionnable** (§7).
   C'est le fait de décision : valeurs avant / proposées, et écriture ou non
   en mode réel.

Un cycle actionnable produit en outre :

- une entrée logbook explicite (`logbook.log`, nom « Chauffage ») :
  « 🧪 Simulation auto-ajustement… » ou « 🔧 Auto-ajustement décidé… »,
  avec, en réel, `appliqué` / `refusé` par paramètre ;
- une ligne mémoire lisible, `input_text.chauffage_last_adjustment`, écrite
  par l'automation « Chauffage - Logger auto-ajustement » à partir de
  `chauffage_adjustment` (dernier événement seulement).

Aucune notification persistante n'est produite : une proposition calculée est
un événement, pas un état ([`contrats/notifications.md`](../notifications.md) ;
constat NOTIF-06 de l'audit Notifications).

### 11.1 `chauffage_courbe_cycle_evalue`

| Champ | Description |
|-------|-------------|
| `decision_id` | Référence de corrélation du cycle |
| `mode` | `simulation` ou `real` |
| `cycle_actionnable` | `true` si les conditions §7 sont toutes satisfaites |
| `cycle_reason` | `non_representatif`, `auto_desactive`, `hors_mode_normal`, `suggestion_indisponible`, `suggestion_identique` ou `actionnable` |
| `pente_before` / `parallele_before` | Consignes courantes |
| `pente_suggeree` / `parallele_suggeree` | États bruts des capteurs de proposition |
| `pente_issue` / `parallele_issue` | `applied`, `refused` ou `abstained` |
| `pente_reason` / `parallele_reason` | Raison de l'issue (ci-dessous) |
| `*_reason_type` | `anomal` pour `suggestion_indisponible` ou `hors_domaine`, `nominal` sinon |
| `representativite`, `poele_stable`, `mode_maison`, `auto_actif` | Contexte d'entrée |
| `timestamp` | Heure locale, format `JJ/MM HH:MM` |

Issue et raison par paramètre :

| Situation | Issue | Raison |
|---|---|---|
| Cycle non actionnable, sauf suggestion identique | `abstained` | raison du cycle |
| Cycle non actionnable car aucune suggestion ne diffère | `refused` | `suggestion_identique` |
| Cycle actionnable, écriture permise (§7) | `applied` | `applied` |
| Cycle actionnable, suggestion = consigne pour ce paramètre | `refused` | `suggestion_identique` |
| Cycle actionnable, baisse sous influence poêle (§9) | `refused` | `baisse_bloquee_poele` |

En simulation, `applied` signifie « aurait été écrit » : le champ `mode`
lève l'ambiguïté.

Une bande morte (§5.4) et une consigne hors domaine (§5.3) se traduisent par
une suggestion égale à la consigne. Elles apparaissent donc comme
`suggestion_identique` : la décision ne peut pas les distinguer.

### 11.2 `chauffage_adjustment`

| Champ | Description |
|-------|-------------|
| `decision_id` | Référence de corrélation du cycle |
| `mode` | `simulation` ou `real` |
| `pente_before` / `para_before` | Consignes avant décision |
| `pente_after` / `para_after` | Valeurs **proposées** par les capteurs, qu'elles aient été écrites ou non |
| `pente_applied` / `para_applied` | Mode réel seulement : `true` si le helper a été écrit, `false` sinon |
| `timestamp` | Heure locale, format `JJ/MM HH:MM` |

> ⚠️ `pente_after` / `para_after` ne sont **pas** les valeurs résultantes :
> la valeur résultante est `*_after` si `*_applied` est `true`, `*_before` sinon.
> Le motif d'un refus et la représentativité se lisent sur l'événement de
> cycle de même `decision_id`.

Principe :

> 🧠 **Toute calibration doit être auditée humainement.**

La trace doit permettre de distinguer sans ambiguïté :

- abstention (aucune décision possible) et refus (décision déclinée) ;
- motif de qualité du signal : `non_representatif` (abstention), `baisse_bloquee_poele` (refus) ;
- abstention de politique (`auto_desactive`, `hors_mode_normal`) ;
- non-application fonctionnelle (`suggestion_identique`) ;
- anomalie de chaîne (`suggestion_indisponible`) ;
- simulation et réel.

L'issue d'exécution chaudière (ACK `applied` / `rejected` / `timeout`) relève
des scripts d'application et de leur contrat
([`contrats/boiler/script_executif.md`](../boiler/script_executif.md)).
Elle n'est pas portée par ces événements.

---

# ----------------------------------------------------------
# 🔒 12. INTERDICTIONS FORMELLES
# ----------------------------------------------------------

La supervision s'entend comme suit — aucune validation humaine n'est
demandée décision par décision :

- activation explicite (`input_boolean.chauffage_reglages_auto`) ;
- mode simulation disponible (`input_boolean.courbe_auto_simulation`) :
  tout est tracé, rien n'est écrit ;
- traçabilité complète de chaque cycle (§11), qui permet l'audit a posteriori.

Il est strictement interdit :

- toute écriture automatique hors de ce cadre de supervision
- toute boucle fermée thermique
- toute calibration temps réel
- toute dépendance cloud instable
- toute décision hors automation dédiée
- toute modification hors helpers consigne
- toute application directe depuis un capteur
- toute réécriture non tracée
- toute suggestion sortant du domaine d'auto-ajustement Arsenal
- toute tentative d'exploration automatique du domaine physique complet

Toute violation constitue :

- une rupture de gouvernance thermique,
- un risque d'instabilité systémique,
- une régression architecturale majeure.

---

# ----------------------------------------------------------
# 🧱 13. INVARIANTS DU MÉCANISME
# ----------------------------------------------------------

Invariants absolus :

- séparation stricte calcul / décision / application
- aucune boucle fermée
- supervision humaine a posteriori (§12)
- immunité asymétrique aux apports poêle : aucune baisse sous influence (§9)
- traçabilité complète
- stabilité longue privilégiée
- aucune urgence thermique
- respect strict du domaine d'auto-ajustement Arsenal

Relation d'invariant :

- le domaine d'auto-ajustement est un **sous-ensemble strict**
  du domaine physique chaudière
- aucune couche d'apprentissage ne peut franchir cette frontière

---

# ----------------------------------------------------------
# 🧠 14. DÉPENDANCES CONTRACTUELLES
# ----------------------------------------------------------

Subordonné à :

- [`00_gouvernance_chauffage.md`](00_gouvernance_chauffage.md)

Complémentaire de :

- [`index.md`](15_capteurs/index.md)
- [`15_capteurs/06_capteurs_auto_ajustement_calibration.md`](15_capteurs/06_capteurs_auto_ajustement_calibration.md) — capteurs de proposition et d'immunité
- [`76_observabilite_auto_ajustement_courbe.md`](76_observabilite_auto_ajustement_courbe.md) — observabilité du domaine (subordonné)
- [`40_blocages__amendement.md`](40_blocages__amendement.md) A5 — mémoire poêle de calibration
- [`70_autorisation_thermostat.md`](70_autorisation_thermostat.md)
- [`80_table_decision_canonique.md`](80_table_decision_canonique.md)
- [`90_semantique_thermique.md`](90_semantique_thermique.md)

Gouverne directement :

- toutes suggestions de pente / parallèle
- toutes décisions de calibration
- toutes écritures de courbe
- tous mécanismes d'apprentissage thermique

Dépend explicitement de :

- [`contrats/boiler/script_executif.md`](../boiler/script_executif.md) §18 — Règle normative de validation des bornes côté exécution Arsenal
  (bornes physiques opposables : pente [0.2 ; 3.5] pas 0.1 / parallèle [-13 ; 40] pas 1)

---

# ----------------------------------------------------------
# 📌 15. PORTÉE & STABILITÉ
# ----------------------------------------------------------

Ce contrat est :

- stratégique dans l'architecture Chauffage,
- frontière critique d'optimisation thermique,
- stable long terme,
- modifié uniquement lors d'évolutions majeures,
- versionné explicitement,
- opposable à toute implémentation.

Il constitue la **stratégie officielle de calibration thermique  
supervisée du Chauffage Arsenal V3 PRO**.

---

# ----------------------------------------------------------
# 🗂️ 16. HISTORIQUE
# ----------------------------------------------------------

| Version | Date | Objet |
|---|---|---|
| 3.0 | 2026-12-23 | Alignement du contrat sur le runtime, qui fait autorité sur le comportement (errata E-1, E-2, E-4 du [backlog du domaine](../../audits/04_chantiers/chauffage/backlog_auto_ajustement_courbe.md)). Aucun changement de code. Immunité poêle : capteur `poele_en_fonction_stable`, effet asymétrique sur la baisse seulement, évalué par paramètre dans la décision et non plus en qualification (§6, §7, §9). Sources réellement consommées par la proposition (§4, §5.1, §5.2) ; politique de suggestion décrite (§5.4). Conditions d'actionnabilité et ordre réels (§7). Traçabilité réécrite sur les deux événements émis (§11) ; transitions de représentativité sans logbook (§8). Supervision précisée (§12). |
| 2.1 | 2026-03-27 | Version antérieure. |

# ==========================================================
