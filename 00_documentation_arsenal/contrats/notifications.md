# 🧠 ARSENAL — CONTRAT NORMATIF · NOTIFICATIONS

## 🎯 OBJET DU CONTRAT

Ce contrat définit le **cadre normatif global** de conception,
d’utilisation et d’interprétation des **notifications dans Arsenal**.

Il établit :

- la **distinction fondamentale** entre les types de notifications,
- leur **statut informationnel** (état vs événement),
- leur **cycle de vie attendu**,
- leurs **invariants de cohérence UI**,
- leur **non-substitution** aux autres mécanismes Arsenal
  (logbook, dashboards, diagnostics).

Ce contrat a vocation à être **enrichi progressivement**.  
Il constitue une **référence structurante**, destinée à aligner
l’ensemble du système sur un modèle cohérent et durable.

---

## 🧱 PÉRIMÈTRE COUVERT

Le présent contrat couvre :

- les **notifications éphémères** (mobiles),
- les **notifications persistantes**,
- leur rôle dans la restitution de l’état du système,
- leur articulation avec :
  - l’UI,
  - le logbook,
  - les automatisations décisionnelles.

Il ne couvre pas :

- le design graphique des notifications,
- les mécanismes techniques spécifiques aux plateformes mobiles,
- la hiérarchisation des priorités visuelles (traitée ailleurs),
- les stratégies de regroupement ou d’agrégation futures.

---

## 🧠 PRINCIPE FONDAMENTAL

Dans Arsenal :

> **Une notification n’est jamais neutre.**

Elle est soit :

- la **trace d’un événement**,
- soit la **projection d’un état courant**.

Toute confusion entre ces deux natures est **architecturalement invalide**.

---

## 🔔 TYPOLOGIE DES NOTIFICATIONS

### 1️⃣ Notification éphémère (mobile)

La notification éphémère est :

- **temporaire**,
- **événementielle**,
- destinée à attirer l’attention à un instant donné.

Elle sert à signaler :

- un changement notable,
- une action utilisateur pertinente,
- une information ponctuelle.

Caractéristiques :

- elle **peut disparaître sans laisser de trace**,
- elle **ne représente jamais un état durable**,
- elle **ne fait pas autorité** sur la situation courante.

👉 Une notification éphémère **n’est pas un état**.

#### 🏷️ Titre mobile — Emoji obligatoire

Toute notification mobile émise via le canal central — `script.notification_envoyer`,
`script.notification_envoyer_famille`, `script.notification_envoyer_avance` — doit
fournir un champ `titre:` commençant par un **emoji de domaine**, au même titre
qu’une notification persistante.

Cette règle prolonge au canal mobile le format normatif défini plus bas
(§ « FORMAT NORMATIF DES NOTIFICATIONS ») : l’emoji de tête identifie le domaine
fonctionnel sur l’écran de verrouillage, sans dépendre du message ni du contexte
d’appel.

Sont non conformes :

- un `titre:` sans emoji initial,
- un `titre:` commençant par une lettre, même accentuée.

Exception explicite : un `titre:` entièrement dynamique (template Jinja `{{ … }}`)
ne peut pas être vérifié statiquement ; sa conformité relève de l’automatisation
émettrice. C’est la même tolérance que pour les titres persistants dynamiques.

Exemples conformes :

- `👶 Enfants`
- `🔋 Audi A3 e-tron`
- `🚨 Badge inconnu`

---

### 2️⃣ Notification persistante

La notification persistante est :

- **durable tant que l’état qu’elle représente est vrai**,
- **décisionnelle**,
- considérée comme une **projection UI de l’état métier courant**.

Elle sert à exposer :

- une situation active,
- un contexte en cours,
- un état saillant nécessitant une lisibilité continue.

👉 Une notification persistante **n’est jamais un historique**.

#### 🏷️ Titre persistant — Emoji obligatoire

Toute notification créée via `persistent_notification.create`
doit posséder un titre commençant par un **emoji de domaine**.

Cette règle est obligatoire car la notification persistante est une
projection UI durable de l’état métier courant : son domaine doit être
identifiable immédiatement, sans dépendre du texte long ni du contexte
d’appel.

Format minimal obligatoire :

> **<emoji> <Titre lisible>**

Sont non conformes :

- un titre sans emoji initial,
- un titre commençant par une lettre, même accentuée,
- un titre commençant par un symbole non fonctionnel,
- un titre dynamique dont la conformité ne peut pas être vérifiée
  explicitement.

