# 🔌 ARSENAL — CHANTIER C60 · Commandabilité Zigbee2MQTT : détection, remédiation et réévaluation métier

## 📌 Statut

- **Ouvert (2026-12-03) — cadrage livré ; aucun runtime modifié. Arbitrages opérateur requis (§7) avant toute implémentation.**
- **Identifiant global** : **C60**. Attribué selon la règle de gouvernance du registre : plus grand identifiant existant (`C59`) + 1. Unicité contrôlée le 2026-12-03 dans le dépôt, dans le registre et dans l'historique des pull requests GitHub.
- **Domaine** : transverse. La remédiation relève de la résilience des intégrations (contrat [`resilience_integrations.md`](../../../contrats/resilience_integrations.md) §7, exception Zigbee2MQTT). La réévaluation relève des domaines consommateurs, à commencer par le bouclage (contrat [`bouclage.md`](../../../contrats/bouclage.md)).
- **Priorité** : **P1**. Deux incidents en neuf jours, chacun ayant privé le foyer d'une fonction de confort quotidienne (bouclage du matin) pendant plus de 24 h, sans aucune alerte.
- **Origine** : demande opérateur du 2026-12-03, après le second incident.

---

## 1. Constats établis

Tous les constats ci-dessous ont été lus en direct sur le runtime, dans les journaux des add-ons Zigbee2MQTT et Mosquitto, les informations de débogage MQTT de Home Assistant et les traces d'automatisation. Ils n'ont **pas** été archivés hors ligne : leur niveau probatoire est celui d'une lecture de la base courante, non conservée.

### 1.1 Incident 1 — du 2026-11-24 au 2026-11-26

- Du 24/11 (redémarrage de HA à 10:37 UTC) au 26/11 au matin, `switch.prise_bouclage` n'a **jamais** changé d'état, alors que `binary_sensor.bouclage_autorise` est passé `on` plusieurs fois.
- L'automatisation `10260000000004` s'est déclenchée à chaque front montant, sans erreur, et a appelé `switch.turn_on`.
- Les informations de débogage MQTT de HA montrent dix publications `ON` sur `zigbee2mqtt/prise_bouclage/set` entre le 25/11 et le 26/11.
- Zigbee2MQTT n'a exécuté aucune de ces commandes et ne répondait plus à `zigbee2mqtt/bridge/request/health_check`. Il continuait pourtant de publier les états des appareils toutes les 10 s.
- `prise_lampe_chambre_enfants` (Sonoff S60ZBTPF) a ignoré une commande le même matin : le défaut n'est pas propre à un appareil ni à une marque.
- **Retour au fonctionnement** après deux redémarrages de Zigbee2MQTT. Le premier n'a pas suffi.
- **Réserve** : la remise sous tension du bouclage à 08:01:55 (heure locale) le 26/11 provenait d'un appui physique de l'opérateur, et non d'une commande HA. La reprise de la chaîne de commande n'a été prouvée qu'après coup, par un essai OFF puis ON exécuté en 0,1 s.

### 1.2 Incident 2 — du 2026-12-02 au 2026-12-03

- Le 03/12 à 05:44 UTC, `10260000000004` s'est déclenchée ; le bouclage n'a pas démarré.
- Le 03/12 à 13:02 UTC, une commande `ON` sur `switch.prise_lampe_sejour` est restée sans effet. Selon l'opérateur, cette lampe n'était plus commandable depuis la veille.
- Zigbee2MQTT ne répondait pas au `health_check` envoyé par MQTT.
- **Un redémarrage propre de Zigbee2MQTT n'a rien changé** (« Zigbee2MQTT started! » à 16:13:33 UTC, toujours aucune réponse aux requêtes MQTT, y compris après 40 s d'attente).
- **Le même `health_check`, envoyé par le websocket du frontend Zigbee2MQTT (ingress), a reçu une réponse immédiate** (`healthy: true`). Zigbee2MQTT, l'adaptateur et le réseau Zigbee fonctionnaient.
- **Le redémarrage de l'add-on Mosquitto (`core_mosquitto`) a tout rétabli** : `health_check` par MQTT en 0,1 s, prise bouclage ON puis OFF exécutés en 0,1 s chacun.

### 1.3 Ce que les deux incidents ont en commun

1. **Le segment défaillant est la livraison broker → Zigbee2MQTT.** Le segment HA → broker est sain : un message retenu publié par HA est relu par HA. Le segment Zigbee2MQTT → broker est sain aussi : les états des appareils continuent d'arriver.
2. **Aucun signal existant ne voit le défaut.** `binary_sensor.zigbee2mqtt_bridge_connection_state` reste `on`, puisque le pont est connecté et publie. Les entités des appareils restent disponibles et à jour.
3. **La perte est silencieuse.** HA considère ses commandes comme transmises, et les automatisations de domaine terminent sans erreur.
4. **Les décisions métier prises pendant l'incident sont perdues.** Le bouclage AUTO agit sur front de `bouclage_autorise`. Une fois le front passé, la décision n'est plus jamais rejouée, même après le rétablissement, tant qu'un nouveau front ou un redémarrage de HA ne survient pas.

