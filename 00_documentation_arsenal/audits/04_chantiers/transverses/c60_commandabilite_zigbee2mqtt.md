# 🔌 ARSENAL — CHANTIER C60 · Commandabilité Zigbee2MQTT : détection, remédiation et réévaluation métier

## 📌 Statut

- **Ouvert (2026-12-03) — cadrage fusionné (#890) ; tous les arbitrages rendus le 2026-12-03 (§7) ; lot 0 fusionné (#891), déployé par l'opérateur et relu sur le runtime le 2026-12-03 (critère de clôture 1 satisfait) ; lot 1 (contrat de résilience v3.6, §7.1) fusionné (#892) ; lot 2 entamé par son préalable, l'analyse alarme (§5.9) : conclusion **défavorable en l'état**, un correctif du domaine ouvertures est requis avant toute activation du runtime ; arbitrages A9 à A11 rendus le 2026-12-03 (§7.3) ; analyse fusionnée (#893) ; lot 2-A (correctif runtime et contrôle CI N8) fusionné (#894), **déployé et relu sur le runtime par l'opérateur le 2026-12-03**, ce qui lève la conclusion défavorable du §5.9 ; reste du lot 2 livré : inventaire et classement (§5.11), contrat bouclage v2.4.0 (RBC-1 à RBC-3), gardes de convenance identifiées ; arbitrages A12 à A15 rendus le 2026-12-03 (§7.4), avec mise en cohérence du contrat de résilience (v3.7, R-Z2M-9) ; reste du lot 2 fusionné (#895) ; lot 3 découpé en 3a (observation), 3b (remédiation) et 3c (bouclage), chacun déployé et validé avant le suivant (arbitrages du 2026-12-03, §7.5) ; **lot 3a en cours** : fusionné (#897) et déployé par l'opérateur le 2026-12-03 ; état N2 d'abord resté `unknown` (§5.2), cause prouvée par le journal HA, correctif fusionné (#898) et déployé le même jour ; **P1 constaté** sur les états (état N2 `verifiee`, erreurs disparues), affichage de la carte non relu ; critères P2 à P7 à constater (§8.3) ; contrat de résilience v3.8 (R-Z2M-3 précisé, R-Z2M-3 bis, R-Z2M-11), contrat bouclage v2.4.1 (limite de RBC-3 au rechargement), couche observation N2.**
- **Exception du 2026-12-28 (§7.7)** : l'axe N1 de `10120000000010` est corrigé **avant** le lot 3b, sur décision du propriétaire du dépôt (contrat de résilience v3.12, §7.2, R-Z2M-12). **Déployé et chargé le 2026-12-28, non constaté en conditions réelles** (aucune panne du pont depuis). L'ordre des lots, les critères P2 à P7 et les prérequis du lot 3b sont **inchangés**.
- **Identifiant global** : **C60**. Attribué selon la règle de gouvernance du registre : plus grand identifiant existant (`C59`) + 1. Unicité contrôlée le 2026-12-03 dans le dépôt, dans le registre et dans l'historique des pull requests GitHub.
- **Domaine** : transverse. La remédiation relève de la résilience des intégrations (contrat [`resilience_integrations.md`](../../../contrats/resilience_integrations.md) §7, exception Zigbee2MQTT). La réévaluation relève des domaines consommateurs, à commencer par le bouclage (contrat [`bouclage.md`](../../../contrats/bouclage.md)).
- **Priorité** : **P1**. Deux incidents en neuf jours, chacun ayant privé le foyer d'une fonction de confort quotidienne (bouclage du matin) pendant plus de 24 h, sans aucune alerte.
- **Origine** : demande opérateur du 2026-12-03, après le second incident.
- **Exception à A12 du 2026-12-28 (§7.4)** : la VMC réapplique sa décision au retour de ses relais, sans attendre S8, sur décision du propriétaire du dépôt. **Déployée et chargée le 2026-12-28, non constatée en conditions réelles.** L'ordre des lots et leurs critères sont **inchangés**.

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

## 3. Trois niveaux à ne jamais confondre

| Niveau | Ce qui est prouvé | Observable | Ce que cela ne prouve pas |
|---|---|---|---|
| **N1 — Disponibilité déclarée** | Zigbee2MQTT est connecté au broker et se déclare en ligne | `binary_sensor.zigbee2mqtt_bridge_connection_state` ; disponibilité des entités | Que Zigbee2MQTT reçoive quoi que ce soit : N1 est resté vrai pendant les deux incidents |
| **N2 — Communication effective avec le pont** | Une requête publiée par HA atteint Zigbee2MQTT, y est traitée, et la réponse corrélée revient | Réponse à `zigbee2mqtt/bridge/request/health_check` portant la `transaction` émise | Qu'un équipement donné exécute une commande : le chemin radio, le routage et l'appareil ne sont pas sollicités |
| **N3 — Commandabilité d'un équipement** | Une commande donnée à un appareil est exécutée, et l'appareil en rapporte l'effet | Convergence de l'état rapporté par l'appareil vers l'état commandé | — |

> **Règle C60-1** (écrite au contrat sous **R-Z2M-1**). Une réponse au `health_check` établit **N2, jamais N3**. Aucun indicateur, aucune notification, aucun journal ne peut présenter le rétablissement de N2 comme celui de la commandabilité des équipements.

La chaîne générique de ce chantier observe et rétablit **N2**. **N3** relève des domaines, qui seuls savent quel état ils ont commandé (§5.6).

---

## 4. Objectif

1. **Détecter** en deux à trois minutes la perte de N2, indépendamment de N1.
2. **Remédier** automatiquement, de façon bornée, gardée, journalisée et conforme au contrat de résilience.
3. **Faire converger les décisions métier** dès que N2 est rétabli, dans les deux sens (activation comme désactivation), chaque domaine réutilisant ses propres mécanismes de décision, sans duplication de règle métier.
4. **Corriger** le défaut latent du §1.4 (lot 0, PR indépendante).

---

## 5. Architecture cible

### 5.1 Principes

- **Réutiliser avant de créer.** La chaîne existante `10120000000010` (exception Zigbee2MQTT, contrat de résilience §7), son timer de backoff, son compteur et ses notifications sont **étendus** d'un axe N2 ; aucune seconde chaîne concurrente n'est créée pour le même pont. La reprise post-boot réutilise `input_boolean.systeme_stable`. La réévaluation du bouclage réutilise `10260000000004` et `10260000000005`.
- **Séparation observation / décision / action** (contrat de résilience §4, §9 ; doctrine [`separation_decision_action.md`](../../../architecture/03_doctrines/separation_decision_action.md)).
- **La remédiation n'écrit jamais un actionneur de domaine** et ne rejoue aucune commande métier : ce serait recréer, hors des domaines, une vérité concurrente sur l'état voulu des appareils.
- **Seuls les maintiens conditionnels se réévaluent ; les impulsions ne se rejouent jamais** (sirène, cycle manuel borné de bouclage, power-cycle des stations Netatmo).
- **Le redémarrage de Mosquitto remédie, il n'identifie pas.** Son efficacité constatée (§1.2) ne vaut pas identification de la cause racine (arbitrage A1). Aucun document, journal ou notification ne présente la cause comme établie.

### 5.2 Observation — sonde N2 et état persistant

- **Sonde** : toutes les **60 s**, publication de `zigbee2mqtt/bridge/request/health_check` avec une `transaction` propre à Arsenal ; réponse attendue sous **10 s** sur `zigbee2mqtt/bridge/response/health_check`, **corrélée** à la transaction émise (une réponse non corrélée ne compte pas).
- **État persistant N2 à trois valeurs** (`verifiee`, `perdue`, `indeterminee`), à déclencheurs explicites. `perdue` après **2 échecs consécutifs** (qualification en 2 min 10 s au plus) ; `verifiee` à la première réponse corrélée. **Au démarrage et au rechargement des modèles, l'état est forcé à `indeterminee`** : une valeur restaurée conserve un résultat, pas sa fraîcheur, et ne prouve jamais une communication effectivement vérifiée (réserve opérateur sur A5bis ; contrat R-Z2M-3).
- **Horodatage** de la dernière réponse corrélée, exposé à l'UI : il date le début d'un incident, ce qui manquait pour instruire la cause racine (§2).
- La sonde est **suspendue** pendant un redémarrage provoqué par la chaîne, pour ne pas compter comme échec une indisponibilité voulue.

**Cadence d'une minute — analyse (arbitrage A2).**

| Point examiné | Constat |
|---|---|
| Doctrine [`gestion_du_temps.md`](../../../architecture/03_doctrines/gestion_du_temps.md) | Usage « surveillance et résilience système », autorisé. L'interdit vise les boucles à la seconde ou sous la minute ; une minute n'en relève pas |
| Contrat de résilience R-AXE3-5 | Exige une cadence « grossière ». **Une minute s'en écarte : dérogation à écrire au contrat (lot 1)**, avec son motif : l'absence de livraison d'un message ne produit **aucun événement** observable (seule une sonde active la révèle), et la latence de détection borne directement la perte métier (bouclage du matin) |
| Couche décision | Inchangée : elle se déclenche sur la transition de l'état persistant, jamais sur le tick (invariant 10) |
| Charge | 1 440 requêtes et réponses par jour. Négligeable pour le broker et pour Zigbee2MQTT, dont le journal en compte des dizaines de milliers par jour |
| Recorder | Liste blanche (`include`) : ni la sonde ni ses entités ne sont enregistrées, sauf ajout explicite. Aucun churn **d'états** (cf. [C43](c43_reduction_churn_recorder.md)). **CORRIGÉ le 2026-12-28** : la liste blanche ne filtre pas les événements sans `entity_id`. Chaque sonde en écrit deux (`call_service` et `zigbee2mqtt_sonde_resultat`), soit environ 86 000 sur 30 jours et 30 Mo (estimation sur base synthétique, non mesurée sur l'installation). Volume modeste, laissé tel quel. Ne pas exclure `call_service` : c'est la trace des commandes envoyées. **Lot 3a** : seul l'état N2 est ajouté (arbitrage du 2026-12-03, §7.5), et une sonde réussie n'y écrit rien (R-Z2M-3 bis) |
| Traces | Rotation des 5 dernières traces de l'automatisation de sonde : sans conséquence, la sonde n'est pas une décision |