Exemples conformes :

- `💨 Aération conseillée – RDC`
- `🔥 Chauffage – Mode Confort`
- `🚿 ECS – Bouclage actif`

---

----------------------------------------------------------
🔀 CANAUX AUTORISÉS SELON LA NATURE INFORMATIONNELLE
----------------------------------------------------------

Cette section définit la **correspondance normative obligatoire**
entre :

- la nature informationnelle d’une notification (état / événement),
- et les **canaux de restitution autorisés** dans Arsenal.

Elle constitue une règle **structurante transverse**.

---

## 🔹 Principe fondamental de canal

Dans Arsenal :

- un **état** se restitue par un **canal persistant**,
- un **événement** se restitue par un **canal éphémère**.

Toute inversion de ce principe constitue :

> une **violation sémantique**,  
> une **dette cognitive**,  
> et une **erreur d’architecture UI**.

---

## 🟦 États métier → canal persistant obligatoire

Tout état métier durable :

- décision thermique,
- mode actif,
- contexte courant,
- situation prolongée,

doit être notifié :

- exclusivement par **notification persistante**,
- unique par état,
- recalculable à partir du seul état courant.

Il est **strictement interdit** :

- d’envoyer un push mobile pour un état durable,
- d’utiliser une notification éphémère pour représenter un état.

Exemples normatifs :

- 💨 Aération conseillée – RDC  
- 🔥 Chauffage – Mode Confort  
- 🚿 ECS – Bouclage actif  

Canal autorisé :
- notification persistante uniquement

Canal interdit :
- notification mobile

---

## 🟥 Événements opérationnels → canal mobile autorisé

Tout événement ponctuel :

- action humaine attendue,
- situation transitoire,
- risque immédiat,
- oubli utilisateur,
- alerte temporelle,

peut être notifié par :

- notification éphémère (mobile),
- éventuellement doublée d’un persistant secondaire.

Exemples normatifs :

- fenêtre ouverte trop longtemps  
- fermeture demandée  
- oubli nocturne  
- alarme déclenchée  

Canal autorisé :
- notification mobile prioritaire

Canal persistant :
- optionnel
- uniquement si un état durable en découle

---

## ⛔ Interdictions structurantes

Il est strictement interdit que :

- un état durable génère une notification mobile,
- un événement soit représenté par un persistant sans état associé,
- un push mobile remplace un persistant décisionnel,
- une notification mobile soit utilisée comme vue d’état.

---

## 🧠 Clause d’alignement obligatoire

Toute nouvelle notification Arsenal doit être validée selon :

1. Nature informationnelle :
   - état  
   - événement  

2. Canal autorisé correspondant :
   - persistant si état  
   - mobile si événement  

Toute notification ne respectant pas cette correspondance est :

> contractuellement invalide
> et candidate à refactor immédiat.

---

## 📌 Portée

Cette règle s’applique à l’ensemble des domaines :

- Chauffage  
- Aération  
- ECS  
- Énergie  
- Sécurité  
- Mobilité  
- Présence  

Elle constitue une **frontière sémantique majeure** de l’architecture Arsenal.

---

## 🧠 STATUT INFORMATIONNEL

### 🔹 Notification persistante = ÉTAT

Une notification persistante :

- décrit **exclusivement un état présent**,
- n’a **aucune valeur** une fois cet état devenu faux,
- ne doit **jamais survivre** à la disparition de l’état.

Deux comportements normatifs sont autorisés :

#### 🔁 Remplacement explicite
- un état A devient faux,
- un état B devient vrai,
- la notification persistante A est **disqualifiée**,
- la notification persistante B la **remplace**.

#### 📴 Extinction naturelle
- l’état devient faux,
- aucun nouvel état ne le remplace,
- la notification persistante est **supprimée**.

---

### 🔹 Notification éphémère = ÉVÉNEMENT

Une notification éphémère :

- signale qu’**un fait s’est produit**,
- peut être ignorée sans perte de cohérence,
- ne doit jamais être utilisée pour représenter un état durable.

---

## 🚫 INTERDICTIONS TEMPORELLES & ÉVÉNEMENTS DÉGUISÉS (PERSISTANT)

Cette section complète et précise le cadre normatif applicable
aux **notifications persistantes**, afin d’éliminer toute ambiguïté
entre **état courant** et **événement passé**.

---

