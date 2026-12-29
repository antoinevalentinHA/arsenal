# Chantier TRANSVERSE (C58) — Fiabilisation de la présence sécurité et du cycle désarmement / réarmement

| Champ | Valeur |
|---|---|
| **Chantier** | Rendre fiable et rapide le cycle **présence → désarmement → absence → réarmement** de l'alarme, en traitant les causes de latence et d'incohérence dans les **sources de présence**, sans complexifier la décision. |
| **Domaine** | Transverse — présence (sécurité) ; consommateur principal : alarme. |
| **Statut** | **Ouvert (2026-10-13) — lot 1 (Wi-Fi) fusionné (#879) et déployé (constat indirect du 2026-12-23, §3.7) ; référentiel BSSID vérifié et assaini ; incident du changement de téléphone (D11, D12) remédié en configuration le 2026-12-23 ; L7 engagé le 2026-12-23 et livré (runtime + contrat + CI, #902), déployé ; état nominal constaté sur l'instance le 2026-12-23 ; L3 réalisé le 2026-12-23 (D3 levé). **Campagne d'analyse du 2026-12-28 (§6)** : douze mois d'historique relus, responsabilité du téléphone de Parent 2 qualifiée (révélateur, pas cause), défauts D13–D15, lots L8–L12, trois arbitrages ouverts (A1–A3), protocole de sortie du mode test écrit. **L8 et L9 fusionnés (#966, #967) et chargés sur l'instance le 2026-12-29 (§6.5) ; effet réel non constaté ; fenêtre de mesure M1 ouverte. L10 (observation Bluetooth, mesure seule) engagé, fusionné (#969) et chargé sur l'instance le 2026-12-29 (§6.6) ; émetteurs des téléphones et liste d'autorisation iBeacon = gestes opérateur restants.** |
| **Priorité** | P1 |
| **Ouvert le** | 2026-10-13, par promotion partielle du dossier dormant **D-PRES** sur décision de l'opérateur. |
| **Dossier d'origine** | [`cadrage_dette_modelisation_presence.md`](../../02_constats/transverses/cadrage_dette_modelisation_presence.md) (D-PRES) — questions §9-1, §9-4 et §9-6, risques R4, R7, R8. Le reste de D-PRES demeure dormant. |
| **Constat d'entrée** | [`audit_latence_desarmement_automatique.md`](../../01_rapports/alarme/audit_latence_desarmement_automatique.md) |
| **Registre** | Ligne **C58**, ① Actifs, [`REGISTRE_CHANTIERS.md`](../../REGISTRE_CHANTIERS.md). Ce document est la source faisant foi. |
| **Dépendances** | **C1** dépend de C58 : le test positif S3 exige une latence de désarmement maîtrisée. **C54** conserve son périmètre propre. |

> **Confidentialité.** Le dépôt est public. Ce document ne contient ni BSSID, ni coordonnée, ni horaire de déplacement, ni information d'absence, ni état opérationnel courant de l'alarme. Les mesures détaillées restent hors dépôt (`arsenal-runtime/analyses/`).

---

## 1. Orientation de l'opérateur (2026-10-13)

1. **L'alarme est un dispositif de confort et de dissuasion**, pas une télésurveillance. Priorités, dans l'ordre : désarmement rapide et automatique à l'arrivée, réarmement fiable au départ, aucun déclenchement sonore intempestif, architecture simple et robuste.
2. **Désarmement transitoire de proximité accepté.** Un téléphone de la famille passant près du domicile peut désarmer l'alarme. Ce n'est pas un faux désarmement à éliminer, à condition que l'alarme se **réarme** lorsque les conditions d'armement sont de nouveau réunies.
3. **Inacceptable** : qu'une information périmée, un équipement inutilisé ou un défaut de réconciliation laisse **durablement** l'alarme dans un état incohérent.
4. **Wi-Fi maintenu.** La présence sécurité peut être établie par le GPS **ou** par le Wi-Fi domestique, sans confirmation simultanée des deux sources.
5. **Ordre de priorité** : (1) remettre le Wi-Fi en fonctionnement ; (2) optimiser les réglages du téléphone de Parent 2, puis de Parent 1 ; (3) retirer l'appareil inutilisé des sources de Parent 1 ; (4) mesurer ; (5) étudier des améliorations GPS supplémentaires seulement si elles restent utiles.
6. **Inchangés jusqu'à nouvel arbitrage** : réglages de fonctionnement de l'alarme, temporisations (`delay_on` 15 s du désarmement, 5 min de l'absence confirmée), délai d'entrée, politique d'armement. Le rayon de `zone.maison_securite` n'est pas intangible, mais ne change pas sans étude des consommateurs.

---

## 2. Défauts confirmés

| Id | Défaut | Preuve | Impact |
|---|---|---|---|
| **D1** | **Branche Wi-Fi inerte depuis le 2026-03-31.** `binary_sensor.presence_wifi_maison` comparait le référentiel canonique (12 hex) au BSSID brut Companion (`aa:bb:…`) sans normaliser ce dernier, en violation de `bssid.md` §6/§11. `binary_sensor.wifi_nouveau_bssid` normalisait correctement. | lecture du code ; format du référentiel vérifié dans les sauvegardes ; test de rendu (l'ancien template échoue sur 9 cas sur 14) | le Wi-Fi, conçu comme source rapide et indépendante du GPS, n'a contribué à aucune présence ; plus de fausses absences au domicile |
| **D2** | **Aucune protection contre un BSSID figé.** Le capteur BSSID n'est publié qu'au changement ; une transition perdue fige la valeur sans expiration. | code Companion (`NetworkSensorManager`) et HA (`mobile_app`) | sans correction, D1 corrigé seul aurait pu maintenir une présence fictive |
| **D3** | **Appareil inutilisé dans les sources de `person.parent_1`.** Un appareil rangé reste un tracker actif de la personne ; HA retient le tracker GPS le plus récent. | registre `person` | chemin potentiel de présence fictive pour Parent 1 (terme `person.parent_1 == 'Maison securite'`) — **levé par L3 le 2026-12-23** |
| **D4** | **Divergence contrat / code sur `person.*`.** `presence.md` affirme que la présence sécurité ne consomme aucune projection `person.*` ; `presence.yaml` teste `person.parent_* == 'Maison securite'`. | lecture | ambiguïté sur les sources autorisées ; D3 n'est un risque que parce que ce terme existe |
| **D5** | **Haute précision tardive et neutralisée.** Activée par HA sur l'approche vue par HA (donc après une livraison parfois retardée), envoyée sans priorité FCM (volet traité par **L8**, effet à mesurer par L9), et désactivée en totalité par `turn_off` à chaque désarmement (volet non traité). | contrat `mobile.high_accuracy.contextuel`, code Companion | la densification GPS n'aide presque jamais au moment de l'arrivée (cf. constat d'entrée) |
| **D6** | **Détection d'arrivée GPS sur une géofence de 40 m**, sous le minimum recommandé par Android (100 à 150 m). | doc Android ; distances mesurées | cause structurelle de la latence GPS (constat d'entrée) |
| **D11** | **Couche téléphones sans contrôle de cohérence.** Les helpers `input_text.telephone_parent_*_{notify,wifi_bssid,tracker}` sont dérivés du nom du téléphone par convention de nommage (`10120000000017`). Rien ne vérifie qu'ils désignent des entités vivantes, ni que le tracker dérivé est celui que suit `person.parent_*`. | incident du 2026-12-23 (§3.7), traces et registres HA | un changement de téléphone peut laisser la présence Wi-Fi et l'apprentissage BSSID sur un appareil muet, sans aucun signal |
| **D12** | **Apprentissage BSSID sans garde de fraîcheur.** Un BSSID publié **avant** l'entrée de la personne dans `Maison securite` (valeur figée, transmission perdue : D2) est appris dès l'entrée. `bssid.md` §10.1 l'admet explicitement (« aucune fenêtre de tolérance »). | incident du 2026-12-23 (§3.7) ; lecture de `bssid.md` et `nouveau.yaml` | pollution du référentiel par un réseau extérieur, puis présence Wi-Fi fictive durable (D2 n'était corrigé que côté présence) |
| **D13** | **Détection d'arrivée sur une chaîne unique non garantie.** La preuve d'arrivée repose sur la géofence réseau de 40 m du téléphone, évaluée par Android toutes les deux minutes environ en arrière-plan, sous le rayon minimum spécifié ; le Wi-Fi n'arrive pas plus tôt. Un retour à pied a de l'ordre d'une chance sur deux d'être vu avant la porte. | audit du 2026-12-28 §4–§5 ; documentation Android | 17 % de délais expirés pour Parent 2 seul depuis L1 ; aucune marge côté Arsenal (15 s) |
| **D14** | **Les géofences larges ne servent pas les retours courts.** Un retour après une absence courte ne franchit ni `zone.home` (9 %) ni, une fois sur deux, `zone.approche_securite` : la haute précision contextuelle est structurellement inopérante pour la moitié des retours. | audit §4.2 | toute amélioration limitée aux absences longues laisse la moitié du défaut |
| **D15** | **Perte des géofences d'un téléphone après remplacement.** Le nouveau téléphone de Parent 1 n'a plus émis d'événement de géofence après son remplacement, alors que ses positions continuent d'arriver ; le suivi par zones semble inactif sur l'appareil. | audit §3 ; événements de géofence par appareil | la reconnaissance de Parent 1 ne tient plus qu'à la localisation d'arrière-plan ; à vérifier sur le téléphone (L2) |