Conclusion : **aucun inconvénient technique identifié** ; seule la dérogation au contrat est à écrire.

**Réalisation (lot 3a).** Couche observation seule, sans aucune action de remédiation :

| Objet | Rôle | Recorder |
|---|---|---|
| `sensor.zigbee2mqtt_health_check_reponse` | Dernière réponse reçue sur `zigbee2mqtt/bridge/response/health_check`, corrélée ou non | Non (volatil) |
| Sonde `10120000000033` | Gardée par `systeme_stable`, publie toutes les 60 s une transaction propre (`arsenal-n2-…`), attend 10 s que l'entité précédente porte cette transaction, émet `zigbee2mqtt_sonde_resultat` (`ok` / `echec`, `essai`) et journalise chaque échec. Pendant un essai, elle publie une transaction non corrélée et attend son **écho** : écho reçu, échec simulé ; pas d'écho, échec **réel** | — |
| `sensor.zigbee2mqtt_communication_effective` | **État N2** (`verifiee`, `perdue`, `indeterminee`) ; attributs `echecs_consecutifs` (plafonné à 2) et `essai` | **Oui** (Population B) |
| `sensor.zigbee2mqtt_communication_derniere_reponse` | Horodatage de la dernière réponse corrélée | Non (volatil) |
| `binary_sensor.zigbee2mqtt_essai_sonde` | Moyen d'essai R-Z2M-11 : non persistant, 8 min au plus | Non (volatil) |
| Journal N2 `10120000000034` | Lignes `logbook.log` : transitions de N1 et de N2, requalification d'une perte simulée en perte réelle, début et fin d'essai (fin rappelant l'état N2 courant), état au démarrage | — |
| Scripts `zigbee2mqtt_essai_sonde_demarrer` / `_arreter`, carte du tableau de bord Zigbee | Geste opérateur d'essai ; lecture de N1, N2, dernière réponse, essai | — |

La corrélation passe par une entité qui **conserve** la dernière réponse, et non par un abonnement ouvert au moment de l'envoi : une réponse plus rapide que l'ouverture de l'abonnement serait perdue et compterait comme un faux échec. Contrôle CI : R21 de `check_resilience_integrations_contracts.py` (machine d'état N2 rejouée sur les gabarits de production, recorder, non-persistance de l'essai, gardes des scripts).

Deux précisions de contrat sont apparues en réalisant 3a. Elles sont écrites en v3.8 :
- **Échec isolé** (R-Z2M-3) : la rédaction v3.6 ne disait pas quel état prendre après un échec isolé suivant une réponse corrélée. Un échec isolé n'est pas concluant et ne change pas l'état. Sans cette règle, une sonde manquée ferait quitter `verifiee`, et la sonde suivante réveillerait le bouclage (RBC-1) sans qu'aucune perte ait été qualifiée.
- **Fin de simulation ≠ fin d'incident** (R-Z2M-11.7 et 11.8, réserve de l'opérateur du 2026-12-03) : une panne réelle peut survenir pendant un essai. L'écho de la transaction non corrélée la distingue, sans mécanisme supplémentaire. Un échec sans écho est réel, même pendant l'essai ; une perte qualifiée sous essai puis prolongée par un échec réel est journalisée comme requalifiée. Seul le retour de N2 à `verifiee` clôt une perte. La sûreté repose sur la borne de la simulation, l'absence de réarmement et des bornes de chaîne indépendantes de la cause. La garantie temporelle « un essai oublié produit au plus un épisode simulé » ne vaut que si la communication réelle fonctionne.
- **Moyen d'essai** (R-Z2M-11) : le §8.1 le prévoyait « à définir au lot 1 et gardé par le contrat ». Le lot 1 ne l'a pas écrit ; la v3.8 comble cet écart. La bascule non persistante validée par l'opérateur ne peut pas être un `input_boolean` à `initial: false`, car la CI le refuse (HINIT-002). C'est donc un binaire template forcé à `off` au démarrage et au rechargement des modèles, avec `auto_off`.

**Constat au déploiement (2026-12-03) — P1 d'abord non satisfait, puis constaté après correctif.** Après déploiement, l'opérateur relève :
- `sensor.zigbee2mqtt_communication_effective` à `unknown` ;
- `sensor.zigbee2mqtt_health_check_reponse` à `arsenal-n2-1796332920403` : la sonde publie et Zigbee2MQTT répond ;
- `sensor.zigbee2mqtt_communication_derniere_reponse` à `2026-12-03T21:23:00+00:00` : les résultats `ok` de la sonde arrivent.

Relevé complémentaire de l'opérateur : `binary_sensor.zigbee2mqtt_essai_sonde` à `off`, donc rendu.

Les deux entités du fichier portent des `variables:` d'entité ; tous les précédents du dépôt n'y placent que des constantes. Celle du binaire d'essai ne lit que `trigger`, et il est rendu. Celles de l'état N2 lisent aussi `this` (`this.attributes.get(...)`), et il ne l'est pas. **Cause prouvée par le journal de Home Assistant**, relevé par l'opérateur. On y lit 36 occurrences, une par sonde, de 22:01:40 à 22:36:00 (heure locale) :
- `Template variable error: 'this' is undefined when rendering '{{ this.attributes.get('echecs_consecutifs', 0) | int(0) }}'` ;
- `UndefinedError: 'this' is undefined`, levé par `trigger_entity._process_data` → `_entity_variables.async_simple_render(coordinator_variables)`.

Les variables d'entité sont rendues avec les seules variables du coordinateur, qui portent `trigger` mais pas `this`. Le binaire d'essai, dont la variable ne lit que `trigger`, était donc bien rendu. La CI rejouait ces variables avec `this` disponible et ne pouvait pas voir le défaut.

Correctif : les expressions sont écrites dans chaque gabarit, sans changement de comportement (R21-b inchangé). Nouvelle règle **R21-h** : aucune variable d'entité du fichier d'observation ne lit `trigger` ni `this`. `trigger` y reste par prudence, bien qu'il soit disponible : les variables d'entité sont réservées aux constantes.