### ⛔ Interdiction de référence au passé

Une notification persistante **ne doit contenir aucune information temporelle**.

Sont strictement interdits :

- timestamps (date, heure, `now()`, durée écoulée),
- compteurs, numéros de tentative ou d’occurrence,
- références à une action passée ou à un résultat,
- formulations de type :
  - « vient de… »
  - « a été… »
  - « relancé »
  - « échoué »
  - « tentative n°X »

👉 Toute notification persistante décrivant un fait passé
est considérée comme **sémantiquement invalide**.

---

### 🔁 Test de recalculabilité forte (obligatoire)

Toute notification persistante doit satisfaire le test suivant :

> Après un redémarrage complet de Home Assistant,
> sans log, sans historique, sans mémoire implicite,
> la notification doit pouvoir être **recréée correctement**
> à partir du **seul état courant**.

Si la notification dépend :

- d’un événement antérieur,
- d’un succès ou d’un échec passé,
- d’une action utilisateur,
- d’un compteur ou d’une tentative,

👉 elle est **contractuellement interdite**.

---

### ❌ Événement déguisé (violation contractuelle)

Est qualifiée **d’événement déguisé** toute notification persistante qui :

- est déclenchée par une action ou une transition,
- confirme un succès ou un échec,
- décrit un changement passé,
- ne possède pas de condition d’extinction explicite,
- ne peut pas être recalculée sans historique.

Un événement déguisé constitue :

> une **dette sémantique UI**
> et une **violation du contrat Notifications Arsenal**.

---

### 🧠 Vitalité & charge cognitive

Tout état candidat à une notification persistante
doit être évalué selon sa **vitalité informationnelle** :

- 🟥 **Vital**  
  L’état doit rester visible tant qu’il est vrai.
- 🟧 **Non vital**  
  L’état est réel mais peut disparaître sans conséquence.
- ❓ **Indéterminé**  
  Requiert une décision métier explicite.

👉 Un état **non vital** ou **indéterminé**
n’est **pas éligible par défaut**
à une notification persistante.

---

### 🧾 Clause de conformité rétroactive

Toute notification persistante existante
doit pouvoir être justifiée
au regard du présent contrat.

À défaut :

- elle peut être **techniquement fonctionnelle**,
- mais est considérée comme **architecturalement invalide**.

---

## 🔄 CYCLE DE VIE NORMATIF (PERSISTANT)

Pour une notification persistante :

1. **Apparition**
   - l’état devient vrai,
   - la notification est affichée.

2. **Maintien**
   - l’état reste vrai,
   - la notification reste visible.

3. **Disqualification ou extinction**
   - l’état devient faux,
   - la notification est remplacée ou supprimée.

👉 Il est interdit de conserver une notification persistante
dont l’état n’est plus valide.

---

## 🏷️ IDENTITÉ & UNICITÉ

Une notification persistante :

- est **unique par état métier**,
- ne doit **jamais être empilée**,
- peut être identifiée par un identifiant stable
  lorsqu’un remplacement est requis.

Il est interdit :

- d’avoir plusieurs notifications persistantes
  représentant le **même état**,
- d’utiliser une notification persistante
  comme journal d’événements.

---

## 🧠 SÉMANTIQUE IMPOSÉE

- Le **titre**, l’**alias** et l’**identité** d’une notification persistante
  décrivent **l’état**, jamais l’action.
- Les **actions suggérées** (ouvrir, fermer, activer, désactiver) :
  - sont contextuelles,
  - figurent uniquement dans le **contenu du message**,
  - ne définissent jamais l’identité de la notification.

---

## 🧾 FORMAT NORMATIF DES NOTIFICATIONS

Cette section définit le **format obligatoire** de toute notification Arsenal,
qu’elle soit **éphémère** ou **persistante**.

Elle vise à garantir :

- une **identification immédiate du domaine fonctionnel**,
- une **lecture homogène dans l’UI**,
- une **cohérence transverse** entre tous les sous-systèmes.

---

### 🏷️ Titre — Principe de forme

Toute notification Arsenal **doit** posséder un titre lisible immédiatement,
identifiant son domaine. Règles obligatoires :

- le titre commence **toujours par un emoji de domaine**, en tout début de
  titre, suivi d’un espace,
- l’emoji identifie le **domaine fonctionnel principal**,
- le titre décrit un **état** ou une **situation**, jamais une action,
- quand un séparateur est utilisé, c’est le tiret demi-cadratin `–` —
  jamais le cadratin long `—`.