### 1.4 Défaut latent dans la chaîne de résilience existante

La chaîne `10120000000010` ([`zigbee.yaml`](../../../../11_automations/system/reload_integrations/zigbee.yaml)) et son inscription au registre ([`resilience_integrations_registre.yaml`](../../../../scripts/arsenal_contracts/resilience_integrations_registre.yaml), bloc `Zigbee2MQTT`) redémarrent l'add-on **`a0d7b954_zigbee2mqtt`**.

L'add-on installé sur le runtime est **`45df7312_zigbee2mqtt`**. Le 2026-11-26, la liste des add-ons du Supervisor ne contenait aucun autre add-on Zigbee. **Une perte réelle du pont ne serait donc pas remédiée** : l'appel cible un add-on absent. Ce défaut est indépendant des deux incidents, que cette chaîne ne pouvait de toute façon pas détecter (§1.3, point 2).

---

## 2. Ce qui n'est pas établi

- **La cause racine** du blocage de la livraison broker → Zigbee2MQTT. Mosquitto ne journalise ni erreur, ni refus, ni déconnexion du client Zigbee2MQTT. Aucune ACL par topic n'est active (cf. [C52](../../REGISTRE_CHANTIERS.md)).
- **Le lien avec le pilote d'adaptateur `ezsp`.** Ce pilote est déprécié (EmberZNet 6.10.3) et génère des centaines d'erreurs `changeSourceRouteHandler` par jour, mais l'incident 2 a montré Zigbee2MQTT et l'adaptateur sains pendant la panne. La migration vers le pilote `ember` reste une dette à part entière, **hors du périmètre de ce chantier** (§9).
- **Le moment exact d'entrée en panne.** Les journaux de Zigbee2MQTT ne couvrent que quelques heures, et HA ne journalise pas l'absence de réponse.

---

## 3. Objectif

1. **Détecter** en quelques minutes la perte de commandabilité de Zigbee2MQTT, c'est-à-dire de sa capacité à recevoir et à exécuter une requête MQTT, indépendamment de l'état de connexion du pont.
2. **Remédier** automatiquement, de façon bornée, gardée, notifiée et conforme au contrat de résilience.
3. **Réévaluer les décisions métier** dès que la commandabilité est rétablie, chaque domaine décidant pour lui-même : le bouclage doit repartir si `bouclage_autorise` est `on`, sans attendre le prochain front.
4. **Corriger** le défaut latent du §1.4.

---

## 4. Principes de conception

- **Contrat avant runtime.** Les règles sont écrites dans les contrats propriétaires avant tout YAML (§6).
- **Séparation observation / décision / action** (contrat de résilience §4, §9 ; doctrine [`separation_decision_action.md`](../../../architecture/03_doctrines/separation_decision_action.md)).
- **La remédiation n'écrit jamais un actionneur de domaine.** Elle répare le transport et **signale** son rétablissement. Elle ne rejoue aucune commande métier ; ce serait recréer, hors des domaines, une vérité concurrente sur l'état voulu des appareils.
- **La réévaluation appartient au domaine.** Chaque domaine consommateur décide, dans son propre contrat, s'il se resynchronise et comment. C'est déjà le patron du bouclage au redémarrage : `10260000000004` et `10260000000005` se réalignent sur `bouclage_autorise` quand `input_boolean.systeme_stable` passe à `on`. Le signal de rétablissement en devient un second déclencheur, de même nature.
- **Seuls les maintiens conditionnels se réévaluent ; les impulsions ne se rejouent pas.** Un domaine dont l'état voulu découle d'une condition persistante (bouclage AUTO) se resynchronise sur cette condition. Une commande ponctuelle (sirène, cycle manuel borné, power-cycle) n'est **jamais** rejouée.
- **Aucun ping n'est une preuve de santé** (R-FRONTIERE-3). La sonde est une requête applicative avec réponse corrélée par `transaction`, pas une joignabilité réseau.

---

## 5. Architecture cible proposée

### 5.1 Observation — sonde de commandabilité