---

## 3. Lots

| Lot | Contenu | Nature | État |
|---|---|---|---|
| **L1** | Wi-Fi : normalisation des deux côtés + règle de fraîcheur (`bssid.md` §11.1) ; contrôles T16/T17 ; test de rendu | runtime + contrat + CI | **fusionné (#879) et déployé** (constat indirect du 2026-12-23, §3.7) ; précondition (référentiel) levée |
| **L2** | Réglages des téléphones (Parent 2 prioritaire, puis Parent 1), relevé de l'historique de localisation Companion | acte opérateur sur les téléphones | à faire |
| **L3** | Retrait de l'appareil inutilisé des trackers de `person.parent_1`, après inventaire des dépendances | configuration HA (interface Personnes) | **réalisé le 2026-12-23** (GO opérateur) — §3.7 |
| **L4** | Mesure avant / après (analyse hors ligne d'une sauvegarde) | analyse | après L1–L3 |
| **L5** | Améliorations GPS conditionnelles : anneau d'approche haute précision natif Companion (exige la fin du `turn_off` Arsenal, amendement `mobile.high_accuracy.contextuel`), et/ou rayon de `zone.maison_securite` | contrat + runtime | conditionnel aux résultats de L4 |
| **L6** | Alignement contractuel des sources de présence sécurité (D4) | contrat | sur arbitrage |
| **L7** | Cohérence de la couche téléphones et fraîcheur de l'apprentissage BSSID (D11, D12) — §3.7 | runtime + contrat + CI | **livré (#902) et déployé ; état nominal constaté le 2026-12-23** (engagé le 2026-12-23) |
| **L8** | Priorité FCM haute (`priority: high`, `ttl: 0`) sur toute commande Core Mobile (D5) ; contrat `mobile.high_accuracy.contextuel` v2.3, contrôle T12, essai de banc | runtime + contrat + CI | **Fusionné (#966) et chargé le 2026-12-29** (`script.reload` ; configuration chargée identique au commit, §6.5) ; effet réel à constater à la prochaine approche sous `armed_away` (critère 8) |
| **L9** | Historisation de mesure (microscope daté, contrat recorder) : `person.parent_*`, `presence_wifi_maison`, projections confirmées, `timer.delai_entree`, `timer.high_accuracy_securite`, capteurs HP des téléphones, diagnostics d'incohérence | `recorder.yaml` + capteurs de diagnostic `haute_precision_parent_*`, `zone_securite_parent_*` | **Fusionné (#967) et chargé le 2026-12-29** (redémarrage de Home Assistant ; les treize entités du microscope sont présentes dans l'historique depuis le redémarrage, §6.5) ; échéance du microscope 2027-03-31 ; fenêtre M1 ouverte le 2026-12-29 |
| **L10** | Observation locale Bluetooth : balises iBeacon des deux téléphones (émetteur Companion) vues par les quatre passerelles ESPHome (`ble_presence`/`ble_rssi`, identifiants hors dépôt), voie native `ibeacon` en comparaison, projections synthétiques, microscope daté 2027-03-31, **sans effet sur la présence** ; contrat [`ble_observation.md`](../../../contrats/ble_observation.md) (O-1 à O-9, T1–T7) ; [dossier de pilote](../../02_conception/presence/dossier_pilote_observation_ble.md) | configuration + contrat + CI + microscope | **engagé le 2026-12-29** (GO opérateur, §6.6) ; critères fixés avant mesure : > 80 % de premières observations avant la porte (Parent 2), 0 observation sans retour, chaîne disponible > 95 % ; réfutation < 50 % |
| **L11** | Contrat `presence.md` : présence établie / absence établie / incertitude / qualité d'observation ; preuves anonymes interdites pour désarmer ; ordre confort ← sécurité ; D4 tranché (remplace L6) | contrat | sur arbitrages A1–A3 |
| **L12** | Protocole de sortie durable du mode test (fenêtres M1/M2, indicateurs I1–I14, acceptation, échec, retour arrière) | plan d'action | **écrit** ; critère 1 révisé le 2026-12-29 : **zéro déclenchement intempestif observé** sur fenêtre représentative (remplace ≤ 5 % / ≤ 7 %) : [`plan_sortie_mode_test_alarme.md`](../../03_plans_action/alarme/plan_sortie_mode_test_alarme.md) ; exécution = opérateur |

### 3.1 Lot 1 — Wi-Fi (préparé)

- **Normalisation** : référentiel **et** valeur observée passés par `lower | replace(':','') | replace('-','')`, validation 12 hex, conformément à `bssid.md` §6. La sémantique OU est conservée : un seul téléphone en Wi-Fi domestique suffit.
- **Fraîcheur** (`bssid.md` §11.1) : le Wi-Fi d'un téléphone ne compte plus si le GPS **du même téléphone** est `not_home` et, soit y est passé **après** le dernier changement de son BSSID, soit continue de rapporter des positions hors domicile **plus de 10 min** après ce changement (cas du redémarrage de Home Assistant). La source la plus récente l'emporte. Seul `not_home` contredit le Wi-Fi : la dérive GPS au domicile ne crée pas de fausse absence. Un GPS muet ne retire jamais le Wi-Fi. Aucune expiration temporelle (limite assumée, §11.1).
- **Effets attendus** :
  - le Wi-Fi redevient une source de présence, indépendante du GPS, typiquement à la porte ;
  - une fausse absence au domicile devient plus rare, ce qui réduit les armements avec occupants quand un téléphone est connecté ;
  - un téléphone resté au domicile en Wi-Fi maintient la présence, ce qui empêche l'armement automatique. C'est cohérent avec la règle « GPS OU Wi-Fi ».
- **Consommateurs du signal brut** concernés par la remise en service : désarmement et armement automatiques (via les projections confirmées, contrat 30), présence confort (`presence_famille_unifiee`), et les consommateurs directs du brut (ECS / bouclage, volets, éclairage jardin). Tous en lecture du même signal ; l'effet est une présence au domicile plus continue.
- **Aucun ID créé, aucun alias ni entité renommés.** Déploiement : `template.reload`.

---

### 3.2 Lot 2 — Réglages des téléphones (acte opérateur)

Diagnostic (détail hors dépôt : `arsenal-runtime/analyses/alarme_pixel6a_tablette_rayon_20261013/`) :

- **Téléphone de Parent 2 (prioritaire).** Problème d'**acquisition**, pas de transmission. Le fix « dans les 40 m » est pris tard (médiane 31 s après l'ouverture), puis transmis en moins de 2 s. **La haute précision commandée par Arsenal ne démarre que dans 29 % des cas**, contre 93 % sur le téléphone de Parent 1. Hypothèse forte : Android interdit le démarrage d'un service de localisation au premier plan depuis l'arrière-plan, sauf exemption d'optimisation de batterie ou message FCM prioritaire. Les commandes partent sans priorité.
- **Téléphone de Parent 1.** Problème de **transmission par lots**. L'acquisition est précoce, et la haute précision démarre en 2,8 s en médiane.

Réglages à vérifier, puis à consigner (avant / après), sur chaque téléphone, Parent 2 d'abord :

| # | Écran | Valeur cible | Mécanisme visé |
|---|---|---|---|
| 1 | Paramètres › Applications › Home Assistant › Utilisation de la batterie par l'appli | autoriser l'arrière-plan, **Non restreinte** | démarrage de la haute précision (P2), lots (P1) |
| 2 | même écran | **Suspendre l'activité si inutilisée** : désactivé | hibernation |
| 3 | Applications › Home Assistant › Autorisations › Position | **Toujours autoriser** + **Utiliser la position exacte** | précision des fix, capteur BSSID |
| 4 | Paramètres › Position › Services de localisation | **Précision de la localisation Google**, **recherche Wi-Fi**, **recherche Bluetooth** : activés | qualité et rapidité des fix, géofences |
| 5 | Paramètres › Batterie | relever économiseur de batterie et batterie adaptative | restrictions d'arrière-plan |
| 6 | App › Paramètres › Application compagnon › Gérer les capteurs › Localisation en arrière-plan | activé ; précision minimale **200** (ne pas abaisser) ; haute précision 5 s ; **« uniquement en entrant dans une zone » désactivé** tant qu'Arsenal envoie `turn_off` | cohérence avec Arsenal |
| 7 | même écran › Localisation des zones / Localisation précise unique | activés | géofences, rattrapage de précision |
| 8 | App › Paramètres › serveur | **Connexion persistante : Toujours** ; réseau maison (SSID) renseigné ; URL interne et externe correctes | commandes livrées sans délai FCM |
| 9 | App › Paramètres › Suivi de la localisation | **historique de localisation activé** | mesure (§3.4) |
| 10 | Play Store | application Companion à jour | correctifs |

### 3.3 Lot 3 — Retrait de l'appareil inutilisé de `person.parent_1` (configuration HA, sur GO)

Dépendances vérifiées : aucune référence à cet appareil dans le dépôt. Aucune automatisation ni notification ne le cible. Aucune activité dans les sauvegardes disponibles. Aucun code ne lit l'attribut `device_trackers`. Le risque de présence fictive reste théorique (aucune occurrence observée), mais le chemin existe : HA retient le tracker GPS mis à jour le plus récemment.

Procédure (configuration hors Git, donc à consigner ici une fois faite) :
1. **Avant** : dans Outils de développement › États, relever `person.parent_1` (attributs `source`, `device_trackers`) et vérifier que `input_text.telephone_parent_1_tracker` désigne le téléphone de Parent 1. Sauvegarder la configuration.
2. **Retrait** : Paramètres › Personnes › Parent 1 › retirer l'appareil inutilisé de la liste des appareils suivis › Mettre à jour. Les entités et l'intégration de l'appareil sont conservées.
3. **Après** : la source de `person.parent_1` est le téléphone, et l'état est inchangé.

### 3.4 Lot 4 — Mesures

- **Avant** (référence du constat d'entrée) : 58 retours avec ouverture sur 73 désarmés à T0 + 60 s ou avant ; 37 % de délais d'entrée expirés.
- **Après** L1, L2 et L3 : analyse hors ligne d'une sauvegarde couvrant au moins 20 retours avec ouverture.
- **Indicateurs** : part des retours désarmés avant l'échéance ; part de ceux portés par le Wi-Fi ; démarrage effectif de la haute précision par téléphone ; acquisition et transmission par téléphone ; armements suivis d'un mouvement dans les 5 min (fausse absence) ; absences non reconnues durables.
- **Historique Companion** (L5 opérateur), après quelques retours : dernière position avant l'arrivée, première dans les 40 m, présence d'entrées « High accuracy », positions écartées et leur motif.

### 3.5 Rayon — éléments pour un arbitrage futur (L5)

- `zone.maison_securite` sert à la fois de zone HA, de géofence Android des téléphones, de condition d'apprentissage BSSID, et elle est figée à 40 m par le contrat `zones.md` (contrôle `check_zones_contracts.py` T3).
- `input_number.zone_securite_radius` (branche « distance » de la présence) n'a pas de valeur initiale. Sa valeur effective, probablement supérieure à 40 m d'après le comportement observé, est à **relever dans l'interface**.
- Ordre de grandeur estimé hors ligne : un rayon de 80 à 100 m rattraperait une part des retours tardifs (estimation fortement dépendante de la vitesse d'approche). En contrepartie, les épisodes de présence par passage à proximité seraient deux à quatre fois plus nombreux, ce qui touche aussi l'éclairage du jardin et les volets pluie. À instruire **après** la mesure L4.

### 3.6 Relevés en direct (2026-10-13, lecture seule de l'interface)

- **D1 confirmé en production** : un téléphone connecté à une borne du domicile publie son BSSID au format brut. Ce BSSID est absent du référentiel tel quel, présent une fois normalisé, et `binary_sensor.presence_wifi_maison` vaut `off`.
- **`input_number.zone_securite_radius` = 60 m** : la branche « distance » de la présence est donc plus large que `zone.maison_securite` (40 m).
- **Appareil inutilisé** : son tracker est `unknown`, sans coordonnées, et `person.parent_1` a le téléphone pour source. Sa contribution est nulle aujourd'hui ; le retrait (L3) est un nettoyage sans effet attendu sur la présence.
- **Référentiel BSSID** : 13 entrées au format canonique, comparées aux bornes du domicile (application Deco). **10** correspondent aux 5 bornes Deco (deux radios chacune), **2** à la box opérateur, **1** à aucun point d'accès du domicile (adresse administrée localement). **Assaini par l'opérateur le 2026-10-13** : l'entrée non identifiée est retirée, il reste 12 entrées (`bssid.md` §13, appartenance à l'infrastructure locale). Le détail par entrée est conservé hors dépôt. Pour éviter un réapprentissage, le réseau correspondant doit être oublié sur les téléphones.

### 3.7 Incident du changement de téléphone (constaté le 2026-12-23)

Relevé en lecture seule de l'instance (registres des appareils et des entités, traces de l'automatisation d'apprentissage `10120000000016`). Le détail, sans valeur publiable, reste hors dépôt.

**Faits.**

- Parent 1 a remplacé son téléphone par un appareil du même modèle. Home Assistant a créé un **second appareil Mobile App** du même nom ; ses 146 entités ont reçu le suffixe `_2`, parfois en fin de nom (`sensor.<tel>_wi_fi_bssid_2`), donc hors de la convention `sensor.<tel>_wi_fi_bssid` de la synchronisation `10120000000017`.
- `person.parent_1` suivait le nouveau tracker. Les helpers `input_text.telephone_parent_1_wifi_bssid` et `_tracker` désignaient toujours l'**ancien** appareil, muet : BSSID figé sur un réseau extérieur au domicile, tracker figé à `not_home`.
- **Apprentissage (D12).** À deux reprises en décembre, à l'entrée de Parent 1 dans `Maison securite` (établie par le nouveau téléphone), l'apprentissage a lu le BSSID figé de l'ancien appareil et l'a intégré : source `parent_1` éligible, candidat absent des bornes Deco et de la box. Le couplage §7 de `bssid.md` était formellement respecté (la personne était dans la zone) ; l'invariant d'appartenance §13 ne l'était pas.
- **Présence Wi-Fi.** Le BSSID figé étant au référentiel, `binary_sensor.presence_wifi_maison` restait `on` en permanence, où que soit Parent 1. La règle §11.1 ne le contredisait pas : l'ancien tracker, figé à `not_home`, portait le même `last_changed` que le BSSID (redémarrage) et ne publiait plus de position, si bien qu'aucune des deux clauses ne s'appliquait. Effet : plus d'armement automatique en l'absence de la famille.
- **L1 est déployé.** Sans la normalisation de la valeur observée (L1), la branche Wi-Fi ne pouvait pas valoir `on` (D1) : l'incident établit le déploiement, de façon indirecte.
- Un relevé de décembre montre en outre une **seconde entrée étrangère** au référentiel (ni borne Deco ni box), antérieure au changement de téléphone, d'origine non retrouvée (traces expirées). Elle n'a pas été réintégrée.

**Remédiation (configuration HA, 2026-12-23).** Ancien appareil supprimé ; 146 entités du nouvel appareil renommées sans suffixe, si bien que les helpers retombent juste sans modification ; `person.parent_1` repointée sur le tracker renommé (le renommage y avait laissé une référence morte : personne `unknown`, sans source de position) ; référentiel remis aux 12 entrées vérifiées le 2026-10-13. Le dépôt n'a pas eu à changer pour cette remédiation. Un téléphone plus ancien, hors service, a aussi été retiré des trackers de `person.parent_1` ; l'appareil inutilisé de L3 y demeure.

**Proposition L7 (non engagée, sur GO).** L'architecture de la couche téléphones (`architecture/notifications_mobiles.md` : helpers de rôle, helper maître, synchronisation) est conservée. L7 lui ajoute ce qui a manqué :

1. **Diagnostic de cohérence par téléphone** (capteur binaire de la couche système) : vrai si les helpers dérivés désignent des entités existantes et disponibles, si le capteur BSSID et le tracker appartiennent au même appareil, et si ce tracker figure dans `person.parent_*`.
2. **Restitution** : notification **persistante** tant que le diagnostic est faux (`📱 Téléphone Parent 1 – Configuration incohérente`) — c'est un état durable (`notifications.md`, canal persistant).
3. **Source inerte** : tant que le diagnostic est faux, la source BSSID de la personne n'alimente ni l'apprentissage ni la présence Wi-Fi ; le GPS reste actif. Révision de `bssid.md` §8.1 et §11.
4. **Fraîcheur de l'apprentissage** (D12) : un BSSID n'est candidat que si le capteur Companion (lu par l'indirection, comme en §11.1) a changé **après** l'entrée de la personne dans `Maison securite` et reste stable pendant une durée à arbitrer. Révision de `bssid.md` §8.1 et §10.1.
5. **Contrôles** : `check_bssid_contracts.py` étendu, test de rendu des cas de l'incident (helpers sur un appareil muet, BSSID figé antérieur à l'entrée dans la zone).

**Arbitrages et réalisation (2026-12-23).** L7 engagé par l'opérateur avec **coupure du Wi-Fi sur incohérence** (point 3). Durée de stabilité (point 4) : **2 minutes**, valeur par défaut retenue à la réalisation, sans arbitrage contraire ; elle se règle en un point (`nouveau.yaml`) et dans `bssid.md` §8.7.

| Élément | Réalisation |
|---|---|
| Diagnostic | `binary_sensor.telephone_incoherent_parent_{1,2}` (`12_template_sensors/system/bssid/telephones_coherence.yaml`), `device_class: problem`, attribut `motif` lisible ; indisponible tant que les helpers ne sont pas restaurés |
| Présence Wi-Fi | un téléphone au diagnostic `on` ne compte pas ; indisponible ne coupe rien (pas de fausse absence au démarrage) |
| Apprentissage | source éligible seulement si le diagnostic vaut `off` ; candidat seulement si le BSSID Companion a changé après l'entrée de la personne dans la zone et n'a pas changé depuis 2 min ; garde résiduelle de `10120000000016` complétée |
| Notification | automatisation `10120000000035` (ID attribué selon la doctrine : dernier ID `1012` observé au dépôt et sur l'instance = `…034`, aucun usage dans les branches ou PR ouvertes) : persistante `📱 Téléphone Parent N – Configuration incohérente` après 2 min, mise à jour sur changement de motif, retirée au retour à `off`, re-projetée à la stabilisation |
| Contrats | `bssid.md` §8.1, §8.6, §8.7 (nouveau), §10.1, §10.3, §11.2 (nouveau), §12–§14, §16, §17 ; `architecture/notifications_mobiles.md` (diagnostic, procédure de changement de téléphone) ; `presence.md` (renvoi §11.2) |
| CI | `check_bssid_contracts.py` T18–T21, éprouvés par mutation (9 mutations distinctes, toutes détectées) ; tests de rendu `test_presence_wifi_maison.py` (+5, dont l'incident rejoué) et `test_bssid_apprentissage_l7.py` (14) |
| Vérifications sur l'instance | rendu des nouveaux templates par l'API de rendu (lecture seule) : diagnostic `off` pour les deux parents dans la configuration actuelle ; configurations de l'incident (capteur `_2` introuvable, tracker d'un autre appareil, tracker non suivi) détectées avec leur motif ; BSSID extérieur courant non candidat même garde de zone forcée |

**Déploiement (2026-12-23).** #902 fusionné et déployé par l'opérateur. Constat sur l'instance (lecture seule, après déploiement) : `binary_sensor.telephone_incoherent_parent_1` et `_2` à `off`, `motif` = `aucun` ; automatisation `10120000000035` chargée, jamais déclenchée ; aucune notification persistante `telephone_incoherent_parent_*` ; `binary_sensor.presence_wifi_maison` à `on` avec Parent 1 au domicile ; `binary_sensor.wifi_nouveau_bssid` à `off`, aucun candidat ; référentiel BSSID intact (12 entrées). **L3 (2026-12-23, GO opérateur).** Inventaire des dépendances du tracker de l'appareil inutilisé (recherche des éléments liés sur l'instance, dépôt, helpers) : seule dépendance `person.parent_1` ; aucune automatisation, aucun script, aucun helper, aucun usage de son service de notification. Tracker retiré de la personne (seul champ modifié, utilisateur lié conservé). Constat : `person.parent_1` n'a plus que le téléphone pour tracker, état et source inchangés, diagnostic de cohérence `off`, présence Wi-Fi `on`. L'appareil reste déclaré dans l'intégration Companion (hors périmètre de L3).

Reste à observer : le cas incohérent en conditions réelles (prochain changement de téléphone ou de helper), seul à prouver la coupure et la notification hors rendu de test.

Validation terrain attendue après déploiement : les deux diagnostics à `off` ; présence Wi-Fi inchangée au domicile ; au prochain changement de téléphone, notification persistante jusqu'à la remise en cohérence.

## 4. Cycle désarmement / réarmement — constats (2026-10-13)

Analyse hors ligne de 31 jours de traces et lecture du code (détail hors dépôt : `arsenal-runtime/analyses/alarme_cycle_rearmement_20261013/`).

- **L'armement automatique est fiable** : tous les armements automatiques de la période surviennent 5 min après la chute de la présence (projection d'absence confirmée, contrat 30) ; **aucun armement manqué**. Chaque désarmement transitoire de proximité observé est suivi d'un réarmement 5 min après le départ.
- **Le réarmement n'est pas une conséquence automatique d'un passage à `off`** : il résulte de la projection d'absence confirmée (5 min), qui déclenche la décision centrale. Celle-ci n'est relancée que par ses déclencheurs (projections, mode, visite, blocage, délai, stabilisation au démarrage). Aucune réconciliation périodique n'existe.
- **Le OU de la présence privilégie toujours la présence** : toute source figée à `on` empêche à elle seule l'armement. D'où l'importance de la fraîcheur de chaque source (Wi-Fi : lot 1 ; GPS et `person.*` : aucune garde aujourd'hui).

Défauts de cycle relevés, **à qualifier par l'opérateur** (aucune modification de la politique d'armement sans arbitrage) :