Pour les notifications persistantes, ces règles s’appliquent
obligatoirement à chaque appel `persistent_notification.create`.

Sont interdits dans le titre :

- verbes d’action (`démarrage`, `relance`, `arrêt`, `tentative`),
- références temporelles,
- confirmations de succès ou d’échec,
- formulations événementielles.

👉 Le titre **désigne un état**, jamais un fait passé.

**Le séparateur `–` n’est pas un gabarit imposé à tous les titres.** Le
patron `<emoji> <Domaine> – <État>` reste un bon défaut quand domaine et
état gagnent à être distingués, mais un titre nominal court et déjà
univoque est tout aussi conforme — le choix relève de la lisibilité, pas
d’une contrainte mécanique :

- avec séparateur, parce que domaine et état apportent chacun une
  information distincte : `🔥 Chauffage – Mode Confort`,
  `🍽️ Lave-vaisselle – Cycle en cours` ;
- sans séparateur, parce que le titre est déjà un état complet et lisible :
  `🔒 Alarme activée`, `🔁 Bouclage ECS actif`, `👤 Présence Parent 2`.

Ne pas forcer un séparateur qui n’apporterait aucune séparation sémantique
réelle ; ne pas le supprimer là où il clarifie effectivement le titre.

**Plusieurs notifications pour un même objet.** Lorsqu’un même équipement
porte plusieurs notifications persistantes distinctes par leur fonction, le
titre différencie la fonction plutôt que de répéter un intitulé générique
de l’objet — par exemple, pour un véhicule portant une notification de
charge et une notification de climatisation :

- `🔋 Audi A3 e-tron – Charge`
- `❄️ Audi A3 e-tron – Climatisation`

plutôt qu’un titre générique unique (`🚗 Voiture – Audi A3 e-tron`) répété
pour deux fonctions différentes. Orientation retenue pour un futur lot
runtime — non appliquée par la présente modification documentaire.

---

### 📝 Message — Règles de contenu

Le corps du message :

- décrit la **situation courante**,
- peut préciser :
  - la valeur cible,
  - la raison métier,
  - le contexte décisionnel,
- peut contenir des **actions suggérées**,
- ne doit jamais définir l’identité de la notification.

---

### 🧑‍🔧 Frontière opérateur / mécanique interne

Une notification est une **interface opérateur**.

Elle n’est ni une documentation d’architecture, ni un diagnostic,
ni une justification contractuelle.

#### ✅ Ce que le message expose

1. le **fait** ou l’**état** utile,
2. son **objet concret** — l’équipement, la pièce, le poste, la valeur,
3. l’**action attendue**, lorsqu’une action humaine est nécessaire,
4. le cas échéant, une **conséquence directement utile à la décision**.

#### ⛔ Ce que le message n’expose jamais

- l’**architecture interne** d’Arsenal — projection, autorité, lecteur pur,
  writer unique, couche, lot, chantier, arbitrage,
- les règles de **déduplication**, d’identifiant ou d’unicité,
- les règles de **persistance**, de suppression manuelle ou de **recréation**,
- les mécanismes de **réconciliation** au démarrage,
- les **détails d’implémentation** — nom de script, de service, de fichier,
  ou d’entité technique non lisible par l’opérateur,
- les **justifications contractuelles ou doctrinales**
  (« le contrat impose… », « décision toujours souveraine »,
  « ce signalement n’agit pas »),
- une **paraphrase de son propre titre** sans apport d’information.

👉 Ces garanties **restent dues**, mais ailleurs : contrat, en-tête de
fichier, commentaire de code, attribut technique, vue de diagnostic.
**Jamais le message opérateur.**

#### 📏 Corps minimal — jamais vide

Le corps d’une notification **n’est jamais vide**.

Un corps vide est **techniquement toléré** par Home Assistant, mais il produit
une notification **sémantiquement incomplète** et **dépendante d’un
comportement implicite de la plateforme**. Il est **interdit**.

Lorsque le **titre énonce déjà le fait**, le corps prend une **forme compacte
et explicite** — état, objet, cause ou action :

> `État : activée.` · `Programme : Confort.` · `Mode maison : Vacances.`

Trois règles encadrent cette forme :

- **Un léger chevauchement avec le titre est acceptable**, et préférable à un
  corps vide artificiel.
