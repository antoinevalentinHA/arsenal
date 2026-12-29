# Dossier de conception — Modèle de présence sécurité et cycle de l'alarme (C58)

| Champ | Valeur |
|---|---|
| **Type** | Dossier de conception (comparaison d'architectures, recommandation argumentée) |
| **Chantier** | [C58](../../04_chantiers/transverses/c58_fiabilisation_presence_securite.md), lots L8 à L12 ; les arbitrages sont tenus dans le chantier (§6) |
| **Fondement** | [`audit_presence_arrivees_telephones.md`](../../01_rapports/alarme/audit_presence_arrivees_telephones.md) (mesures), contrats `presence.md`, `bssid.md`, `zones.md`, `mobile.high_accuracy.contextuel.md`, `50_intrusion_detection.md`, `60_delais_et_blocages.md` |
| **Statut** | non normatif ; ce qui est retenu entre dans les contrats par leurs PR propres |

> **Confidentialité.** Aucune donnée de localisation, aucun horaire, aucun identifiant réseau, aucune description exploitable de l'installation. Les cas sont synthétiques.

---

## 1. Objectif et contraintes

Faire fonctionner l'alarme toute l'année hors mode test, avec la protection contractuelle, **sans intervention quotidienne des habitants et sans changer leurs habitudes ni leurs téléphones**. Le système doit être discret, réactif, et robuste aux sources de présence en retard ou en panne, en réduisant simultanément : fausses absences, fausses présences, désarmements tardifs, armements intempestifs, réarmements manqués.

Contraintes retenues :

- **La protection contre l'intrusion ne se réduit pas pour éviter des faux déclenchements** : tout assouplissement est contextuel, borné, et arbitré.
- **Déterminisme** : toute décision est explicable par des états lisibles ; aucune intelligence artificielle dans la chaîne de décision ; les apprentissages se limitent au référentiel BSSID existant.
- Les orientations de l'opérateur (chantier §1) restent en vigueur : alarme de confort, désarmement transitoire de proximité accepté, réarmement fiable exigé, GPS **ou** Wi-Fi, temporisations et délai d'entrée inchangés jusqu'à arbitrage, aucune expiration des sources GPS (D10) sans arbitrage.

## 2. Ce que les mesures imposent au modèle

1. **La chaîne unique « géofence réseau de 40 m en arrière-plan » ne peut pas être rendue fiable par Arsenal** : Android évalue cette géofence toutes les deux minutes environ, sur position réseau, avec un rayon sous sa spécification. Un retour à pied laisse une chance sur deux d'avoir une position avant la porte. Le Wi-Fi n'arrive pas plus tôt.
2. **Les retours courts n'activent aucune géofence large** : la haute précision déclenchée à l'approche ne les sert jamais. Toute amélioration qui ne vaut que pour les absences longues laisse la moitié du problème.
3. **La haute précision commandée n'a pas produit de preuve plus tôt** : remise de commande sans priorité et démarrage du service soumis aux restrictions Android (chantier D5). Elle n'est pas inutile ; elle est mal livrée.
4. **Le traitement Arsenal est négligeable** (15 s de confirmation) et **le cycle d'armement est fiable**. Le seul état incohérent durable observé vient de la couche téléphones (changement d'appareil, D11/D12, corrigé par L7).
5. **Les sources ne sont pas indépendantes** : GPS, géofences, Wi-Fi (capteur BSSID) et haute précision passent toutes par l'application Companion et par l'état d'énergie du même téléphone. Une preuve réellement indépendante doit venir d'un capteur de la maison.

## 3. Modèle de présence sécurité proposé

Le modèle distingue, **par source** puis **globalement**, quatre notions que le brut actuel (`presence_famille_securite`, OU de termes) ne sépare pas.

