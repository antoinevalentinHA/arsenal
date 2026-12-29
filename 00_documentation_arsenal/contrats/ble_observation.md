# CONTRAT `ble_observation` — v1.0

**Statut :** Normatif (pilote observationnel, C58 lot L10)
**Domaine :** Système / Observation locale
**Portée :** Observation, par les passerelles BLE de la maison, de la balise iBeacon émise par le téléphone de chaque parent, à seule fin de mesure

---

## 0. Périmètre d'application

Ce contrat s'applique :

- aux capteurs ESPHome `ble_presence` et `ble_rssi` déclarés dans les quatre passerelles du contrat [`passerelles_ble_synthese.md`](passerelles_ble_synthese.md) ;
- aux projections de synthèse `12_template_sensors/system/telephones/observation_ble.yaml` ;
- aux projections de l'intégration iBeacon (`device_tracker.ble_ibeacon_parent_*`, entités renommées sur l'instance) ;
- aux identifiants d'entité des capteurs ESPHome ci-dessus, **renommés sur l'instance** vers les identifiants contractuels (§5.1) ;
- au bloc microscope correspondant de `recorder.yaml`.

Sont hors périmètre : la présence (sécurité ou confort), la décision alarme, le délai d'entrée, toute commande d'équipement, et toute utilisation décisionnelle future des observations BLE, qui relève d'une mission distincte après qualification empirique et arbitrage.

---

## 1. Objet

Mesurer si la maison peut **observer elle-même** l'arrivée d'un téléphone, indépendamment de la cadence de géolocalisation d'Android et de la transmission des positions par Companion, et confronter cette observation aux autres preuves d'arrivée sur les mêmes retours réels.

> Une observation BLE est une **donnée de mesure**. Elle n'est ni une preuve de présence, ni une preuve d'identité, ni une entrée de décision.

---

## 2. Positionnement architectural

**Couche** : Perception locale (ESPHome) → projection système (templates) → microscope Recorder.

| Niveau | Élément | Rôle |
|---|---|---|
| Acquisition | `binary_sensor.ble_parent_N_<lieu>` (ESPHome `ble_presence`, `timeout: 30s`) ; `sensor.ble_parent_N_rssi_<lieu>` (ESPHome `ble_rssi`, échantillonnage 10 s ; **valeur périmée après perte** : à lire seulement quand le `ble_presence` associé est `on`) | ce que chaque passerelle voit de la balise du téléphone de Parent N |
| Acquisition (comparaison) | `device_tracker.ble_ibeacon_parent_N` (intégration iBeacon de Home Assistant) | la même balise, vue par la couche Bluetooth native de Home Assistant, **agrégée** (sans distinction de passerelle) |
| Projection | `binary_sensor.ble_parent_N_vu`, `sensor.ble_parent_N_proxies`, `binary_sensor.ble_ibeacon_parent_N` | synthèses finies, historisables, symétriques |
| Chaîne | `sensor.passerelles_ble_synthese` (contrat `passerelles_ble_synthese`) | disponibilité de l'acquisition |

`<lieu>` ∈ `jardin`, `cave`, `sdb_enfants`, `petite_maison` (les quatre passerelles du contrat cité). `N` ∈ `1`, `2`.

---

## 3. Sémantique — ce qu'une observation prouve, et ne prouve pas

| Niveau | Signification | Ce que le pilote en fait |
|---|---|---|
| **Détection d'un signal** | une passerelle a reçu une annonce iBeacon portant l'identifiant attendu | c'est tout ce que les capteurs mesurent |
| **Proximité physique** | l'émetteur est à portée radio d'une passerelle (dizaines de mètres, murs et portes compris) | déduite seulement en confrontant plusieurs passerelles et la force du signal ; jamais affirmée par une entité |
| **Présence au domicile** | un habitant est dans la maison | **jamais** déduite d'une observation BLE seule (O-1, O-4) |
| **Authentification d'un habitant** | la personne porteuse est bien celle attendue | **impossible** : une balise iBeacon ordinaire est rejouable par quiconque a capté son identifiant |

Conséquence : si une utilisation décisionnelle est un jour envisagée, elle ne peut concerner qu'une **preuve d'arrivée** venant corroborer d'autres sources, jamais une preuve d'absence, et jamais seule.

---

## 4. Invariants

