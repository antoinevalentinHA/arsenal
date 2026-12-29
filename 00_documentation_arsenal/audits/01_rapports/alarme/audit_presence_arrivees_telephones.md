# Audit — Reconnaissance des arrivées, téléphones et cycle de l'alarme (campagne C58, décembre 2026)

| Champ | Valeur |
|---|---|
| **Type** | Rapport d'analyse L4 (historique de l'instance, lecture seule), version publiée agrégée |
| **Chantier** | [C58](../../04_chantiers/transverses/c58_fiabilisation_presence_securite.md) — ce rapport en est une pièce ; le chantier reste la source faisant foi |
| **Période** | douze mois de sauvegardes de la base Recorder, avec une lacune de douze jours en octobre |
| **Détail** | scripts et chronologies conservés hors dépôt (`arsenal-runtime/analyses/c58_fiabilisation_presence_20261228/`) |
| **Statut** | non normatif, non décisionnel ; les arbitrages sont listés dans le chantier |

> **Confidentialité.** Ce rapport ne contient ni date ni heure d'épisode, ni lieu, ni habitude de déplacement, ni identifiant réseau, ni état opérationnel courant de l'alarme. Les chiffres sont des proportions, des médianes et des quantiles. Toute affirmation sur une personne est en réalité une affirmation sur **son téléphone**.

---

## 1. Question posée

Question de l'opérateur : le désarmement automatique est-il assez fiable (désarmements tardifs au retour, soupçon de déclenchements intempestifs) pour que l'alarme fonctionne durablement en mode réel ? Le soupçon porte sur le téléphone de Parent 2 (Pixel 6a, géolocalisation jugée lente). L'audit doit établir, sur les faits, ce qui échoue, à quelle étape (phénomène physique, détection par le téléphone, traitement par Arsenal), et ce qui est imputable au téléphone.

## 2. Méthode et vocabulaire

- **Sources** : états historisés (panneau, présence sécurité brute, présence unifiée, mode babysitting), événements de géofence Android (`android.zone_entered` / `exited`, avec l'horodatage du **fix** côté téléphone et celui de la **réception** côté HA), appels de service (portes via la réconciliation, timers, scripts d'alarme, commandes mobiles, décisions), notifications persistantes (états `person.*`, reconstitués).
- **T0** : première ouverture d'un contact d'accès (entrée ou garage) maison vide. **Arrivée anticipée** : panneau déjà désarmé par automatisme avant T0. **Non anticipée** : panneau `armed_away` à T0 ; on mesure alors la latence porte → désarmé et si le délai d'entrée a expiré.
- **Attribution** : un téléphone est « arrivant » s'il produit une géofence d'entrée dans la zone sécurité, ou un passage `person → home`, dans la fenêtre [T0 − 20 min ; T0 + 15 min].
- **Périodes** : **A** avant L1 (Wi-Fi inerte) ; **B** après L1 ; **C** incident du changement de téléphone de Parent 1 ; **D** après L7. Les lots sont datés dans le chantier.
- 621 arrivées maison vide analysées (A 491, B 107, C 21, D 2) ; 7 673 géofences ; 456 démarrages HA.

Ce que les données **ne contiennent pas** : positions brutes, états `device_tracker.*` et `person.*` (non historisés), état de la haute précision, projections confirmées, timers, capteurs Companion (écran, batterie, Doze). L'activité réelle du téléphone est donc **indéterminée** ; seules ses géofences sont observées.

## 3. Résultats d'ensemble

| Période | n | anticipées | délai expiré | latence porte → désarmé (non anticipées), méd. / p90 |
|---|---|---|---|---|
| A | 491 | 67 % | 10 % | 46 s / 102 s |
| B | 107 | 64 % | 10 % | 46 s / 83 s |
| C | 21 | 52 % | 24 % | 34 s / 110 s |
| D | 2 | 100 % | 0 | — |