| Id | Constat | Impact réel | Fréquence observée (31 j) | Priorité | Correction envisageable (non engagée) | Effets secondaires |
|---|---|---|---|---|---|---|
| **D8** | Un désarmement manuel en l'absence de présence suivie est suivi d'un réarmement automatique à la fin du blocage | **confort** : une personne non suivie présente à l'intérieur peut se retrouver sous alarme armée | rare (un désarmement manuel sur la période) | **haute** (risque sonore) | ne réarmer automatiquement qu'après un nouveau cycle présence → absence, au lieu de la seule fin du blocage | l'alarme peut rester désarmée si la personne part sans téléphone suivi (sécurité réduite, conforme à l'orientation confort) |
| **D10** | Aucune garde de fraîcheur sur les sources GPS et `person.*` (position ancienne livrée après une récente, téléphone muet) | **confort** (fausse absence → armement avec occupants) et sécurité (présence fictive) | quelques géofences reçues hors ordre ; des armements suivis d'un mouvement dans les 5 min | **haute**, traitée d'abord par le Wi-Fi (L1), puis mesurée (L4) | aucune expiration (exclue par l'opérateur) ; la source Wi-Fi rétablie compense la fausse absence au domicile | — |
| **D9** | Un blocage d'armement dont le timer expire pendant un arrêt de Home Assistant peut rester actif au redémarrage : l'événement de fin est émis pendant le chargement, et le watchdog `10020000000034` ne réagit qu'au passage `off → on` de l'incohérence | sécurité (plus d'armement automatique), pas de risque sonore | jamais observé | moyenne | faire réagir le watchdog existant aussi à l'état incohérent présent au démarrage (sans nouvel ID) | aucun attendu |
| **D7** | Aucune réconciliation de l'état armé lorsque l'alarme se retrouve désarmée sans nouveau signal de présence (désarmement manuel depuis l'état déclenché) | sécurité, pas de risque sonore | jamais observé | basse | réconciliation de la décision sur l'état du panneau | à évaluer |

## 5. Critères de clôture

1. L1 déployé, puis la présence Wi-Fi constatée en conditions réelles (un téléphone connecté au Wi-Fi domestique produit `binary_sensor.presence_wifi_maison = on`), et la règle de fraîcheur constatée au départ.
2. L2 et L3 réalisés et consignés (sans données sensibles).
3. Mesure L4 : la part des retours désarmés avant l'échéance du délai d'entrée progresse nettement par rapport au constat d'entrée, **sans** état incohérent durable (absence persistante non reconnue, présence fictive durable, réarmement manqué).
4. Le cycle de réarmement est démontré pour les scénarios de l'analyse de cycle (passage à proximité, arrivée puis départ, perte de Wi-Fi au domicile, arrêt de transmission, position périmée, départ d'un seul parent, appareil inutilisé, sources contradictoires).
5. L5 instruit : retenu, ou abandonné par décision motivée.
6. D4 tranché et le contrat `presence.md` aligné.
7. L7 livré, ou abandonné par décision motivée.
8. L8 déployé et son effet mesuré par L9 (délai commande → haute précision active → première position).
9. Protocole L12 exécuté : une fenêtre de mesure complète satisfaisant ses critères d'acceptation (délais expirés ≤ 5 % ; aucun état incohérent durable), sans critère d'échec rencontré.
10. Arbitrages A1–A3 rendus et L11 livré, ou abandonné par décision motivée.

## 6. Campagne d'analyse du 2026-12-28

Mission : rendre l'alarme opérable toute l'année hors mode test, sans changer les téléphones ni les habitudes. Pièces : [`audit_presence_arrivees_telephones.md`](../../01_rapports/alarme/audit_presence_arrivees_telephones.md) (mesures, douze mois d'historique), [`dossier_conception_modele_presence_securite.md`](../../02_conception/presence/dossier_conception_modele_presence_securite.md) (modèle et stratégies comparées), [`plan_sortie_mode_test_alarme.md`](../../03_plans_action/alarme/plan_sortie_mode_test_alarme.md) (trajectoire et protocole). Détail, chronologies et scripts hors dépôt (`arsenal-runtime/analyses/c58_fiabilisation_presence_20261228/`).

### 6.1 Conclusions

- Le traitement Arsenal coûte 15 s et le cycle d'armement est fiable ; le défaut est **en amont**, dans l'acquisition de position du téléphone à l'arrivée (D13). Le téléphone de Parent 2 est le **révélateur**, pas la cause : rien ne le singularise dans les sources, et le téléphone de Parent 1 perd aussi 26 points d'anticipation sur les trajets courts.
- L1 (Wi-Fi) protège contre la fausse absence au domicile mais n'accélère pas l'arrivée. La haute précision commandée n'a pas produit de preuve plus tôt (D5), et ne peut pas servir les retours courts (D14).
- Tous les désarmements sans porte et toutes les absences non reconnues sont expliqués (babysitting, visiteur, proximité, incident §3.7). Aucun effet de redémarrage depuis octobre.
- Hypothèse « habitacle automobile » (version initiale de l'analyse) **écartée** par l'opérateur ; l'analyse a été refaite avec une vitesse d'approche piétonne.

### 6.2 Hypothèses soumises à validation (conditionnent le diagnostic)

| Id | Hypothèse | Effet sur le diagnostic si fausse |
|---|---|---|
| H1 | Les arrivées par le garage se distinguent physiquement des arrivées par l'entrée (chemin d'approche, objets portés, téléphone en main ou dans un sac, attente devant la porte), ce qui expliquerait l'absence de position pendant l'approche | l'écart garage / entrée resterait inexpliqué ; chercher côté géofence (bornes voisines visibles) |
| H2 | Le téléphone de Parent 2 est porté pendant ces trajets, écran éteint | un écran allumé changerait la cadence de localisation attendue |
| H3 | L'économiseur de batterie n'est pas actif en permanence sur le téléphone de Parent 2 | la localisation serait coupée écran éteint : L2 devient la correction principale |
| H4 | Aucune personne non suivie n'ouvre régulièrement un accès en l'absence de tout téléphone suivi | une part des « arrivées sans téléphone » ne serait pas un défaut de détection |
| H5 | Le suivi par zones est désactivé sur le nouveau téléphone de Parent 1 (D15) | si activé, la perte des géofences a une autre cause (permissions, Play services) |

### 6.3 Arbitrages ouverts

| Id | Question | Options documentées | Recommandation |
|---|---|---|---|
| **A1** | Présence périmée (téléphone muet, dernière position `home`) : durée pendant laquelle elle maintient le désarmement avant de devenir « incertitude » restituée | (a) aucune expiration (D10, orientation actuelle) ; (b) grâce bornée de quelques heures puis notification, sans armement automatique ; (c) expiration avec armement | (b) |
| **A2** | Délai d'entrée contextuel : prolongation seulement lorsqu'une approche d'un téléphone suivi a été vue avant l'ouverture | (a) inchangé 60 s ; (b) contextuel 60 → 120 s sur approche récente ; (c) nominal allongé pour tous | (b) à instruire après L9 ; (c) non recommandé (réduction inconditionnelle de la protection) |
| **A3** | Réarmement après un désarmement manuel sans présence suivie (D8) | (a) fin de blocage (actuel) ; (b) nouveau cycle présence → absence exigé | (b) |

### 6.4 Opérations de la campagne

- Branches : `claude/c58-fiabilisation-presence-alarme` (documents), `claude/c58-commandes-mobiles-prioritaires` (L8), `claude/c58-historisation-mesure` (L9, avec un correctif de portabilité du banc : chemins des modèles normalisés). Aucune modification déployée, aucun état de l'alarme modifié, aucune simulation sur l'installation réelle.
- Banc d'essai : exécuté localement sous Windows avec trois adaptations hors dépôt (modules POSIX `fcntl`/`resource` factices, garde réseau neutralisée) ; les essais à modèles n'y passaient pas avant le correctif de portabilité livré avec L9 ; les nouveaux essais sont verts et la preuve négative sur `main` est établie. La CI reste la référence.
- Identifiants : aucun nouvel identifiant d'automatisation créé. Les candidats calculés selon la doctrine, si L10/S3 en exigent : `10210000000009` (présence) et `10020000000035` (alarme), vérifiés absents de `main`, des branches, des PR et de l'historique le 2026-12-28.

### 6.5 Livraison de L8 et L9 sur l'instance (2026-12-29, décision opérateur)

Autorisation opérateur du 2026-12-29 : fusion, mise à jour du clone, chargement, rechargements, vérification du chargé et de l'historisation ; désarmement temporaire admis si un rechargement l'exigeait ; politique de sécurité et mode test inchangés ; A1–A3 traités séparément.

| État | L8 | L9 | Preuve |
|---|---|---|---|
| 1. Fusionné sur GitHub | #966, squash `3c241a62` | #967, squash `b6a735a1` | CI verte sur chaque PR et sur `main` après chaque fusion (contrats, banc, YAML réel, validation, doctrine) |
| 2. Présent dans le clone | avance simple `c6d19050 → 3c241a62` | puis `→ b6a735a1` | garde-fous du dossier d'autoguérison §4.1 (ancêtre, aucun fichier local en conflit, aucun fichier ignoré écrasé) ; clone propre, sur `main` |
| 3. Chargé par Home Assistant | `script.reload` à 07:54 ; les trois scripts rechargés ont l'empreinte du commit (elles différaient avant) | redémarrage de Home Assistant à 07:55 (le Recorder ne lit sa configuration qu'au démarrage, aucun service de rechargement n'existe) ; `haute_precision_parent_*`, `zone_securite_parent_*` présents ; historique disponible pour les treize entités du microscope dès le redémarrage ; empreintes L8 inchangées après redémarrage | lecture de la configuration chargée (WebSocket), historique, journal système sans erreur de modèle ni de Recorder |
| 4. Qualifié sur l'installation réelle | **non** : aucune approche sous `armed_away` depuis le chargement | **non** : première fenêtre M1 en cours | protocole du plan de sortie du mode test, §3 |

Conduite : sauvegarde complète vérifiée avant toute avancée (base comprise, 203 Mo, Home Assistant 2026.12.3) ; configuration vérifiée valide avant chaque chargement ; contrôle avant (conditions communes du dossier d'autoguérison, créneaux d'eau chaude, aucun script de commande mobile en cours) satisfait ; maison inoccupée, alarme `armed_away` **conservée** pendant tout le déploiement : aucun désarmement n'a été nécessaire, l'état armé a été restauré au redémarrage et les détections d'intrusion sont gardées par `systeme_stable` ; mode test inchangé (`off`). Le redémarrage est une occasion d'observation opportuniste pour la campagne d'autoguérison (§7 de son dossier : pont Zigbee2MQTT sain, aucune relance attendue) ; les données de référence de cette campagne (bilan « avant » sur l'instance) n'ont pas été touchées. Suivi de quinze minutes après le redémarrage : aucune commande d'appareil, aucune relance d'intégration (les reprises de la campagne d'autoguérison se sont évaluées sans action, pont Zigbee2MQTT sain et jamais relancé), aucune notification inattendue, aucune erreur de journal imputable aux lots.

Observation annexe, hors périmètre de ces lots : au redémarrage, la projection `presence_famille_securite_absence_confirmee_alarme` est passée à `on` immédiatement, sans attendre ses cinq minutes de confirmation (comportement des modèles à retard au démarrage). Avec la maison vide, c'est sans effet ; à instruire avec L11 (qualité d'observation au démarrage).