- **Aucune information métier n’est inventée** pour remplir le corps. À défaut
  de complément factuel disponible dans l’autorité que l’automation lit déjà,
  la forme compacte suffit.
- La longue paraphrase du titre reste **interdite** : c’est elle que la forme
  compacte remplace.

#### 🚧 Bornes de la simplification

Une réécriture rédactionnelle ne doit **jamais** faire disparaître :

- une **gravité** ou une urgence réelle,
- une **échéance**,
- une **cause utile** au diagnostic humain,
- une **action requise**,
- une **donnée dynamique utile** — liste, valeur, cible, motif.

👉 Entre concision et perte d’information, **l’information l’emporte**.

Cette règle est **rédactionnelle**. Elle ne modifie ni la nature
informationnelle d’une notification, ni son canal, ni son cycle de vie,
ni son identité.

---

### 🔡 Ponctuation et forme du corps

Le corps d’une notification se ponctue selon la nature du contenu, pas
mécaniquement :

- **Phrase ou proposition rédigée** (naturelle, ou compacte `Label :
  valeur` constituant un énoncé complet) → **point final obligatoire**.
  `État : activée.` · `Programme : Confort.` · `Mode maison : Vacances.` ·
  `Parent 2 est présent.`
- **Valeur dynamique brute, unité, pourcentage, ou liste jointe terminant
  le message** → pas de point mécanique lorsqu’il n’a aucun rôle
  syntaxique et dégrade la lecture d’une valeur.
  `SOC : {{ states('sensor.bluetti_battery_soc') }} %` ·
  `Postes dus : {{ state_attr('sensor.aspirateur_entretien_du', 'postes_dus') | join(', ') }}`
- **Listes** — fragments nominaux courts : pas de point par item ; items
  formés de phrases complètes : ponctuation normale de phrase.

👉 Une phrase rédigée se ponctue toujours ; un affichage de donnée brute
n’y est pas mécaniquement contraint. Un même message ne mélange pas une
ligne rédigée pointée et des lignes de données sans logique explicite
entre les deux conventions.

### 🗣️ Vocabulaire d’état et de processus

Le contrat n’impose **aucun mot unique** pour désigner un état actif :
`actif`, `activé(e)`, `présent`, `allumé`, ou tout autre terme métier
approprié sont conformes — le choix suit le vocabulaire naturel de l’objet
décrit, pas une convention lexicale forcée.

`en cours` est réservé en priorité aux **processus réellement continus** —
charge, chauffage/refroidissement/déshumidification, lavage, mission
aspirateur, ou tout autre déroulement temporel réel :

`État : chauffage en cours.` · `État : refroidissement en cours.` ·
`État : lavage en cours.`

`en cours` n’est pas un synonyme universel de `actif` : un état stable sans
déroulement propre reste désigné par le terme métier le plus naturel —
`🔒 Alarme activée` / `État : activée.`, `🔁 Bouclage ECS actif` /
`État : actif.`

### 🗨️ Phrases naturelles

Une phrase naturelle est autorisée, et préférable à la forme compacte
`Label : valeur` lorsqu’elle est plus lisible pour l’objet décrit :

`Parent 2 est présent.` · `L’éclairage du garage est allumé.`

Il n’est pas nécessaire de reformuler ces messages en `État : présent.` ou
`État : allumé.` pour obtenir une uniformité artificielle : la forme
compacte et la phrase naturelle coexistent légitimement selon ce qui se lit
le mieux pour l’objet décrit.

### 🩺 Diagnostics — latitude de style

Une notification de diagnostic ou d’anomalie peut être plus longue,
multiligne, explicative et techniquement précise lorsque c’est utile à la
décision humaine — une instruction ou une recommandation explicite y est
autorisée dès qu’une action humaine est réellement attendue (cf.
`🔋 Rain Bird – Batterie critique` ci-dessous). Le style diagnostic n’est
pas contraint à la même concision qu’une simple projection d’état ; il
reste cependant soumis à la frontière opérateur / mécanique interne
ci-dessus — la technicité porte sur le fait observé, jamais sur
l’architecture Arsenal.

### 🖋️ Markdown et mise en valeur

Une mise en valeur (gras, emphase) répond à un besoin réel de lisibilité —
par exemple souligner le label d’une valeur (`**Postes dus :**`). Éviter
les particularités de style isolées, propres à un seul domaine, sans
justification UX transverse.

---

### 🧾 Exemples normatifs

**Notification persistante**