- Publication périodique de `zigbee2mqtt/bridge/request/health_check` avec un identifiant `transaction` unique, puis attente de la réponse corrélée sur `zigbee2mqtt/bridge/response/health_check`, avec délai maximal.
- Le réveil périodique est autorisé en **couche observation** (R-AXE3-5) ; la couche décision reste sans `time_pattern` (invariant 10).
- Résultats exposés : horodatage de la dernière réponse corrélée ; binaire `commandabilité KO` **débouncé** (N échecs consécutifs) ; binaire `retour OK`.
- La sonde est inhibée pendant un redémarrage en cours de l'un des deux add-ons, pour ne pas compter comme échec une indisponibilité provoquée.
- Réveil au déploiement conforme à R-OBS-1.

### 5.2 Discrimination du segment défaillant

- **Boucle HA ↔ broker** : publication d'un message de contrôle sur un topic dédié, relu par HA. Si cette boucle échoue aussi, le défaut n'est pas dans le segment broker → Zigbee2MQTT, et l'échelle du §5.3 ne s'applique pas telle quelle ; la chaîne notifie sans redémarrer Zigbee2MQTT à l'aveugle.
- La sonde par le websocket du frontend, qui a servi au diagnostic de l'incident 2, **n'est pas retenue** pour le runtime : elle supposerait une session ingress, propre à l'interface et non à un appelant automatisé.

### 5.3 Décision et action — échelle de remédiation

| Échelon | Action | Fondement |
|---|---|---|
| E1 | Redémarrage de `core_mosquitto` | Seul remède constaté pour l'incident 2 ; le redémarrage de Zigbee2MQTT n'y suffisait pas |
| E2 | Redémarrage de `45df7312_zigbee2mqtt`, si E1 n'a pas rétabli la sonde | Remède de l'incident 1 (non discriminé à l'époque) |
| Blocage | Arrêt des relances, notification | Plafond (invariant 7) ; levée par retour constaté (R-RECOV-2) |

Exigences du contrat de résilience reprises telles quelles : `mode: single`, garde `systeme_stable`, backoff borné, plafond, inhibition en panne secteur, bail armé avant l'action (R-RECOV-4), reprise au démarrage (R-RECOV-5), notification de chaque issue (invariant 9).

**Effet de bord à garder.** Redémarrer Mosquitto déconnecte **tous** ses clients : HA, Zigbee2MQTT, le pont de la chaudière, le pont d'arrosage et les tâches du serveur de fichiers. En particulier, une transaction de consigne ECS en cours (chantier [C59](../ecs/c59_retry_transactionnel_ecs.md) — retry transactionnel) pourrait perdre son accusé. L'échelon E1 doit donc être gardé contre une transaction ECS ou boiler en vol (§7, A3).

### 5.4 Signal de rétablissement

À la fermeture d'un épisode par retour constaté de la sonde (et seulement alors), la chaîne émet **un signal unique et nommé** de rétablissement de la commandabilité Zigbee2MQTT. Il est émis sur le retour, pas sur l'action, puisqu'un redémarrage ne prouve rien. Sa forme exacte (événement HA dédié ou transition d'un binaire d'état) fait l'objet de l'arbitrage A5.

Le signal est émis **que le retour vienne ou non d'une remédiation automatique** (retour spontané, redémarrage manuel par l'opérateur) : dans tous les cas, des décisions ont pu être perdues pendant l'épisode.

### 5.5 Réévaluation métier par les domaines consommateurs

Chaque domaine dont un actionneur passe par Zigbee2MQTT est classé dans son propre contrat, et ce classement est contrôlé en CI :

| Classe | Comportement au signal | Exemples à confirmer |
|---|---|---|
| **Maintien conditionnel** | Réévaluation de la décision sur l'état courant de ses conditions, par les automatisations du domaine | Bouclage AUTO (`10260000000004` / `10260000000005`), VMC, éclairage du séjour |
| **Impulsion / commande ponctuelle** | Aucune action ; jamais de rejeu | Sirène, cycle manuel de bouclage (5 min), power-cycle des stations Netatmo |
| **Commande utilisateur directe** | Aucune action | Bascules UI brutes (souveraineté UI, contrat bouclage § Règle inter-domaines) |

**Pour le bouclage**, le signal devient un déclencheur secondaire de `10260000000004` (sous condition `bouclage_autorise == on`) et de `10260000000005` (sous condition `bouclage_autorise == off`), exactement comme `systeme_stable → on` aujourd'hui. Le contrat bouclage, § Écrivains officiels et note de réconciliation post-boot, doit le dire. Ce déclencheur ne viole pas l'interdit « corriger un état imposé par UI » : il réapplique la décision AUTO, comme la réconciliation post-boot déjà admise. L'arbitrage A6 doit néanmoins le confirmer.

L'inventaire exhaustif des domaines consommateurs (appareils Zigbee2MQTT × automatisations qui les commandent) est un livrable du lot 2.

---

## 6. Lots