Réserves : `haute_precision_parent_1` est `unavailable` (capteur Companion de haute précision absent sur ce téléphone : lot L2) ; la mesure M1 ne couvrira Parent 1 que sur les autres entités du microscope tant que L2 n'est pas fait.

### 6.6 Engagement de L10 — observation locale Bluetooth (2026-12-29, décision opérateur)

Question posée : la maison peut-elle observer elle-même, assez tôt, l'arrivée d'un téléphone, indépendamment de la cadence de géolocalisation Android et de la transmission Companion ? Piste préférée : balise Bluetooth du téléphone vue par les passerelles ESPHome existantes — **une piste à éprouver, pas une architecture imposée**.

Livrables du lot : inventaire qualifié, justification d'architecture, limites et menaces, instrumentation strictement observationnelle, intégration au protocole M1, manipulations opérateur et outil d'analyse privé — tous dans le [dossier de pilote](../../02_conception/presence/dossier_pilote_observation_ble.md) ; instrumentation normée par [`ble_observation.md`](../../../contrats/ble_observation.md).

Inventaire (résumé) : émission possible sur les deux téléphones (capteur Companion présent, **désactivé**) ; quatre passerelles opérationnelles mais **aucune implantée pour un accès** ; intégration `ibeacon` installée mais jamais mise en place (installée ≠ opérationnelle) ; module ESPHome arrêté ; aucun mécanisme existant ne lit le Bluetooth des téléphones. Aucun achat proposé : une insuffisance de couverture devra être démontrée par la mesure.