| Notion | Définition | Exemples |
|---|---|---|
| **Présence établie** | au moins une preuve positive, fraîche, d'un téléphone suivi au domicile | géofence ou position dans le rayon sécurité ; `person` en zone ; Wi-Fi domestique avec diagnostic de cohérence `off` ; (futur) balise BLE vue par un proxy de la maison |
| **Absence établie** | toutes les sources suivies rapportent une position fraîche hors rayon, aucune n'est en Wi-Fi domestique | départ ordinaire |
| **Incertitude** | au moins une source n'est ni fraîche ni contredite : téléphone muet dont la dernière position est `home`, entité `unknown`/`unavailable`, diagnostic d'incohérence `on`, système non stabilisé | redémarrage HA ; téléphone éteint à la maison ; changement de téléphone |
| **Qualité d'observation** | âge de la dernière position, précision, cohérence de la couche téléphones, haute précision active ou non | restitution UI et mesure ; **jamais** une condition de décision |

Règles :

- **Inconnu ≠ absence.** L'incertitude n'arme jamais à elle seule (aujourd'hui garanti par `systeme_stable` au démarrage et par l'absence d'expiration GPS ; à écrire dans `presence.md`).
- **Périmé ≠ présent.** Une présence qui n'est plus fraîche ne *désarme* jamais (sans objet aujourd'hui, un désarmement exige un front) et ne doit plus être restituée comme « présence » mais comme « incertitude ». Son effet sur le *maintien* du désarmement est un arbitrage (A1, chantier §6) : l'orientation D10 (aucune expiration) le maintient indéfiniment ; l'orientation opérateur du 2026-12-28 (chantier §6) demande que l'incertitude ne réduise pas mécaniquement la protection. Le dossier propose : maintien **borné** (fenêtre de grâce longue, de l'ordre de quelques heures), au-delà de laquelle l'état devient « incertain » et **une notification** est émise, sans armement automatique.
- **Preuves anonymes** (ouverture, mouvement, présence non attribuée) : **jamais** suffisantes pour désarmer. Elles peuvent seulement *moduler le délai d'entrée* dans un contexte où une approche d'un téléphone suivi a été vue (§4, S1), et nourrir la présence confort.
- **Présence sécurité ≠ présence confort.** La présence confort (`presence_famille_unifiee`) peut consommer la sécurité ; l'inverse est interdit (déjà le cas, à verrouiller en contrat).

## 4. Séparation des décisions

| Décision | Entrée autorisée | Interdit |
|---|---|---|
| **Désarmer** | présence établie d'un téléphone suivi (front), mode visiteur/babysitting explicite, action manuelle | preuve anonyme, incertitude, haute précision, succès supposé d'une commande |
| **Maintenir désarmé** | présence établie ou incertitude récente (grâce) | — |
| **Armer** | absence établie, confirmée 5 min, système stable, aucune source en incertitude (arbitrage A1 pour la durée) | silence d'un téléphone, `unknown` au démarrage |
| **Réarmer** après un désarmement transitoire ou manuel | même règle que l'armement ; après un désarmement manuel sans présence suivie, exiger un nouveau cycle présence → absence (D8, arbitrage) | fin de blocage seule |
| **Délai d'entrée** | durée nominale contractuelle ; prolongation **contextuelle** seulement si une approche d'un téléphone suivi a été vue récemment (S1) | prolongation inconditionnelle sans arbitrage |

Ces décisions existent déjà dans la décision centrale (`alarme_decision_centrale`) ; le dossier ne la remplace pas, il nomme ses entrées et ferme celles qui n'y ont pas leur place.

## 5. Stratégies comparées (marges mesurées, P2 seul depuis L1, n=66 ; sous-ensemble détaillé hors dépôt)

