# Plan d'action — Trajectoire de déploiement et protocole de sortie durable du mode test (C58)

| Champ | Valeur |
|---|---|
| **Type** | Plan d'action (trajectoire, qualification réelle, protocole d'acceptation, retour arrière) |
| **Chantier** | [C58](../../04_chantiers/transverses/c58_fiabilisation_presence_securite.md) ; conception dans [`dossier_conception_modele_presence_securite.md`](../../02_conception/presence/dossier_conception_modele_presence_securite.md) ; mesures dans [`audit_presence_arrivees_telephones.md`](../../01_rapports/alarme/audit_presence_arrivees_telephones.md) |
| **Statut** | **à exécuter** ; non normatif ; chaque étape de déploiement est une décision de l'opérateur |

> **Confidentialité.** Ce plan ne décrit ni l'état courant de l'alarme, ni les horaires, ni l'installation. Les seuils sont des proportions.

---

## 1. Principe

L'absence d'incident observé n'est pas une preuve de sûreté. Le mode test n'est levé durablement qu'après une **mesure** sur un nombre et une diversité suffisants d'épisodes, avec des critères d'acceptation et d'échec écrits à l'avance, et un retour arrière connu.

Taux de référence (audit §4, depuis L1) : sur les retours maison vide à un seul téléphone, **17 % de délais d'entrée expirés pour Parent 2, 0 % pour Parent 1** ; ensemble 2 sur 30. Hors mode test, chaque expiration est un déclenchement sonore au retour d'un habitant.

## 2. Trajectoire

| Étape | Contenu | Nature | Preuve attendue | Décision |
|---|---|---|---|---|
| **E0** | Réglages des téléphones (L2) : autorisation de position « tout le temps », optimisation de batterie désactivée pour Companion, économiseur de batterie relevé et désactivé s'il coupe la localisation écran éteint, suivi par zones activé et vérifié sur **les deux** téléphones (le nouveau téléphone de Parent 1 n'émet plus de géofence) | acte opérateur | une géofence d'entrée dans la zone sécurité reçue de chaque téléphone après réglage | opérateur |
| **E1** | L8 : priorité FCM haute sur les commandes mobiles | merge + `script.reload` | contrôle T12 vert ; essai de banc ; sur l'instance, un appel de script avec `priority` visible dans les traces | opérateur (déploiement comportemental sur la présence : décision opérateur, chantier §6) |
| **E2** | L9 : historisation de mesure (microscope daté) | merge + redémarrage du recorder (reload de la configuration YAML du recorder) | entités listées présentes dans l'historique le lendemain | opérateur |
| **E3** | Fenêtre de mesure **M1** (≥ 4 semaines, voir §3) | observation | rapport hors dépôt + synthèse agrégée dans le chantier | — |
| **E4** | L10 : pilote d'observation Bluetooth (balises des deux téléphones vues par les passerelles ESPHome, voie native `ibeacon` en comparaison, **sans effet sur la présence**) — [dossier de pilote](../../02_conception/presence/dossier_pilote_observation_ble.md), contrat `ble_observation.md` | configuration + microscope | **engagé le 2026-12-29** ; critères fixés avant mesure (dossier §4.3) : première observation avant la porte dans > 80 % des retours de Parent 2, 0 observation sans retour, chaîne disponible > 95 % | opérateur (émetteurs des téléphones) |
| **E5** | Arbitrages A1–A3 rendus ; L11 (contrat `presence.md`) ; intégration éventuelle de la preuve BLE comme source de **désarmement** (jamais d'absence) | contrat + runtime + banc | banc vert sur les scénarios S-A1 à S-A10 ; CI verte | opérateur |
| **E6** | Fenêtre de mesure **M2** puis décision de maintien hors mode test | observation | critères §3 | opérateur |

**État au 2026-12-29.** E1 et E2 sont fusionnées et chargées sur l'instance (chantier C58 §6.5) ; la fenêtre M1 court depuis le redémarrage du 2026-12-29 ; E0 reste à faire (le capteur de haute précision du téléphone de Parent 1 est absent).

Les étapes E0 à E2 ne modifient aucune décision ; elles sont déployables avant toute levée du mode test. E5 est la seule étape qui change la décision, et elle passe par ses propres PR, essais et arbitrages.

## 3. Protocole de qualification réelle (fenêtres M1 et M2)

### 3.1 Taille et diversité minimales

- au moins **40 retours maison vide**, dont au moins **15 du téléphone de Parent 2 seul** ;
- au moins **10 retours après absence longue** (> 2 h) et **10 retours courts** (< 2 h après une première arrivée) ;
- les **deux accès** représentés (au moins 8 épisodes chacun) ;
- au moins **4 semaines calendaires**, avec des jours de semaine et de fin de semaine ;
- au moins **1 redémarrage** de Home Assistant et **1 rechargement** des automatisations pendant la fenêtre ;
- au moins **1 fenêtre visiteur** et **1 activation du babysitting**.

### 3.2 Indicateurs (calcul hors ligne, sur une sauvegarde)

| Id | Indicateur | Source |
|---|---|---|
| I1 | part des retours **anticipés** (désarmé avant la porte), par téléphone et par type de trajet | panneau, portes, géofences |
| I2 | part des retours avec **délai expiré** (ou déclenchement), par téléphone | timers, notifications de fin de délai, panneau |
| I3 | latence porte → désarmé (médiane, p90) | panneau, portes |
| I4 | délai commande haute précision → capteur HP `on` → première position dans le rayon | appels de service, capteur HP (L9), géofences |
| I5 | part des retours où le Wi-Fi précède le GPS | `presence_wifi_maison` (L9) |
| I6 | **absences non reconnues** : maison vide (deux `person.*` absents) et brut `on` > 30 min hors babysitting/visiteur | `person.*` (L9), brut, modes |
| I7 | **désarmements sans porte ni mode explicite** dans ± 15 min | panneau, portes, modes |
| I8 | armements suivis d'un mouvement ou d'une porte < 5 min (fausse absence) | panneau, portes |
| I9 | armement manqué : maison vide > 30 min sans armement ni motif | panneau, `person.*`, modes |
| I10 | effets de redémarrage / rechargement : armement ou désarmement < 10 min après | démarrages, panneau |
| I11 | (L10) première observation Bluetooth − T0, par téléphone et par passerelle (médiane, p90, part avant la porte) | capteurs de passerelle `ble_parent_*` (L10), portes |
| I12 | (L10) position de la première observation Bluetooth par rapport à la première preuve de géolocalisation et à la présence Wi-Fi | L9 + L10 |
| I13 | (L10) continuité : pertes > 5 min de `ble_parent_*_vu` téléphone à la maison ; indisponibilités de la chaîne | projections L10, `passerelles_ble_synthese` |
| I14 | (L10) observations Bluetooth **sans retour** (aucune ouverture ni preuve de téléphone dans les 15 min) | projections L10, portes, L9 |

### 3.3 Critères d'acceptation (fenêtre entière)

1. **I2 = 0 déclenchement intempestif observé** sur la fenêtre entière, pour chaque téléphone (référence 17 % pour Parent 2 ; l'ancien seuil « ≤ 5 % / ≤ 7 % » est abandonné le 2026-12-29 : un déclenchement sonore par quinzaine n'est pas une alarme de confort). Le zéro est **observé sur une fenêtre représentative** (§3.1), pas une garantie de fiabilité absolue ; un déclenchement imputable à l'installation (et non à un téléphone éteint ou à un acte volontaire) rouvre la fenêtre après analyse (§3.4). Aucune expiration imputable à un défaut de couche téléphones (diagnostic d'incohérence `on`).
2. **I6 = 0**, **I9 = 0**, **I10 = 0** : aucun état incohérent durable.
3. **I7 = 0** hors passages transitoires avec réarmement dans les 10 min.
4. **I8 ≤ 2** sur la fenêtre, chacun réarmé/désarmé sans action manuelle.
5. I1 en progression par rapport à l'audit pour Parent 2 (référence 45 %).
6. L10 (admission de la piste en décision, mission distincte) : I11 avant la porte dans > 80 % des retours de Parent 2, I14 = 0, chaîne disponible > 95 %, I13 sans perte inexpliquée ; réfutation sous 50 % ; non conclusif sous 15 retours (dossier de pilote §4.3). Ce critère conditionne une **suite**, pas la sortie du mode test.

