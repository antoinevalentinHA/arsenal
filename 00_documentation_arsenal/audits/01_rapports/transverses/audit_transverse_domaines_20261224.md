# Audit transverse des domaines Arsenal — 2026-12-24

> **NAVIGATION — NON NORMATIF, NON DÉCISIONNEL.** Rapport d'audit. N'amende aucun contrat, n'ouvre aucun chantier, ne décide rien. Les corrections citées vivent dans des PR séparées, soumises à relecture.
> Index audits : [`../../index.md`](../../index.md) · Registre : [`../../REGISTRE_CHANTIERS.md`](../../REGISTRE_CHANTIERS.md)

| Champ | Valeur |
|---|---|
| **Nature** | Audit **statique** du dépôt, complété par des bancs d'essai simulés. **Aucun accès à l'instance réelle** : aucun incident terrain n'est affirmé. |
| **Base** | `origin/main` = `f91dc3c` |
| **Méthode** | Lecture contrat ↔ runtime par domaine ; tentative de réfutation de chaque constat ; YAML réel chargé dans un cœur Home Assistant simulé pour les mécanismes d'ordonnancement ; mutations du runtime pour mesurer la CI. |
| **Rattachement** | Aucun chantier ouvert ni modifié. Les constats touchant un chantier existant le nomment (§4). |

**Classes.** **A** : anomalie avérée (écart démontré entre contrat et runtime). **R** : risque, dépendant d'une condition non vérifiable ici. **I** : simple amélioration.

---

## 1. Synthèse

1. **L'architecture tient.** Autorité de domaine, écrivains uniques, verrous et chemins nominaux sont conformes dans tous les domaines lus. Aucune clé, aucune entité et aucun `unique_id` dupliqués, aucun gabarit invalide, aucun script inexistant appelé.
2. **Les défauts se concentrent sur les chemins de reprise** : retry, front manqué, redémarrage, équipement muet. Le nominal est soigné ; la reprise a souvent été validée par lecture, rarement par exécution.
3. **La CI prouve surtout la structure.** Elle détecte mal un comportement inversé (§5). C'est la première cause de survie des défauts du point 2.

---

## 2. Verdict par domaine

| Domaine | Verdict |
|---|---|
| ECS | Cycle, bouclage, chaudière conformes. Désinfection de retour soldée sans preuve de température (corrigé). |
| Chauffage | Décision, courbe, calibration, pré-confort conformes. Retry inopérant pont muet (corrigé) ; blocage possible après deux changements de consigne (§4, ARB-1). |
| Aération / ouvertures | Machine M0–M6 conforme en nominal. Trois états de blocage sans sortie automatique (ARB-2). |
| Climatisation | Aucun défaut décisionnel dans le périmètre lu. |
| Déshumidificateur | Autorité saine. Retry jamais effectif (corrigé). |
| VMC | Décision et exécution conformes. Alerte de non-conformité défaillante (corrigé). |
| Alarme / présence | Décision centrale conforme sur ses 64 combinaisons d'entrées. Remise à zéro de la présence enfants à 05:00 : sécurité volontaire, conforme (§3). |
| Météo / palmarès | Humidité jardin et fraîcheur des palmarès (corrigés). Tendance et pluie conformes. |
| Volets pluie | Fermeture du séjour manquée après un rechargement des templates (corrigé). |
| Arrosage | Vanne ouverte bien couverte. Arsenal et secours bloqués ensemble (corrigé). |
| Éclairage | Séjour, entrée conformes. Décalage du soir ignoré au jardin (corrigé). |
| Aspirateur, voiture, électroménager, vacances, réveils | Conformes, hors écarts documentaires. |
| Résilience, UPS, batteries, Bluetti | Panne secteur, Ping, paramètres invalides conformes. Quatre diagnostics trop optimistes (corrigés). |
| Santé, imprimerie | Conformes, sauf deux arbitrages (ARB-6, ARB-7). |

---

## 3. Corrections proposées (PR ouvertes, non fusionnées)

Chacune s'appuie sur une clause contractuelle existante, citée dans la PR.

