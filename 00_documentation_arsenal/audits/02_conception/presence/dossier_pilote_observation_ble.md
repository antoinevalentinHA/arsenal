# Dossier de pilote — Observation locale Bluetooth de l'arrivée des téléphones (C58, L10)

| Champ | Valeur |
|---|---|
| **Type** | Dossier de pilote (inventaire qualifié, justification d'architecture, limites, protocole de mesure, manipulations opérateur) |
| **Chantier** | [C58](../../04_chantiers/transverses/c58_fiabilisation_presence_securite.md), lot **L10** ; engagé le 2026-12-29 sur décision de l'opérateur, en parallèle de la fenêtre de mesure M1 |
| **Question** | La maison peut-elle observer **elle-même**, assez tôt, l'arrivée d'un téléphone, indépendamment de la cadence de géolocalisation Android et de la transmission de l'application Companion ? |
| **Fondement** | [`audit_presence_arrivees_telephones.md`](../../01_rapports/alarme/audit_presence_arrivees_telephones.md) (le téléphone est physiquement à la porte dans 100 % des retours ; la position n'arrive pas toujours à temps), [`dossier_conception_modele_presence_securite.md`](./dossier_conception_modele_presence_securite.md) (stratégie S5) |
| **Normatif** | [`contrats/ble_observation.md`](../../../contrats/ble_observation.md) (invariants O-1 à O-9, contrôles T1–T7), [`contrats/passerelles_ble_synthese.md`](../../../contrats/passerelles_ble_synthese.md), [`architecture/01_recorder/contrat.md`](../../../architecture/01_recorder/contrat.md) (microscope daté) |
| **Statut** | pilote **strictement observationnel** ; aucune décision de présence, de sécurité ou de confort ne lit ses entités ; tout usage décisionnel relève d'une mission distincte |

> **Confidentialité.** Le dépôt est public. Ce document ne contient aucun identifiant de balise, aucune adresse radio, aucune coordonnée, aucune chronologie réelle, aucune habitude familiale, aucune implantation au-delà de ce que les fichiers ESPHome publics nomment déjà. Les valeurs, chronologies et relevés restent dans `arsenal-runtime/analyses/` (hors dépôt).

---

## 1. Inventaire qualifié de l'existant (2026-12-29)

Chaque élément est qualifié par ce qui a été **vérifié sur l'instance**, pas par ce qui est installé.

| Élément | Constat vérifié | Qualification |
|---|---|---|
| Adaptateur Bluetooth du serveur (Raspberry Pi, puce intégrée) | chargé par l'intégration `bluetooth`, balayage passif désactivé, mode automatique | opérationnel ; portée limitée au local technique, sans intérêt pour une approche |
| Quatre passerelles ESPHome ESP32 (`esphome/esp32-ble-proxy-{1,3,4,5}.yaml`) | `esp32_ble_tracker` actif (intervalle = fenêtre = 1,1 s, balayage actif), `bluetooth_proxy` ; les quatre sont connectées, capteurs de disponibilité et synthèse `sensor.passerelles_ble_synthese` à `ok` | opérationnelles ; implantées pour la couverture intérieure (jardin, cave, salle de bain des enfants, petite maison), **aucune n'est placée pour un accès** : la couverture des approches est inconnue et constitue l'objet même du pilote |
| Module complémentaire ESPHome Device Builder | installé, **arrêté** | nécessaire pour compiler et téléverser les passerelles ; à démarrer le temps du déploiement puis remettre dans l'état trouvé |
| Intégration `ibeacon` | entrée de configuration **ignorée**, jamais mise en place, aucune entité | installée ≠ opérationnelle ; la mise en place fait partie du déploiement (voie native de comparaison, §3.3) |
| Intégration `esphome` | quatre appareils chargés | opérationnelle ; les capteurs ajoutés par ce lot arrivent par ce canal |
| Application Companion (Android) sur les deux téléphones | capteur « BLE transmitter » présent mais **désactivé** (désactivé par défaut par l'intégration), comme les capteurs d'état Bluetooth | capacité d'émission présente, **non active** : activation = acte opérateur (§6) |
| Tablette et anciens appareils | capteurs équivalents présents, désactivés | hors périmètre du pilote |
| Mécanismes existants lisant le Bluetooth | aucun : aucune automatisation, aucun modèle, aucun consommateur ne lit une entité Bluetooth des téléphones | le pilote part d'une surface vide |

Conclusion d'inventaire : le matériel nécessaire à **émettre** (téléphones) et à **observer** (passerelles) existe, mais rien n'est actif, et les passerelles n'ont pas été implantées pour observer une arrivée. Aucun achat n'est proposé : une insuffisance de couverture, si elle est constatée, sera démontrée par la mesure (§5), pas présumée.

## 2. Étude technique

### 2.1 Émission côté téléphone

- L'application Companion émet une balise de format **iBeacon** (couche AltBeacon) : identifiant universel (UUID) tiré aléatoirement une fois par appareil et persisté, numéros majeur et mineur fixes, puissance mesurée de référence. Tous ces paramètres sont modifiables par des commandes de notification émises depuis Home Assistant, ce qui permet d'attribuer un identifiant **choisi par l'installation**, conservé hors dépôt, et de le reconduire sur un futur téléphone (persistance de l'identité au changement d'appareil : il suffit de rejouer la commande).
- Modes d'annonce disponibles : économique (environ une annonce par seconde), équilibré (environ trois), faible latence (environ dix). Puissances : très faible, faible, moyenne, forte. Le pilote retient **économique / moyenne** au départ ; la puissance monte à forte si la couverture mesurée l'exige, le mode ne monte que si la latence de première observation le justifie.
- L'annonce Bluetooth basse énergie est une fonction radio de bas niveau : les restrictions d'économie d'énergie Android (Doze) portent sur le réseau, les travaux planifiés, les alarmes et les balayages Wi-Fi, **pas** sur une annonce déjà démarrée. C'est précisément ce qui différencie cette voie des deux causes de retard mesurées dans l'audit (prise de position et transmission).
- L'émission cesse si le Bluetooth est coupé, si l'application est arrêtée de force, si l'autorisation « appareils à proximité » est retirée ; après un redémarrage du téléphone, la reprise dépend du redémarrage des capteurs de l'application. Ces cas sont des **modes communs** avec la présence Wi-Fi (téléphone éteint) mais pas avec la géolocalisation ; leur fréquence réelle est un résultat attendu du pilote (indicateur I13).
- Consommation : à cadence économique et puissance moyenne, le coût est de l'ordre de celui d'un accessoire connecté en veille ; il est mesuré indirectement (aucune plainte, aucun capteur de batterie dédié ajouté).

### 2.2 Observation côté maison

Deux chaînes d'observation existent ; le pilote instrumente les deux pour les comparer.

| Chaîne | Principe | Latence attendue | Limites connues |
|---|---|---|---|
| **A — capteurs ESPHome par passerelle** (`ble_presence`, `ble_rssi`, clé = UUID lu par `!secret`) | chaque passerelle décide seule, à chaque annonce reçue, et publie un binaire par téléphone ; disparition après 30 s sans annonce | de l'ordre de la seconde après la première annonce reçue | consomme de la mémoire sur l'ESP32 en plus du relais `bluetooth_proxy` ; quatre entités par téléphone |
| **B — intégration `ibeacon` de Home Assistant** (voie native) | la pile Bluetooth de Home Assistant agrège les annonces de tous les récepteurs ; un `device_tracker` par balise ; balises sans nom tolérées par liste d'autorisation | de l'ordre de la minute (mise à jour périodique), indisponibilité déclarée après 3 min sans annonce | agrégation : on ne sait pas quelle passerelle a vu ; la pile supprime les annonces identiques successives ; l'adresse radio du téléphone tourne et l'intégration ne regroupe la balise en une seule entité qu'après **dix adresses distinctes** (entités éphémères avant, à nettoyer ; le tracker à renommer n'apparaît qu'après plusieurs heures) ; aucun seuil de force de signal (vérifié dans le code de l'intégration) |

La chaîne A est la **mesure** ; la chaîne B est la **référence native** et le candidat le plus simple si un usage décisionnel était un jour décidé. L'adresse radio des téléphones change régulièrement (adresse aléatoire) : les deux chaînes sont clés sur l'UUID, pas sur l'adresse, ce qui rend cette rotation sans effet.

### 2.3 Ce qu'une observation signifie — et ne signifie pas

| Observation | Signifie | Ne signifie pas |
|---|---|---|
| une passerelle voit la balise | une annonce portant l'identifiant a été reçue à portée radio de cette passerelle | que le téléphone est dans la pièce (portée variable : murs, portes, orientation, corps) |
| plusieurs passerelles la voient | l'émetteur est dans l'enveloppe de la maison avec une forte vraisemblance | que son porteur est **présent** au sens de la décision (téléphone oublié, passage sans entrée) |
| la balise n'est plus vue depuis 30 s | aucune annonce n'a atteint une passerelle pendant 30 s | que le téléphone est parti (émission coupée, passerelle indisponible, zone d'ombre) |
| la balise est vue | — | que le porteur est **authentifié** : une balise iBeacon ordinaire est **clonable et rejouable** par quiconque l'a captée |

Conséquence contractuelle (contrat O-1, O-6) : les entités du pilote ne portent pas de classe de présence et ne sont lues par aucun consommateur. Si un usage décisionnel était un jour décidé, il ne pourrait être qu'une **corroboration d'arrivée** s'ajoutant à une preuve de téléphone existante, jamais une preuve d'absence, jamais une preuve seule pour désarmer.

### 2.4 Limites et menaces (analyse indépendante, résumé)

- **Clonage / rejeu** : l'identifiant est émis en clair, en permanence ; il se capte et se rejoue avec un appareil grand public. Mitigation du pilote : aucun effet. Mitigation d'un usage futur : corroboration seulement, jamais désarmement sur BLE seul.
- **Traçabilité** : un identifiant fixe émis partout permet de suivre le téléphone hors de la maison par quiconque l'écoute. Le pilote l'accepte pour sa durée ; une exploitation durable exigerait une rotation périodique de l'identifiant (possible par commande, non automatisée aujourd'hui) ou une émission limitée au voisinage du domicile (option « réseau Wi-Fi domestique seulement », qui réintroduit la dépendance au Wi-Fi).
- **Mode commun avec le Wi-Fi** : téléphone éteint, batterie vide, mode avion, Bluetooth coupé ; indépendant en revanche de la cadence de géolocalisation et de la transmission réseau.
- **Passage sans retour** : un trajet qui longe la maison peut être observé par une passerelle ; indicateur I14.
- **Atténuation** : murs, portes, orientation, corps du porteur, téléphone dans un sac ; la couverture d'une approche depuis des passerelles intérieures n'est pas acquise.
- **Détections intermittentes** : la temporisation de 30 s absorbe les trous courts ; au-delà, la chaîne A publie `off` et la chaîne B `not_home` après 3 min ; l'historique garde les deux. À une annonce par seconde et un balayage de 1,1 s, une ou deux annonces manquées suffisent à faire clignoter une passerelle : le compte de passerelles et la projection « vu » lissent ce clignotement, pas les capteurs bruts.
- **Force de signal périmée** : `ble_rssi` conserve la dernière valeur après disparition de la balise ; toute lecture sans le binaire associé à `on` est fausse. Non historisée, elle ne sert qu'au réglage de la puissance d'émission.
- **Identifiants distincts** : deux téléphones portant le même identifiant seraient indiscernables ; la mise en place vérifie deux identifiants distincts (contrat O-2).
- **Voisinage iBeacon** : d'autres balises (porte-clés, enseignes, autres téléphones) peuvent apparaître dans l'intégration native ; aucune n'est suivie, par respect des tiers et pour la propreté du registre.
- **Chaîne d'acquisition** : une passerelle indisponible rend ses capteurs `unavailable`, pas `off` ; la synthèse des passerelles est historisée avec les observations pour qualifier chaque épisode.
- **Interférences** : la bande 2,4 GHz est partagée avec le Wi-Fi et Zigbee ; le balayage actif des passerelles est déjà en place depuis des mois sans incident connu. La validation hors ligne des quatre configurations avec ESPHome 2026.12.3 (secrets factices) passe sans erreur ; elle signale un avertissement **préexistant** : une fenêtre de balayage de 1,1 s sur la même radio que le Wi-Fi peut affamer le Wi-Fi de la passerelle. Ce réglage n'est pas modifié par le pilote ; si I13 révèle des indisponibilités de passerelle, c'est le premier réglage à instruire, par une modification distincte.
- **Démarrage et redémarrage** : au démarrage de Home Assistant, les entités ESPHome arrivent indisponibles puis prennent leur valeur ; aucune projection du pilote ne vaut `off` avant d'avoir vu au moins une passerelle disponible (O-7).
- **Charge des passerelles** : quatre capteurs de plus par passerelle ; le téléversement se fait une passerelle à la fois, avec vérification du capteur de disponibilité avant la suivante.

## 3. Architecture retenue et justification

### 3.1 Pourquoi cette voie et pas une autre

| Voie | Verdict | Motif |
|---|---|---|
| Balise du téléphone vue par les passerelles existantes (retenue) | **pilote** | matériel présent des deux côtés ; indépendance des deux causes de retard mesurées ; coût d'implémentation faible ; réversible (une commande au téléphone, un retrait de configuration) |
| Téléphone observant des balises de la maison (moniteur de balises Companion) | écartée | l'information doit encore être **transmise** par le téléphone : même mode commun que la géolocalisation ; l'inverse de la question posée |
| Suivi Bluetooth par adresse (anciennes plateformes de suivi) | écartée | l'adresse des téléphones est aléatoire et tournante ; aucun identifiant stable |
| Sollicitation de position à l'ouverture (S3) | différée | dépend de la transmission ; à essayer seulement si le pilote échoue (dossier de conception) |
| Matériel supplémentaire près des accès | non proposé | une insuffisance de couverture doit d'abord être **démontrée** par la mesure ; le cas échéant, le pilote dira où et pourquoi |

### 3.2 Instrumentation réalisée (mesure seule)

| Couche | Entités | Rôle |
|---|---|---|
| Acquisition (ESPHome, par passerelle) | `binary_sensor.ble_parent_{1,2}_{jardin,cave,sdb_enfants,petite_maison}` ; `sensor.ble_parent_{1,2}_rssi_*` (identifiants obtenus par **renommage sur l'instance**, contrat §5.1 : Home Assistant préfixe par défaut les entités ESPHome du nom de l'appareil) | observation brute par passerelle ; force du signal **non historisée**, périmée après perte (à lire seulement si le binaire associé est `on`) |
| Projection (modèles Home Assistant) | `binary_sensor.ble_parent_{1,2}_vu` ; `sensor.ble_parent_{1,2}_proxies` ; `binary_sensor.ble_ibeacon_parent_{1,2}` | vu par au moins une passerelle ; nombre de passerelles ; état de la voie native B ; indisponibles plutôt que fausses |
| Chaîne d'acquisition | `sensor.passerelles_ble_synthese` (existant) | qualification de chaque épisode |
| Historisation | microscope recorder daté, échéance **2027-03-31**, sortie **retrait** | relecture hors ligne (L4) sur sauvegarde |

Les identifiants de balise sont lus par `!secret` dans les fichiers ESPHome (hors dépôt, sur l'hôte) ; la liste d'autorisation de la voie B et les renommages d'entités vivent sur l'instance. Le contrôle T2 refuse tout identifiant littéral dans le dépôt ; T1 refuse tout consommateur.

Symétrie : les deux téléphones sont instrumentés à l'identique (O-3). Le téléphone de Parent 2 est prioritaire pour l'exploitation (révélateur de l'audit) ; celui de Parent 1 sert de comparaison à coût nul.

### 3.3 Déploiement (états distincts, dossier d'autoguérison §4)

1. Sauvegarde complète vérifiée (base comprise).
2. Hôte : création de deux secrets ESPHome **distincts** ; démarrage du module ESPHome ; compilation et téléversement des passerelles **une à la fois**, disponibilité vérifiée entre chaque ; module remis dans l'état trouvé ; **renommage** des seize entités ESPHome créées vers leurs identifiants contractuels (contrat §5.1), vérifié par lecture du registre.
3. Instance : mise en place de l'intégration `ibeacon`, liste d'autorisation des deux identifiants ; le `device_tracker` regroupé n'apparaît qu'après dix adresses radio distinctes (plusieurs heures d'émission) : renommage des deux trackers **à ce moment**, nettoyage des appareils éphémères créés avant regroupement ; vérification que **aucune** autre balise du voisinage n'est suivie.
4. Clone runtime : avance simple, configuration vérifiée, rechargement des modèles ; redémarrage pour le recorder, aux conditions du dossier d'autoguérison (maison vide ou habitants prévenus, alarme conservée, `systeme_stable` observé).
5. Téléphones : §6, puis envoi des paramètres par commande depuis Home Assistant ; vérification de l'état « Transmitting » du capteur Companion.
6. Preuve de chargement : les quinze entités du microscope présentes sous leur identifiant contractuel, au moins une passerelle à `on`/`off` par parent (sinon les projections restent `unavailable` et la fenêtre n'est pas ouverte), historique écrit, journal sans erreur ; empreintes de la configuration chargée.

## 4. Intégration au protocole de mesure (M1)

Le plan de sortie du mode test ([§3](../../03_plans_action/alarme/plan_sortie_mode_test_alarme.md)) porte les indicateurs ; ce dossier fixe ce que le pilote y ajoute et ce qui le réfute, **avant** la première mesure.

### 4.1 Chronologie de référence d'un retour

Pour chaque retour maison vide de la fenêtre, l'outil privé d'analyse (`arsenal-runtime/analyses/…/comparatif_arrivees.py`) aligne sur une même échelle : première preuve de géolocalisation ; entrée en zone sécurité ; approche ; commande et activation effective de la haute précision ; présence Wi-Fi ; **première observation Bluetooth par passerelle** et projection native ; ouverture physique de l'accès (T0) ; état de la décision et du panneau. Les retours courts (après une première arrivée) sont exploités séparément.

### 4.2 Indicateurs ajoutés

| Id | Indicateur | Source |
|---|---|---|
| I11 | première observation Bluetooth − T0, par téléphone et par passerelle (médiane, p90, part négative = avant la porte) | capteurs de passerelle, portes |
| I12 | position de la première observation Bluetooth par rapport à la première preuve de géolocalisation et à la présence Wi-Fi (avant / après, écart) | L9 + L10 |
| I13 | continuité : pertes > 5 min de la projection « vu » pendant que le téléphone est à la maison selon les autres preuves ; épisodes d'indisponibilité de la chaîne | projections, synthèse des passerelles |
| I14 | observations Bluetooth **sans retour** (aucune ouverture ni preuve de téléphone dans les 15 min) | projections, portes, L9 |

### 4.3 Critères (fixés avant mesure)

| Issue | Condition sur la fenêtre M1 (minimums du plan §3.1, dont 15 retours du téléphone de Parent 2) |
|---|---|
| **Piste admise en décision** (ouvre une mission distincte, pas une modification de ce pilote) | I11 : première observation **avant la porte dans plus de 80 %** des retours du téléphone de Parent 2 ; I14 = 0 sur un retour réel ; disponibilité de la chaîne > 95 % du temps ; I13 : aucune perte > 5 min non expliquée par une indisponibilité de passerelle |
| **Piste réfutée avec ce matériel** | I11 avant la porte dans **moins de 50 %** des retours, ou I14 > 0 non explicable, ou indisponibilité de chaîne > 5 % |
| **Non conclusif** | moins de 15 retours du téléphone de Parent 2, ou émission interrompue plus de 20 % de la fenêtre (I13) |
| **Entre 50 % et 80 %** | la mesure dit **où** les observations manquent (par passerelle, par accès) ; seule une démonstration de ce type peut fonder une proposition de matériel ou de déplacement |

Un résultat admis n'autorise rien par lui-même : l'usage décisionnel, s'il est décidé, passe par un contrat propre et la mission dédiée.

### 4.4 Critère de sortie durable du mode test (révision)

L'acceptation antérieure (plan §3.3, I2 ≤ 5 % / ≤ 7 %) est **remplacée** : la cible est **zéro déclenchement intempestif observé** sur une fenêtre de qualification représentative (§3.1 du plan), sans prétention à une fiabilité absolue. Un déclenchement intempestif imputable à l'installation (et non à un téléphone éteint ou à un acte volontaire) rouvre la fenêtre après analyse. Les critères d'échec du plan §3.4 restent en vigueur.

## 5. Ce que le pilote ne fait pas

- aucune lecture par la présence, l'alarme, le confort ou une commande d'équipement (T1) ;
- aucune modification du mode test, de la politique de sécurité, des zones, des délais ;
- aucune balise d'un tiers suivie ; aucune autre entité Bluetooth des téléphones activée ;
- aucun RSSI historisé, aucune position, aucun identifiant dans l'historique ni dans le dépôt.

## 6. Manipulations physiques demandées à l'opérateur (liste minimale)

Regroupées avec les gestes restants du lot L2 ; la procédure détaillée (valeurs exactes, ordre des commandes) est tenue hors dépôt.

| # | Téléphone | Geste | Vérification côté Arsenal |
|---|---|---|---|
| 1 | Parent 2, puis Parent 1 | Companion → Paramètres → Capteurs → **BLE transmitter** : activer le capteur, puis l'interrupteur de transmission ; accorder l'autorisation « appareils à proximité » si demandée ; laisser le Bluetooth allumé | état du capteur « Transmitting » ; identifiant reçu puis remplacé par commande |
| 2 | Parent 1 | (L2) activer le suivi par zones et vérifier que le nouveau téléphone est bien celui suivi | capteur de haute précision et zone sécurité disponibles |
| 3 | les deux | après l'envoi des paramètres par Home Assistant, ne rien modifier dans les réglages Bluetooth de l'application | identifiants distincts constatés sur les deux capteurs Companion ; historique des capteurs de passerelle |

Aucune manipulation des passerelles, de l'alarme ou du réseau n'est demandée.

## 7. Résultats attendus et suite

Le pilote produit, à l'échéance ou dès que la fenêtre est suffisante : la distribution I11 par passerelle, les ordres relatifs I12, les pertes I13, les faux positifs I14, et un verdict selon §4.3. Trois suites possibles, toutes décidées par l'opérateur : mission décisionnelle distincte (corroboration d'arrivée), déplacement ou ajout de matériel **démontré** par la mesure, ou abandon de la piste avec retrait du microscope.

---

*Dossier produit le 2026-12-29 dans le cadre de C58 (L10) ; revue indépendante intégrée le même jour (identifiants d'entité ESPHome, regroupement iBeacon, périmètre du contrôle T1, force de signal périmée). Non normatif : le contrat `ble_observation.md` fait foi pour l'instrumentation.*