- **Traitement Arsenal** : brut `on` → désarmé = 15 s en médiane, stable (projection `delay_on`). Aucune latence imputable à la décision. Aucun désarmement ni armement induit par un redémarrage depuis octobre.
- **L1 (Wi-Fi) n'a pas changé la reconnaissance des arrivées** : sur 105 arrivées de B avec preuve téléphone, le brut passe `on` avant toute preuve GPS dans 4 cas seulement, tous avec un téléphone déjà au domicile. Le Wi-Fi ne précède pas le GPS à la porte : l'association Wi-Fi d'un téléphone qui arrive est plus lente que sa géofence.
- **Armement** : fiable. 100 % par automatisme depuis L1, conforme à la temporisation contractuelle d'absence confirmée ; aucune absence non armée hors motif explicite (babysitting, fenêtre visiteur, mode non automatique).
- **Désarmements sans aucune porte** (42 sur douze mois) : tous expliqués — activation du mode babysitting, fenêtre visiteur programmée, ou passage transitoire d'un téléphone (accepté par l'orientation opérateur). **Aucun désarmement inexpliqué** en B, C, D.
- **Absences non reconnues** (deux `person.*` absents et brut `on` plus de 30 min) : toutes couvertes par babysitting ou visiteur, **sauf en C** : les jours de l'incident du changement de téléphone (chantier §3.7), la maison est restée désarmée plusieurs heures. C'est le seul état incohérent durable de la période.
- **Incident C, sans téléphone identifié** : deux délais d'entrée expirés coup sur coup lors d'une même arrivée, compatibles avec le nouveau téléphone de Parent 1 encore invisible d'Arsenal. En mode réel : deux déclenchements.

## 4. Comparaison des téléphones (arrivées à un seul téléphone)

| | P1 (Pixel 10 Pro Fold, n=195) | P2 (Pixel 6a, n=271) |
|---|---|---|
| anticipées | 87 % | 48 % |
| désarmée dans le délai (≤ 60 s) | 7 % | 35 % |
| **délai expiré** | **4 %** | **13 %** |
| fix dans les 40 m − T0, médiane | −121 s | −29 s |
| fix avant la porte | 96 % | 63 % |
| fix avant T0 + 60 s | 99 % | 89 % |
| transmission (réception − fix), médiane / p90 | 7 s / 67 s | −0,5 s / 4,5 s |
| précision du fix (médiane) | 11,5 m | 12,6 m |
| distance au centre au moment du fix (médiane) | 52 m | 9,6 m |
| géofences 400 m et 40 m sur le **même** fix | 4 % | 31 % |

Depuis L1 : P1 seul 93 % anticipées, 0 expirée (n=27) ; **P2 seul 45 % anticipées, 17 % expirées (n=66)** ; les deux ensemble 80 %, 2 expirées (n=30).

**Lecture.** Le Pixel 6a **transmet** en moins d'une seconde. Il **n'acquiert pas** de position pendant l'approche : dans un tiers des arrivées les deux géofences tombent sur le même fix, pris à moins de 10 m du centre, c'est-à-dire une fois le téléphone arrêté au domicile. Le téléphone de Parent 1 produit des positions en chemin (fix à 52 m du centre).

### 4.1 Effet de l'accès emprunté, contrôlé par le trajet

| P2 seul | anticipées | expirées | fix − T0 (méd.) | distance au centre au fix (méd.) |
|---|---|---|---|---|
| garage ouvert en premier (n=162) | 34 % | 20 % | +8 s | 7 m |
| entrée ouverte en premier (n=109) | 68 % | 3 % | −98 s | 31 m |