| Lot | Contenu | Prérequis |
|---|---|---|
| **0** | Correctif du slug d'add-on (§1.4) dans la chaîne `10120000000010` et dans le registre de résilience ; garde CI empêchant un slug d'add-on non vérifié au registre | Aucun : correctif sans changement de comportement nominal. Déployable avant tout arbitrage |
| **1** | Contrat : nouvel axe « commandabilité » pour l'exception Zigbee2MQTT de `resilience_integrations.md` (§7, §14) ; signal de rétablissement ; règle de non-rejeu des impulsions | A1–A5 |
| **2** | Inventaire des domaines consommateurs et classement ; amendements des contrats concernés (bouclage d'abord) | Lot 1, A6 |
| **3** | Runtime : sonde, binaires, chaîne de remédiation, signal, déclencheurs de réévaluation, carte UI ; checker CI (règles nouvelles du contrat de résilience et des contrats de domaine) | Lots 1–2 |
| **4** | Déploiement, validation terrain, clôture (§8) | Lot 3 |

---

## 7. Arbitrages opérateur requis

| # | Question | Recommandation |
|---|---|---|
| **A1** | Ordre de l'échelle : Mosquitto puis Zigbee2MQTT, Zigbee2MQTT puis Mosquitto, ou Mosquitto seul ? | **Mosquitto puis Zigbee2MQTT** : seul ordre compatible avec les deux incidents |
| **A2** | Période de sonde, délai de réponse, nombre d'échecs avant incident | 5 min, 10 s, 2 échecs consécutifs : détection en 10 min au plus, sans faux positif sur un retard ponctuel |
| **A3** | Gardes de l'échelon Mosquitto | Garde `systeme_stable` ; inhibition en panne secteur ; **report** tant qu'une transaction ECS ou boiler est en vol ; au plus un redémarrage de Mosquitto par heure |
| **A4** | Destinataires et forme des notifications (incident, chaque tentative, blocage, retour) | Celles de la chaîne Zigbee2MQTT actuelle (`telephone_parent_1`), en notification persistante plus push |
| **A5** | Forme du signal de rétablissement | Événement HA dédié, unique, documenté au contrat de résilience. Il n'a pas d'état restauré à reconsommer au redémarrage : la reprise post-boot est déjà assurée par `systeme_stable` |
| **A6** | Réévaluation du bouclage au signal | Oui, sur le patron exact de la réconciliation post-boot |
| **A7** | Mode de validation terrain (§8) | Constat sur incident réel (deux en neuf jours) **et** essai contrôlé de la chaîne de réévaluation, en émettant le signal à la main hors incident |

---

## 8. Critères de clôture

1. Lot 0 déployé : le slug ciblé est celui de l'add-on réellement installé, vérifié sur le runtime.
2. Contrats amendés et contrôlés en CI : résilience (axe commandabilité, signal, non-rejeu) et chaque domaine consommateur classé.
3. Sonde en service : un `health_check` corrélé est observé sur le runtime à la période arbitrée, et un échec provoqué de la sonde (A7) produit l'incident, la notification et l'escalade attendus.
4. Réévaluation métier constatée : émission du signal avec `bouclage_autorise == on` et prise éteinte, suivie de la mise en marche de la prise, sans autre déclencheur.
5. Un incident réel de perte de commandabilité est détecté, remédié et refermé sans intervention humaine, et le bouclage repart s'il était autorisé. **Réserve différée** au sens de [`solvabilite_probatoire.md`](../../../architecture/03_doctrines/solvabilite_probatoire.md) si aucun incident ne survient dans la fenêtre de validation ; le critère 3 en tient alors lieu à titre provisoire.
6. Les preuves des critères 3 à 5 sont archivées dans `arsenal-runtime/analyses/`.

---

## 9. Hors périmètre

- **Migration du pilote d'adaptateur `ezsp` → `ember`** (reflash EmberZNet ≥ 7.4 du Sonoff Dongle Plus V2, `adapter: ember`, miroir [`zigbee2mqtt/configuration.example.yaml`](../../../../zigbee2mqtt/configuration.example.yaml)). Dette réelle et décidée par l'opérateur, mais sans lien établi avec les deux incidents (§2) ; elle se mène indépendamment.
- **Recherche de la cause racine côté broker.** Si un incident se reproduit, la sonde du §5.1 en datera le début, ce qui la rendra instructible.
- **Remplacement de la prise Nous du bouclage.** Sa mesure de puissance reste à 0 W alors qu'elle est allumée, et son compteur d'énergie est figé. C'est un défaut de mesure, distinct de la commandabilité, et l'incident 2 a touché une prise Sonoff tout autant.
- **ACL du broker** : [C52](../../REGISTRE_CHANTIERS.md).