| Catégorie | Titre | Corps |
|---|---|---|
| État compact, titre avec demi-cadratin | `🔥 Chauffage – Mode Confort` | `Programme : Confort.` |
| État compact, titre sans demi-cadratin (conforme) | `🔒 Alarme activée` | `État : activée.` |
| Phrase naturelle, titre avec demi-cadratin | `💡 Simulation de présence – Garage` | `L’éclairage du garage est allumé.` |
| Phrase naturelle, titre sans demi-cadratin | `👤 Présence Parent 2` | `Parent 2 est présent.` |
| Processus en cours | `🍽️ Lave-vaisselle – Cycle en cours` | `État : lavage en cours.` |
| Valeur dynamique brute | `⚡ Énergie chaudière – Bluetti actif` | `SOC : {{ states('sensor.bluetti_battery_soc') }} %` |
| Liste | `🧰 Aspirateur – Entretien requis` | `Postes dus : {{ state_attr('sensor.aspirateur_entretien_du', 'postes_dus') \| join(', ') }}` |

**Notification mobile — diagnostic / action requise**

| Titre | Corps |
|---|---|
| `🔋 Rain Bird – Batterie critique` | `Le contrôleur Rain Bird est à 8 %. Remplacement des piles à prioriser.` |

---

## 🛡️ ROBUSTESSE & COHÉRENCE

Le système de notifications doit garantir :

- absence de notification persistante orpheline,
- cohérence après reload YAML,
- recalcul possible à partir du seul état courant,
- absence de dépendance à un historique implicite.

Une notification persistante est considérée comme :

> une **vue synthétique**,  
> pas comme une source de vérité.

---

## ⏱️ ORDRE — AGIR, PUIS NOTIFIER

Dans une séquence, **une notification mobile vient après toutes les actions**.

Une notification peut échouer : téléphone remplacé, application réinstallée,
service `notify` renommé. Home Assistant arrête alors la séquence, et rien de ce
qui suit n’est exécuté. `continue_on_error` n’y change rien quand le service est
absent. Placée avant une minuterie ou une remise à zéro, la notification peut
donc empêcher une réparation.

Règles :

- armer, annuler, remettre à zéro, commander, écrire un verdict : **avant** ;
- notifier : **ensuite** ;
- une valeur citée dans le message et modifiée par l’action est lue dans une
  variable **avant** l’action.

Peuvent suivre une notification mobile : une autre notification, une ligne de
journal, une attente, un `stop`.

Appeler un script qui notifie revient à notifier : son échec arrête aussi
l’appelant. Si l’appelant doit agir ensuite, le script appelé **détache** sa
notification : `script.turn_on` vers `script.notification_envoyer`, champs sous
`data.variables`. Son échec n’arrête alors rien, mais rien ne garantit qu’elle
parte avant l’action suivante.

Une notification qui doit précéder l’action est une **dérogation**, déclarée avec
son motif dans `check_notifications_contracts.py` (règle T7) :

| Bloc | Motif |
|---|---|
| `script.redemarrer_box` | action manuelle : prévenir tant que la box est alimentée |
| `script.lancer_vaisselle_et_bouclage` | annonce du départ, 30 min au plus avant le bouclage |
| `10120000000001` (batteries faibles) | le verrou du jour atteste un envoi : un envoi manqué reste à refaire |

---

## 🛑 INVARIANTS ABSOLUS

Il est strictement interdit que :

- une notification persistante subsiste
  alors que l’état qu’elle représente est faux,
- une notification persistante décrive un événement passé,
- une notification éphémère soit utilisée
  pour maintenir un état,
- une notification remplace un dashboard ou un diagnostic,
- une notification décide à la place du système métier,
- l’échec d’une notification empêche une action.

---

## 📌 PORTÉE CONTRACTUELLE

Ce contrat constitue la **référence normative transverse**
pour tout usage des notifications dans Arsenal.

Tout sous-système (chauffage, aération, énergie, mobilité, sécurité, etc.)
souhaitant utiliser des notifications persistantes
doit s’aligner sur les principes définis ici.

Toute extension devra :

- respecter ce socle,
- être explicitement documentée,
- ne jamais contredire les principes fondamentaux.

---

## ✅ STATUT

- Contrat normatif : **ACTIF**
- Domaine : **Notifications**
- Évolutivité : **PRÉVUE**
- Rôle : **STRUCTURANT**

# ==========================================================