**Après le correctif (#898), déployé le 2026-12-03** : l'opérateur relève que les erreurs ont cessé après le rechargement des entités template, sans nouvelle occurrence, et que l'état N2 vaut `verifiee`. La dernière réponse corrélée est datée et le binaire d'essai vaut `off`. **P1 est constaté sur les états** (L1, relevé de l'opérateur). L'affichage de la carte n'a pas été relu.

**Ce que 3a ne fait pas.** Pas de suspension de la sonde pendant un redémarrage (R-Z2M-2) : en 3a, aucun redémarrage n'est provoqué sur l'axe N2. Un redémarrage de Zigbee2MQTT par la chaîne N1 existante produit `perdue`, ce qui est exact et sans conséquence, faute de consommateur de N2.

### 5.3 Décision et action — échelle de remédiation

| Échelon | Action | Fondement |
|---|---|---|
| E1 | Redémarrage de `core_mosquitto` | Seul remède constaté pour l'incident 2 |
| E2 | Redémarrage de `45df7312_zigbee2mqtt`, si E1 n'a pas rétabli N2 | Remède de l'incident 1 (non discriminé à l'époque) |
| Blocage | Arrêt des relances | Plafond (invariant 7) ; levée par retour constaté (R-RECOV-2) |

Reprises telles quelles du contrat de résilience : `mode: single`, garde `systeme_stable`, inhibition en panne secteur, backoff borné, plafond, bail armé avant l'action (R-RECOV-4), reprise au démarrage (R-RECOV-5), retour constaté sur l'axe N2 lui-même et non sur l'action.

**Discrimination préalable.** Avant E1, une boucle HA → broker → HA (message de contrôle relu par HA) vérifie que le broker accepte et livre les publications de HA. Si cette boucle échoue aussi, le défaut n'est pas dans le segment broker → Zigbee2MQTT : la chaîne journalise et notifie, sans redémarrer Zigbee2MQTT à l'aveugle.

**Récidive.** Un nouvel épisode après un retour constaté dispose d'un budget neuf (R-RECOV-2). Deux épisodes ou plus sur 24 h font l'objet d'une notification dédiée : la remédiation masque alors un défaut structurel. Au plus **un redémarrage de Mosquitto par heure**, toutes causes confondues.

### 5.4 Gardes de sécurité et gardes de convenance (arbitrage A3)

- **Deux classes de gardes** (contrat R-Z2M-7). Les **gardes de sécurité** (panne secteur, démarrage `systeme_stable`, bornes anti-boucle, et toute garde qu'un contrat de domaine qualifiera comme telle ; l'analyse alarme du §5.9 n'en ajoute **aucune**, et recommande au contraire de ne pas faire de l'armement une garde, arbitrage A10) restent **opposables sans limite de durée**. Les **gardes de convenance** (transaction de consigne chauffage ou ECS en vol, identifiées au §5.11.3, cf. [C59](../ecs/c59_retry_transactionnel_ecs.md)) **reportent** l'échelon.
- **Seul le report de convenance est borné à 5 minutes.** À l'échéance, l'échelon est exécuté et le report forcé journalisé : pendant l'incident, la livraison broker → abonnés est elle-même suspecte, attendre la fin d'une transaction qui ne peut peut-être pas aboutir n'a pas de sens au-delà de quelques minutes. **Ce délai n'est pas une dérogation générale aux protections d'Arsenal** : il ne lève jamais une garde de sécurité. Une garde non classée est traitée comme une garde de sécurité.
- **Reprise à la levée** : une tentative arrêtée par une garde, ou reportée, reprend à la levée de la garde ou à l'échéance du report, sans attendre une nouvelle transition (contrat R-Z2M-8). Recouvrement avec C56 : §5.8.

### 5.5 Conséquences sur les domaines dépendants de MQTT (arbitrage A3)

**Pendant une perte de N2** : toute commande vers un appareil Zigbee est perdue sans erreur. Il n'est **pas établi** que les autres abonnés du broker (pont chaudière, NAS) aient été épargnés pendant les incidents. Leurs propres mécanismes (accusés transactionnels du chauffage et de l'ECS, C59) sont les seuls à pouvoir le révéler.

**Pendant un redémarrage de Mosquitto (E1)** : tous les clients sont déconnectés puis se reconnectent. HA rend indisponibles ses entités MQTT puis les restaure **avec leur dernière valeur**, ce qui produit des transitions **état → indisponible → état** sur toutes les entités MQTT. **Mesuré le 2026-12-03** lors du redémarrage de l'incident 2 : entités MQTT indisponibles de 16:17:46 à 16:17:56–58 UTC, soit **11 à 12 s** (journal HA, traces).

**Pendant un redémarrage de Zigbee2MQTT (E2)** : toutes les entités Zigbee passent indisponibles puis reviennent, avec les mêmes transitions. Durée non mesurée (quelques dizaines de secondes) ; transitions de retour constatées le 2026-12-03 à 16:13:35 UTC.

**Pendant la coupure elle-même**, les messages des appareils ne sont pas rejoués : Zigbee2MQTT ne retient pas les états des appareils, et un capteur de contact ne se manifeste qu'au changement ou à son rapport périodique. Un changement physique survenu pendant la coupure n'est donc vu qu'au rapport suivant.

| Famille | Usage MQTT | Risque au redémarrage (analyse alarme conclue au §5.9 ; autres familles : inventaire du lot 2) |
|---|---|---|
| Alarme | Contacts, mouvements, sirène (`10_scripts/alarme/sirene`) | **Analysé (§5.9)** : faux délai d'entrée, puis déclenchement et sirène, si une porte d'entrée ou de garage est vue ouverte pendant l'armement ; sirène inopérante pendant toute perte de N2 |
| Météo (pluie) | Détecteur de pluie Zigbee (`binary_sensor.zigbee_pluie_water_leak`) | **Constaté le 2026-12-03** : un `on` figé, redevenu « frais » au retour d'indisponibilité, a ouvert un faux épisode de pluie (§5.9.4) |
| Éclairage, boutons | Appareils Zigbee ; déclencheurs MQTT de boutons (`11_automations/boutons`, `eclairage`) | Action sur transition depuis l'indisponibilité ; appuis perdus pendant la coupure |
| Bouclage, prises, VMC | Prises et commutateurs Zigbee | Décision prise pendant la coupure, perdue |
| Chauffage, ECS | Pont chaudière (`application_consigne`, `appliquer_consigne_bridge`, courbe de chauffe) | Accusé perdu, retry transactionnel (C59) |
| NAS | `nas_admission_demander_audit`, `..._release_diff`, `system/release_diff` | Requête ou réponse perdue |
| Capteurs MQTT | `14_mqtt_sensors/`, `15_mqtt_binary_sensors/` | Transitions depuis l'indisponibilité sur les consommateurs |

L'analyse s'appuie sur le corpus du chantier clos [C34](chantier_comportement_reboot_reload_domaines.md) (comportement au redémarrage et au rechargement), qui ne couvrait pas le redémarrage du broker. **Le lot 3 n'est pas activé tant que l'analyse de l'alarme n'a pas conclu à l'absence de faux déclenchement.** Elle a conclu le contraire (§5.9) : le correctif qu'elle désigne est un prérequis du lot 3.

**Remarque sur le lot 0.** La chaîne `10120000000010` redémarre déjà Zigbee2MQTT après 5 min de pont hors ligne. Une fois son slug corrigé, elle le fera vraiment. Les entités étant déjà indisponibles depuis 5 min, la transition au retour est identique à celle d'un retour spontané : le lot 0 n'ajoute pas de risque nouveau. Le défaut du §5.9.2 existe donc **déjà** sur tout retour du pont, spontané ou provoqué ; C60 en multiplierait les occasions.

### 5.6 Convergence métier (arbitrages A5 et A6)

**Source de la convergence — arbitrage A5bis rendu.** L'état persistant N2 est le support de la convergence ; l'événement dédié n'est qu'une trace d'épisode (contrat R-Z2M-9) :

| Support | Rôle | Pourquoi |
|---|---|---|
| **État persistant N2** (§5.2), transition vers `verifiee` depuis toute autre valeur | **Déclencheur de réévaluation des domaines** | Produit par l'observation, indépendant de la chaîne de remédiation ; couvre le retour spontané, le redémarrage manuel par l'opérateur et la remédiation automatique ; restauré au démarrage ; visible à l'UI. C'est le patron déjà en usage dans Arsenal : `input_boolean.systeme_stable` est un état persistant dont la transition déclenche la réconciliation |
| **Événement dédié** | Trace de la clôture d'un épisode, avec son contexte (échelon, durée, issue) ; journal et notification | Un événement n'est pas restauré : manqué pendant un rechargement des automatisations, il est perdu |
| **`systeme_stable → on`** (existant) | Réconciliation après redémarrage de HA, sous condition N2 = `verifiee` | Déjà câblé sur `10260000000004` / `10260000000005` |
| **`automation_reloaded`** | Réconciliation après rechargement des automatisations, sous condition N2 = `verifiee` | Rattrape une transition survenue sans auditeur (voir ci-dessous) |

**Consommation de la transition — `automation.reload`.** La persistance de l'état ne garantit pas la consommation de sa transition. Un rechargement des automatisations détruit et recrée leurs déclencheurs, et interrompt les exécutions en cours ; une transition survenue dans cette fenêtre n'a pas d'auditeur et est perdue, alors que l'état, lui, reste `verifiee`. D'où la réconciliation des domaines sur l'événement **`automation_reloaded`**, sous condition N2 = `verifiee`. C'est le patron déjà en usage dans l'éclairage (extinctions de l'entrée, du garage et du jardin), consigné par [C34](chantier_comportement_reboot_reload_domaines.md). La chaîne de remédiation se reprend de même sur `automation_reloaded` (contrat R-Z2M-4).

Pour une même situation, un domaine peut donc être réveillé plusieurs fois. **La réévaluation est idempotente** : elle ne commande rien si l'état est déjà conforme. `10260000000004` ne commande `switch.turn_on` que si la prise est `off` (constaté sur trace le 2026-11-26).

**Convergence dans les deux sens, sans duplication.** Le domaine n'écrit aucune règle nouvelle. Il ajoute **un déclencheur** à ses automatisations de décision existantes :
- bouclage : la transition N2 KO → OK devient un déclencheur secondaire de `10260000000004` (sous condition `bouclage_autorise == on`) **et** de `10260000000005` (sous condition `bouclage_autorise == off`), sur le patron exact de `systeme_stable → on`. La règle de décision reste `binary_sensor.bouclage_autorise`, seule source.

**Classement des domaines consommateurs** (principe ; inventaire du lot 2 au §5.11, contrôle CI au lot 3) :

| Classe | Comportement au rétablissement de N2 | Exemples (confirmés au §5.11) |
|---|---|---|
| Maintien conditionnel | Réévaluation par ses propres automatisations de décision | Bouclage AUTO, VMC, éclairage du séjour |
| Impulsion / commande ponctuelle | Aucune action, jamais de rejeu | Sirène, cycle manuel de bouclage, power-cycle Netatmo |
| Commande utilisateur directe | Aucune action | Bascules UI brutes (souveraineté UI, contrat bouclage) |

**N3 — rétablissement partiel (arbitrage A8 rendu).** N2 peut revenir alors qu'un équipement reste injoignable. La vérification de convergence **relève du domaine bouclage, non de la chaîne de remédiation**. Elle compare l'état rapporté par la prise à la **décision métier courante au moment de la vérification** (`bouclage_autorise` relu à cet instant), jamais à la décision qui a motivé la commande, potentiellement obsolète. En cas de non-convergence après 60 s : une ligne de journal et une notification persistante, **sans nouvelle tentative automatique dans le périmètre de C60**. **Une conformité constatée sans qu'aucune commande ait été émise ne démontre pas la commandabilité** : seule une commande émise, suivie de la convergence de l'état rapporté, établit N3 pour cette commande (réserve opérateur du 2026-12-03 ; R-Z2M-9 v3.7). Écrite au contrat bouclage v2.4.0 (RBC-3, lot 2). Comportement en cas de rechargement des automatisations pendant l'attente de 60 s : *limite connue* documentée au contrat bouclage v2.4.1 (arbitrage du 2026-12-03, §7.5).

### 5.7 Journalisation et notifications (arbitrage A4)

**Journalisation exhaustive** : une ligne `logbook.log` sans `entity_id`, sur le modèle du journal de l'action canon (contrat de résilience §13.3), pour :
- chaque sonde en échec, et chaque transition de N1 ou de N2 ;
- chaque qualification, report (avec son motif), report forcé, inhibition et levée d'inhibition ;
- chaque action de remédiation et son issue, le blocage, le retour constaté et l'émission de l'événement ;
- chaque réévaluation de domaine provoquée par le rétablissement, et chaque non-convergence N3.

Les **sondes réussies** ne sont pas journalisées une à une : leur continuité est attestée par l'horodatage de la dernière réponse corrélée et par l'absence de ligne d'échec.

**Notifications proportionnées** :

| Situation | Notification persistante | Notification téléphonique |
|---|---|---|
| Épisode ouvert (N2 KO qualifié) | Oui, jusqu'à la clôture | Non |
| Tentative E1 ou E2, report, report forcé | Mise à jour de la persistante | Non |
| Épisode clos après remédiation automatique | Effacement de la persistante | **Oui, un message de synthèse** (durée, échelon efficace, rappel que la cause n'est pas établie) |
| Blocage (plafond atteint) | Oui | **Oui** : intervention requise |
| Récidive (2 épisodes ou plus sur 24 h) | Oui | **Oui** |
| Non-convergence N3 (bouclage) | Oui | Non |

Ce barème doit être confronté au contrat Notifications et à l'invariant 9 du contrat de résilience (notifications effectivement émises sur échec, blocage et retour) au lot 1.

### 5.8 Recouvrement avec C56

[C56](c56_dette_inhibition_tentative_sans_reprise.md) décrit, pour les chaînes du **script canon**, une tentative arrêtée par une garde (panne secteur, WAN) à l'expiration du backoff : rien ne la relance à la levée de la garde.

| Point | C56 | C60 |
|---|---|---|
| Chaînes concernées | Chaînes du script canon `resilience_integration_recover` | Chaîne Zigbee2MQTT, **inline** (exception §7 du contrat), hors script canon |
| Défaut | Aucune reprise à la levée de la garde | **Exclu par construction** : reprise à la levée de toute garde et à l'échéance d'un report (R-Z2M-8) |
| Script canon | Concerné | **Non modifié** |

C60 ne résorbe donc **pas** C56, ordonnancé séparément le 2026-12-27 : pour les chaînes du script canon, la reprise est portée par **R-RECOV-8** (contrat v3.9, report sous bail). Ce mécanisme peut servir de précédent au lot 3 de C60, sans le préjuger. Le lot 3 doit vérifier, scénario S4 à l'appui, que la reprise fonctionne pour chaque garde, y compris la retombée de `binary_sensor.panne_secteur_en_cours`.

### 5.9 Analyse alarme — préalable du lot 3 (conclue le 2026-12-03)

**Méthode.** Lecture du code des chaînes de détection, de délai et de sirène, et des contrats [`50_intrusion_detection.md`](../../../contrats/alarme/50_intrusion_detection.md) et [`ouvertures/alarme.md`](../../../contrats/ouvertures/alarme.md) ; confrontation aux redémarrages réels de Zigbee2MQTT (16:13 UTC) et de Mosquitto (16:17 UTC) du 2026-12-03 (journal HA, traces d'automatisation, `last_changed` des entités). Les contacts n'étant pas enregistrés par le recorder (liste blanche), leur passage par l'indisponibilité est établi par la coïncidence de leur `last_changed` avec le redémarrage, et non par un historique. Niveau probatoire : lecture directe du runtime, non archivée (comme au §1).

**Conclusion : défavorable en l'état.** Une remédiation E1 ou E2 peut provoquer un faux délai d'entrée, puis un déclenchement de l'alarme avec sirène (§5.9.2). La cause est un écart d'implémentation au contrat ouvertures, antérieur à C60 et déjà exposé à tout retour du pont. Il doit être corrigé avant toute activation du lot 3 (arbitrage A9). À l'inverse, la sirène dépend du chemin même que la perte de N2 coupe (§5.9.3) : la remédiation sert aussi la sécurité, et l'armement ne doit pas, à lui seul, la bloquer (arbitrage A10).

#### 5.9.1 Chaînes robustes à une coupure MQTT

| Chaîne | Signal consommé | Comportement à la coupure et au retour | Verdict |
|---|---|---|---|
| Intrusion ouverture `10020000000007` (déclencheur `to: on`, sans `from`) | Contacts normalisés (`contact_entree_fenetre`, `contact_sejour_1/2/4`) | Couche de normalisation à déclencheur : une source indisponible **conserve** le dernier état (`this.state`) ; le retour ne change rien | Aucune transition, aucun faux déclenchement |
| Idem | Contacts redondants (`contact_chambre_enfants`, `contact_salle_de_jeux`, `contact_sejour_3`, `contact_chambre_parents_*`) | Moteur de réconciliation `10170000000015` : une source indisponible n'a aucun effet (aucun cas du script ne la traite) ; le retour à `on` d'un ouvrant déjà ouvert est idempotent (cas 3). Le retour à `on` d'une source divergente (ouvrant fermé) ouvre au plus une quarantaine, qui expire en `divergent` sans changer l'état métier : la corroboration (cas 4) exige un front `off → on` réel de l'autre source, qu'un retour d'indisponibilité ne produit pas | Aucune transition métier |
| Idem | Agrégats `contact_sejour`, `contact_chambre_parents` | Leurs membres sont les entités ci-dessus, jamais indisponibles | Aucune transition |
| Intrusion mouvement `10020000000009` (`off → on`, `for: 2 s`) | `mouvement_*` (normalisation : indisponible → `off`) | Le retour ne produit un front que si l'occupation était `on` au moment de la coupure, ce qui, en `armed_away`, aurait déjà déclenché l'alarme. Le robot en nettoyage reste exclu (I7) | Risque négligeable |

#### 5.9.2 Chaîne exposée : signal de délai d'entrée

`binary_sensor.alarme_ouverture_entree` et `binary_sensor.alarme_ouverture_garage` ([`ouvrants_entree.yaml`](../../../../12_template_sensors/alarme/ouvrants_entree.yaml)) se calculent **directement sur les sources Zigbee brutes** (`contact_entree_porte_1/2`, `contact_garage_1/2`), par `is_state(source, 'on')`. Une source indisponible vaut donc `false`.

Enchaînement si une porte d'entrée ou de garage est vue ouverte pendant l'armement `armed_away` :

1. Coupure E1 ou E2 : la source ouverte passe indisponible, et le signal retombe à `off`.
2. Retour : la source revient à `on`, et le signal remonte à `on`. C'est un front `off → on`.
3. `10020000000031` démarre le délai d'entrée et émet un bip sirène. Aucune de ses conditions ne l'en empêche : `systeme_stable` ne bouge pas lors d'une reconnexion MQTT.
4. À l'échéance (`input_number.alarme_delai_entree`, 30 s par défaut), `10020000000032` déclenche le panneau, puis la sirène forte (`sirene_forte.yaml`) et une notification haute priorité, hors mode test.

**Écart au contrat.** [`ouvertures/alarme.md`](../../../contrats/ouvertures/alarme.md) prévoit que le signal n'est réinitialisé que lorsque **les deux capteurs sont revenus à `off`**, et que `unknown` et `unavailable` sont traités comme une **absence d'information**. Une source indisponible n'est pas une source à `off` : la retombée de l'étape 1 est donc contraire au contrat, et le front de l'étape 2 n'est pas une ouverture. Le contrat demande aussi la promotion « sur transition vers `on` » d'une source ; il ne précise pas qu'un retour d'indisponibilité n'en est pas une. Cette précision relève du domaine ouvertures.

**Exposition réelle.** L'armement automatique (`binary_sensor.armement_alarme_possible`) ne vérifie pas les ouvrants. Une source restée `on` pendant l'armement n'a rien d'exceptionnel : au moment de l'analyse, `contact_garage_1` était `on` et `contact_garage_2` `off` (divergence visible au diagnostic de redondance), et `alarme_ouverture_garage` valait donc `on`. Le même défaut se produit déjà sur tout retour du pont, spontané ou provoqué par la chaîne existante.

**Précédent.** Le défaut appartient à la classe déjà corrigée en juin 2026 par OUV-R1 (registre, ⑤ Clos récents) : la couche de normalisation N1 forçait `unavailable → off` et fabriquait un front à la reconnexion d'un ouvrant resté ouvert. L'invariant N1 de [`ouvertures/global.md`](../../../contrats/ouvertures/global.md) §2.2 impose depuis le **maintien du dernier état valide**, avec repli `off` à froid. Les signaux du délai d'entrée lisent les sources brutes N0 (consommation historique admise par §2.1, sans obligation rétroactive) : OUV-R1 ne les a pas couverts.

**Correctif (arbitrage A9 rendu).** Il relève du **domaine ouvertures**, et non de la chaîne de remédiation, qui ne touche à aucune entité de domaine (§5.1). Porté par le **lot 2-A**, en PR indépendante : mise en conformité du runtime et renforcement de la CI. Une source invalide conserve sa dernière contribution valide, et son retour ne produit une transition que si sa valeur a changé. **Le contrat n'est pas amendé** : ses clauses de réinitialisation et d'états non valides, lues avec l'invariant N1, suffisent à fonder ce comportement. Aucune insuffisance normative n'est avérée.

#### 5.9.3 Capacité d'actionnement de la sirène pendant une perte de N2

**Établi.** Les scripts de sirène (`bip`, `bip_bip`, `brutale`, `stop`, `test`) publient uniquement sur `zigbee2mqtt/sirene/set`, c'est-à-dire par le chemin HA → broker → Zigbee2MQTT. Pendant les deux incidents, ce chemin n'a livré aucune des commandes observées : prises de deux marques, lampe, requêtes `health_check`.

**Déduit, non vérifié sur la sirène.** Une commande de sirène émise pendant ces fenêtres aurait été perdue de la même façon. Aucune commande de sirène n'a été relevée pendant les incidents, et la sirène n'y a pas été essayée. Hors incident, la sirène fonctionne : le constat du 2026-10-03 (C54) en atteste. Qu'elle reste silencieuse sous le mode test ne dit rien de N2 : le verrou C54 coupe toute émission sonore de la chaîne alarme, quel que soit l'état du pont.

**Constat consigné (A10) : indisponibilité silencieuse de la capacité d'actionnement.** Pendant une perte de N2, la détection (Zigbee2MQTT → HA), le passage du panneau à `triggered` et la notification téléphonique, qui ne passe pas par MQTT, restent opérants. Seule l'action terminale physique est atteinte. Aucun signal du domaine alarme ne le révèle : l'armement se fait, et l'alarme se croit complète. La perte est aussi silencieuse que pour le bouclage (§1.3). Cette lacune d'observabilité appartient au domaine alarme et n'est pas résolue par C60. L'état N2 du lot 3 en sera l'observable, consommable par l'alarme. Dette consignée au §5.10 (D-ALM-1).

**Non-rejeu d'une commande passée, ou actionnement sur une condition encore active ?** Examen au regard des contrats :

| Point | Constat |
|---|---|
| Déclenchement de la sirène forte | `10020000000011` réagit à la **transition** du panneau vers `triggered` ; `script.sirene_brutale` émet `warning/burglar` avec une durée portée par l'appareil (`number.sirene_max_duration`, 60 s) ([`70_sirene_actions_terminales.md`](../../../contrats/alarme/70_sirene_actions_terminales.md)) |
| Condition d'alarme | Le panneau reste `triggered` pendant `trigger_time` (180 s), puis revient à son état armé |
| Règle C60 | R-Z2M-9 : une impulsion ou une commande ponctuelle n'est **jamais** rejouée ; seuls les domaines à **maintien conditionnel** se réévaluent, et ce **classement appartient au contrat du domaine** |
| Contrat alarme | Le contrat 70 ne classe pas la sirène forte, et ne dit rien d'un actionnement au rétablissement du chemin de commande |

Distinction retenue :

- **rejouer** la commande perdue d'un épisode clos (panneau revenu à l'état armé) est interdit. Ce serait faire hurler la sirène pour une condition qui n'existe plus ;
- **actionner** la sirène parce que la condition d'alarme (`triggered`) est **encore active** au moment du retour de N2 serait une réévaluation, et non un rejeu. Elle n'est admissible que si le contrat alarme classe la sirène forte comme **maintien conditionnel borné**, et pour la durée restante de la condition seulement.

En l'état du contrat, la sirène forte est une impulsion sur front : **aucun actionnement au rétablissement**. La fenêtre concernée est courte (180 s au plus), mais non nulle : une reprise à la levée d'une garde ou une récidive peut rétablir N2 pendant un déclenchement. La décision de classement appartient au domaine alarme, hors C60. Dette consignée au §5.10 (D-ALM-2).

**Conséquences pour C60** :

- l'état `armed_away` **ne constitue pas, à lui seul, une garde bloquante** de la remédiation (arbitrage A10 rendu) : la bloquer pendant l'armement prolongerait la perte de l'action terminale de sécurité, sans protéger contre le faux déclenchement, que seul le lot 2-A corrige ;
- la coupure E1 crée une fenêtre aveugle de 11 à 12 s, E2 une fenêtre de quelques dizaines de secondes, pendant lesquelles un changement de contact n'est vu qu'au rapport suivant (§5.5). Le budget d'au plus un redémarrage de Mosquitto par heure (§5.3) borne cette exposition, que la détection de mouvement continue de couvrir dès le retour.

#### 5.9.4 Constats hors alarme, relevés pendant l'analyse

| Domaine | Constat du 2026-12-03 | Effet |
|---|---|---|
| Météo (pluie) | `binary_sensor.zigbee_pluie_water_leak` était figé à `on` depuis 12:39 UTC (pluviomètre Netatmo à 0). Le retour d'indisponibilité remet à zéro son `last_changed`, que `binary_sensor.pluie_evidence_active` utilise comme preuve de fraîcheur (600 s) | Faux épisode de pluie à 16:13:35 UTC : `pluie_en_cours` → `10160000000011` a pris la branche absence, sans effet physique cette fois faute de volet cible. Seconde impulsion `10160000000005` à 16:17:58. **Écart au contrat** [`pluie_production.md`](../../../contrats/meteo/pluie_production.md) §8 : un détecteur « mouillé prolongé, au-delà de la fenêtre de fraîcheur » est présumé bloqué et « cesse d'être une évidence ». L'anomalie est métier, **indépendante du défaut matériel du détecteur** : un détecteur sain resté mouillé produirait le même faux épisode. Consignée hors C60 (arbitrage A11 rendu, §5.10, D-PLU-1) |
| VMC | `10190000000004` resynchronise `input_boolean.vmc_haute_vitesse` sur l'état réel des relais au retour | Sans conséquence : idempotent, reflète le terrain |
| Arrosage | `10270000000001` et `10270000000003` réagissent à la perte puis au retour du pont Rain Bird | Sans conséquence : alerte puis retour |

### 5.10 Principe transverse — le retour de disponibilité n'est pas une nouvelle observation

Instruction demandée par l'opérateur le 2026-12-03, en marge des arbitrages A9 à A11. **Elle ne sort pas du périmètre de C60** : elle énonce le principe, en relève les occurrences connues et consigne les dettes connexes, sans les résoudre.

**Énoncé proposé.** Le retour de disponibilité d'une observation ne constitue pas, par lui-même, une nouvelle observation du monde physique. Une valeur qui reparaît après une indisponibilité :

- **identique** à la dernière valeur valide : aucune information nouvelle. Ni front, ni regain de fraîcheur ;
- **différente** : observation **tardive** d'un changement réel survenu pendant la coupure. Le changement est légitime, mais il est daté au retour, et non au moment où il s'est produit.

**Mécanique Home Assistant en cause.** Une transition `unavailable → X` remet à zéro `last_changed`, que la valeur `X` soit nouvelle ou non. Un déclencheur `to: X` sans `from` ni `not_from` s'y déclenche, et une fraîcheur datée par `last_changed` y regagne sa validité. Une coupure MQTT, un redémarrage de Zigbee2MQTT ou de Home Assistant (`unknown → X`) produisent ces transitions sur toutes les entités concernées (§5.5).

**Occurrences déjà codifiées dans Arsenal** :

| Où | Forme |
|---|---|
| [`ouvertures/global.md`](../../../contrats/ouvertures/global.md) §2.2 (OUV-R1, juin 2026) | Invariant N1 : maintien du dernier état valide, repli `off` à froid, pour ne pas fabriquer de front à la reconnexion |
| [`resilience_integrations.md`](../../../contrats/resilience_integrations.md) R-Z2M-3 (C60, lot 1) | Une valeur N2 restaurée conserve un résultat, pas sa fraîcheur |
| [`pluie_production.md`](../../../contrats/meteo/pluie_production.md) §8 | Borne de fraîcheur du détecteur de pluie : énoncée, mais contournée par la mécanique ci-dessus (D-PLU-1) |

Le principe existe donc par fragments, domaine par domaine. Il n'a ni énoncé commun ni contrôle transverse. **L'élever en doctrine** (`architecture/03_doctrines/`) est une décision opérateur, distincte de C60.

**Dettes connexes consignées** (relevé du 2026-12-03, borné et non exhaustif ; aucune n'est traitée par C60) :

| # | Domaine | Constat | Statut |
|---|---|---|---|
| D-ALM-1 | Alarme | Indisponibilité silencieuse de la capacité d'actionnement de la sirène pendant une perte de N2 (§5.9.3) : aucun signal du domaine ne la révèle | Ouverte, domaine alarme ; l'observable sera l'état N2 du lot 3 |
| D-ALM-2 | Alarme | Classement de la sirène forte au regard de R-Z2M-9 : impulsion (état actuel, aucun actionnement au rétablissement) ou maintien conditionnel borné à la durée restante de `triggered` (§5.9.3) | Ouverte, décision du domaine alarme |
| D-PLU-1 | Météo (pluie) | Faux épisode de pluie au retour d'indisponibilité : la fraîcheur du détecteur de pluie est datée par `last_changed`, contre `pluie_production.md` §8 ; le déclencheur `to: on` de `10160000000005` se déclenche aussi depuis `unavailable` (§5.9.4) | Consignée dans le cadrage de [C17](../../02_conception/meteo/cadrage_autorite_unique_precipitations.md) (acquisition sécurisée) |
| D-MVT-1 | Mouvements | La normalisation N1 des mouvements (`12_template_sensors/mouvements/capteurs_base.yaml`) ramène une source indisponible à `off`, sans maintien : une occupation `on` au moment d'une coupure produit un front `off → on` au retour. Sans conséquence relevée en `armed_away` (§5.9.1) ; effet sur les autres consommateurs (éclairage sur mouvement) non instruit | Candidate, à qualifier par le domaine ; le maintien n'est pas transposable tel quel à une occupation, qui est transitoire |
| D-BCL-1 | Bouclage | Relevé en vérifiant la concurrence du cycle manuel (lot 2) : en superposition (cycle manuel pendant AUTO), un front descendant de `bouclage_autorise` fait couper la prise par `10260000000005`, ce qui écourte le cycle manuel. La table de transitions du contrat bouclage ne prévoit pas ce cas (transition 4 : fin du cycle manuel à la fin du timer). Comportement nominal préexistant, **non modifié** par C60 : la garde du cycle manuel ne s'applique qu'à RBC-1 et RBC-2 | Ouverte, domaine bouclage ; arbitrage du comportement voulu en superposition |
| D-TRV-1 | Transverse | 31 gabarits de `12_template_sensors` lisent `last_changed`, dont 13 en chauffage et 4 en météo. Beaucoup portent sur des entités non MQTT ou sur des durées d'état légitimes | Candidat, non qualifié ; à instruire si le principe est élevé en doctrine |

### 5.11 Inventaire et classement des domaines consommateurs (lot 2)

**Méthode.** Relevé du 2026-12-03 sur le dépôt. Parc : 73 appareils au miroir versionné de Zigbee2MQTT ([`configuration.example.yaml`](../../../../zigbee2mqtt/configuration.example.yaml)). Écrivains : services appelés sur les entités commandables dans `10_scripts/` et `11_automations/`, plus les publications directes sur `zigbee2mqtt/*/set`. L'UI (`18_lovelace/`, `19_button_card_templates/`) relève de la classe « commande utilisateur directe ». Les appareils seulement observés (contacts, mouvements, capteurs météo, boutons en entrée) n'ont pas de commande à réévaluer : leurs effets au retour relèvent du §5.10.

#### 5.11.1 Actionneurs Zigbee commandés par le runtime

| Actionneur | Écrivains runtime | Classe | Au rétablissement de N2 |
|---|---|---|---|
| `switch.prise_bouclage` | `10260000000004` / `…0005` (AUTO), `script.bouclage_ecs_5_minutes` (cycle manuel, appelé aussi par la désinfection ECS), `…0002` (fin de cycle) | **Maintien conditionnel** (AUTO) ; impulsion bornée (cycle manuel) | **Réévalué** (contrat bouclage v2.4.0, RBC-1 à RBC-3) ; cycle manuel jamais rejoué |
| `switch.vmc_l1` / `switch.vmc_l2` | `10190000000001` (gestion, sur changement de décision, `systeme_stable`), scripts VMC, `10190000000003` (watchdog), `10190000000004` (synchronisation) | **Maintien conditionnel** ; N3 déjà observable (`binary_sensor.vmc_conformite_decision`, notification de non-conformité à 3 min) | Candidat (A12) ; aujourd'hui, réapplication seulement au prochain changement de décision ou au démarrage. **Exception du 2026-12-28 (§7.4)** : réapplication au retour des relais, et non de N2 |
| `switch.prise_jardin` | Activation matin et soir (`10070000000001`, `…0003`, sur cycles binaires), extinction (`…0004`, échéances, démarrage, rechargement), bouton cuisine, scripts | Maintien conditionnel (cycle actif) ; commande utilisateur (bouton) | Candidat de faible enjeu (A12) |
| `switch.prise_lampe_sejour` | Allumage sur mouvement (`10070000000014`), extinctions sur échéance et luminosité (`…0015`, `…0035`, démarrage, rechargement), scénario du soir | Réaction événementielle (allumage) ; maintien conditionnel (extinction échue) | Allumage : jamais rejoué. Extinction : candidat de faible enjeu (A12) |
| `switch.lumiere_entree`, `switch.lumiere_garage` | Allumage sur mouvement (`10070000000026`), extinction sur échéance (`…0027`, démarrage, rechargement), boutons, simulation de présence (`…0028`) | Réaction événementielle ; maintien conditionnel (extinction, simulation) | Idem |
| `switch.prise_sejour_baies_vitrees` (guirlande) | `10070000000018` / `…0019` (mouvement séjour) | Réaction événementielle | Jamais rejoué |
| `switch.prise_lampe_parents` | Simulation de présence | Maintien conditionnel (plage) | Candidat de faible enjeu (A12) |
| `switch.prise_lampe_chambre_enfants` | Bascule par bouton (`toggle_chambre_enfants`) | Commande utilisateur directe | Jamais rejouée |
| `switch.prise_sejour_placard` | `10080000000005` (extinction après cycle borné) | Impulsion bornée | Jamais rejouée |
| `switch.prise_chambre_enfants`, `switch.prise_salle_de_jeux` | Redémarrage des stations Netatmo (`10160000000007` et suivantes) | Impulsion (power-cycle) | Jamais rejouée ; rallumage réaffirmé dans l'impulsion (précision ci-dessous) |
| `switch.prise_palier` | Escalade power-cycle du pont iDiamant (`10120000000030`) | Impulsion (power-cycle) | Jamais rejouée ; rallumage réaffirmé dans l'impulsion (précision ci-dessous) |
| `switch.prise_box` | `script.redemarrage_box` | Impulsion (power-cycle) | Jamais rejouée |
| Sirène (`zigbee2mqtt/sirene/set`) | Scripts sirène (contrat alarme 70) | Impulsion (en l'état du contrat, §5.9.3) | Jamais rejouée ; classement relevant de l'alarme (D-ALM-2) |

Hors inventaire : `switch.deshumidificateur` est un SwitchBot, et non un appareil Zigbee (la prise Zigbee du déshumidificateur ne sert qu'à la mesure). Les prises sans écrivain runtime (réfrigérateur, onduleur, lave-vaisselle, buanderie, cage d'escalier, salle de bain enfants) n'ont aucun écrivain runtime.

**Précision du 2026-12-28, rendue par le propriétaire du dépôt.** Pour ces trois prises, l'ordre de rallumage est répété tant que la prise n'est pas vue à `on`, cinq fois au plus en 50 secondes ([`homekit_diagnostic.md`](../../../contrats/homekit_diagnostic.md) §9.1, v1.7). Cette répétition appartient à l'impulsion en cours. **R-Z2M-9 est inchangée** : au rétablissement de N2, l'impulsion n'est pas rejouée. Une prise restée éteinte après les cinq ordres le reste.

#### 5.11.2 Conclusion du classement

- **Seul le bouclage AUTO est réévalué dans C60** (RBC-1 à RBC-3). C'est le domaine des deux incidents, et le seul dont la perte est à la fois silencieuse et quotidienne.
- La **VMC** est le candidat le plus fondé : même mode de perte, enjeu réel, et une vérification N3 déjà en place. Son traitement, comme celui des candidats de faible enjeu (éclairage échu, jardin, simulation de présence), est soumis à l'arbitrage A12. Il ne fait pas partie du lot 3 par défaut, ce qui est conforme au §9 (contrôle N3 généralisé, décidé sur constat).
- Les impulsions, réactions événementielles et commandes utilisateur ne sont **jamais** rejouées (R-Z2M-9).

#### 5.11.3 Gardes de convenance : transactions MQTT en vol

Marqueur retenu : un **registre de corrélation non vide**. Le contrat boiler impose de l'écrire avant la publication et de le vider à toute fin de transaction ([`consommation_ack.md`](../../../contrats/boiler/consommation_ack.md) §3) ; les registres repartent vides au démarrage (`initial: ""`).

| Registre | Transaction |
|---|---|
| `input_text.boiler_req_heating_set_temperature` | Consigne de chauffage |
| `input_text.boiler_req_heating_set_curve_shift` | Décalage de courbe de chauffe |
| `input_text.boiler_req_heating_set_curve_slope` | Pente de courbe de chauffe |
| `input_text.boiler_req_dhw_set_setpoint` | Consigne ECS |
| `input_text.nas_admission_req_audit` | Audit NAS (C51) |
| `input_text.nas_admission_req_release_diff` | Release diff NAS (C51) |

- Le contrat de résilience cite la consigne de chauffage ou d'ECS (R-Z2M-7) ; les deux transactions NAS passent par le même broker et sont proposées dans la même classe (A13).
- **Risque connu, borné par construction** : un registre peut rester plein après une publication refusée (incident ECS déjà rencontré : publication refusée par le broker, registre jamais vidé). Le report de convenance étant borné à 5 minutes (R-Z2M-7), un registre figé ne bloque jamais la remédiation au-delà.
- Non retenus : `input_boolean.chauffage_retry_pending` et `input_boolean.ecs_retry_pending` (une relance programmée n'est pas une transaction en vol ; elle aboutira après le rétablissement) ; `input_boolean.chauffage_application_en_cours` et `input_boolean.ecs_pipeline_en_cours` (portée plus large que la transaction MQTT, attentes incluses) ; les transactions SwitchBot (hors MQTT).
- La déclaration des gardes au registre de résilience est faite au lot 3 (R-Z2M-7).

---

## 6. Lots

| Lot | Contenu | Prérequis |
|---|---|---|
| **0** | Correctif du slug d'add-on (§1.4) dans `10120000000010` et au registre de résilience | ✅ Fusionné (#891), déployé et relu sur le runtime le 2026-12-03 |
| **1** ✅ | **Livré** : contrat de résilience v3.6, §7.1, R-Z2M-1 à R-Z2M-10. Contenu : axe N2 de l'exception Zigbee2MQTT, règle C60-1 (N1/N2/N3), dérogation de cadence à R-AXE3-5, échelle, report borné, signal et état persistant, non-rejeu des impulsions, journal et barème de notifications | Arbitrages rendus ; A5bis et A8 |
| **2** ✅ | Inventaire et classement des domaines consommateurs (§5.11) ; amendement du contrat bouclage (v2.4.0 : RBC-1 à RBC-3) ; analyse des effets d'un redémarrage du broker et de Zigbee2MQTT sur les domaines (§5.5), alarme en priorité (§5.9) ; identification des gardes de convenance (§5.11.3) | Lot 1. **Livré** : analyse alarme (#893) ; inventaire, contrat bouclage et gardes de convenance (#895) |
| **2-A** | **Correctif du domaine ouvertures** désigné par le §5.9.2 : mise en conformité de `ouvrants_entree.yaml` avec [`ouvertures/alarme.md`](../../../contrats/ouvertures/alarme.md), lu avec l'invariant N1 de `global.md` §2.2 ; contrôle CI comportemental (`check_alarme_contracts.py`, N8). **Contrat inchangé** (A9). Porté par le domaine ouvertures, hors chaîne de remédiation, en PR indépendante | ✅ Fusionné (#894), **déployé et relu sur le runtime par l'opérateur le 2026-12-03** |
| **3a** | **Observation seule** : sonde, état N2 enregistré, journal N2, moyen d'essai (R-Z2M-11), carte de diagnostic ; contrat de résilience v3.8 ; limite de RBC-3 documentée (bouclage v2.4.1) ; règle CI R21. **Aucun redémarrage, aucun consommateur de N2** | Lots 1, 2 et 2-A ✅ ; identifiants `10120000000033` et `10120000000034` attribués par l'opérateur le 2026-12-03. **En cours** : fusionné (#897) et déployé le 2026-12-03 ; correctif des variables d'entité fusionné (#898) et déployé le même jour ; P1 constaté (§5.2) ; P2 à P7 à constater |
| **3b** | Remédiation : extension de `10120000000010` (axe N2, discrimination, E1, E2, blocage), gardes de sécurité et de convenance (§5.11.3) déclarées au registre, reprise à la levée, suspension de la sonde pendant un redémarrage, événement de clôture, récidive, notifications ; règles CI | 3a déployé et **critères de passage du §8.3 satisfaits** |
| **3c** | Bouclage : RBC-1 à RBC-3 (contrat bouclage v2.4.1) ; contrôle CI du classement du §5.11 | 3b déployé et validé |
| **4** | Scénarios du §8.1 restants, clôture (§8.2) | Lots 3a, 3b, 3c |

**Hors ordre — correctif N1 (décision du 2026-12-28, §7.7).** Il porte sur la seule automatisation `10120000000010`, axe N1 : détection à l'état, bail avant la relance, reprise après démarrage et rechargement, épisode clos par un retour tenu 2 min et par lui seul, blocage et retour notifiés (R-Z2M-12). Il n'ajoute aucun consommateur de N2, aucun redémarrage de Mosquitto et aucune garde.

**Conséquences pour le lot 3b** : il part de cette version de l'automatisation (contrat v3.12). L'inhibition pendant une panne secteur (invariant 8, R-Z2M-7) et la reprise à sa levée (R-Z2M-8) **y restent à faire**, comme le journal et le barème de notifications sur N1 (R-Z2M-10). Ses prérequis ne changent pas.

---

## 7. Arbitrages

### 7.1 Rendus par l'opérateur le 2026-12-03

| # | Décision |
|---|---|
| A1 | Échelle Mosquitto puis Zigbee2MQTT, **sans assimiler l'efficacité du redémarrage de Mosquitto à une identification de la cause racine** (§5.1) |
| A2 | Sonde toutes les **60 s**, délai de réponse de 10 s, incident qualifié après **2 échecs consécutifs**, sous réserve d'absence d'inconvénient technique. Analysée au §5.2 : aucun inconvénient ; dérogation à R-AXE3-5 à écrire |
| A3 | Report de l'échelon Mosquitto validé dans son principe, **impérativement borné** (§5.4) ; analyse des conséquences sur les domaines dépendants de MQTT exigée (§5.5) |
| A4 | **Tout est journalisé** ; les notifications téléphoniques restent proportionnées (§5.7) |
| A5 | Événement HA dédié validé ; la convergence **ne doit pas reposer exclusivement** sur cet événement ; étude d'un état persistant complémentaire demandée (§5.6) |
| A6 | Réévaluation du bouclage validée, **dans les deux sens**, en réutilisant les mécanismes décisionnels existants sans dupliquer les règles métier (§5.6) |
| A7 | Validation sur incident réel et essai contrôlé, **complétée** par les scénarios d'échec de remédiation, de récidive, d'inhibition, de réception multiple du signal et de rétablissement partiel (§8) |
| — | Distinction rigoureuse entre disponibilité déclarée, communication effective et commandabilité (§3) ; réutilisation maximale de l'existant, sans complexité superflue (§5.1) |

### 7.2 Rendus par l'opérateur le 2026-12-03 (second tour)

| # | Décision |
|---|---|
| A5bis | **Validé** : état persistant exploitable par les domaines, l'événement restant une trace d'épisode. Deux réserves intégrées : une valeur restaurée ne prouve pas la fraîcheur (§5.2, R-Z2M-3) ; la persistance ne garantit pas la consommation de la transition, notamment lors d'un `automation.reload` (§5.6, R-Z2M-4, R-Z2M-9) |
| A8 | **Validé** : la vérification de convergence relève du domaine bouclage, compare l'état constaté à la décision métier courante au moment de la vérification, sans nouvelle tentative automatique dans le périmètre de C60 (§5.6) |
| A3 (nuance) | Distinction entre **gardes de sécurité**, opposables, et **gardes de convenance**, dépassables après temporisation ; le délai de 5 min n'est pas une dérogation générale (§5.4, R-Z2M-7) |
| — | L'analyse des conséquences sur l'alarme est un **préalable impératif** à l'activation du runtime (§5.5) |
| — | Recouvrement avec C56 à vérifier explicitement (§5.8) |

### 7.3 Rendus par l'opérateur le 2026-12-03 (troisième tour, issus de l'analyse alarme §5.9)

| # | Décision |
|---|---|
| A9 | **Validé** : lot 2-A en PR indépendante, **préalable impératif** à l'activation du lot 3. S'agissant de la violation d'un contrat existant, **mise en conformité du runtime et renforcement de la CI** ; le contrat n'est amendé qu'en cas d'insuffisance normative avérée ; aucune ne l'est (§5.9.2) |
| A10 | **Validé** : l'armement de l'alarme ne constitue pas, **à lui seul**, une garde bloquante de la remédiation. Constat consigné : indisponibilité silencieuse de la capacité d'actionnement de la sirène ; distinction examinée entre non-rejeu d'une commande passée et actionnement sur une condition d'alarme encore active au rétablissement (§5.9.3, D-ALM-1, D-ALM-2) |
| A11 | **Validé** : hors périmètre C60 ; anomalie métier du faux épisode pluvieux **consignée formellement**, indépendamment du défaut matériel du détecteur (§5.9.4, D-PLU-1) |
| — | Instruction du principe « le retour de disponibilité d'une observation n'est pas une nouvelle observation du monde physique », de portée possiblement transverse, **sans dériver du périmètre de C60** : dettes connexes identifiées et consignées, non résolues ici (§5.10) |


### 7.4 Rendus par l'opérateur le 2026-12-03 (quatrième tour, issus du reste du lot 2)

| # | Décision |
|---|---|
| A12 | **Validé** : la réévaluation au rétablissement de N2 se limite, dans C60, au bouclage ; la VMC est le premier candidat, à décider sur constat après S8 |
| A13 | **Validé** : les transactions NAS (`nas_admission_req_audit`, `…_release_diff`) sont des gardes de convenance, au même titre que les consignes chauffage et ECS |
| A14 | **Validé** : un état imposé par l'UI peut être réaligné au rétablissement de N2, exception bornée et énumérée au contrat bouclage |
| A15 | **Validé** : borne de 2 minutes du rattrapage sur `automation_reloaded`, acceptée comme **compromis borné entre convergence et souveraineté de l'UI**, et non comme garantie exhaustive de rattrapage |
| — | Resynchronisation au démarrage : raisonnement technique recevable, mais **aucune contradiction ne doit subsister** entre le contrat de résilience et le contrat bouclage. Rendu : R-Z2M-9 amendé (contrat de résilience v3.7) |
| — | RBC-3 : une conformité constatée ne démontre pas la commandabilité si l'actionneur était déjà dans le bon état. Rendu : formulation corrigée au contrat bouclage et à R-Z2M-9 |
| — | Protection du cycle manuel : couvrir la concurrence entre sa mise en route et la réévaluation AUTO, sans modifier les comportements nominaux. Rendu : garde évaluée au moment de la commande, sur le timer et le flag ; analyse des entrelacements au contrat bouclage ; dette préexistante D-BCL-1 consignée (§5.10) |

**Exception à A12, rendue par le propriétaire du dépôt le 2026-12-28**

| # | Décision |
|---|---|
| — | **Accepté**, par exception explicite à A12 et **limité à la VMC** : sa décision courante est réappliquée au retour de ses relais, dans la minute et en respectant la durée minimale, **sans attendre S8**. Aucune alerte nouvelle : Arsenal reste un système silencieux, et la VMC ne justifie pas d'y déroger. Un ordre envoyé au retour et perdu à son tour n'est pas répété ; la notification de non-conformité existante reste alors affichée |

Traduction : contrat [`vmc.md`](../../../contrats/vmc.md) v2.10, §8.4 et §13.10. Le signal est le retour de **disponibilité** des relais, pas le rétablissement de N2 : aucun consommateur de N2 n'est ajouté. Une perte silencieuse comme celle des deux incidents, relais toujours disponibles, n'est donc **pas** rattrapée ; la non-conformité la signale, comme avant. A12 reste entier pour les autres domaines et pour une réévaluation de la VMC sur N2.

**Preuve terrain** (doctrine de solvabilité, §3) : réserve **opportuniste, non bloquante**. À la prochaine absence naturelle des relais où la décision change, `binary_sensor.vmc_conformite_decision` revient à `on` dans la minute qui suit leur retour, ou au terme de la durée minimale pour une descente. Ce délai n'était relisible nulle part (L2 absent) : l'entité est historisée jusqu'au **2027-06-30**, avec retrait à cette date ou dès la preuve acquise (`recorder.yaml`). Aucune absence n'est provoquée.

### 7.5 Rendus par l'opérateur le 2026-12-03 (cinquième tour, préparation du lot 3)

| # | Décision |
|---|---|
| A16 | **Validé** : découpage du lot 3 en 3a (observation), 3b (remédiation) et 3c (bouclage), avec **déploiement et validation intermédiaire de chaque sous-lot**, sans anticipation du runtime de 3b et 3c dans 3a |
| A17 | Passage de 3a à 3b sur **critères probatoires** (fiabilité constatée de la sonde, essais contrôlés nominaux et dégradés), et non sur une durée impérative ; une semaine d'observation reste la cible (§8.3) |
| A18 | **Validé** : moyen d'essai non persistant, inscrit au contrat de résilience v3.8, avec **expiration automatique**, **qualification explicite** des incidents simulés dans les journaux et **maintien intégral** des gardes de sécurité et des bornes de remédiation ; **l'oubli de l'essai ne doit pas pouvoir provoquer des redémarrages successifs** (R-Z2M-11) |
| A19 | **Validé** : enregistrement de l'état N2 au recorder, **sans enregistrement de chaque sonde réussie** ; informations historiques et informations techniques volatiles séparées (R-Z2M-3 bis) |
| A20 | RBC-3 : identifier le comportement en cas de rechargement des automatisations pendant l'attente de 60 s ; la limite éventuelle doit être connue et documentée. Rendu : *limite connue* au contrat bouclage v2.4.1 |
| — | Les identifiants d'automatisation proposés sont **soumis à l'opérateur avant leur attribution effective** (doctrine [`id_automatisations.md`](../../../architecture/03_doctrines/id_automatisations.md)) |

### 7.6 Rendus par l'opérateur le 2026-12-03 (sixième tour, lot 3a)

| # | Décision |
|---|---|
| A21 | **Identifiants attribués** : `10120000000033` (sonde N2) et `10120000000034` (journal N2) |
| A22 | **Validé** : un échec isolé ne change pas l'état N2 (R-Z2M-3, v3.8) |
| A23 | **Validé** : limite connue de RBC-3 au rechargement des automatisations (contrat bouclage v2.4.1) |
| A24 | Moyen d'essai : sa sûreté ne doit pas reposer exclusivement sur l'articulation des temporisations ; une panne réelle peut survenir pendant un essai, et **la fin de la simulation doit être distinguée de la fin de l'incident**, sans complexifier le dispositif. Rendu : qualification par l'écho de la transaction non corrélée, requalification journalisée, R-Z2M-11.7 et 11.8 ; contrôles R21-b et R21-f |

### 7.7 Rendu par le propriétaire du dépôt le 2026-12-28 (correctif N1)

| # | Décision |
|---|---|
| — | **Accepté** : corriger maintenant l'axe N1 de `10120000000010`, **par exception explicite à l'ordre des lots**. Un pont hors ligne est relancé, puis signalé au bout de cinq échecs ; un message clôt chaque épisode qui a demandé au moins une relance. Seul un retour **tenu 2 min** clôt l'épisode : un retour bref ne remet pas le compteur à zéro. L'exception est limitée à N1. Elle n'avance ni N2, ni l'échelle, ni les gardes : le lot 3b attend toujours P2 à P7 (§8.3). Le conflit de fusion avec le lot 3b est accepté |

---

## 8. Validation et critères de clôture

### 8.1 Scénarios d'essai

L'échec de sonde est provoqué par le moyen d'essai du contrat de résilience, **R-Z2M-11** (v3.8). Prévu « à définir au lot 1 », il n'a été écrit qu'en v3.8, au lot 3a. C'est une transaction volontairement non corrélée, publiée sous un indicateur d'essai non persistant qui expire à 8 min, ne se réarme jamais seul et ne lève aucune garde. Les échelons de remédiation provoqués sont, eux, **réels** : les essais se font donc sous supervision de l'opérateur, après le déploiement du lot 2-A qui lève la conclusion défavorable de l'analyse alarme (§5.9), et alarme désarmée ou en mode test.

| # | Scénario | Résultat attendu |
|---|---|---|
| S1 | Nominal : échec provoqué, E1 rétablit | Qualification ≤ 2 min 10 s ; E1 ; retour N2 ; événement ; réévaluation du bouclage dans le sens de `bouclage_autorise` ; synthèse téléphonique |
| S2 | Échec de remédiation : E1 sans effet | Passage à E2, puis blocage au plafond ; notifications de blocage ; journal complet |
| S3 | Récidive : nouvel échec après un retour constaté | Budget neuf ; pas plus d'un redémarrage de Mosquitto par heure ; notification de récidive au 2ᵉ épisode sur 24 h |
| S4 | Inhibition : panne secteur, `systeme_stable = off`, transaction en vol | Aucune tentative sous inhibition, tentative à la levée ; report borné à 5 min puis E1 forcé et journalisé |
| S5 | Réception multiple et rechargement : transition N2, `systeme_stable`, `automation_reloaded` (y compris un rechargement des automatisations au moment exact du retour) pour une même situation | Une seule commande effective (idempotence) ; chaque réveil journalisé |
| S6 | Rétablissement partiel : N2 revenu, prise du bouclage injoignable | Pas de faux succès N3 ; non-convergence journalisée et notifiée ; aucune boucle de commande |
| S7 | Convergence dans les deux sens | Signal avec `bouclage_autorise == on` et prise `off` → prise `on` ; signal avec `bouclage_autorise == off` et prise `on` → prise `off` |
| S8 | Incident réel | Détecté, remédié et clos sans intervention humaine ; bouclage convergé |

### 8.2 Critères de clôture

1. Lot 0 déployé : le slug ciblé est celui de l'add-on réellement installé, vérifié sur le runtime.
2. Contrats amendés et contrôlés en CI (lot 1, lot 2), analyse des effets des redémarrages sur les domaines conclue.
3. S1 à S7 exécutés et conformes.
4. S8 constaté. **Réserve différée** au sens de [`solvabilite_probatoire.md`](../../../architecture/03_doctrines/solvabilite_probatoire.md) si aucun incident ne survient dans la fenêtre de validation ; S1 en tient lieu à titre provisoire.
5. Preuves de S1 à S8 archivées dans `arsenal-runtime/analyses/`.

### 8.3 Critères de passage de 3a à 3b (arbitrage A17)

Le passage à 3b se décide sur preuves, non sur une durée. Une semaine d'observation reste la cible. Chaque critère est constaté sur le runtime, avec un niveau de preuve qualifié au sens de [`solvabilite_probatoire.md`](../../../architecture/03_doctrines/solvabilite_probatoire.md). Les preuves sont archivées dans `arsenal-runtime/analyses/`.

| # | Critère | Preuve attendue |
|---|---|---|
| P1 | Déploiement relu : après le rechargement des modèles, l'état N2 passe de `indeterminee` à `verifiee` en 70 s au plus ; la dernière réponse corrélée est datée ; la carte affiche N1, N2, la dernière réponse et l'essai | Relecture des états sur le runtime (L1) |
| P2 | **Fiabilité de la sonde** sur la fenêtre d'observation : aucune qualification `perdue` inexpliquée. Chaque échec, isolé ou non, est rapproché d'une cause identifiée (essai, redémarrage du broker ou de Zigbee2MQTT, maintenance, incident réel). Le nombre d'échecs isolés inexpliqués est relevé et soumis à l'opérateur | Historique de l'état N2 et de `echecs_consecutifs` ; lignes de journal du premier échec (L2, recorder) |
| P3 | **Essai nominal** : l'essai démarré, N2 passe à `perdue` en 2 min 10 s au plus, avec `essai=oui` sur chaque ligne et sur l'état ; l'essai arrêté, N2 revient à `verifiee` à la sonde suivante | Journal et historique de N2 |
| P4 | **Essai dégradé, expiration** : un essai laissé actif prend fin seul à 8 min, fin journalisée comme expiration ; N2 revient à `verifiee` ; aucun réarmement | Journal et historique |
| P5 | **Essai dégradé, non-persistance** : un rechargement des modèles pendant un essai le désarme et force N2 à `indeterminee`, puis `verifiee`. Un démarrage refusé (essai déjà actif, N2 non vérifiée) est journalisé | Journal et historique |
| P6 | **Sonde réussie sans écriture** : sur 24 h sans incident, l'état N2 n'a aucune ligne d'historique hors transitions et échecs ; les entités volatiles sont absentes de la base | Requête sur l'historique (L1) |
| P7 | Journal enregistré : au moins une ligne `logbook.log` du journal N2 relue en base | Constat en base (L2 démontré, §13.3 du contrat de résilience) |

**Note pour P2 (2026-12-28).** Un redémarrage de Zigbee2MQTT provoqué par la chaîne N1 (`10120000000010`, §7.7) est une **cause identifiée** d'échec de sonde, au titre du « redémarrage de Zigbee2MQTT » déjà prévu par le critère. Depuis la v3.12, il peut survenir dans des cas jusque-là sans relance, par exemple un pont déjà hors ligne au démarrage. Il se reconnaît à la notification de la chaîne et au compteur `input_number.zigbee_reload_tentatives`. Le critère est inchangé.

Une panne réelle pendant un essai n'est pas provoquée : sa qualification est contrôlée en CI (R21-f rejoue la sonde avec et sans écho, R21-b la requalification de l'état N2), et constatée sur le runtime si elle survient. Un incident réel survenu pendant la fenêtre, détecté et journalisé, vaut preuve supplémentaire de P2. Son absence n'est pas une réserve, car S8 reste le critère de clôture (§8.2). Un redémarrage de Home Assistant pendant un essai n'est pas exigé : la non-persistance au démarrage repose sur le même forçage que P5, contrôlé en CI (R21-d).

---

## 9. Hors périmètre

- **Migration du pilote d'adaptateur `ezsp` → `ember`** (reflash EmberZNet ≥ 7.4 du Sonoff Dongle Plus V2, `adapter: ember`, miroir [`zigbee2mqtt/configuration.example.yaml`](../../../../zigbee2mqtt/configuration.example.yaml)). Dette réelle, sans lien établi avec les deux incidents (§2) ; elle se mène indépendamment.
- **Recherche de la cause racine côté broker.** L'horodatage de la dernière réponse corrélée (§5.2) la rendra instructible au prochain incident.
- **Contrôle N3 généralisé** à tous les domaines : décidé sur constat, après le bouclage.
- **Remplacement de la prise Nous du bouclage.** Sa mesure de puissance reste à 0 W alors qu'elle est allumée, et son compteur d'énergie est figé. C'est un défaut de mesure, distinct de la commandabilité ; l'incident 1 a aussi touché une prise Sonoff.
- **ACL du broker** : [C52](../../REGISTRE_CHANTIERS.md).