### 3.4 Critères d'échec (arrêt de la fenêtre et retour en mode test)

- **un déclenchement sonore** au retour d'un habitant dont le téléphone a produit une preuve dans les 5 min ;
- **deux expirations** de délai la même semaine ;
- **une absence non reconnue > 1 h** ou **un armement manqué** ;
- **un désarmement sans preuve de téléphone ni mode explicite**.

Un critère d'échec rencontré n'invalide pas la trajectoire : il déclenche l'analyse de l'épisode (chronologie hors dépôt), la qualification (phénomène, détection, traitement), puis la reprise de la fenêtre après correction.

### 3.5 Retour arrière

| Étape | Retour arrière |
|---|---|
| E1 (L8) | `git revert` de la PR + `script.reload` ; aucun état à nettoyer |
| E2 (L9) | retrait des entités du recorder ; l'historique déjà écrit est purgé par la rétention |
| E4 (L10) | arrêt de l'émetteur par commande ou sur le téléphone ; retrait des capteurs ESPHome et des projections (PR), retrait de l'intégration `ibeacon` sur l'instance ; aucun effet sur la présence (pilote sans consommateur, T1) |
| E5 | `git revert` de la PR de décision + reload ; les contrats reviennent à la version antérieure dans le même revert |
| Mode test | remise du mode test par l'opérateur (acte opérateur ; Arsenal ne le modifie jamais seul) |

## 4. Ce qui reste à l'opérateur

- valider les hypothèses du chantier §6 ;
- réaliser E0 ; décider E1 et E2 ; décider la levée ou la remise du mode test ;
- rendre A1, A2, A3.

---

*Plan produit le 2026-12-28 dans le cadre de C58 ; critère d'acceptation 1 et indicateurs I11–I14 révisés le 2026-12-29 (engagement de L10).*