| Id | Stratégie | Ce que les mesures disent | Coût / risque | Verdict |
|---|---|---|---|---|
| **S4** | Priorité FCM haute sur les commandes mobiles (`priority: high`, `ttl: 0`) | non mesurable rétrospectivement ; cause documentée plausible du D5 ; sans effet sur les retours courts | nul ; aucun changement de décision | **retenu (L8, PR)** ; effet à mesurer par L9 |
| **L2** | Réglages des téléphones (autorisation « tout le temps », optimisation batterie désactivée, économiseur, suivi par zones) | la perte des géofences du nouveau téléphone de Parent 1 montre qu'un réglage seul change tout | acte opérateur | **retenu (déjà L2)** |
| **S5** | Preuve locale indépendante : balise BLE du téléphone (émetteur Companion) vue par un proxy ESPHome près des accès | le téléphone est physiquement présent à T0 + 20 s dans 74 % des cas, à la porte dans 100 % ; proxies BLE déjà en place ; intégration `ibeacon` présente sans entité ; non mesuré | émetteur BLE côté téléphone (batterie), portée à qualifier, risque de rejeu BLE à encadrer (preuve d'arrivée seulement, jamais d'absence) | **pilote engagé (L10, 2026-12-29)** : mesure seule, sans effet sur la décision — [dossier de pilote](./dossier_pilote_observation_ble.md) |
| **S1** | Délai d'entrée contextuel : prolongé seulement si une approche a été vue avant T0 | approche vue dans 53 % des retours ; parmi les 11 expirés, 5 ; un délai de 90 s aurait sauvé 10/11 mais la condition « approche » n'était réunie que pour 5 | protection réduite uniquement quand un téléphone suivi vient d'approcher ; demande un marqueur « approche récente » | **à arbitrer (A2)** ; ne couvre pas les retours courts |
| **S1'** | Délai d'entrée nominal allongé (60 → 90–120 s) | aurait sauvé 10/11 | **réduction inconditionnelle de la protection** | **non recommandé** ; arbitrage opérateur explicite s'il est voulu |
| **S2** | Haute précision déclenchée dès la zone `home` (824 m) | géofence `home` présente ≥ 60 s avant la porte dans 89 % des absences longues ; **9 %** des retours courts | activations parasites (contrat §6), batterie | **non retenu** ; S4 + L2 d'abord, puis mesure |
| **S3** | Sollicitation de position à l'ouverture (`request_location_update`) | le fix est pris ≤ T0 + 20 s dans 74 % des cas, donc la position existe ; mais la commande est documentée non fiable depuis l'arrière-plan | nouvelle automatisation, amendement du contrat mobile ; faisabilité non prouvée | **différé** ; à essayer en pilote mesuré après L9 si S5 échoue |
| **S6** | Rayon de la zone sécurité 40 → 80–100 m | sans effet sur le défaut principal (aucune position pendant l'approche) ; rayon pris en compte seulement au redémarrage de l'application | passages à proximité 2 à 4 fois plus nombreux, consommateurs confort touchés | **non retenu** |
| **S7** | Association Wi-Fi vue côté routeur (mesh) | même dépendance à l'association Wi-Fi, qui n'a rien apporté à l'arrivée | intégration réseau, exposition | **non retenu** |
| **S8** | Expiration des positions GPS | exclue par l'opérateur (D10) ; le dossier propose une **incertitude** restituée, pas une absence | — | **arbitrage A1** |

## 6. Recommandation

1. **Immédiat, sans changement de décision** : L8 (priorité FCM) et L9 (historisation de mesure, microscope daté) ; L2 sur les deux téléphones, avec vérification du suivi par zones du nouveau téléphone de Parent 1.
2. **Pilote mesuré** : L10, balise BLE du téléphone de Parent 2 vue par les proxies existants, historisée sans effet sur la présence pendant au moins un mois de retours ; critère : première détection BLE **avant** la porte dans plus de 80 % des retours, aucune détection sans retour.
3. **Contrat** : L11, `presence.md` formalise présence établie / absence établie / incertitude, l'interdiction des preuves anonymes pour désarmer, l'ordre confort ← sécurité, et tranche D4.
4. **Arbitrages** (chantier §6) : A1 (durée de grâce d'une présence périmée), A2 (délai d'entrée contextuel), A3 (réarmement après désarmement manuel, D8).
5. **Sortie durable du mode test** : selon le protocole [`plan_sortie_mode_test_alarme.md`](../../03_plans_action/alarme/plan_sortie_mode_test_alarme.md), après L8 + L9 + L2, avec un taux de délais expirés mesuré et accepté, jamais sur l'absence d'incident observé.

Ce que la recommandation **ne fait pas** : elle ne change ni le rayon, ni les temporisations, ni le délai d'entrée, ni la politique d'armement, ni le mode test ; elle n'introduit aucune règle apprise ; elle ne lie aucune décision au succès d'une commande mobile.

---

*Dossier produit le 2026-12-28 dans le cadre de C58.*