Limites imperatives tenues : pilote sans consommateur (T1), aucun effet sur l'alarme, le mode test, la politique de sécurité, les zones, les délais ; A1–A3 hors périmètre ; une balise iBeacon est clonable et n'authentifie personne : tout usage futur ne pourrait être qu'une corroboration d'arrivée, par mission distincte. Identifiants, chronologies, implantations sensibles et habitudes : hors dépôt.

Revue indépendante du commit d'instrumentation intégrée avant fusion : un point bloquant (identifiants d'entité ESPHome composés du nom de l'appareil → renommage explicite à la mise en place et vérification avant ouverture de la fenêtre), trois majeurs (périmètre du contrôle T1 dérivé de `configuration.yaml`, automatisations embarquées ESPHome refusées, regroupement iBeacon à dix adresses documenté) et les mineurs (couverture par invariant, T5 borné au bloc avec six champs et autorités existantes, T8, force de signal périmée, cardinalité de la synthèse, identifiants distincts).

Critères fixés **avant** mesure (dossier §4.3, plan §3.2–3.3, indicateurs I11–I14) : admission si première observation avant la porte dans > 80 % des retours de Parent 2, aucune observation sans retour, chaîne disponible > 95 % ; réfutation sous 50 % ; non conclusif sous 15 retours. Critère de sortie durable du mode test révisé : **zéro déclenchement intempestif observé** sur une fenêtre représentative (plan §3.3-1).

