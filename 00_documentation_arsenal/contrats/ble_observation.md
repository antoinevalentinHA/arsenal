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
| Acquisition | `binary_sensor.ble_parent_N_<lieu>` (ESPHome `ble_presence`, `timeout: 30s`) ; `sensor.ble_parent_N_rssi_<lieu>` (ESPHome `ble_rssi`, lissage 10 s) | ce que chaque passerelle voit de la balise du téléphone de Parent N |
| Acquisition (comparaison) | `device_tracker.ble_ibeacon_parent_N` (intégration iBeacon de Home Assistant) | la même balise, vue par la couche Bluetooth native de Home Assistant |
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

| Id | Invariant |
|---|---|
| **O-1** | **Strictement observationnel.** Aucune automatisation, aucun script, aucun panneau d'alarme, aucun modèle de présence ou de confort ne lit une entité de ce contrat (`ble_parent_*`, `ble_ibeacon_*`). Seuls les fichiers du périmètre (§0) et le Recorder les référencent. |
| **O-2** | **Identifiants hors dépôt.** L'identifiant de balise (UUID iBeacon) de chaque téléphone n'apparaît jamais dans le dépôt : les capteurs ESPHome le lisent par `!secret ble_ibeacon_uuid_parent_N` ; l'allowlist de l'intégration iBeacon et les renommages d'entités vivent sur l'instance. |
| **O-3** | **Symétrie.** Chaque capteur et chaque projection existe à l'identique pour `parent_1` et `parent_2`, sur les quatre passerelles. |
| **O-4** | **Jamais une source de présence.** [`presence.md`](presence.md) n'est pas modifié par ce contrat ; ses sources admises restent les seules sources de présence. |
| **O-5** | **Microscope daté.** L'historisation des entités de ce contrat est un bloc microscope du contrat Recorder, avec échéance opposable (2027-03-31) et action de sortie écrite. Les forces de signal (`ble_rssi`) ne sont **pas** historisées. |
| **O-6** | **Sémantique du §3 opposable.** Aucun nom, aucun attribut, aucune carte ne présente une observation BLE comme une présence ou une identité. |
| **O-7** | **Indisponible plutôt que faux.** Une projection sans aucune source lisible est `unavailable`, jamais `off`. |
| **O-8** | **Temporisations déclarées.** Perte de détection ESPHome : 30 s sans annonce ; perte iBeacon (Home Assistant) : 180 s, évaluée toutes les 60 s. Toute modification est un amendement. |
| **O-9** | **Côté téléphone, acte opérateur.** L'activation du capteur émetteur, ses autorisations et sa puissance relèvent de l'opérateur ; Arsenal peut lire l'état du capteur, jamais l'imposer en silence. |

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
- Contrôle CI : `scripts/arsenal_contracts/check_ble_observation_contracts.py` (T1–T7).
- Autorité de retrait : chantier C58 (§3 L10, §6) ; échéance du microscope.

---

## Historique des versions

| Version | Date | Changement |
|---|---|---|
| 1.0 | 2026-12-29 | Création : pilote d'observation BLE strictement observationnel (C58, L10). |