L'écart **résiste** au contrôle par la nature du trajet précédent (absence longue > 2 h, retour court < 2 h après une première arrivée, autres) et par la tranche horaire : dans chaque strate, l'accès garage reste moins bien reconnu (par exemple, absence longue : 27 % contre 71 % ; retour court : 43 % contre 63 %). Mais accès et trajet sont **confondus** : les arrivées par le garage suivent des trajets différents (franchissant plus souvent la zone d'approche de 400 m). Les données ne séparent pas l'accès de ce qui le précède.

Ce qui est **certain** : quand le garage s'ouvre en premier, le téléphone n'a produit **aucune position pendant l'approche** (fix à 6–8 m du centre, après la porte) ; quand l'entrée s'ouvre en premier, une position existe avant la porte, à plusieurs dizaines de mètres du centre (31 m en médiane sur l'ensemble, 54 à 69 m selon la strate de trajet). La **cause** est indéterminée (chemin d'approche, position du téléphone sur la personne, écran, attente devant la porte) : hypothèses à valider par l'opérateur, listées dans le chantier.

### 4.2 Retours successifs (absence longue puis retour court)

| P2 seul | n | anticipées | expirées | fix − T0 (méd.) | sortie 40 m vue | approche 400 m franchie | zone `home` (824 m) franchie |
|---|---|---|---|---|---|---|---|
| après absence > 2 h | 104 | 40 % | 17 % | −31 s | — | 85 % | 98 % |
| retour court (< 2 h après une 1re arrivée) | 47 | 51 % | 11 % | −42 s | 91 % | 47 % | **9 %** |
| P1, absence < 40 min | 60 | 72 % | 10 % | −79 s | | | |
| P1, absence > 2 h | 64 | 98 % | 0 | −142 s | | | |

- Le retour court **n'est pas moins bien reconnu** que le retour après absence longue. Les trajets courts sont plus difficiles pour les deux téléphones (P1 : 72 % contre 98 %), P1 restant nettement meilleur à trajet comparable.
- **Un retour court ne franchit ni la zone `home` ni, une fois sur deux, la zone d'approche** : toute stratégie fondée sur les géofences larges (haute précision déclenchée à 824 m ou à 400 m) est **structurellement inopérante** pour ce type de retour. Seule la géofence de 40 m, ou une preuve locale, peut le servir.
- Au départ, la sortie des 40 m est vue 3 min après la porte (médiane), le brut retombe en 2,4 min, l'armement suit 5 min plus tard. Dans quelques absences de 9 à 16 min, Android n'a signalé aucune sortie ; le brut est quand même retombé (mise à jour de position hors rayon sans événement de géofence).
- Séjour intermédiaire court (< 10 min) : 27 % anticipées, fix à +9 s ; séjour de 30 à 60 min : 73 %, fix à −57 s. Le séjour court est confondu avec l'accès garage ; l'effet propre n'est pas isolable.
- Lecture quantitative : à vitesse de marche, les 60 derniers mètres se parcourent en 45 à 60 s ; un geofencing réseau évalué « toutes les deux minutes environ » (documentation Android, §5) donne de l'ordre d'une chance sur deux d'avoir une position avant la porte. C'est la proportion observée pour P2.

### 4.3 Haute précision (HP) commandée par Arsenal

- HP active avant T0 sur P2 : 42 arrivées, **0 anticipée**, 10 expirées. Délai commande → première preuve dans les 40 m : 118 s en médiane après une absence longue (p75 405 s), 385 s après un retour court. **La haute précision, telle qu'elle est commandée, n'accélère pas la preuve.**
- La géofence d'approche (400 m) de P2 tombe souvent quand le téléphone est déjà au domicile (distance au centre p25 = 26 m) : la commande arrive trop tard, et rien ne prouve qu'elle est remise sans délai (commandes envoyées **sans priorité FCM**, chantier D5).
- Le mécanisme n'est pas neutre pour autant : avant une absence longue, l'entrée dans la zone d'approche précède T0 de 5 min en médiane (≥ 60 s dans 63 % des cas). La marge existe ; c'est la **remise et le démarrage** de la haute précision qui sont en cause, pas sa position.

## 5. Faits documentaires Android et Companion (sources publiques, lues le 2026-12-28)

- Le geofencing Google Play services est spécifié pour un rayon **minimum de 100 à 150 m**, n'utilise que la **position réseau** (Wi-Fi/cellulaire, pas le GNSS), avec une précision Wi-Fi « de 20 à 50 m ». Latence documentée : « généralement moins de 2 min, moins quand l'appareil bouge ; 2 à 3 min sous limites d'arrière-plan ; jusqu'à 6 min à l'arrêt ». Depuis Android 8, réponse « toutes les deux minutes environ » pour une application en arrière-plan.
- Écran éteint sur batterie, le **light Doze** suspend les scans Wi-Fi hors fenêtres de maintenance, même en mouvement ; l'économiseur de batterie des Pixel « arrête la localisation quand l'écran est éteint » ; l'exemption d'optimisation de batterie ne rend que le réseau et les wakelocks.
- Un service de localisation au premier plan (la haute précision Companion, GPS toutes les 5 s) est le seul moyen documenté de retrouver la cadence du premier plan ; il ne peut pas démarrer depuis l'arrière-plan sans l'autorisation « tout le temps », et une position n'est pas recalculée « tant que l'appareil reste connecté au même point d'accès ».
- Companion : la géofence Google ne fixe pas l'état `home` (le serveur le déduit des coordonnées) ; **un changement de rayon de zone n'est pris en compte qu'après redémarrage de l'application** ; mode normal = positions `BALANCED_POWER` toutes les 60 s avec livraison groupée jusqu'à 200 s ; `request_location_update` est documenté comme non fiable depuis l'arrière-plan. Le relais de notifications HA transmet `priority` et `ttl` à FCM pour tout message, commandes comprises ; la documentation des notifications critiques recommande `priority: high`, `ttl: 0` pour qu'un message ne soit pas différé jusqu'à l'allumage de l'écran.
- **Pixel 6a** : GNSS Broadcom ; un incident GPS corrigé en 2022 ; aucun défaut de geofencing spécifique documenté ; mises à jour jusqu'à la mi-2027 environ. Les ralentissements de localisation rapportés en 2024–2026 touchent toute la gamme Pixel sous Android 14 à 16.

## 6. Qualification de la responsabilité du Pixel 6a

- **Établi** : le téléphone de Parent 2 est l'arrivant dans 11 des 13 délais expirés attribuables depuis L1 ; son défaut est une **absence de position pendant l'approche**, pas une transmission lente ni une imprécision.
- **Établi** : ce comportement est celui qu'Android documente pour un geofencing réseau évalué toutes les deux minutes, avec un rayon sous le minimum spécifié, sur un téléphone en arrière-plan, écran éteint. Il est **architectural** (plateforme + rayon + mode de localisation), et Arsenal le subit tel quel.
- **Non établi** : un défaut propre au Pixel 6a. Rien dans les sources ne le singularise ; le téléphone de Parent 1 fait mieux surtout parce qu'il produit des positions **en chemin**, ce qui peut tenir à l'usage (écran, navigation, charge), aux réglages (économiseur, optimisation de batterie, autorisation de position) ou à l'appareil — **non départageable** avec les données, en l'absence des capteurs Companion dans l'historique.
- **Réfuté** : « remplacer le téléphone résoudrait le problème ». Le téléphone de Parent 1, plus récent, perd aussi 26 points d'anticipation sur les trajets courts, et ses propres géofences ont cessé d'arriver après son remplacement (suivi par zones à vérifier sur l'appareil, chantier).
- Conclusion : **le Pixel 6a n'est pas la cause ; il est le révélateur** d'une détection d'arrivée qui repose sur une seule chaîne (géofence réseau de 40 m, en arrière-plan) dont Android ne garantit pas la latence. La correction est du côté d'Arsenal : commandes mobiles livrées sans délai, réglages du téléphone vérifiés, et surtout une preuve d'arrivée qui ne dépende pas de la cadence de localisation Android.

## 7. Lacunes de mesure à combler avant tout déploiement

Pour qualifier une amélioration, l'historique doit contenir : `person.parent_*`, `binary_sensor.presence_wifi_maison`, les deux projections confirmées, `timer.delai_entree`, `timer.high_accuracy_securite`, les capteurs binaires de haute précision des téléphones, les diagnostics d'incohérence. Sans eux, ni l'effet de la priorité FCM, ni celui des réglages de téléphone, ni la contribution du Wi-Fi ne sont mesurables autrement que par reconstruction indirecte. Les positions brutes n'ont pas à être historisées (la géofence suffit).

## 8. Scénarios synthétiques dérivés (pour le banc et la rétrospective)

| Id | Scénario | Attendu |
|---|---|---|
| S-A1 | arrivée, géofence 40 m reçue 2 min avant la porte | désarmé avant T0 |
| S-A2 | arrivée, géofence 40 m reçue 20 s après la porte | désarmé avant la fin du délai, sirène muette |
| S-A3 | arrivée, aucune géofence dans les 5 min | délai expiré ; en mode réel, déclenchement ; aucune présence inventée |
| S-A4 | retour court : sortie 40 m 3 min après le départ, brut off, armement à 5 min, retour 20 min plus tard sans franchir l'approche | réarmement puis désarmement sur la seule géofence 40 m |
| S-A5 | passage transitoire : géofence 40 m sans porte, sortie 2 min après | désarmement puis réarmement 5 min après la sortie |
| S-A6 | téléphone muet (dernière position `home` ancienne) et personne partie par la porte | aucune absence inventée ; état « incertain » restitué ; pas d'armement sur silence seul (arbitrage) |
| S-A7 | redémarrage HA avec un téléphone `unknown` | ni armement ni désarmement induit |
| S-A8 | commande haute précision émise | portée avec `priority: high`, `ttl: 0` |
| S-A9 | second téléphone vu à l'approche, premier déjà au domicile | aucun double désarmement, aucun effet sur l'armement |
| S-A10 | fenêtre visiteur et babysitting | désarmement sans téléphone, réarmement à la fin de la fenêtre |

---

*Rapport produit le 2026-12-28 dans le cadre de C58. Les hypothèses conditionnant le diagnostic sont listées dans le chantier (§6) et attendent validation de l'opérateur.*