| Id | Invariant | Couverture |
|---|---|---|
| **O-1** | **Strictement observationnel.** Aucune automatisation, aucun script, aucun panneau d'alarme, aucun modèle de présence ou de confort ne lit une entité de ce contrat (`ble_parent_*`, `ble_ibeacon_*`). Seuls les fichiers du périmètre (§0) et le Recorder les référencent. Aucune automatisation embarquée (`on_*`, `homeassistant.*`) sous un capteur BLE de passerelle. | T1 (périmètre dérivé des `!include` de `configuration.yaml`, fichiers racine, Lovelace ; blocs ESPHome) |
| **O-2** | **Identifiants hors dépôt.** L'identifiant de balise (UUID iBeacon) de chaque téléphone n'apparaît jamais dans le dépôt : les capteurs ESPHome le lisent par `!secret ble_ibeacon_uuid_parent_N` ; l'allowlist de l'intégration iBeacon et les renommages d'entités vivent sur l'instance. Les deux téléphones portent des **identifiants distincts** (ou un identifiant commun avec `ibeacon_major` distinct) : vérifié à la mise en place, non mécanisable côté dépôt. | T2 (dépôt) ; distinction des identifiants : preuve L4 à la mise en place |
| **O-3** | **Symétrie.** Chaque capteur et chaque projection existe à l'identique pour `parent_1` et `parent_2`, sur les quatre passerelles. | T3 |
| **O-4** | **Jamais une source de présence.** [`presence.md`](presence.md) n'est pas modifié par ce contrat ; ses sources admises restent les seules sources de présence. | T8 (aucune entité BLE dans `presence.md`) + T1 (aucune lecture dans les modèles de présence) |
| **O-5** | **Microscope daté.** L'historisation des entités de ce contrat est un bloc microscope du contrat Recorder, avec échéance opposable (2027-03-31) et action de sortie écrite. Les forces de signal (`ble_rssi`) ne sont **pas** historisées. | T5 (bloc L10 : quinze entités, six champs, documents d'autorité existants, échéance datée, aucun RSSI) |
| **O-6** | **Sémantique du §3 opposable.** Aucun nom, aucun attribut, aucune carte ne présente une observation BLE comme une présence ou une identité. | T7 (`device_class`) ; noms et cartes : revue |
| **O-7** | **Indisponible plutôt que faux.** Une projection sans aucune source lisible est `unavailable`, jamais `off`. | T6 (disponibilité déclarée) + banc `test_observation_ble.py` |
| **O-8** | **Temporisations déclarées.** Perte de détection ESPHome : 30 s sans annonce ; perte iBeacon (Home Assistant) : 180 s sans annonce, évaluée toutes les 60 s (constantes `UNAVAILABLE_TIMEOUT` et `UPDATE_INTERVAL` de l'intégration, non réglables). Toute modification est un amendement. | T4 (ESPHome) ; côté Home Assistant : constantes de l'intégration, relues à chaque montée de version |
| **O-9** | **Côté téléphone, acte opérateur.** L'activation du capteur émetteur, ses autorisations et sa puissance relèvent de l'opérateur ; Arsenal peut lire l'état du capteur, jamais l'imposer en silence. | non mécanisable ; preuve L4 : état « Transmitting » du capteur Companion et paramètres envoyés, consignés hors dépôt |

---

## 5. Référence des capteurs ESPHome

Déclaration identique dans `esphome/esp32-ble-proxy-{1,3,4,5}.yaml`, pour `N` ∈ `1`, `2` :

```yaml
binary_sensor:
  - platform: ble_presence
    ibeacon_uuid: !secret ble_ibeacon_uuid_parent_N
    name: "BLE Parent N <Lieu>"
    timeout: 30s
sensor:
  - platform: ble_rssi
    ibeacon_uuid: !secret ble_ibeacon_uuid_parent_N
    name: "BLE Parent N RSSI <Lieu>"
    filters:
      - throttle: 10s
```

Le balayage des passerelles (intervalle 1100 ms, fenêtre 1100 ms, actif) n'est pas modifié par ce contrat.

### 5.1 Identifiants d'entité

Les passerelles déclarent un `friendly_name` : Home Assistant compose alors l'identifiant par défaut d'une entité ESPHome à partir du **nom de l'appareil et du nom de l'entité** (par exemple `binary_sensor.esp32_ble_proxy_1_ble_parent_1_jardin`), pas du seul nom de l'entité. Les identifiants contractuels s'obtiennent par **renommage sur l'instance**, étape explicite de la mise en place, comme pour les capteurs de disponibilité du contrat `passerelles_ble_synthese`.

| Nom ESPHome | Identifiant contractuel |
|---|---|
| `BLE Parent N <Lieu>` | `binary_sensor.ble_parent_N_<lieu>` |
| `BLE Parent N RSSI <Lieu>` | `sensor.ble_parent_N_rssi_<lieu>` |

Vérification avant toute mesure : les quinze entités du microscope existent sous leur identifiant contractuel et au moins une passerelle publie `on`/`off` pour chaque parent ; tant que ce n'est pas constaté, les projections restent `unavailable` (O-7) et la fenêtre de mesure n'est pas ouverte.

---

## 6. Projections

| Entité | État | Disponibilité |
|---|---|---|
| `binary_sensor.ble_parent_N_vu` | `on` si au moins une passerelle voit la balise | au moins une passerelle publie `on`/`off` |
| `sensor.ble_parent_N_proxies` | nombre de passerelles (0..4) qui voient la balise | idem |
| `binary_sensor.ble_ibeacon_parent_N` | `on` si `device_tracker.ble_ibeacon_parent_N` est `home` | le tracker est `home` ou `not_home` |

---

## 7. Limites connues (non garanties, à mesurer)

- Le téléphone n'émet que si Bluetooth est actif, si l'application Companion vit et si l'autorisation « appareils à proximité » est accordée ; l'émission s'arrête avec l'application ou au redémarrage du téléphone tant que l'application n'est pas relancée.
- La portée dépend de la puissance d'émission choisie, des murs, des portes et de la position du téléphone sur la personne.
- Les passerelles sont placées pour d'autres usages ; aucune n'est près d'un accès. La couverture des approches est **l'objet de la mesure**, pas une hypothèse.
- Une balise clonée produit une observation identique : voir §3.
- La force de signal (`ble_rssi`) conserve sa **dernière valeur** après la disparition de la balise ; `throttle` est une cadence d'échantillonnage, pas un lissage.
- Voie native iBeacon : l'adresse radio d'un téléphone Android tourne ; l'intégration ne regroupe les annonces d'une même balise en **une seule entité** qu'après l'avoir vue depuis **dix adresses distinctes** (`MAX_IDS`). Avant ce regroupement, chaque adresse peut produire une entité éphémère : le `device_tracker` à renommer n'apparaît qu'après plusieurs heures, et les appareils éphémères sont à nettoyer sur l'instance. L'intégration n'applique aucun seuil de force de signal (aucune option de ce type dans sa configuration) ; la différence entre les deux voies tient à l'agrégation et à la cadence de 60 s.
- Deux téléphones portant le même identifiant seraient indiscernables (§4, O-2).
- Défaillances communes avec les autres sources : téléphone éteint ou déchargé, application arrêtée. Indépendance : aucune dépendance au GPS, au réseau mobile, à Internet, à la messagerie push ni à l'association Wi-Fi.

---

## 8. Relations avec les autres contrats

- [`passerelles_ble_synthese.md`](passerelles_ble_synthese.md) : disponibilité de la chaîne ; périmètre des quatre passerelles inchangé (ajout de capteurs dans leurs fichiers, pas de changement de périmètre).
- [`presence.md`](presence.md) : inchangé (O-4).
- [`mobile.high_accuracy.contextuel.md`](mobile.high_accuracy.contextuel.md) : indépendant ; aucune commande Companion n'est émise par ce contrat.
- [`../architecture/01_recorder/contrat.md`](../architecture/01_recorder/contrat.md) : bloc microscope (O-5).

---

## 9. Classification

- Nature : contrat de **mesure** (perception locale), pas de décision.
- Contrôle CI : `scripts/arsenal_contracts/check_ble_observation_contracts.py` (T1–T8) ; banc : `tools/banc_ha/tests/test_observation_ble.py`.
- Autorité de retrait : chantier C58 (§3 L10, §6) ; échéance du microscope.

---

## Historique des versions

| Version | Date | Changement |
|---|---|---|
| 1.0 | 2026-12-29 | Création : pilote d'observation BLE strictement observationnel (C58, L10). Revue indépendante intégrée avant fusion : identifiants d'entité ESPHome (§5.1), périmètre de T1, automatisations embarquées, regroupement iBeacon, couverture par invariant, T8. |