| PR | Constat (classe A) | Gravité | Preuve |
|---|---|---|---|
| [#905](https://github.com/antoinevalentinHA/arsenal/pull/905) | ECS : helpers de sauvegarde absents du dépôt, exclus par `.gitignore` ; s'ils manquent aussi sur l'hôte, « Restaurer » efface le planning | haute | lecture |
| [#906](https://github.com/antoinevalentinHA/arsenal/pull/906) | ECS : désinfection de retour soldée sans atteinte de la cible (C46) | haute | rendu, mutations |
| [#922](https://github.com/antoinevalentinHA/arsenal/pull/922) | Volets : séjour non fermé sous pluie forte après `template.reload` | haute | banc |
| [#924](https://github.com/antoinevalentinHA/arsenal/pull/924) | ECS : cycle vaisselle refusé après le Nouvel An | moyenne, **échéance 1er janvier** | rendu |
| [#915](https://github.com/antoinevalentinHA/arsenal/pull/915) | Chauffage : retry non armé quand le pont est muet | moyenne | rendu |
| [#916](https://github.com/antoinevalentinHA/arsenal/pull/916) | Arrosage : secours neutralisé alors qu'Arsenal s'abstient | moyenne | lecture |
| [#920](https://github.com/antoinevalentinHA/arsenal/pull/920) | Déshumidificateur : retry jamais émis | moyenne | banc |
| [#921](https://github.com/antoinevalentinHA/arsenal/pull/921) | VMC : descente échouée muette, fausse alerte sur état indéterminé | moyenne | banc |
| [#917](https://github.com/antoinevalentinHA/arsenal/pull/917) | Jardin : aucun allumage le soir si le décalage dépasse 5 min | moyenne | rendu |
| [#910](https://github.com/antoinevalentinHA/arsenal/pull/910) | Bluetti : passage `critical` → `offline` non notifié | moyenne | rendu |
| [#912](https://github.com/antoinevalentinHA/arsenal/pull/912) | Résilience : retour constaté sur l'âge seul (6 chaînes) | moyenne | rendu |
| [#907](https://github.com/antoinevalentinHA/arsenal/pull/907) | Humidité relative jardin non convergente | moyenne | rendu |
| [#908](https://github.com/antoinevalentinHA/arsenal/pull/908) | Fraîcheur des palmarès | moyenne | rendu |
| [#911](https://github.com/antoinevalentinHA/arsenal/pull/911) | Passerelle BLE absente ou batterie décimale masquée | basse à moyenne | rendu |
| [#918](https://github.com/antoinevalentinHA/arsenal/pull/918) | Deux capteurs d'affichage morts | basse | rendu |
| [#923](https://github.com/antoinevalentinHA/arsenal/pull/923) | Cause affichée du mode DRY | basse | lecture |
| [#919](https://github.com/antoinevalentinHA/arsenal/pull/919) | Contrat aspirateur en retard sur C53 | basse | lecture |
| [#926](https://github.com/antoinevalentinHA/arsenal/pull/926) | CI : code commenté accepté comme présent | CI | mutations |
| [#913](https://github.com/antoinevalentinHA/arsenal/pull/913) | CI : arrêt UPS testé en comportement | CI | mutations |
| [#914](https://github.com/antoinevalentinHA/arsenal/pull/914) | CI : deux contrôles alarme inopérants, canon testé, tests non déclenchés | CI | mutations |

**Constat retiré le 2026-12-25 : #909, fermée sans fusion.** Le rapport classait en anomalie la remise à zéro de la présence enfants à 05:00 pendant un babysitting. Le propriétaire a confirmé que c'est une **sécurité volontaire** : elle évite qu'un babysitting oublié empêche l'armement automatique de l'alarme au-delà d'une nuit. L'en-tête de l'automation `10090000000002` le revendiquait déjà ; le contrat `babysitting.md` le précise depuis sa v1.1.0. Effet de bord déduit du code, non observé : pendant une garde prolongée après 05:00, désactivation automatique coupée et parents absents, l'alarme en mode Automatique peut s'armer.

---

## 4. Arbitrages nécessaires

### 4.1 À traiter en premier

| ID local | Constat | Preuve | Options |
|---|---|---|---|
| **ARB-1** | **A, haute. Chauffage : deux changements rapprochés de la consigne active peuvent figer la décision.** Le second est ignoré (`mode: single`) pendant que le premier attend l'ACK. La consigne chaudière ne correspond plus à aucun réglage, `sensor.programme_chauffage` vaut `Inconnu`, et la garde « programme inconnu » arrête toute décision automatique (absence, fenêtre, poêle, vacances) jusqu'à une nouvelle édition, un passage en manuel ou un redémarrage. | `11_automations/chauffage/modification_consigne.yaml` ; `12_template_sensors/chauffage/programme.yaml` ; `10_scripts/chauffage/decision_centrale.yaml` (garde « programme inconnu ») | (a) `mode: queued`, petite correction ; (b) sortie de l'état `Inconnu` au retour de commandabilité, qui touche la garde. **Recommandation : (a) d'abord, (b) ensuite.** |
| **ARB-2** | **A, moyenne. Aération : un blocage du chauffage peut rester actif sans fin**, dans trois cas. (1) Ouverture en grâce chevauchant la fin du blocage, si la grâce dépasse 30 s. (2) Front de refermeture M6 manqué. (3) Interrupteur maître coupé pendant un blocage. Reproduit au banc : toujours bloqué après 6 h (cas 1 et 2). | `auto_reset_incoherence.yaml` ; `blocage_chauffage/pipeline.yaml` (M6 sur le seul `fermeture_stable`) ; `aeration_blocage_chauffage/README.md` « aucun blocage ne doit survivre sans mécanisme temporel » | Réconciliation sur état, comme C19 l'a fait pour M2. **Recommandation : prolongement unique de C19 pour les trois cas.** |
| **ARB-3** | **R, potentiellement haute. Hôte du serveur NUT.** S'il est hébergé par le NAS, arrêté en premier, les capteurs UPS deviennent indisponibles et Home Assistant ne s'arrête jamais proprement. | non déterminable depuis le dépôt | Vérifier l'hôte ; selon la réponse, amender `ups_arret_ha.md`. |
| **ARB-4** | **A, gouvernance. Échéance C44 dépassée.** Le microscope C20 `binary_sensor.clim_extinction_absence_prolongee_autorisee` devait être réexaminé au 2026-11-16. Le contrôle anti-inertie prévu par C44 n'est pas livré. Prochaines échéances : 2027-02-07 (C22), 2027-04-30 (C5). | `recorder.yaml` ; `c44_gouvernance_sortie_microscopes.md` | Prolonger avec date, ou retirer. |
| **ARB-5** | **A, moyenne à haute. Cumulus Petite Maison : l'échec du mode absence n'est jamais signalé.** Le script compare `away_mode` à `true`, valeur que Home Assistant n'expose pas (`on` / `off`) ; à l'expiration, `continue_on_timeout: false` arrête le script avant la notification. | `10_scripts/cumulus/absence.yaml` | Le critère de succès est à redéfinir : l'intégration semble aussi changer le mode de fonctionnement en absence. **Relever d'abord les attributs réels en absence.** |

### 4.2 Ensuite

| ID local | Constat | Classe |
|---|---|---|
| ARB-6 | NAS imprimerie : `unknown` testé avant `critical`, une panne peut être masquée ; `synthese_sante.md` §7.1 et §9 se contredisent | A moyenne |
| ARB-7 | Cardio : une nuit invalide interrompt la confirmation d'une anomalie | A moyenne |
| ARB-8 | Campagne de remédiation Internet non reprise après une panne secteur ou un arrêt de Home Assistant | A moyenne |
| ARB-9 | Push « Coupure secteur » retardé par l'attente d'un cycle ECS bloquant | A moyenne |
| ARB-10 | ECS : auto-correction désactivée ⇒ `ecs_fin_cycle_signal` jamais acquitté | A moyenne |
| ARB-11 | ECS, à verser à **C59** : même défaut de retry que #915 dans `11_automations/ecs/retry_transactionnel/armement.yaml` | A moyenne |
| ARB-12 | Déshumidificateur : clause de réarmement physique absente du runtime, et incompatible à la lettre avec la recommandation sur humidité haute | A moyenne |
| ARB-13 | Prise du placard (yaourtière) : coupure à 3 h perdue au redémarrage, sans contrat | R moyenne |
| ARB-14 | Chauffage manuel : une commande non partie n'est pas rejouée (à grouper avec ARB-1) | R moyenne |
| ARB-15 | Restauration du planning ECS : tout est éteint avant de vérifier la sauvegarde | R |
| ARB-16 | VMC : fenêtre des salles de bain réglable à l'écran, sans effet réel (`vmc.md` §10.4) | A basse |
| ARB-17 | Jardin : rallumage possible en pleine nuit après un cycle déjà accompli | A basse à moyenne |
| ARB-18 | Aération : prolongation M3 calculée sur `remaining`, figé au départ du timer ; le contrat prescrit ce calcul | A basse |
| ARB-19 | Arrosage : ouverture tardive de la vanne après un démarrage non confirmé | R basse à moyenne |
| ARB-20 | Fraîcheur du BSSID (C58) et notification de désarmement en `mode: restart` : traitement à choisir | A basse |
| ARB-21 | SOC Bluetti dans le groupe des batteries à piles | A basse |

---

## 5. Ce que prouve la CI

**Mesure.** Deux campagnes de mutation du runtime, sur des copies.

- **Ciblée**, mutations graves choisies à la main : aération / ouvertures / volets, 25 survivantes sur 26 ; climatisation / VMC / déshumidificateur, 19 sur 20 ; chauffage, 18 sur 20 ; ECS, 13 sur 15.
- **Automatique**, 1 376 mutations fines (alarme, ECS, VMC, arrosage) : 1 259 survivent, soit 91 %. Taux **brut** : il inclut des mutations bénignes, comme un texte de notification. Ce n'est pas un taux de défauts.

**Prouvé** : présence des fichiers et des entités, unicité des écrivains, listes fermées d'appelants, synchronisation de quelques miroirs, cohérence documentaire.

**Non prouvé** : l'effet. Exemples acceptés par la CI : chauffage en confort fenêtre ouverte ; les deux relais de la VMC activés ensemble ; retour de consigne ECS à 60 °C au lieu de 10 °C ; arrêt de sûreté de l'arrosage supprimé.

**Causes récurrentes.**
1. Recherche de texte dans le fichier brut : un fichier entièrement commenté pouvait passer pour présent. #926 le corrige pour 16 des 31 fichiers repérés ; les 15 autres ne sont contrôlés que par leur existence, dont les huit automations de retry chauffage et ECS.
2. Noms de services inexacts : le contrôle ne peut jamais échouer (alarme, #914).
3. Tests non déclenchés : filtres `paths:` incomplets (#914), `tools/arrosage/` lancé par aucun workflow.
4. Aucun contrôle ne détecte une référence à un helper interne non défini ; #905 en est la conséquence.

**Autres constats.**
- `check_aeration_m0_recover_contracts.py` T5 affiche « Trace logbook M0 présente » sur la foi de l'en-tête : le runtime n'écrit plus cette trace depuis la v11.1, le contrat la demande encore. À arbitrer : amender le contrat ou rétablir la trace.
- Les quatre tests de `tools/arrosage/` passent ; il suffit de les brancher sur un workflow (C14).
- Les trois étages `arsenal_ci` ont zéro violation : le préalable de C14 au mode bloquant `ARSENAL_CI_ENFORCE` est rempli. **Arbitrage.**
- Aucun cas relevé aujourd'hui : clé YAML dupliquée, gabarit invalide, script inexistant ou appelé sans champ requis (311 appels).

---

## 6. Plan d'action hiérarchisé

1. **Relire et déployer** les PR de gravité haute : #905, #906 et #922. Déployer #924 avant le 1er janvier.
2. **Vérifier sur l'instance** : hôte NUT (ARB-3), attributs du chauffe-eau en absence (ARB-5), valeur de `input_number.delai_allumage_jardin_soir` (#917), attribut `nb_passerelles_total` = 4 (#911).
3. **Arbitrer** ARB-1 et ARB-2 : seuls constats restants pouvant figer un équipement.
4. **Régulariser** ARB-4.
5. **Fusionner** les autres PR, indépendantes entre elles (fusion d'essai locale des PR #905 à #923 sans conflit, CI locale verte).
6. **CI** : un test comportemental par machine critique plutôt que de nouveaux contrôles textuels. Ordre proposé : raison → mode du chauffage, M4 / M5 / M6 de l'aération, câblage décision → relais de la VMC. Y joindre les relais VMC exclusifs, les retours de consigne ECS et l'arrêt de l'arrosage. Ajouter un contrôle des références à des helpers non définis (C14, à arbitrer).
7. **Arbitrer** le §4.2 au fil de l'eau.

**Petites corrections légitimes, non faites** : `vaisselle_bouclage.yaml` annonce un cycle lancé même s'il est refusé ; `ecs_cycle_boost_si_necessaire.md` indique `+ 1` à deux endroits contre `+ 5` au runtime ; entrée morte dans `logbook.yaml` ; `15_capteurs/06_capteurs_auto_ajustement_calibration.md` contredit le contrat 75 sur la validation humaine ; `infrastructure_puissance.md` décrit un seuil d'arrêt UPS différent du contrat ; `20_triggers_decisionnels.md` cite des déclencheurs remplacés.

---

## 7. Périmètre restant à auditer

- **Instance réelle** : valeurs des réglages, historique, traces, registre des entités. Aucun constat de ce rapport n'y a été confronté.
- **Interface Lovelace** : survolée (références mortes seulement), pas auditée.
- **Climatisation** : contrats 01, 02, 05, 10, 11, 13 et 14 non lus ; 12 et 15 partiellement ; gabarits de ventilation.
- **Chauffage** : diagnostics thermiques lus par échantillon ; contrats 20 et 65 partiellement.
- **Arrosage** : contrat 19, demande climatique. **Aspirateur** : contrats 01 à 14 partiellement.
- **Ouvertures** : contrat `ouvertures/alarme.md`.
- **Transverse** : `17_zones`, `15_mqtt_binary_sensors`, plateformes statistiques, bornes thermiques, résilience Netatmo.
- **CI** : checkers climatisation (partiel), Lovelace, vacances, électroménager, aspirateur et résilience non éprouvés par mutation automatique.
- **Matériel** : comportement physique (Rain Bird, Zigbee, contacts, volets).