| État | L10 | Preuve |
|---|---|---|
| 1. Fusionné sur GitHub | #969, squash `5c26f8b4` (2026-12-29) | CI verte sur la PR (dix contrôles) et sur `main` ; revue indépendante intégrée avant fusion |
| 2. Présent dans le clone | avance simple `78defeea → 5c26f8b4` | ancêtre, aucun fichier local en conflit, aucun fichier ignoré écrasé ; clone propre, sur `main` |
| 3. Chargé par Home Assistant | **oui, le 2026-12-29** : sauvegarde complète vérifiée (base comprise) ; deux secrets distincts créés sur l'hôte ; module ESPHome démarré le temps du déploiement puis remis arrêté ; quatre passerelles compilées et téléversées une à une, chacune revenue disponible ; seize entités ESPHome renommées vers leurs identifiants contractuels (contrat §5.1, identifiants générés par Home Assistant composés de la zone et du nom de l'appareil, comme prévu par la revue) ; intégration `ibeacon` mise en place (entrée ignorée supprimée, entrée chargée) ; `template.reload` ; redémarrage de Home Assistant pour le recorder, aux conditions du dossier d'autoguérison (contrôle avant `PRÊT`, maison vide, alarme conservée armée, mode test inchangé) | huit capteurs de passerelle `off`, huit forces de signal `unknown`, projections `vu` `off`, compte `0`, projections iBeacon `unavailable` (aucun tracker : conforme O-7), synthèse `ok` ; les quinze entités du microscope ont un historique depuis le redémarrage ; journal système sans entrée sur les modèles, le recorder, iBeacon ni les appareils ESPHome ; alarme restaurée armée, `systeme_stable` revenu `on` ; suivi de quinze minutes après le redémarrage : aucune commande d'appareil, aucun script ni automatisation, aucune notification, pont Zigbee2MQTT sain et jamais relancé (occasion §7 du dossier d'autoguérison, conforme), décision revenue à l'armement autorisé après les cinq minutes de confirmation |
| 4. Qualifié sur l'installation réelle | **non** : émetteurs des téléphones à activer par l'opérateur (dossier §6), puis fenêtre M1 | protocole §3 du plan |

Réserves de chargement : (a) la **liste d'autorisation iBeacon** (voie native B, comparaison) n'est pas renseignée — la saisir exige de lire les identifiants de balise, tenus hors de toute conversation ; geste opérateur de deux minutes (Paramètres → Intégrations → iBeacon → Configurer → « nouvel UUID », deux fois, valeurs lues dans le fichier de secrets de l'hôte) ou autorisation explicite donnée à l'assistant ; la voie A (passerelles) mesure sans elle ; (b) l'intégration iBeacon suit automatiquement toute balise **nommée** à portée : une balise tierce a été observée et ses entités retirées du registre, mais cette version n'offre aucune exclusion tant qu'aucune adresse n'est exclue ; à traiter lors du geste (a) ; (c) avertissement préexistant du balayage ESPHome (fenêtre 1,1 s sur la radio du Wi-Fi), inchangé.

---

*Chantier ouvert le 2026-10-13. Source faisant foi pour la ligne C58 du registre.*
