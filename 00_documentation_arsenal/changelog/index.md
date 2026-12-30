# 🧠 ARSENAL — CHANGELOG / INDEX (canon)
Fichier : 00_documentation_arsenal/changelog/index.md

# 🎯 Rôle
Index chronologique des versions/époques Arsenal.
- Donne une lecture "signal net" (3 bullets max) par version.
- Sépare clairement :
  - les **TRANSITIONS pré-V6** (snapshots `arsenal_v*` + digests),
  - les **VERSIONS ARSENAL HA v6+** (STABLE/CLOSE/CONSOLIDATION).

> ✍️ Pour **produire** une entrée : voir la procédure [redaction_changelog.md](../architecture/03_doctrines/redaction_changelog.md).

> 🔏 **Neutralisation du 2026-12-30** — dans les entrées existantes, les désignations de personnes sont remplacées par `enfant_a`, `enfant_b`, `<prénom>` et `<nom>`, y compris dans les anciens identifiants cités, et les renommages concernant les adultes sont présentés groupés (décision du propriétaire du dépôt, [C33](../audits/04_chantiers/transverses/chantier_desidentification_surface_exposee.md) §12). Ce sont des conventions de lecture ; le contenu technique des entrées est inchangé.

# 🧾 Légende
- **DIGEST** : transition (diff) entre snapshots, orientée gouvernance/architecture.
- **STABLE** : consolidation validée (système mature, restaurable).
- **CLOSE** : clôture de chantier (pas forcément une "version majeure").
- **CONSOLIDATION** : synthèse/alignement (sans intention nouvelle).

# 🧭 Tags (vocabulaire)
`chauffage` `ecs` `vicare` `clim` `ui` `docs` `energie` `reseau` `zigbee` `aeration` `volets` `modes` `mco` `integrite`


==================================================
🦴 PRÉHISTOIRE — INDEX (archives)
==================================================

## DIGEST — 2025_08_final → 20250920_final — CONSOLIDATION STRUCTURANTE (G1) — 2025-09-20
**Tags :** socle, configuration, includes, gouvernance_arborescence, ui_navigation, button_card_templates, utility_meter, zigbee2mqtt, secrets, recorder, history, logbook, migration

**Indicateurs (macro) :**
- Added (raw) **541** | Removed (raw) **88** | Changed **37** | Renamed/Moved **11**
- Added (net) **530** | Removed (net) **77**

### Signal net (ce qui change vraiment)
- **Pivot d’architecture “dossiers canoniques”**
  - `automatisations/` → `automations/`
  - `sensors/` → `template_sensors/`
  - `binary_sensors/` → `template_binary_sensors/`
  - `alarm_control_panel/` → `16_template_alarm_panels/`
  - retrait explicite du chargement `scene: !include scenes.yaml`
- **Normalisation/moves “packs → fichiers dédiés”**
  - gros “packs historiques” reclassés en fichiers cibles lisibles (alarme, modes, volets, scripts, aération…)
  - move **très signal** : `scenes.yaml` → `input_booleans/modes.yaml` (reclassement de nature : correction de gouvernance d’un “tiroir historique”)
- **UI Lovelace : refonte navigation + gabarits**
  - vue “Accueil” (réglages), pattern de navigation via badges
  - gabarits `button-card` structurants : `bouton_accueil`, `bouton_navigation_cercle`, `battery_status`, etc.
- **Mesure/énergie : extension `utility_meter`**
  - industrialisation des compteurs daily/weekly/monthly/yearly (plusieurs prises)
  - extension “mobilité” (autonomie Audi) → **métriques deviennent une couche** et pas un bricolage local
- **Zigbee2MQTT : nouveaux devices + backup coordinateur**
  - ajout net prises + capteurs météo Zigbee
  - backup coordinateur mis à jour (frame_counter/date)
- **Secrets : gouvernance des intégrations via `entry_id`**
  - `netatmo_entry_id`, `vicare_entry_id`, `mqtt_entry_id` externalisés

### Durcissements (micro-signal utile)
- MQTT : `value_template` rendu défensif (tolérance payload inattendu)
- Exclusions `recorder/history/logbook` autour de `browser_mod_*` (débruitage volontaire)

**Lecture gouvernance :**
Transition d’ère : abandon des agrégats legacy, adoption d’une arborescence atomisée “par rôle”.
Le risque principal est structurel (chargement/chemins), pas thermique ni métier.

---

## DIGEST — 20250920_final → 20251010_final — INDUSTRIALISATION / DURCISSEMENT (G4-like) — 2025-10-10
**Tags :** infrastructure, configuration, timers, scripts_unifies, observabilite, modes, alarme, chauffage, ecs, clim, meteo, aeration, zigbee, recorder, logbook, ui, arborescence, panne_secteur

**Indicateurs :**
- Fichiers : **+858 / -103**
- Dossiers impactés : `template_sensors/` (+359), `sensor_platforms/` (+100), `dashboards/` (+25)

**Signal net :**
- `timer:` devient un pilier (watchdogs / anti-rebond / remplacement de `delay`)
- Découplage orchestration → **scripts unifiés** (alarme, ECS, chauffage, panne secteur)
- Structuration par domaines (relocalisations massives)

---

✅ **Âge de pierre : bouclé.**
Chaîne préhistorique complète jusqu’aux bases `2025_08_final` (puis G1 20250920, puis industrialisation 20251010).

==================================================
🧱 ÈRE SNAPSHOTS — `arsenal_v1 … arsenal_v5` (pré-V6)
==================================================

## DIGEST — arsenal_v1 → arsenal_v2 — DURCISSEMENT CIBLÉ (G2) — (date : non fournie)
**Tags :** aeration, chauffage, ouvertures, ui, robustesse
**Signal net :**
- Aération ↔ Chauffage : blocage + récupération thermique → **machine d’état explicite** (plus d’implicite).
- Chauffage : apparition d’un **cerveau décision centrale** + capteurs diagnostic (`mode_calcule`, `raison_calculee`).
- Ouvertures “avec délai” : bascule sémantique (ON = **délai expiré + ouverture persistante**) → alignement chauffage.

**Points de vigilance (doc) :**
- Risque de confusion naming “avec délai / grâce” (ON ≠ délai en cours).
- Couverture complète de l’ancien paquet “fenêtres ↔ chauffage” vs décision centrale.

---

## DIGEST — arsenal_v2 → arsenal_v3 — DURCISSEMENT CIBLÉ (G2) — (date : non fournie)
**Tags :** aeration, chauffage, ouvertures, ui, gouvernance
**Signal net (tel que documenté) :**
- Aération : blocage chauffage + récupération thermique consolidés (états + timers + diagnostics).
- Chauffage : décision centrale + observabilité UI renforcée (mode/raison + antirebond visibles).
- Ouvertures “avec délai” : doctrine chauffage (ne pas réagir aux micro-ouvertures).

---

## DIGEST — arsenal_v2 → arsenal_v3 — CONSOLIDATION STRUCTURANTE (G4) — (date : non fournie)
**Tags :** architecture, notifications, aeration, vicare, reseau, zigbee, gouvernance
**Signal net :**
- Point d’entrée HA : refonte via `!include_dir_merge_*` → risque principal = **chargement incomplet** si include manquant.
- Notifications : standardisation via scripts façade (`script.notification_envoyer*`) → gouvernance transverse.
- Aération : anti-spam persisté (`input_datetime`) au lieu de `last_triggered` → reboot-safe.
- Chauffage/ViCare : durcissement auto-ajustement (garde-fous contexte).
- Réseau : pivot de vérité (entité réseau) → impact sémantique potentiel.

---

## DIGEST — arsenal_v3 → arsenal_v4 — TRANSITION (doc daté 2026-02-09)
**Tags :** ui, aeration, chauffage, ecs, volets, eclairage, integrations
**Signal net :**
- UI : abandon navigation par scripts → **navigation directe** + template sensors dédiés aux cartes.
- Aération : refonte/consolidation (micro-automations supprimées → logique plus centralisée) + vocabulaire V5 (épisode/blocage).
- Volets : passage “groupe cover open/close” → scripts unitaires + “open=100% garanti” (set_cover_position) + **renames cover (risque casse)**.
- Jardin : sortie “état présumé” (bouton SwitchBot + boolean) → commande directe switch/prise + garde-fous horaires.
- Suppression Browser Mod : rupture potentielle popups/overlays.

---

## DIGEST — arsenal_v4 → arsenal_v5 — TRANSITION (date : non fournie)
**Tags :** gouvernance, boot, systeme_stable, alarme, chauffage, clim, zigbee, ui
**Signal net :**
- Pivot “BOOT” → `input_boolean.systeme_stable` (déclenchements post-reboot gouvernés) sur plusieurs domaines.
- Extension Alarme (helpers + scripts + timer) : industrialisation type “décision centrale”.
- Chauffage : déclenchement plus événementiel, baisse du bruit (moins de garde-fous boot aveugles).
- Risque structurel : si `systeme_stable` est mal piloté → pertes d’initialisations critiques.

==================================================
🏠 ÈRE ARSENAL HA — Versions v6.x → v8.x
==================================================

## 🧠 ARSENAL HA — v6.0 — STABLE — (date : à renseigner)
**Tags :** architecture, ui, temps, chauffage, clim, ecs, energie, gouvernance
**Signal net :**
- Socle V6 : décisions centralisées + applicateurs idempotents + UI gouvernée.
- Modèle temporel ECS-like (temps = donnée, fin du polling).
- Doctrine Énergie (séparation proxy/utility_meter/capteurs bruts) initiée et structurée.

---

## 🧠 ARSENAL HA — v6.1 — STABLE — (date : non fournie)
**Tags :** chauffage, geofencing, poele, robustesse, clim
**Signal net :**
- Garde-fou thermique geofencing (absence non destructrice).
- Poêle non connecté : blocage temporisé + neutralisation auto-ajustement (événementiel).
- Alignements diagnostics et explicabilité (raison injectée, décision observable).

---

## 🧠 ARSENAL HA — v6.2 — CLOSE — (date : non fournie)
**Tags :** clim, chauffage, ui, diagnostics, recorder
**Signal net :**
- Clim : vérités métier explicites (seuils) via binary_sensors, triggers sémantiques.
- Chauffage : clarification finale “attente vs blocage”, capteur raison explicatif.
- UI/Recorder/Logbook alignés (faits → interprétation → paramètres).

---

## 🧠 ARSENAL HA — v6.3 — STABLE — (date : non fournie)
**Tags :** chauffage, autorisation, poele, energie, robustesse
**Signal net :**
- Chauffage : `sensor.chauffage_autorisation_cible` = autorité, automation = application idempotente.
- Poêle : durée blocage configurable (fin du hardcode).
- Énergie : bascule fondatrice vers **proxys monotones** (sécurisation dashboard Énergie).

---

## 🧠 ARSENAL HA — v6.4 — CONSOLIDATION — 2026-01-08
**Tags :** gouvernance, helpers, scripts, robustesse, eclairage, alarme, modes
**Signal net :**
- Normalisation totale des en-têtes helpers/scripts (doc honnête, auditabilité).
- Hygiène structurelle (orphelins, vestiges) + reboot-safe généralisé.
- Jardin : modèle à état métier continu (cycles matin/soir), événementiel.

---

## 🧠 ARSENAL HA — v6.5 — CONSOLIDATION — 2026-01-09
**Tags :** chauffage, clim, eclairage, vacances, alarme, vmc, robustesse
**Signal net :**
- Chauffage V3 PRO : alignement décision ↔ diagnostic ↔ UI (présence non autorité thermique).
- Clim “silencieux” : exécution événementielle + idempotence (mode queued).
- Jardin : consolidation matin/soir + mémoire anti-spam robuste.
- Vacances : décision métier (binaire + raison) + UI lecture seule.

---

## 🧠 ARSENAL HA — v7.0 — STABLE — (date : à renseigner)
**Tags :** ui, docs, energie, temps, gouvernance, chauffage, clim, ecs
**Signal net :**
- Transition d’ère : doctrine documentée (`00_documentation_arsenal/`) + UI industrialisée (templates segmentés).
- Énergie : verrouillage définitif des sources (proxy monotone only pour Energy dashboard).
- Temps : timers/états gouvernés (modèle ECS-like généralisé).

---

## 🧠 ARSENAL HA — v7.1 — STABLE — (date : non fournie)
**Tags :** ui, chauffage, vmc, sémantique
**Signal net :**
- VMC : séparation stricte aération naturelle vs VMC (UI lecture fidèle).
- Chauffage : clarification officielle des “attentes” (confort vs protection absence).
- Élimination des dettes sémantiques UI (sans changement fonctionnel).

---

## 🧠 ARSENAL HA — v7.2 — STABLE — 2026-01-13
**Tags :** chauffage, ui, aeration, docs, observabilite
**Signal net :**
- Chauffage : intention **Neutre** (abstention gouvernée), fin des décisions implicites de présence.
- UI : finalisation taxonomie templates génériques.
- Aération : migration capteur ΔT + refonte dashboard diagnostic.

---

## 🧠 ARSENAL HA — v7.2.1 — STABLE — (date : non fournie)
**Tags :** ui, chauffage, diagnostics, observabilite
**Signal net :**
- UI supervision automatisations : diagnostic binaire mature (Normal/Incident).
- Chauffage : restructuration Diagnostics Chauffage autour de l’état global.
- Observabilité : débruitage logbook + retrait diagnostic journalier “lourd”.

---

## 🧠 ARSENAL HA — v7.3 — STABLE — (date : non fournie)
**Tags :** ecs, chauffage, diagnostics, docs, gouvernance
**Signal net :**
- ECS : fin de cycle canonique + ACK explicite (signal consommable).
- Chauffage : verrou décisionnel présence (autorisation_cible réintégrée).
- Diagnostics/UI : recentrage état global + réduction surface “diagnostic jour”.

---

## 🧠 ARSENAL HA — v7.3.1 — STABLE — (date : non fournie)
**Tags :** chauffage, geofencing, robustesse
**Signal net :**
- Inhibition geofencing : offsets ON/OFF + booléen stabilisé (hystérésis externalisée).
- Décision centrale : consommation d’un état qualifié, plus de seuil brut.
- Triggers décision : réduction bruit (faits stables seulement).

---

## 🧠 ARSENAL HA — v7.3.2 — STABLE — (date : non fournie)
**Tags :** integrite, chauffage, ui
**Signal net :**
- Intégrité paramètres : capteurs par domaine + agrégat global (signal, pas correction).
- Chauffage : clarification Eco/protection absence, capteurs canoniques plus explicites.
- UI : suppression faux positifs d’incohérence (lecture fidèle).

---

## 🧠 ARSENAL HA — v7.3.3 — STABLE — (date : non fournie)
**Tags :** panne_secteur, chauffage, ecs, ui
**Signal net :**
- Panne secteur : chauffage 100% via décision centrale, exception ECS bornée assumée.
- Décision centrale : bypass temporisation pour override prioritaire.
- UI : correction attente vs repos nominal, standby vs blocage (alignement strict).

---

## 🧠 ARSENAL HA — v7.3.4 — STABLE — 2026-01-16
**Tags :** ui, chauffage, clim
**Signal net :**
- UI températures chambres : socle neutre, logique chauffage/clim portée par cartes dédiées.
- Chauffage : normalisation consignes Présence/Absence → Confort/Réduit (migration contrôlée).
- Clim : garde-fou absence prolongée (interdiction application).

---

## 🧠 ARSENAL HA — v7.3.5 — STABLE — 2026-01-16
**Tags :** diagnostics, chauffage, ui
**Signal net :**
- Diagnostics Chauffage : réorganisation autour diagnostic global (moins de redondance).
- Vannes thermostatiques : dashboard diagnostic dédié, lecture seule.
- Nettoyage : retrait capteurs/bruit logbook (sans changement décision).

---

## 🧠 ARSENAL HA — v8.0.0 — STABLE — 2026-01-19
**Tags :** notifications, mco, batteries, mobilite, chauffage, ui, docs
**Signal net :**
- Notifications : persistantes = projection d’état uniquement (fin des succès persistants).
- MCO batteries : périmètre group + script unique + verrou journalier + contrat.
- Mobilité : utility_meter mensuel/annuel + source unique kilométrage.
- Chauffage UI/diagnostics : triggers réactifs + meilleure distinction inhibition/standby.

---

## 🧠 ARSENAL HA — v8.1.0 — STABLE — 2026-01-20
**Tags :** chauffage, vicare, souverainete, ecs, bouclage, ui, docs
**Signal net :**
- Chauffage : anti-yo-yo (sémaphore applicatif) + mémoire souveraine après confirmation cloud.
- Chauffage : réalignement ViCare ↔ HA dédié + miroir d’état appliqué.
- Chauffage : watchdog /10 min désactivé → régime plus événementiel.
- Auto-ajustement courbe : contractualisation complète + capteurs propositionnels (pas de boucle fermée).
- ECS : bouclage auto gouverné (plage horaire + présence) + section UI réglages.

---

## 🧠 ARSENAL HA — v8.1.1 — STABLE — 2026-01-23  
**Tags :** chauffage, ecs, gouvernance, observabilite, docs, vicare, architecture

**Signal net :**
- **Chauffage : décision centrale 100% événementielle** (suppression du polling `/10`, couverture exhaustive des causes contractuelles, idempotence conservée).
- **Observabilité thermique structurée (A/B/C/D)** : création d’un domaine diagnostic passif (inertie, cycles, stabilisation), reload-safe et strictement non décisionnel.
- **Architecture : migration “vicare → domaines” + gouvernance explicite des IDs** (préfixes 1024/1025/1026, 104 mouvements, resynchronisation documentaire complète).

---

## 🧠 ARSENAL HA — v8.2 — STABLE — 2026-01-24  
**Tags :** chauffage, ecs, ui, observabilite, reseau, clim, docs

**Signal net :**
- **Chauffage : fiabilisation B0 + observabilité long terme** (capteur fondation strictement numérique, statistiques natives HA activées, Famille C absence refondue sous contrat normatif).
- **Gouvernance idempotente hiver (chauffage/clim)** : calcul état cible explicite, écriture uniquement en cas de divergence réelle, suppression transitions fantômes.
- **UI : factorisation structurelle des navigations Lovelace** (`lovelace/includes/navigation/`), socle includes canonisé.

---

## 🧠 ARSENAL HA — v8.2.1 — STABLE — 2026-01-27  
**Tags :** chauffage, vicare, zigbee, aeration, ui, reseau, observabilite, docs

**Signal net :**
- **Chauffage : cohérence matériel ↔ décision** via `binary_sensor.chauffage_incoherence_vicare_decision` (ViCare canal surveillé non fiable, ré-alignement déclenché uniquement sur incohérence qualifiée).
- **Observabilité thermique structurée étendue + recorder gouverné** (A1/B0/cycles/absence, séparation stricte décision ↔ diagnostic).
- **Zigbee : migration canal 11 → 25 + reconstruction maillage** (LQI homogènes, résilience radio consolidée).

---

## 🧠 ARSENAL HA — v8.2.2 — STABLE — 2026-01-27  
**Tags :** chauffage, zigbee, reseau, modes, observabilite, integrite

**Signal net :**
- **Présence : réactivité maîtrisée sans autorité d’écriture** (temporisations fortement réduites, invariants confirmés : aucune action directe chauffage/clim).
- **Zigbee : LQI enfin vérifiable via source unique** (`group.zigbee_linkquality_all` + capteur triggered canon), migration arborescence système.
- **Chauffage : géofencing qualifié par capteur métier** (`binary_sensor.chauffage_inhibition_geofencing_requise`) — hystérésis déplacée hors automation, séparation stricte qualification ↔ mémoire.

---

## 🧠 ARSENAL HA — v8.3.0 — STABLE — 2026-01-27  
**Tags :** chauffage, vicare, ui, zigbee, docs, securite, observabilite

**Signal net :**
- **Chauffage : souveraineté consignes (HA maître / ViCare esclave passif)** — fin de toute sync inverse, scripts d’application matériels uniques, réalignement déclenché uniquement sur incohérence qualifiée.
- **Alarme/Wi-Fi : apprentissage BSSID piloté par signal métier** (capteur → automation → helper), logique déductive supprimée.
- **Documentation : socle architecture formalisé** (cartographie entités, couches, supervision) + structuration sous-domaines templates.

---

## 🧠 ARSENAL HA — v8.3.1 — STABLE — 2026-01-28  
**Tags :** clim, chauffage, ui, observabilite, docs, integrite

**Signal net :**
- **Climatisation : pipeline canonique complet** (`sensor.clim_target_mode` → `script.clim_execution` → watchdog + capteur d’incohérence), suppression du script monolithique historique.
- **Chauffage : observabilité cycles fiabilisée** (anti-replay reload/restart, incrément strictement événementiel).
- **UI : dashboard Températures Min/Max + hygiène ressources Lovelace** (suppression composants inutilisés, includes normalisées).

---

## 🧠 ARSENAL HA — v8.3.2 — STABLE — 2026-02-04  
**Tags :** chauffage, ecs, clim, ui, docs, gouvernance, integrite

**Signal net :**
- **Templates : factorisation interne par ancres YAML** (moteurs uniques + déduction via `this.entity_id`), réduction massive de duplication sans changement fonctionnel.
- **Modes maison recentrés sur le contexte ECS** (Vacances / Normal / Désinfection) : suppression d’actions annexes, périmètre clarifié, modèle capteur → action.
- **Réalignements sémantiques d’arborescence** (déshumidification rattachée aux seuils clim via humidex).

---

## 🧠 ARSENAL HA — v9.0.0 — STABLE — 2026-02-05 / 2026-02-06  
**Tags :** architecture, ui, chauffage, docs, integrite

**Signal net :**
- **Extinction complète des legacy templates** (`platform: template`) → moteur moderne `template:` exclusivement.
- **Assainissement d’arborescence capteurs** (extinction `12_template_binary_sensors`, 40+ moves vers `13_sensor_platforms`, includes nettoyés).
- **Chauffage : notifications persistantes découplées des scripts** (automation UI dédiée, idempotente, projection fiable).

---

## 🧠 ARSENAL HA — v9.0.1 — CONSOLIDATION — 2026-02-08  
**Tags :** chauffage, ecs, ui, docs, gouvernance

**Signal net :**
- **Chauffage : override opérateur institutionnalisé (N0)** — `mode_confort_chauffage` devient commande souveraine prioritaire sur le régime automatique.
- **UI Chauffage : “observable only”** — notification persistante limitée au **Confort**, source exclusive `sensor.programme_chauffage`.
- **ECS : institutionnalisation documentaire** — éclatement du contrat monolithique en corpus normatif spécialisé, ancien document déclassé en référence.

---

## 🧠 ARSENAL HA — v9.0.2 — CONSOLIDATION — 2026-02-10  
**Tags :** docs, gouvernance, integrite

**Signal net :**
- **Refactor complet du système de changelog** : passage d’un fichier monolithique à un modèle versionné (`changelogs/vXX_X_X.md` + historique transversal).
- Suppression du legacy `changelog.md` au profit d’une gouvernance diffable et industrialisable.
- Nettoyage mineur ViCare : retrait d’un capteur local `modulation_local` (vérifications requises si dépendances).

---

## 🧠 ARSENAL HA — v9.0.3 — CONSOLIDATION — 2026-02-10  
**Tags :** alarme, presence, gouvernance, architecture, docs

**Signal net :**
- **Alarme institutionnalisée** : création d’un corpus normatif complet (`contrats/alarme/`), sous-système désormais opposable et extensible.
- **“Visite” migrée d’Alarme vers Présence** (helpers, timers, automations + changement d’ID) : recentrage sémantique et séparation des domaines.
- **Domainisation des helpers système** (`input_selects/`, `input_booleans/`) : arborescence clarifiée, sous-dossiers par domaine.

---

## 🧠 ARSENAL HA — v9.0.4 — CONSOLIDATION — 2026-02-11  
**Tags :** meteo, pluie, presence, visite, templates, hygiene_repo

**Signal net :**
- **Météo / Pluie enrichie** : introduction d’un cumul hebdomadaire (utility_meter) + totalisation locale + intégration recorder + UI long terme (52 semaines).
- **Visite consolidée côté Présence** : migration d’`input_select` + création d’un contrat opposable dédié.
- **Standardisation des en-têtes templates** : montée en qualité documentaire (opposabilité, lisibilité, invariants explicités).
- **Éclairage jardin** : clarification sémantique “plage_active” + ajout d’un capteur d’heure d’allumage.

**Anomalie snapshot :**
- Import massif non fonctionnel du dossier `git/` (+4034 fichiers) → bruit structurel majeur à exclure des diffs futurs.

---

## 🧠 ARSENAL HA — v9.1.0 — STABLE — 2026-02-14  
**Tags :** ui, docs, modes, integrite, reseau

**Signal net :**
- **UI : architecture à 3 niveaux** (socle → TPL génériques → métier) + application réelle sur plusieurs dashboards (CO₂, Clim diag, VMC, Éclairage).
- **Lovelace : factorisation par includes structurels** (headers / sous-headers) + nettoyage d’agrégats historiques côté button-card.
- **Compat webhooks : accès externe migré** `8443 → 9443` (`external_url`), pour Netatmo/Withings et validations.

---

## 🧠 ARSENAL HA — v9.1.1 — STABILISATION — 2026-02-14  
**Tags :** upgrade, home_assistant, webhooks, stabilisation

**Signal net :**
- Mise à jour **Home Assistant Core → 2026.2.2**.
- Stabilisation post-upgrade (validation webhooks Netatmo / Withings via port 9443).
- Aucune évolution fonctionnelle Arsenal revendiquée.

**Contexte :**
- Séquence réelle : migration port (8443 → 9443) → v9.1 → upgrade HA → v9.1.1.
- v9.1.1 acte la compatibilité complète après montée de version HA.

---

## 🧠 ARSENAL HA — v9.1.2 — CONSOLIDATION — 2026-02-15  
**Tags :** ui, charte_couleurs, navigation, volets, diagnostics, logger

**Signal net :**
- **Charte couleurs enrichie** : distinction explicite couleur métier vs couleur structure UI + introduction sémantique NAV/HUB (`rgba(90, 110, 130, 0.08)`).
- **Nouveau socle ACTION (TPL-06)** : `socle_action_simple_sans_couleur` → base structurelle neutre (sans fond, sans action imposée).
- **Navigation rebasée proprement** sur le nouveau socle (fond défini localement, pas au niveau socle).
- **Volets refactorisés** : variantes déterministes (`open/close/stop`) basées sur `socle_kpi_72`, suppression logique “tone”.
- **Diagnostics Chauffage/Aération clarifiés** : lecture explicite du verrou post-aération + renommage “Blocage chauffage” → “Effet sur chauffage”.
- **Logger durci** : réduction bruit via niveaux `warning/error` sur intégrations bavardes.

---

## 🧠 ARSENAL HA — v9.1.4 — CONSOLIDATION — 2026-02-15  
**Tags :** ui, nas, templates, lecture_seule, monitoring

**Signal net :**
- **Nouveau template générique** : `capteur_seuil_sans_action` (lecture seule, sans interaction).
- **Dashboard NAS sécurisé en lecture seule** : remplacement des tuiles à seuils interactives par `carte_capteur_seuils_sans_action`.
- Périmètre : CPU, RAM, charge, volumes, températures disques, etc. → monitoring pur, aucune action possible.

**Intention :**
- Séparer clairement **supervision** et **action**.
- Éviter toute interaction accidentelle sur un dashboard technique.

---

## 🧠 ARSENAL HA — v9.1.5 — CONSOLIDATION — 2026-02-15  
**Tags :** ui, nettoyage, climatisation, navigation, meteo

**Signal net :**
- **Suppression du dashboard “Diagnostics Sommeil”** + retrait de toutes les références associées (dashboards.yaml, bouton Météo/Bruit).
- **Climatisation — UI corrigée et structurée** :
  - titres nettoyés (“Climatisation” sans espaces parasites),
  - section “Décision” restructurée (header dédié + grille 2 colonnes).
- **Navigation normalisée** :
  - `/clim-dashboard/climatisation_` → `/clim-dashboard/climatisation`
  - correction appliquée dans `navigation.yaml` et templates concernés.

**Intention :**
- Élimination d’un dashboard obsolète.
- Alignement sémantique et visuel côté Clim.
- Suppression d’un path incohérent (underscore résiduel).

---

## 🧠 ARSENAL HA — v9.2.0 — STABLE — 2026-02-17  
**Tags :** ui, ergonomie, pipeline_couleur, diagnostics, reglages

**Signal net :**
- **Refonte massive des dashboards Réglages** : passage `entities` → `grid` + `tile` avec `numeric-input` inline (ergonomie homogène multi-domaines : éclairage, aération, ecs, chauffage, clim, alarme, vmc, volets, ouvertures, déshumidificateur).
- **Pipeline couleur généralisé** : externalisation des couleurs vers des capteurs dédiés (`sensor.couleur_*`) + migration KPI Santé / CO₂ / Bruit vers `socle_kpi` + `ui_profile: arsenal`.
- **Diagnostics renforcés** :
  - Alarme : cartes dédiées cohérence / raison / divergence persistante (fin du markdown bricolé).
  - Chauffage : bloc performance rationalisé (bar-card 24h/7j sans couleurs codées en dur).
- **Nettoyage UI Chauffage** : suppression définitive de `input_select.chauffage_mode` (retrait helper + retrait dashboard).

---

## 🧠 ARSENAL HA — v9.2.1 — STABLE — 2026-02-17  
**Tags :** ui, navigation, factorisation, ecs, bouclage, changelog

**Signal net :**
- **Navigation simplifiée** : retrait des raccourcis système (Automations, Scripts, Logs, États, Entités, etc.) + suppression de l’action “Reboot HA”.
- **Factorisation Bouclage ECS** : remplacement des cartes inline par un include canon (`includes/cartes/bouclage.yaml`) partagé entre dashboards.
- **Template générique ajouté** : `bouclage_timer.yaml` ; suppression de l’ancien template spécifique Arsenal (remplacé proprement).
- **Changelog versionné v9.2 ajouté** + alignement de `en_cours.md`.

**Intention :**
- Alléger l’UI utilisateur (moins d’accès “système brut”).
- Réduire la duplication (include unique pour Bouclage).
- Stabiliser la gouvernance documentaire.

---

## 🧠 ARSENAL HA — v9.2.2 — STABLE — 2026-02-17  
**Tags :** ui, ouvertures, diagnostics, templates, navigation, secrets

**Signal net :**
- **Diagnostics Ouvertures refactorisés** : remplacement des blocs `markdown` par des cartes statut structurées (fenêtres, délais, timers) → UI homogène Arsenal.
- **Enrichissement capteurs Ouvertures** : ajout d’icônes explicites (`mdi:window-open`, `mdi:lock`) pour meilleure lisibilité métier.
- **Nouveau template générique** : `status_72_on_off` + ajustements sur `bouclage_timer` et `compteur_seuils_variables` (alignement socle compact).
- **Navigation ajustée** : Historique repositionné, retrait File Editor (ingress), ajout bouton Logs HA.
- **Maintenance intégration ViCare** : mise à jour `vicare_entry_id` dans `secrets.yaml`.

**Intention :**
- Supprimer le rendu texte fragile au profit de cartes statut canoniques.
- Renforcer la cohérence visuelle des Ouvertures.
- Maintenir l’alignement intégration ViCare après changement d’entry id.

---

## 🧠 ARSENAL HA — v9.2.3 — STABLE — 2026-02-17  
**Tags :** sante, sommeil, withings, templates, factorisation, changelog

**Signal net :**
- **Dashboard Santé (Sommeil) enrichi et densifié** : grille 2→3 colonnes, ajout KPI “Réveils” + bloc Ronflements (épisodes & durée), UI plus sobre (bar-card sans labels visibles).
- **Capteurs Withings _local industrialisés** : dérivation automatique de la source depuis `this.entity_id` + fallback robuste sur `this.state` + factorisation via ancres YAML (fin de la duplication Jinja).
- **Nouveau template Santé** : `duree_ronflements.yaml` ; suppression d’un template générique transitoire devenu inutile.
- **Gouvernance changelog alignée** : ajout `v09_2_2.md` + mise à jour de `en_cours.md`.

**Intention :**
- Fiabiliser les capteurs locaux face aux `unknown/unavailable`.
- Réduire la duplication template (maintenance simplifiée).
- Enrichir la lecture sommeil sans ajouter de logique métier.

---

## 🧠 ARSENAL HA — v9.2.4 — STABLE — 2026-02-17  
**Tags :** ui, ecs, planning, navigation, volets, templates, documentation

**Signal net :**
- **Planning ECS refondu** : structure `grid` + `vertical-stack`, sous-sections Matin/Soir standardisées (`sub_section_header`) + `tile` homogènes (ergonomie claire, compacte).
- **Navigation “outillage” réintroduite** : accès directs (Sauvegardes, Automations, Scripts, Logs, États, Entités, Dashboards, Intégrations, Templates, File Editor) + bloc actions (Reboot HA, Ressources).
- **Volets normalisés** : suppression variantes colorées au profit de `shutter_action_base` neutre + icônes cohérentes (`mdi:window-shutter*`) + section Chambres regroupée.
- **Template volets simplifié** : fond neutre canon (`rgba(158, 158, 158, 0.2)`), fin des couleurs vert/rouge embarquées.
- **Helper Chauffage** : icône `inhibition_geofencing_etat` alignée (`mdi:shield-check`).
- **Documentation gouvernée** : ajout `v09_2_3.md` + note prospective `zigbee_reseau.md`.

**Intention :**
- Harmoniser l’ergonomie Réglages (planning ECS).
- Assumer un menu Navigation “expert” complet.
- Supprimer les couleurs décisionnelles des actions volets (neutralité UI).

---

## 🧠 ARSENAL HA — v9.2.5 — STABLE — 2026-02-18  
**Tags :** ui, diagnostics, reglages, templates, climatisation, robustesse

**Signal net :**
- **Industrialisation des Diagnostics** : retrait massif des pavés `markdown` Jinja au profit de cartes statut 72px (Chauffage / Clim / ECS / Aération) + titres uniformisés “Diagnostics X”.
- **Socle templates Diagnostics enrichi** : base dédiée Chauffage + templates spécifiques Climatisation / ECS (cartes compactes réutilisables).
- **Réglages homogénéisés** : titres alignés “Réglages X” + bascule ponctuelle `entities` → `tile` (contrôles natifs, plus lisibles).
- **Climatisation durcie** : script `execution_mode_cible` sécurisé (lecture explicite `states('climate.clim')` + garde-fous `unknown/unavailable`).
- **Changelog complété** : ajout versionné v9.2.4.

**Intention :**
- Remplacer le diagnostic narratif par un diagnostic structuré, lisible, canon Arsenal.
- Unifier la grammaire visuelle (Diagnostics / Réglages).
- Éviter toute décision basée sur un état HVAC non fiable.

---

## 🧠 ARSENAL HA — v9.2.6 — STABLE — 2026-02-19  
**Tags :** ui, diagnostics, chauffage, ouvertures, pluie, vicare, robustesse

**Signal net :**
- **Diagnostics Éclairage industrialisés** : disparition des blocs markdown “Simulation” au profit de grilles 3 colonnes homogènes (status_72_on_off + socle_info_72).
- **Chauffage — Diagnostics durcis** : refactor profond des templates (objet `variables.diag` / `variables.diagnostic`) → catégorisation explicite (ok/warn/ko/info/indisponible), couleurs pilotées par type, labels normalisés.
- **Ouvertures — Icônes dynamiques** : intégration des états temporisés (grâce) via `mdi:timer-sand` + variants ouverts/fermés cohérents (lecture pure, sans impact décisionnel).
- **Pluie & ViCare — Fallback unifié** : factorisation Jinja via ancres (`this.entity_id` → source) + suppression `default_entity_id` → robustesse homogène des capteurs locaux.
- **ViCare Gaz refactorisé** : rationalisation des templates (périodique / total) en remplacement des anciens fichiers segmentés.

**Intention :**
- Rendre les diagnostics 100 % structurés (plus aucun rendu narratif lourd).
- Centraliser la logique d’étiquetage / couleur côté templates (UI déterministe).
- Uniformiser tous les fallbacks “_local” (pluie, électricité, gaz) pour éviter les états incohérents après indisponibilité API.
- Améliorer la lisibilité opérationnelle des ouvertures temporisées sans toucher aux invariants métier.

---

## 🧠 ARSENAL HA — v9.2.7 — STABLE — 2026-02-18  
**Tags :** ui, factorisation, meteo, thermique, sante, robustesse, imprimerie

**Signal net :**
- **Factorisation Lovelace massive** : disparition des blocs markdown/auto-entities monolithiques au profit d’`includes/cartes/*` et `section_headers/*` gouvernables (Météo Min/Max, Diagnostics thermique, Clim, ECS, Zigbee, Batteries, Imprimerie, Déshumidificateur).
- **Diagnostics Thermique Chauffage industrialisés** : décomposition en cartes dédiées (interprétation, inertie, oscillateur, contexte…) → maintenance fine, lisibilité accrue.
- **`sensor.temperature_moyenne_maison` contractuel** :
  - renommage + normalisation,
  - seuils calculés exposés en attributs (`seuil_chauff_on`, `seuil_clim_on`),
  - couleur Arsenal en attribut (`arsenal_bg`),
  - alignement customize + recorder.
- **Pluie & Santé durcies** :
  - fallback numérique explicite sur capteurs pluie locaux,
  - parsing robuste sommeil Withings (regex + gestion chaînes vides).
- **Template chauffage (`*_courbe_diag_72`) renforcé** :
  - normalisation `kind`,
  - fallback explicite,
  - couleurs strictement conformes à la charte Arsenal.

**Intention :**
- Éliminer les “monolithes UI” au profit de briques réutilisables, diffables et gouvernables.
- Transformer la température moyenne maison en **KPI thermique central contractuel**.
- Durcir les pipelines capteurs (météo / santé) face aux sources intermittentes.

---

## 🧠 ARSENAL HA — v9.4 — RECONSTRUCTION POST-ROLLBACK — 2026-02-23  
**Type :** G4 — Consolidation stratégique  
**Tags :** resilience, aeration_v3, volets_pluie, architecture, canonisation, timers, refactor_majeur

**Signal net :**
- **Résilience canonisée** : script unique `resilience_integration_recover` + backoff réel via timers dédiés → suppression totale des `time_pattern` et logiques anti-spam implicites.
- **Intégrations structurées** : reload événementiel homogène (Netatmo, ViCare, Overkiz, SwitchBot, Airstage, Zigbee2MQTT, Synology, HomeKit) avec condition `systeme_stable`.
- **Capteurs système consolidés** : centralisation `age_donnees_integrations` + `etat_integrations`, fin des fragments `age_des_donnees/*`.
- **Aération V3 PRO atomique** : pipeline découpé (M1→M5), timers explicites, guard anti-zombie renforcé, séparation stricte détection / décision / action / analyse.
- **Volets pluie industrialisés** : capteurs décisionnels dédiés + automatisation métier + templates UI 72 intégrés au socle.
- **Nettoyage structurel massif** : suppression anciens reload, ancien `aeration.yaml`, logs zigbee, duplications diverses.
- **Secrets rationalisés** : alignement `*_entry_id`, suppression doublons obsolètes.

---

## 🧠 ARSENAL HA — v9.5 — STABLE — 2026-02-XX  
**Tags :** aeration, anticipation_meteo, chauffage, integrite, ui, architecture  
**Signal net :**
- Aération : M2 blindé + ΔT 100 % paramétrable (seuils & durées), fin des incohérences fantômes.
- Chauffage : module Anticipation météo intégré au cœur décisionnel (confort différé si favorable).
- Intégrité : invariants automatiques sur seuils/prolongations (impossible de configurer incohérent).
- UI : diagnostic chauffage refactoré (anticipation intégrée), suppression includes legacy.
- Documentation : hiérarchie v9 rationalisée, fin du modèle en_cours.

---

## 🧠 ARSENAL HA — v9.6 — STABLE — 2026-02-27  
**Tags :** ouvertures, aeration, chauffage, alarme, observabilite, normalisation  
**Signal net :**
- Ouvertures : migration totale vers `contact_*` (N1/N2 canonique), capteurs “avec délai” fiabilisés (anti faux positifs reboot, cohérence timer).
- Aération : pipeline M1–M6 consolidé (fermeture stable canonique, M5 sécurisé, déclenchement M1 unifié).
- Chauffage : triggers rationalisés — alignement exclusif sur `fenetre_ouverte_maison_avec_delai` (fin recalculs parasites).
- Alarme : alignement structurel sur couche `contact_*`, sans dérive métier.
- Système : observabilité étendue (internet / stats) — couche purement diagnostic.

---

## 🧠 ARSENAL HA — v10 — STABLE — 2026-03-XX — Ouvertures / Aération / Anti-zombie
**Tags :** ouvertures, aeration, chauffage, temporalite, robustesse, anti_zombie, architecture  
**Signal net :**
- Fin de grâce explicitée (writer unique) : booléens `*_grace_echue` → causalité exclusivement portée par `timer.finished`.
- Qualification d'ouverture refondée : marqueurs métier explicites + `binary_sensor.ouverture_qualifiee_maison` → fin des confirmations tardives.
- Temporalité thermique canonisée : généralisation `as_timestamp`, calculs bornés, hiérarchie stricte `analyse < blocage`, M6 refondu.
- Neutralisation des traces datetime : remise à zéro explicite des `input_datetime` → fin des états orphelins post-reboot.
- Anti-zombie renforcé (M0) : détection blocages orphelins, cohérence enveloppe / timers / traces.
- Pipeline blocage enrichi : déclenchement sur `ouverture_qualifiee_maison` → gestion déterministe des réouvertures (M5).
- Observabilité étendue : bandeau de stabilité + outillage diagnostic.

---

## 🧠 ARSENAL HA — v10.3 — STABLE — 2026-03-XX
**Tags :** infrastructure, ecs, vacances, eclairage, vicare, simplification, robustesse  
**Signal net :**
- Infrastructure : suppression complète de Pyscript → migration intégrale vers scripts natifs HA, élimination d'un custom component.
- ECS : timestamp de début de cycle → fiabilisation des offsets, refactor logs + capacité sauvegardes JSON étendue.
- Mode vacances : nouveau pipeline préconfort dédié (helpers + capteurs + automation) → gouvernance explicite des fenêtres, suppression ancien mécanisme.
- Vicare : capteur + alerte gateway → détection explicite des pertes de connectivité.
- Éclairage garage : capteur d'autorisation métier + alignement UI (template + couleurs canoniques).
- Documentation : archivage versionné des changelogs v10.x, suppression journaux internes non versionnés.

---

## 🧠 ARSENAL HA — v10.7 — STABLE — 2026-03-XX
**Tags :** ouvertures, zigbee, mouvements, aeration, chauffage, ui, documentation, robustesse  
**Signal net :**
- Ouvertures : généralisation redondance Zigbee (`_1/_2`) + fusion événementielle, harmonisation schéma `contact_<zone>_<type>` sur toutes les couches, extension porte d'entrée full stack.
- Mouvements : couche N2 agrégée par zone (`binary_sensor.mouvement_<zone>`) → découplage total des automatisations des capteurs physiques.
- Éclairage / Alarme : migration vers capteurs agrégés → robustesse accrue face aux défaillances Zigbee.
- Aération : mémoire monotone ΔT de cycle (M3) + neutralisation systématique des artefacts fin de cycle (M4).
- Chauffage : refonte normative des contrats capteurs (N1 / structurants / stabilisation), recadrage `chauffage_autorisation_cible`.
- UI : observabilité chauffage enrichie (poêle, météo) + harmonisation palettes barres (opacité 0.2).
- Système : métriques séjour (ΔT, CO₂) + capteur uptime + rétention recorder 30 jours.
- Documentation : restructuration massive (contrats extraits, nettoyage obsolètes, archivage v10.4–v10.7).

---

## 🧠 ARSENAL HA — v10.8 — STABLE — 2026-03-11
**Tags :** ouvertures, redondance, zigbee, architecture, automatisations, templates, robustesse  
**Signal net :**
- Ouvertures : passage last-valid-state (v2.0) → moteur de corroboration temporelle (v2.2) avec quarantaine et inhibition système.
- Ouvertures : séparation stricte `observed_event` / `business_state` / `reconciliation_status` → fin des états ambigus.
- Ouvertures : politique asymétrique fail-safe — `off` immédiat, `on` soumis à corroboration → suppression des faux positifs Zigbee.
- Ouvertures : fenêtres de corroboration + statuts `divergent`, `quarantine`, `inhibited`.
- Templates : refonte auto-paramétré (`this.entity_id`) + ancres YAML → suppression logique inline par capteur, externalisation totale de la décision.
- Automations : moteur centralisé de réconciliation → pilotage timers, contextes (`input_text`) et timestamps.
- Helpers : contextes de réconciliation, timestamps de transition et timers dédiés par capteur.
- Diagnostic : alignement `reconciliation_status` v2.2 + états étendus (`quarantine`, `inhibited`).
- UI : navigation dynamique pilotée par l'état système → suppression des couleurs statiques.
- Infrastructure : nettoyage anciens diagnostics globaux + simplification architecture templates.

---

## 🧠 ARSENAL HA — v10.9 — STABLE — 2026-03-12
**Tags :** ouvertures, scripts, meteo, ui, refactor, structure, nettoyage  
**Signal net :**
- Ouvertures : moteur de réconciliation → orchestrateur pur, logique métier extraite vers 5 scripts spécialisés, automation réduite au routage.
- Scripts : module dédié `reconciliation_redondance` (traitement source, expiration, inhibition, levée, application).
- Météo : KPI température min/max journaliers fusionnés → exploitation directe en UI.
- Couleurs météo : reclassement structurel sans modification fonctionnelle.
- Diagnostic : simplification résumé redondance → retrait statut métier ligne `A/B`, séparation UI / diagnostic.
- Zigbee : simplification template reload → réutilisation variable locale, suppression redondance.
- Documentation : purge changelogs v6/v7 + refonte historique en phases d'inflexion.
- Timers : nettoyage cosmétique global sans impact fonctionnel.

---

## 🧠 ARSENAL HA — v10.9.1 — STABLE — 2026-03-12
**Tags :** ouvertures, ui, nettoyage, semantique, normalisation  
**Signal net :**
- Ouvertures : clarification sémantique `aeration_confirmee` → renommage automation (rôle garantie de cohérence, non clôture d'épisode).
- Réconciliation : normalisation typographique aliases (`Réconciliation`, `Résilience`) sur automations et scripts.
- UI : libellés contacts séjour → identifiants minimalistes (`1–4`), suppression cartes météo min/max héritées.
- Système : nettoyage global sans impact fonctionnel (moteurs décisionnels et pipeline aération inchangés).

---

## 🧠 ARSENAL HA — v10 (consolidation finale) — STABLE — 2026-03-XX — Système contractuel / Viessmann
**Tags :** architecture, contrats, meteo, chauffage, eclairage, viessmann, ui, robustesse  
**Signal net :**
- Architecture : transformation en système contractuel, déterministe, boot-safe et découplé → documentation prescriptive.
- Contrats : éclatement des monolithes en sous-domaines (climatisation, météo, ouvertures, éclairage, pannes) + création contrats alarme et diagnostic.
- Viessmann : promotion corpus ADR en architecture cible active + documents de migration.
- Météo : modèle déterministe validation / fallback / TTL / abstention → fin des états persistants non bornés.
- Température : consolidation intérieure/extérieure TTL 30 min + triggers temporels → mémoire strictement conditionnée.
- Éclairage garage : pivot vers mesure physique (`lux < seuil`) → suppression heuristiques saison/météo + exposition UI du seuil.
- Boiler : capteurs bridge local (état dégradé, feedback commande) + migration hors Vicare.
- Alarme : signal métier `ouvrants_entree` → découplage total des capteurs physiques.
- Automatisations : triggers `homeassistant.start` + garde `systeme_stable` → reconvergence post-boot généralisée.
- UI : contrôle luminosité garage + nettoyage blocs clim/aération obsolètes.
- Documentation : corpus UI couleurs, refonte socles UI status, dette technique, pré-changelog v11.
- Nettoyage : contrats legacy, capteurs Vicare, helpers obsolètes et documentation non gouvernée supprimés.

---

## 🧠 ARSENAL HA — v11 — STABLE — 2026-03-23
**Tags :** boiler, ecs, chauffage, climatisation, transactionnel, local, execution, robustesse  
**Signal net :**
- Boiler : exécution transactionnelle (request_id + ACK) → validation obligatoire (`applied`), suppression complète ViCare, souveraineté locale totale.
- ECS : refonte modulaire transactionnelle sur température réelle post-inertie + température max de cycle → autocorrection physique des offsets, écriture centralisée via `ecs_appliquer_consigne_bridge`.
- Chauffage : vérité interne Arsenal réaffirmée, script unifié `chauffage_appliquer_consigne` + verrou ACK, courbe de chauffe migrée en transactionnel (MQTT + ACK corrélé).
- Climatisation : moteur résilient post-condition + retry contrôlé, séparation orchestrateur / exécution, helpers dédiés (retry, compteur, état échec).
- Alarme : automation centrale v3 → exécution `restart` + garde `systeme_stable`.
- Éclairage garage : recalage nocturne + formalisation contractuelle de l'action physique.
- Système : capteurs transactionnels boiler (ACK, heartbeat, brûleur), helpers request_id, domaine `counter` introduit.
- Recorder / UI : nettoyage massif entités obsolètes + restructuration dashboard système.
- Documentation : refonte chauffage/ECS transactionnel + contrats boiler, ECS pipeline et recorder.

---

## 🧠 ARSENAL HA — v11.1 — STABLE — 2026-03-25
**Tags :** systeme, panne, ecs, reseau, netatmo, boiler, ui, normalisation  
**Signal net :**
- Système : contexte explicite (panne secteur, campagne réseau, stabilité) → conditionne tout comportement nominal.
- Panne secteur / réseau : sous-système structuré (helpers, timer, compteur, pipeline de remédiation cadencé) + orchestration réseau globale → fin des automations Netatmo concurrentes.
- ECS : transactionnel vérifié sous contexte système → inhibition nominale en régime dérogatoire, clarification guard de démarrage.
- Aération : persistance boot durcie + suppression massive `logbook.log` sur tout le pipeline.
- Chauffage : nettoyage traces logbook diagnostic et décision centrale.
- Boiler bridge : capteurs métier ajoutés (modulation brûleur, erreur récente, santé bridge, couleur modulation).
- UI : refonte `button_card_templates/` en architecture déclarative (`socles` / `génériques` / `dashboards`), introduction `carte_timer_status` et `carte_base_v2`, suppression variantes redondantes.
- Dashboard système : synthèse ECS remplacée par lecture santé boiler bridge.
- Recorder / logbook / documentation : nettoyage structurel, recentrage entités métier observables, invariants ECS mis à jour.

---

## 🧠 ARSENAL HA — v11.1.1 — STABLE — 2026-03-25  
**Tags :** chauffage, boiler, verite, contrats, ui, normalisation  
**Signal net :**
- Chauffage : bascule complète en vérité chaudière → `programme_chauffage` et consigne appliquée dérivés du `boiler_heating_setpoint`, fin de toute reconstruction locale.
- Chauffage : abandon de la mémoire décisionnelle comme source → les capteurs deviennent des lectures du réel, plus des projections Arsenal.
- Chauffage : introduction assumée de l’état `Inconnu` → signal explicite des désynchronisations ou influences externes.
- Chauffage : stabilisation des dérivations (tolérance flottante) + disponibilité alignée sur le bridge → capteurs cohérents avec la réalité système.
- Contrats : correction conceptuelle majeure → passage de “frontière d’exécution” à “cohérence d’exécution”, séparation nette logique / physique.
- Contrats : repositionnement des capteurs chauffage comme interfaces de lecture réelle.
- Boiler : affirmation du bridge comme source unique de vérité exposée → Arsenal cesse toute reconstruction thermique.
- UI : correction sémantique ACK → passage en logique statut (`socle_status_72`), clarification du cycle transactionnel (accepted ≠ applied).
- Documentation : alignement complet des contrats chauffage avec le modèle boiler bridge.
- Infrastructure : normalisation changelog v11 + nettoyage mineur sans impact fonctionnel.

---

## 🧠 ARSENAL HA — v11.1.2 — STABLE — 2026-03-26  
**Tags :** climatisation, alarme, boiler, correction, normalisation, robustesse  
**Signal net :**
- Climatisation : correction critique d’un `binary_sensor` invalide (`seuil_extinction_heat_atteint`) → passage valeur numérique → condition booléenne réelle, rétablissement du seuil OFF.  
- Climatisation : fiabilisation complète des capteurs seuils (COOL / HEAT / DRY) → suppression des conversions `float(default)`, introduction guard `unknown/unavailable`, fin des faux positifs silencieux.  
- Climatisation : nettoyage structurel templates → suppression `default_entity_id`, homogénéisation Jinja, recentrage strict sur logique booléenne.  
- Alarme : externalisation de la temporalité du blocage d’armement → suppression logique locale (`delay`), adoption `timer.blocage_armement_auto` comme mécanisme canonique.  
- Alarme : introduction invariant structurel blocage ↔ timer + watchdog dédié → détection et correction minimale des incohérences (fin des blocages orphelins).  
- Boiler : alignement complet du contrat MQTT avec l’implémentation réelle → suppression modèle confort/réduit/programme, unification `set_temperature`, clarification ACK et payload.  
- Boiler : enrichissement télémétrie (modulation brûleur) + clarification frontière → chaudière = réalité technique, Arsenal = sémantique métier.  
- Documentation : structuration massive des contrats climatisation (besoins, autorisations, blocages, cohérence, décision, seuils) → disparition des zones grises.  
- Documentation : refonte contrats alarme (blocage, watchdog, diagnostic) → séparation stricte diagnostic vs correction structurelle.  
- Système : nettoyage silencieux global (scripts, automations, incohérences diffuses) sans impact fonctionnel visible.  

---

## 🧠 ARSENAL HA — v11.1.3 — STABLE — 2026-03-27
**Tags :** chauffage, boiler, execution, contrats, normalisation, determinisme  
**Signal net :**
- Boiler : formalisation du socle transactionnel → contrats ACK, script exécutif et frontière MQTT ; le bridge devient la frontière contractuelle entre logique Arsenal et réalité physique.
- Chauffage : introduction du guard `boiler_bridge_online` dans la décision centrale → point d'entrée canonique de la capacité d'exécution pour tout le domaine chauffage.
- Chauffage : propagation de la condition bridge dans les automations (application courbe + démarrage) → fin de toute exécution hors capacité physique réelle.
- Chauffage : séparation stricte domaine physique Viessmann / domaine d'apprentissage Arsenal → `input_number` alignés sur les bornes réelles, auto-ajustement limité au sous-domaine contrôlé, zéro retour progressif.
- Chauffage : capteurs de suggestion refondus → propagation native `unknown/unavailable`, suppression des `float(default)` implicites, blocage hors domaine avec attributs diagnostics.
- Climatisation : GUARD `mode: single → restart` → idempotence réelle, zéro événement perdu.
- Notifications : `notification_envoyer_avance` sécurisé → validation service, résolution stricte `extra`, suppression des comportements implicites silencieux.
- Système : suppression des plans `evolutions_futures/` absorbés par l'implémentation → corpus documentaire strictement aligné sur l’implémentation réelle.

---

## 🧠 ARSENAL HA — v11.1.4 — STABLE — 2026-03-28
**Tags :** retry, transactionnel, robustesse, alarme, diagnostic, contrats, normalisation  
**Signal net :**
- Chauffage / ECS : déploiement du retry transactionnel comme couche externe de résilience → infrastructure complète (helpers, timers, pipeline 4 automations par domaine), aucune logique de retry dans les scripts exécutifs, invariant ACK préservé.
- Alarme : watchdog rebranché sur déclencheur structurel (`binary_sensor.blocage_armement_incoherent`) → fin de la stabilisation par `delay` interne, alignement strict diagnostic → action.
- Boiler / Alarme : normalisation kebab-case des contrats (`CONTRAT_*.md` → `socle_transactionnel.md`, `mqtt_ack_ha.md`, `script_executif.md`, `51_ouvrants_entree.md`, `90_ui.md`) → fin du suffixe redondant avec le dossier parent, aucun changement fonctionnel.

---

## 🧠 ARSENAL HA — v11.1.5 — STABLE — 2026-03-29
**Tags :** presence, mobile, alarme, high_accuracy, securite, templates  
**Signal net :**
- Présence : introduction du sous-système High Accuracy mobile contextuel → capteur d'approche, timer anti-spam GPS, canal unifié `script.envoi_commande_mobile`, contrat dédié encadrant le signal probabiliste hors décision centrale.
- Alarme : désarmement basé sur présence réelle fiabilisé → réduction des faux négatifs à l'entrée domicile.
- Templates : écarts de consigne migrés vers `availability:` natif → suppression des fallbacks `unknown/unavailable` dans `state:`, propagation correcte des indisponibilités.

---

## 🧠 ARSENAL HA — v11.1.6 — STABLE — 2026-03-30
**Tags :** zones, presence, securite, aeration, architecture, cleanup  
**Signal net :**
- Architecture : introduction du domaine spatial `zone` comme brique de premier rang Arsenal (`zone: !include_dir_merge_list zones/`) → passage d'un géofencing implicite à un socle spatial explicite et contractuel, contrats `zones.md` + `structure_includes/zones.md` ajoutés.
- Aération : suppression complète du sous-système de notifications (4 booleans + 4 automations + 1 datetime) → l'aération redevient un domaine purement informatif.
- Aération : ancrage temporel via `sensor.periode_meteo` (`'nuit'`) en remplacement du hardcode `now().hour >= 22 or < 9` → fin d'une dépendance fragile au mur d'horloge.

---

## 🧠 ARSENAL HA — v11.1.7 — STABLE — 2026-04-XX
**Tags :** presence, volets, pluie, garage, netatmo, bluetooth, data_driven, sensors, decision, refactor_majeur  
**Signal net :**
- Bascule data-driven généralisée : sensors porteurs de vérité métier, scripts réduits à des exécutants purs, automations cantonnées à l'orchestration → externalisation totale des décisions sur volets/pluie, présence, garage.
- Volets / pluie : pipeline décomposé en `template sensor → automation → script` avec politiques contractuelles asymétriques exposées en attribut (`sejour_protection_totale` vs `chambres_conditionnelles`) → fin des branches conditionnelles dans le script exécutif.
- Présence : trigger natif `platform: zone` sur `zone.approche_securite` en remplacement des `binary_sensor.approche_*` intermédiaires → déclenchement structurel aligné sur le modèle Home Assistant natif.
- Système : sous-système diagnostic Netatmo / Bluetooth complet (scores WiFi/RF agrégés, alertes `*_degrade` et `connectivite_ko`, customize, groupes, dashboard) → couche "qualité du monde réel" formalisée.
- Cleanup massif : corrections en lot de références d'entités inexistantes (Zigbee LQI, point de rosée, BSSID, chauffage retry timer, batteries SwitchBot, déshumidificateur) → réduction silencieuse de la dette de cohérence.

---

## 🧠 ARSENAL HA — v12.0.0 — DURCISSEMENT ARCHITECTURAL — 2026-04-XX
**Tags :** architecture, climatisation, meteo, vacances, vmc, bssid, eclairage, integrite, durcissement, refactor_majeur  
**Signal net :**
- Pattern "verrou d'admissibilité" généralisé (climatisation HEAT/COOL/DRY) → l'exécution directe sans admissibilité devient contractuellement interdite, séparation stricte besoin admissible / exécution.
- Météo : monolithes `jardin.yaml` (température + humidité relative) remplacés par pipelines contractuelles complètes (sources validées → cible robuste → diagnostic fusion → façade), EWMA orchestré, contrats `axe_temperature_jardin` et `axe_humidite_relative_jardin` formalisés.
- Mode Vacances : passage d'un booléen plat à un socle quatre composantes (calendrier, demande, effectivité, intégrité) → fin de la vérité plate.
- VMC : reconstruction de la vérité depuis les deux relais physiques `switch.vmc_l1/l2`, déclassement explicite du booléen UI, watchdog et capteur de cohérence introduits.
- Système : introduction des capteurs d'intégrité des réglages (`integrite_reglages/`) → un état système n'est exploitable que s'il est explicitement valide, validation explicite en prérequis à l'exécution.

---

## 🧠 ARSENAL HA — v12.1 — STABLE — 2026-04-XX
**Tags :** chauffage, preconfort, vacances, decision_centrale, diagnostic, meteo_interieure, ui, dashboard  
**Signal net :**
- Chauffage : refonte majeure du pré-confort retour Vacances → pipeline complet (orchestrateur + cycle + 3 template sensors), sortie du domaine `modes` vers `chauffage`, exception contractuellement explicite au comportement Vacances standard.
- Décision centrale : hiérarchie diagnostique étendue de 5 à 9 niveaux (`chauffage_raison_calculee` + `chauffage_mode_calcule`) → ordre d'évaluation revu, condition aération renforcée (`episode_en_cours AND aeration_confirmee`), nouvelle raison `pre_confort_vacances`.
- Météo intérieure : nouveau domaine pipeline multi-capteurs (sources → consolidation → stabilisation → façade) sur température et humidité relative, contrats formalisés, remplacement des `backup_zigbee.yaml`.
- Dashboard système : convention binaire `alert` / `off` généralisée → suppression systématique des états intermédiaires sur les capteurs d'agrégation.

---

## 🧠 ARSENAL HA — v12.1.1 — STABLE — 2026-04-XX
**Tags :** chauffage, deshumidificateur, meteo, jardin, ewma, humidite, robustesse, normalisation  
**Signal net :**
- Température jardin : durcissement contractuel du pipeline EWMA v1.2 → `float(none)` au lieu de `float(0)` (fin de la fabrication silencieuse de S(t-1)), qualification explicite de S(t-1) en précondition CAS 3, CAS 2bis de reseed de secours, gardes défensives multiples, sentinelle `-20` propagée jusqu'à `unavailable` sur la façade.
- Déshumidificateur : passage des automations on/off en strict événementiel (suppression du polling et de `systeme_stable` en trigger) → suppression de `guard.yaml` et `logique.yaml`, nouveau `demarrage_recommande.yaml`, validation des prérequis de sécurité dans `forcer_etat.yaml`.
- Chauffage : rappel décisionnel sur `boiler_bridge_online` (montée uniquement) couvre l'espace décisionnel bloqué pendant la déconnexion bridge, bypass override opérateur sur l'anti-rebond géoloc formalisé.
- Humidité relative intérieure : pipeline stabilisation v1.1 (fraîcheur mémoire par zone, double TTL 1800 s nominal / 7200 s post-boot), états passés en valeurs numériques arrondies.

---

## 🧠 ARSENAL HA — v12.2 — STABLE — 2026-04-09
**Tags :** transactionnel, switchbot, deshumidificateur, boiler, guard, bots, esphome, ble, refactor_majeur  
**Signal net :**
- Généralisation du modèle transactionnel `request → execution → guard → verdict → trace` à tous les actionneurs physiques (SwitchBot, déshumidificateur, boiler) → socle `transactions_bots/` multi-domaines extensible sans duplication, contrat `switchbot_transactionnel.md`.
- Déshumidificateur : rupture architecturale → suppression des automations monolithiques on/off, pipeline structuré 6 automations + script d'application pur + script guard comme seul juge de vérité post-commande, contrat `deshumidificateur_guard.md`.
- Boiler : exposition HA du guard (cohérence bridge + fraîcheur diagnostics) via template sensor `guard_stale` et 4 cartes synthèse, contrat `guard_exposition_ha.md`.
- ESPHome : scan BLE agressif activé sur proxies 2/3/4 (window = interval = 1100 ms, active=true) → charge radio accrue assumée en échange de latence réduite et stabilité bots.
- Documentation : introduction du système d'étiquettes Arsenal (automatisations, capteurs, helpers, scripts, palette UI) → base normative pour audit et tooling.

---

## 🧠 ARSENAL HA — v12.2.1 — STABLE — 2026-04-XX
**Tags :** invariants, vacances, deshumidificateur, ui, projection, verite_metier, normalisation, palette  
**Signal net :**
- Invariants formalisés et rendus systématiques → la fin d'une contrainte temporelle est un trigger de premier ordre (timers déshumidificateur en triggers), l'UI lit exclusivement la vérité métier (jamais la projection ni la source physique brute), une condition exprime un état atomique indépendant et ne réplique pas le trigger.
- Vacances : scission `actions.yaml` en `application_debut.yaml` + `application_fin.yaml`, enrichissement normatif des automations de projection avec périmètre négatif explicite → consolidation de la séparation projection (`input_select.mode_maison`) / vérité métier (`binary_sensor.vacances_actives`) établie en v12.2.
- Déshumidificateur : scission `retry.yaml` en `retry_on.yaml` / `retry_off.yaml`, conditions `template` remplacées par `state` atomiques, timeout guard porté de 35 s à 125 s (alignement empirique sur latence ACK SwitchBot réelle).
- UI : `carte_mode_maison` corrigée → `socle_toggle` (interactif) → `socle_status` (lecture seule) sur `binary_sensor.vacances_actives`, notifications climatisation rebranchées sur `sensor.clim_mode_local` au lieu de `climate.clim` brut, palette structure alignée (info bleu canonique, vacances actives vert au lieu de jaune).
- Pipeline météo jardin : 4 fichiers renommés selon `physical quantity first, functional qualifier second, zone last` → chaque fichier porte le nom de l'entité qu'il produit, pas la famille YAML.

---

## 🧠 ARSENAL HA — v12.2.2 — STABLE — 2026-04-XX
**Tags :** invariants, vacances, chauffage, contexte_parametre, autorisation, simulation_presence, lovelace, outillage_externe, robustesse  
**Signal net :**
- Nouveau pattern architectural : **contexte = transformation réversible d'un paramètre métier** → trois propriétés obligatoires (réversibilité avec sauvegarde + sentinelle, idempotence reconnaissant son propre état, encapsulation dans un script dédié portant la transaction). Premier emploi : adaptation contextuelle de la consigne réduite chauffage pendant les vacances (`script.vacances_adapter_consigne_reduite` / `script.vacances_retirer_consigne_reduite`), réutilisable pour toute paire (contexte, paramètre).
- Moteur d'autorisation extrait dans un capteur canonique → `binary_sensor.simulation_presence_autorisee` remplace trois conditions `or` dupliquées dans les automations de simulation de présence (entrée, garage, chambre parents), alignement sur le pattern du climatisation admissibility lock.
- Invariant d'exécution explicité : **tolérance au démarrage** → toute automation consommant un état métier au boot absorbe une phase de stabilisation, application via `delay: "00:00:20"` conditionné au trigger `homeassistant.start` sur les automations `application_debut` / `application_fin` du domaine Vacances.
- Convention UI généralisée : ~25 dashboards Lovelace ramenés à la forme minimale `views: - badges: cards:`, métadonnées sidebar centralisées dans `lovelace/dashboards.yaml` → fin d'un facteur de désynchronisation silencieuse.
- Standard d'outillage externe formalisé : verrou d'exécution + détection d'idempotence + stratégie de rollback pour scripts critiques hors Arsenal → premier emploi sur `update_from_latest_backup.sh` (Termux), grille de revue pour les futurs scripts d'import/export/migration/déploiement.

---

## 🧠 ARSENAL HA — v12.3 — ÉLARGISSEMENT CONTRÔLÉ — 2026-04-XX
**Tags :** nas, imprimerie, outils_externes, ups, shutdown, logbook, system_log, alarme, principes_generaux, refactor_majeur  
**Signal net :**
- Ouverture d'un nouveau type de domaine : la **supervision d'outils externes**, avec patron stratifié réutilisable (mesures → état → santé par axe → santé synthèse → alerte) → premier emploi sur le NAS Imprimerie (9 capteurs `nas_*`, automation `alerte_nas`, dashboard dédié, contrat `outils_externes/nas_imprimerie/monitoring.md`). Règle : un capteur ne saute jamais une couche, l'UI ne consomme que la synthèse et l'alerte.
- Fermeture de la boucle UPS : politique d'arrêt HA déclarée et exécutée → `binary_sensor.critere_ups_sur_batterie` comme critère canonique, automation `ha_shutdown_ups` (seuil + délai + action), chaîne `sensor.ups_*` consolidée, dashboard dédié, contrat `ups_arret_ha.md`. Fin de la coupure implicite à l'extinction de l'UPS.
- Bifurcation du contrat journalisation → `logbook.md` v2.1 (narratif fonctionnel destiné à l'humain) et `system_log.md` v1.1 (technique destiné à l'opérateur et au diagnostic) deviennent jumeaux et mutuellement exclusifs, chacun avec sa règle d'admission ABC. Impact immédiat : suppression du `system_log.write` d'abstention dans le script de fin de vacances.
- `principes_generaux.md` promu au rang de **recueil normatif des invariants universels d'Arsenal** → passage d'un document monothématique (robustesse au rechargement YAML) à un document de version dont les instanciations plateforme (HA, MQTT, shell) sont traitées dans des documents dédiés qui citent les principes.
- Alarme : réécriture de tous les en-têtes au format contractuel canonique (🗂️ COUCHE, 🧱 TYPE, 🔍 NIVEAU DE CONFIANCE, 🎯 RÔLE, 📡 SOURCE, ⚙️ LOGIQUE, 🔗 SATELLITE) → alignement opposable sans changement de logique, plus retouche sémantique sur le pipeline humidité intérieure (`'unknown'` littéral → `none` natif).

---

## 🧠 ARSENAL HA — v13 — STABLE — 2026-04-XX
**Tags :** bouclage_ecs, visite, decouplage, bluetti, panne_secteur, imprimerie, ui, layout_card, navigation, refactor_majeur  
**Signal net :**
- Bouclage ECS : changement de paradigme → modèle thermique opportuniste + présence remplace modèle plage horaire + présence (contrat v2.1.2), `binary_sensor.bouclage_autorise` conserve son nom mais sa sémantique est entièrement remplacée. Helper renommé (`bouclage_plage_active` → `bouclage_auto_active`), suppression des `input_datetime` de plage horaire, seuils ON/OFF dynamiques exposés en UI.
- Visite : découplage complet du bouclage ECS → retrait de toutes les actions `switch.prise_bouclage` (activation, désactivation, securite_reboot, notification), section Énergie supprimée du contrat visite, invariant I5 reformulé. Migration UI de la carte Mode Visiteur du dashboard alarme vers le dashboard modes.
- Nouveau domaine Bluetti : 7 template sensors stratifiés (`secteur_present`, `sortie_ac_active`, `sur_batterie`, `batterie_faible`, `batterie_critique`, `alerte_active`, `sante_synthese`), automation d'alerte panne secteur, contrat dédié, carte de supervision système → application du patron outils externes établi en v12.3.
- Migration UI navigation : `type: grid` / `horizontal-stack` → `custom:layout-card` sur toutes les barres de navigation (météo, imprimerie, voiture), ressource JS ajoutée, suppression définitive de `bouton_spacer.yaml` remplacé par `grid-template-columns` + `view_layout` déclaratif.
- Imprimerie : agrégation humidex par zone (administratif / atelier) via `carte_climat_zone`, refonte du bruit en `bruit_activite`, NAS factorisé en include partagé entre dashboard imprimerie et dashboard NAS, réorganisation arborescente `imprimerie/nas_*.yaml` → sous-dossier `imprimerie/nas/`.

---

## 🧠 ARSENAL HA — v13.1 — STABLE — 2026-04-XX
**Tags :** bssid, bouclage_ecs, ecs_petite_maison, decouplage, defense_profondeur, contrats, normalisation, maturite  
**Signal net :**
- BSSID : refondation architecturale → passage d'une garde globale ("un adulte dans Maison securite") à une **garde locale par source** avec couplage canonique strict source ↔ personne (`telephone_<prénom>_bssid_dynamic` → `person.<nom>`, une paire par adulte). Sources évaluées indépendamment, fusion après filtrage, défense en profondeur niveau sensor + garde résiduelle à l'écriture. Élimine la pollution silencieuse du référentiel (un BSSID observé par le téléphone d'une personne en déplacement ne pouvait plus être validé par la présence d'une autre au domicile).
- Bouclage ECS : séparation stricte état logique / état physique → fin de cycle manuel éteint le flag `bouclage_ecs_5_minutes_en_cours` **inconditionnellement**, switch `prise_bouclage` arbitré séparément (éteint uniquement si AUTO non autorisé), suppression de la dépendance d'AUTO au flag manuel → AUTO devient idempotent et autonome. Contrat `bouclage.md` v2.2.1.
- ECS Petite Maison : extraction complète en sous-domaine autonome → dashboards dédiés (`ecs-petite-maison-dashboard` + `reglages-ecs-petite-maison-dashboard`), sortie des dashboards Réglages ECS et Diagnostics ECS, templates de cartes spécialisés, capteur couleur dédié.
- ECS Petite Maison : changement de source canonique → `water_heater.petite_maison.current_temperature` avec validation `[20, 80] °C` remplace `sensor.petite_maison_bottom_tank_water_temperature` et son fallback `float(0)` → fin des valeurs `0.0 °C` post-restart, repli explicite vers la dernière valeur valide ou `unknown`. Contrat `cumulus_petite_maison.md` étendu.
- Templates UI : introduction de `carte_kpi_bleu` générique → remplace l'ad-hoc `nas_imprimerie_info` (supprimé), 5 cartes du dashboard NAS Imprimerie migrées. Nouveau contrat `ressources_lovelace.md`.

---

## 🧠 ARSENAL HA — v13.2 — STABLE — 2026-04-XX
**Tags :** sommeil, withings, snapshot, integrite_parametres, taxonomie, vmc, atomicite, conformite, imprimerie, regime_acoustique, refactor_majeur  
**Signal net :**
- Sommeil : refonte complète autour d'un **snapshot consolidé Arsenal** → rupture de la dépendance directe aux capteurs Withings, helpers Population A (`input_number.sommeil_derniere_nuit_*`), automations de consolidation et de détection nuit manquante, capteurs dérivés rebranchés via garde `sommeil_derniere_nuit_valide`, statistiques redimensionnées (1000/2000/4000 → 20/30/60 échantillons reflétant la cardinalité réelle), dashboard `sommeil-dashboard` dédié, contrat `sommeil.md`.
- Intégrité paramètres : taxonomie unifiée appliquée à 6 capteurs `parametres_invalides_*` (chauffage, VMC, déshumidificateur, éclairage, vacances, bouclage ECS) → patron normatif unique (state booléen + attribut `cause` priorisé + `helpers_indisponibles` + attributs par invariant), principe d'**indisponibilité stricte** (toute source `unknown/unavailable` rend l'invariant violé, pas d'optimisme silencieux), nouveau capteur `modes_maison`, contrat `parametres_invalides.md` centralisé.
- VMC : durcissement de la chaîne exécutive → capteur de demande purgé de toute mémoire d'état, scripts de bascule passés en `mode: single` avec `delay 200 ms` entre `turn_off` et `turn_on` (séquence atomique non interruptible), capteur de cohérence physique tolérant les transitoires < 2 s (`delay_off: 2 s`), automation `gestion_auto` réécrite (triggers restreints `on/off`, conditions `state` atomiques, garde explicite post-délai, branche `default` fail-safe), nouveau capteur de conformité décision.
- Déshumidificateur : capteur de conformité d'exécution observable (commande émise vs état physique observé), `request_source` alignés sur les noms canoniques des automations retry → suppression d'une dérivation héritée.
- Imprimerie : nouveau régime acoustique en pipeline 3 niveaux (numérique brut par machine → qualification → agrégation atelier), 3 contrats par machine (Komori, Bobst, Media), suppression de l'ancien `bruit_activite`. Éclatement du dashboard météo agrégé en 4 dashboards spécialisés (température, HR, HA, humidex), navigation 9 colonnes.

---

## 🧠 ARSENAL HA — v13.3 — STABLE — 2026-05-XX
**Tags :** cardio_nuit, sante, snapshot, baseline, reference_personnelle, respiratoire, sommeil, volets_pluie, recorder, etiquettes  
**Signal net :**
- Cardio nuit : nouveau sous-système complet → pipeline `mesure Withings → snapshot Arsenal → état qualitatif + delta baseline → anomalie binaire → confirmation de persistance → 3 capteurs couleur UI → dashboard dédié`. Application directe du pattern snapshot/interprétation établi pour le sommeil en v13.2, avec couche supplémentaire de **confirmation de persistance** sémantiquement distincte de la détection brute (`anormal` non confirmé → orange, confirmé → rouge). Saut sémantique : le système expose désormais un état physiologique interprété, plus seulement l'état brut.
- Couleur respiratoire : bascule vers référence personnelle → seuils absolus universels (11/17/20/23 rpm) remplacés par delta vs moyenne glissante 14 j, plage de validité explicite `[8, 30]` rpm, attributs diagnostic exposés (`reason` priorisé, `reference_7j/14j/30j`, `delta_14j`). Cohérence inter-domaines avec cardio. Point d'attention assumé : dérive lente de la baseline elle-même à instruire en v13.4+.
- Sommeil : sécurisation de la consolidation → triggers temporels de rattrapage (`06:00`, `09:00`) ajoutés au trigger événementiel, couvre les cas où la transition de `donnees_exploitables` survient avant le démarrage de HA ou échappe à la fenêtre de stabilisation. Contrat migré `contrats/sommeil.md` → `contrats/sante/sommeil.md` (cohérence avec `sante/cardio_nuit.md`).
- Volets pluie : correction de fiabilité → cibles alignées sur le nommage canonique `cover.<piece>` du registre HA (`cover.volet_enfant_a` → `cover.chambre_enfant_a`, etc.), logique décisionnelle et invariants préservés.
- Documentation : structuration par sous-domaines → `architecture/recorder.md` → `architecture/recorder/{contrat,fiche_decision}.md`, `architecture/etiquettes_*.md` → `architecture/etiquettes/{automatisations,capteurs,helpers,scripts}.md`, fichiers plats devenus domaines structurés. Allègement de `recorder.yaml` (suppression des blocs de commentaires détaillés Population A/B, doctrine portée par le contrat).

---

## 🧠 ARSENAL HA — v14 — STRUCTURELLE MAJEURE — 2026-05-XX
**Tags :** nomenclature, arborescence, contrats, gouvernance, voiture, autonomie, snapshot_atomique, cumulus_petite_maison, refactor_majeur, durcissement  
**Signal net :**
- Nomenclature canonique formalisée → préfixe numérique strict `00_*` à `19_*` sur tous les dossiers consommés par `configuration.yaml` (renommages : `08b_counters` → `09_counters`, `09_scripts` → `10_scripts`, `10_automations` → `11_automations`, `11_template_sensors` → `12_template_sensors`, `12_sensor_platforms` → `13_sensor_platforms`, `mqtt_sensors` → `14_mqtt_sensors`, `zones` → `17_zones`, `lovelace` → `18_lovelace`, `button_card_templates` → `19_button_card_templates`, `documentation_arsenal` → `00_documentation_arsenal`). Le numéro n'est plus décoratif : il fixe l'ordre canonique de lecture (documentation → helpers → timers → counters → scripts → automations → templates → sensors → MQTT → panels → zones → UI), et la documentation précède strictement le code rendant visible la primauté du contrat sur l'implémentation. 1263 fichiers déplacés / renommés.
- Corpus de contrats normatifs formalisé → `00_documentation_arsenal/contrats/` devient le **point d'entrée unique** de la gouvernance Arsenal, avec contrats publiés, opposables et versionnés sur Alarme (13 fichiers numérotés `00_gouvernance` à `99_hors_perimetre`), Chauffage (13 fichiers avec sous-arborescence `15_capteurs/`), ECS (`00_fondations` → `03_orchestration`), Boiler, Bouclage, Babysitting, Cumulus petite maison, Aération. Principe : aucun YAML d'un domaine couvert ne doit plus exister sans contrat amont, toute évolution passe d'abord par le contrat.
- Voiture / Autonomie : passage à un **snapshot atomique** → trio de helpers cohérents (`autonomie_audi_etron_full` conservé + `audi_temperature_charge` nouveau + `audi_autonomie_corrigee_temperature` nouveau, normalisé à 20 °C), invariant critique posé en en-tête (tous écrits dans la même automation au même instant logique, snapshot pleine charge ≈ 100 %). La valeur figée devient un tuple cohérent permettant l'analyse de l'influence thermique sur l'autonomie.
- Suppressions assumées sans remplacement direct → 5 templates boiler ACK/feedback (couverts par `contrats/boiler/README.md`), 3 templates pré-confort (couverts par contrat), 4 templates + 1 automation ouvertures redondantes (sous-domaine sorti du périmètre), consolidation sommeil retirée (2 automations + 1 template), notifications domaine chauffage et climatisation absorbées par le canal central `notifications_mobiles.yaml`.
- Cumulus petite maison entre dans l'observabilité → nouvelle catégorie recorder « CONSOMMATION – CUMULUS PETITE MAISON » avec `sensor.petite_maison_modbuslink_1_2_electric_energy_consumption`, alignement sur le contrat dédié `cumulus_petite_maison.md`. Ajouts symétriques côté véhicule pour les helpers Audi température/correction.

---

## 🧠 ARSENAL HA — v14.1 — STABLE — 2026-05-08
**Tags :** ping_lan, supervision_reseau, high_accuracy, reentrance, cardio, hygiene_headers, normalisation, lovelace  
**Signal net :**
- Nouveau domaine **Ping LAN** : supervision réseau introduite de bout en bout avec contrat cadre, 6 groupes, capteur de synthèse `sensor.ping_lan_synthese` (lecture seule, aucune logique décisionnelle ni d'action en v14.1), template de bouton et intégration au dashboard de diagnostic système.
- High Accuracy : invariant **I-9 de réentrance** ajouté au contrat `mobile.high_accuracy.contextuel.md` (promu hors Draft) → chaque entrée valide dans la zone d'approche en mode armé absent ouvre un cycle indépendant sans considération des cycles antérieurs, implémenté par le passage de `mode: parallel` à `mode: restart` sur `high_accuracy_on.yaml`.
- Cardio : bascule en pipeline purement événementiel → suppression du déclencheur horaire fixe `06:00:00` dans `cardio_consolidation.yaml` (cohérent avec la philosophie données → consolidation établie en v13.3, et inverse partiellement le rattrapage temporel ajouté au sommeil en v13.3).
- Documentation : formalisation explicite de la **gouvernance Git** dans `architecture/git.md`, trois nouvelles fiches d'intention (cumulus petite maison à périmètre élargi, arborescence Lovelace, records de précipitations).
- Hygiène : campagne de normalisation des en-têtes sur **175 fichiers** consécutive à v14 (input_numbers 99, sensor_platforms 46, MQTT 14, groups 11, counters 4, customize 1) → purge des rubriques redondantes désormais portées par les contrats (hiérarchie décisionnelle, dépendances, lecture métier), grammaire typographique unifiée (majuscules, apostrophes typographiques), aucune logique modifiée.

---

## 🧠 ARSENAL HA — v14.2 — DOCS — 2026-05-09
**Tags :** outils_externes, nas_arsenal, search, audit, documentation_pure  
**Signal net :**
- Retrait complet de l'outillage mobile/PC obsolète → suppression des scripts Termux (`ha_find.sh`, `ha_find_contexte.sh`, `update_from_latest_backup.sh`) et PC (`ha_find_pc.py`, `ha_find_context.py`) + leurs documentations d'accompagnement (`README.md`, `script_termux.md`). Fin d'un écosystème externe.
- Formalisation de la future suite d'outillage **NAS Arsenal** → spécifications Arsenal Search (`vision_domaine.md`, `moteur_cli.md`, `webapp.md` dans `outils_externes/nas_arsenal/search/`), automatisation des diffs (`diff_auto.md`), fiches d'intention pour le moteur d'audit patrimonial et la rétention des sauvegardes.
- Correction éditoriale du changelog v14.1 → recentrage sur les fichiers à changement de comportement fonctionnel réel (les modifications strictement éditoriales d'en-têtes restent listées séparément).

---

## 🧠 ARSENAL HA — v15 — STABLE — 2026-05-12
**Tags :** self_audit, nas_arsenal, mqtt, supervision, contrats, quarantine_purger, retention_manager, normalisation, slugs  
**Signal net :**
- **Arsenal Self Audit** — supervision de l'audit patrimonial exécuté côté NAS exposée à HA : 5 capteurs MQTT (`audit_published_at`, `audit_statut`, `audit_total_anomalies`, `audit_total_observations`, `audit_version_auditee`), 4 template sensors de dérivation (`audit_age_minutes`, `audit_stale`, `audit_error`, `audit_alerte`), helper de seuil de fraîcheur, carte UI dédiée sur le dashboard système. Application directe du patron outils externes (mesures → état → santé par axe → synthèse) établi en v12.3 et appliqué à Bluetti en v13.
- Formalisation contractuelle de la suite d'outils NAS Arsenal → migration des fiches d'intention `evolutions_futures/moteur_audit.md` et `nas_gestion_retention_sauvegardes.md` vers 4 contrats publiés sous `outils_externes/nas_arsenal/` : `audit/audit.md`, `audit/mqtt.md`, `quarantine_purger.md`, `retention_manager.md`. Passage du statut prospective au statut opposable.
- Aération : normalisation lexicale des slugs → `sensor.deltaT_*` (camelCase) → `sensor.deltat_*` (minuscules strictes) sur les 6 zones (entrée, séjour, palier, chambres enfant_a / enfant_b / parents), propagation dans l'orchestrateur `m3_0_analyse_deltat.yaml`, template `blocage_chauffage_valide.yaml` et contrats associés.
- UPS NAS Imprimerie : francisation du capteur `nas_imprimerie_ups_on_battery` → `nas_imprimerie_ups_sur_batterie`, alignement contrat `synthese_sante.md` + template `nas_ups.yaml`.
- Hygiène modes : retrait définitif des actions sur `input_boolean.bouclage_visiteur` lors de l'activation du mode Normal (réactivation retirée) et du mode Vacances (désactivation retirée) → clôture définitive du découplage Visite ↔ Bouclage initié en v13. Réorganisation : helpers `reload_integrations.*` déplacés vers `system/reload_integrations/`.

---

## 🧠 ARSENAL HA — v15.1 — STABLE — 2026-05-12
**Tags :** self_audit, arsenal_self, contrats, meteo, palmares_pluie, utility_meter, snapshot  
**Signal net :**
- Self Audit consolidé → contrat `audit/mqtt.md` passé en v1.0.1 (état actif et implémenté acté, clarification des payloads d'erreur via `error_reason`, du fichier `latest.verdict.json` côté NAS, et de la frontière d'autorité collecte brute / entités HA). Nouveau **contrat cadre `arsenal_self.md`** régissant l'exposition des entités du domaine d'auto-observation.
- Nouveau sous-domaine **palmarès journalier de pluie** → matérialisation de la fiche d'intention `precipitations_records.md` (supprimée) : `utility_meter.pluie_journaliere` à reset quotidien sur `sensor.pluie_total_local`, deux automations (`palmares_journalier_snapshot` pour isolement du cumul de veille avant reset + `palmares_journalier_evaluation` pour analyse et mise à jour du classement), helpers de stockage (10 rangs × valeur + 10 rangs × date, snapshot veille, traçabilité dernière évaluation), capteurs de synthèse et d'anomalie structurelle, carte UI dédiée, contrat `meteo/pluie_palmares.md`.
- Persistance : historisation complète des nouvelles entités du palmarès dans `recorder.yaml` (helpers de rangs, dates, synthèse, anomalie, utility meter).

---

## 🧠 ARSENAL HA — v15.2 — DOCS — 2026-05-12
**Tags :** nas_arsenal, diff, release, documentation_pure, outils_externes  
**Signal net :**
- Domaine NAS Arsenal : structuration du sous-système de gestion des diffs → `diff_auto.md` déplacé dans un sous-domaine dédié `outils_externes/nas_arsenal/diff/`, fin du stockage plat à la racine de `nas_arsenal/`.
- Nouveau guide `diff_release.md` → formalisation documentaire de la génération et de la gestion des rapports de release côté NAS Arsenal.
- Historisation : intégration du changelog `v15_1.md` dans le suivi officiel de la branche v15.

---

## 🧠 ARSENAL HA — v15.3 — STABLE — 2026-05-15
**Tags :** nas_arsenal, arsenal_search, export, webapp, pipeline, cardio_nuit, pluie_palmares, lovelace, documentation  
**Signal net :**
- Arsenal Search : introduction d'une route `POST /export` sur la webapp → export Markdown direct des résultats de recherche sans persistance NAS ni reformatage intermédiaire, encapsulant le flux brut monochrome du moteur CLI. Normalisation forte du nommage (`arsenal_search_<slug>_<date>.md`) avec slugification ASCII stricte et limite dure de longueur.
- Arsenal Search : durcissement documentaire → `vision_domaine.md` et `webapp.md` mis à jour avec clarification explicite des non-objectifs v1 (pas d'historique, pas de planification, pas d'exports structurés multi-formats). Ajout des documents `pipeline_watcher.md` et `pipeline_nas_ha.md` pour la supervision et la visualisation textuelle du pipeline NAS ↔ HA.
- Cardio nuit : suppression de `initial: "[]"` sur `input_text.cardio_nuit_historique_7j` → abandon d'une initialisation artificielle au profit d'un état natif vide.
- UI Modes : simplification volontaire du dashboard réglages → suppression du bloc de pilotage global `mode_maison` et retrait du bouton d'activation directe Babysitting.
- Pluie palmarès : refonte du rendu UI → abandon du tableau Markdown au profit d'un affichage textuel hiérarchisé avec médailles emoji, plus robuste en mobile. Sécurisation supplémentaire du template via fallback `or []` sur l'attribut `records`.

---

## 🧠 ARSENAL HA — v15.4 — STABLE — 2026-05-17
**Tags :** alarme, intrusion, eclairage_jardin, race_condition, soleil, systeme_stable, recorder, cardio  
**Signal net :**
- Alarme intrusion : durcissement du délai d'entrée → ajout d'une garde `input_boolean.systeme_stable` et revalidation explicite de l'intrusion (`binary_sensor.ouverture_qualifiee_maison`) à l'échéance du timer avant toute action. Documentation assumée d'une dette technique temporaire : appel direct des actions sirène/panneau hors pipeline canonique.
- Éclairage jardin matin : campagne complète de fiabilisation temporelle → suppression des déclenchements parasites liés aux transitions `unavailable`, arbitrage explicite avec le cycle soir, abandon du trigger astronomique au profit d'un recalcul journalier fixe `00:01`, correction des ambiguïtés de jour civil (`next_rising` / `last_rising`) et remplacement de la dépendance à `sun.sun` par une comparaison mathématique directe sur timestamps.
- Éclairage jardin matin : validation structurelle renforcée → une plage devient invalide si `h_fin <= h_debut`, couvrant explicitement les cas où le soleil se lève avant l'heure programmée d'allumage.
- Recorder : extension de l'observabilité cardio avec historisation longue durée de `sensor.cardio_baseline_7j`.
- Historisation : intégration du changelog `v15_3.md` et suppression du document de planification obsolète `AUDIT_RELEASE_0.2.1.md`.

---

## 🧠 ARSENAL HA — v15.5 — STRUCTURELLE — 2026-05-20
**Tags :** eclairage_jardin, deadlines_persistantes, stateless, cumulus_petite_maison, robustesse_templates, mqtt, contrats, refactor_majeur  
**Signal net :**
- Éclairage jardin soir : bascule architecturale majeure → abandon des décisions temps réel basées sur états volatils au profit d'un modèle à **deadlines persistantes explicites** stockées dans des helpers `input_datetime`. Les décisions d'extinction deviennent entièrement déterministes et rejouables après restart.
- Jardin : clarification des responsabilités → `binary_sensor.lumiere_jardin_soir_extinction_autorisee` rétrogradé en capteur d'observabilité UI/diagnostic sans aucun rôle causal dans la chaîne exécutive. La causalité est désormais portée exclusivement par les deadlines persistantes et les automations temporelles.
- Éclairage jardin soir : refonte complète des automations `allumage.yaml` et `extinction.yaml` → enregistrement immédiat de l'heure d'allumage et de la deadline d'extinction, remplacement des triggers événementiels par des déclencheurs horaires stricts, ajout de routines de rattrapage post-redémarrage (`homeassistant.start`, `automation_reloaded`) protégées par revalidation temporelle.
- Nouveau pipeline séjour → introduction de `mouvements_sejour.yaml` chargé d'alimenter explicitement la chaîne de calcul des deadlines d'inactivité du cycle jardin.
- Cumulus petite maison : durcissement des templates → abandon des conversions `float` permissives et des filtres textuels `'unknown'` au profit de validations natives `is number` avec propagation explicite de `none` en cas de donnée invalide ou absente.
- Documentation NAS Arsenal : nettoyage du domaine Search avec suppression des anciens documents `moteur_cli.md`, `vision_domaine.md` et `webapp.md`. Ajout du document prospectif `EVOLUTION_MQTT_RELEASE_DIFF-1.md`.

---

## 🧠 ARSENAL HA — v15.5.1 — STRUCTURELLE — 2026-05-22
**Tags :** doctrines, eclairage, deadlines_persistantes, restart_safe, causalite_metier, separation_decision_action, lovelace, robustesse  
**Signal net :**
- Architecture : formalisation du corpus doctrinal Arsenal → création du sous-domaine `architecture/03_doctrines/` et migration des documents fondateurs (`principes_generaux`, `gestion_du_temps`, `separation_decision_action`, `git`, `nommage_entites`, `id_automatisations`). Ajout des doctrines `causalite_metier.md` et `entetes_fichiers.md`.
- Éclairage : généralisation du modèle à **deadlines persistantes** initié sur le jardin → abandon des temporisations `for:` au profit de deadlines stockées dans des helpers `input_datetime`, avec rattrapage explicite après restart (`homeassistant.start`) et reload (`automation_reloaded`).
- Éclairage entrée / garage / séjour : introduction d'un pipeline normatif commun `ecriture_deadline → extinction temporelle`, avec validation systématique du dépassement réel des deadlines via templates Jinja avant extinction.
- Éclairage entrée : normalisation de la perception → remplacement du capteur brut `binary_sensor.capteur_mouvements_entree_occupancy` par l'entité métier `binary_sensor.mouvement_entree`.
- Standardisation YAML : homogénéisation des en-têtes structurels Arsenal (Identifiant, Périmètre, Nature, Mode, Déclencheurs, Dépendances, Autorité, Idempotence, Interdits) sur les automations d'éclairage.
- Contrats métier : publication des nouveaux contrats `eclairage/entree.md` et `eclairage/sejour.md`.
- Lovelace voiture : amélioration de lisibilité analytique des graphes Audi avec lissage (`curve: smooth`) et agrégation hebdomadaire moyenne sur les séries autonomie/température.

---

## 🧠 ARSENAL HA — v15.6 — STABLE — 2026-05-22
**Tags :** climatisation, autorisations, fenetres, dry, cool, heat, diagnostic_ui, nas_arsenal, diff_release  
**Signal net :**
- Climatisation : harmonisation complète des chaînes d'autorisation COOL / HEAT / DRY → remplacement de `binary_sensor.fenetre_ouverte_maison` par `binary_sensor.fenetre_ouverte_maison_avec_delai` comme primitive métier canonique d'ouverture.
- DRY : suppression d'un risque d'arrêt transitoire lors d'ouvertures brèves de fenêtres → alignement comportemental avec les chaînes COOL et HEAT.
- Contrats climatisation : enrichissement documentaire des comportements temporisés d'ouverture, clarification des invariants des chaînes d'autorisation et des comportements par zone (`10_autorisations.md`, `20_chaines.md`, `90_observations.md`).
- UI diagnostic climatisation : mise à jour de `carte_clim_diagnostic_fenetres_maison` avec bascule sur la primitive temporisée et renommage des libellés diagnostic pour cohérence métier.
- NAS Arsenal Diff : extension du contrat `diff_release.md` au support des versions patch (`v15.5.1`), clarification de la gestion des collisions d'ancres et du tri canonique des releases.

---

## 🧠 ARSENAL HA — v15.6.1 — STABLE — 2026-05-22
**Tags :** climatisation, dry, admissibilite, deadlines_persistantes, restart_safe, lovelace, changelog, documentation  
**Signal net :**
- Climatisation DRY : refonte de `input_boolean.clim_dry_admissible` → suppression de l'activation immédiate, introduction d'une validation par stabilité temporelle continue de l'autorisation DRY via calcul basé sur `last_changed`.
- DRY : ajout des recalculs automatiques sur changement d'autorisation, démarrage Home Assistant et rechargement des automatisations → comportement désormais cohérent après restart et reload.
- DRY : enrichissement diagnostique avec les attributs `requalification_possible`, `age_autorisation_minutes` et `stable_depuis_minutes`, exposant explicitement l'état temporel de qualification.
- UI diagnostic climatisation : extension de `carte_clim_diagnostic_fenetres_maison` avec affichage direct de `input_boolean.clim_dry_admissible` et des métriques temporelles de stabilité DRY.
- Éclairage entrée / garage : poursuite de la migration vers les deadlines persistantes → remplacement complet des temporisations `for:`, ajout des triggers `homeassistant.start` et `automation_reloaded`, passage des automations d'extinction de `single` vers `restart` pour suppression des warnings `Already running`.
- Documentation : création de `prompt_changelog.md` fixant les règles rédactionnelles des changelogs Arsenal (style technique, priorité runtime, suppression des formulations narratives/doctrinales).
- Changelogs historiques : réécriture massive des versions v14 → v15.5.1 avec recentrage sur les comportements runtime, entités, helpers, triggers et fichiers réellement modifiés.

---

## 🧠 ARSENAL HA — v15.6.2 — STABLE — 2026-05-22
**Tags :** eclairage, extinction_automatique, deadlines, as_local, logs, warnings, temporisation  
**Signal net :**
- Éclairage : ajustement du mode d'exécution des automations d'extinction automatique → retour de `restart` vers `single` avec `max_exceeded: silent`, supprimant les warnings `Already running` sans réintroduire de concurrence d'exécution.
- Deadlines persistantes : homogénéisation des comparaisons temporelles via `| as_local` avant confrontation à `now()` → correction des ambiguïtés potentielles liées aux datetimes naïfs/localisés.
- Éclairage entrée / garage / séjour : alignement des vérifications temporelles dans les automations d'extinction automatique (`entree/extinction.yaml`, `garage/extinction_automatique.yaml`, `sejour/off.yaml`).
- Documentation inline : normalisation des commentaires `# ⚙️ MODE` et suppression d'un bloc documentaire redondant dans `sejour/off.yaml`.
- Historisation : intégration du changelog `v15_6_1.md` dans la branche v15.

---

## 🧠 ARSENAL HA — v15.7 — STABLE — 2026-05-23
**Tags :** babysitting, simulation_presence, bouclage_ecs, arsenal_self, mode_single, recorder, contrats, documentation  
**Signal net :**
- Babysitting : réécriture complète du contrat `babysitting.md` → structuration des sections, ajout des entités constitutives du domaine (helpers, timers, automations), clarification des règles d'écriture sur `input_boolean.mode_babysitting` et des impacts sur présence, chauffage et alarme.
- Simulation de présence : extension du domaine avec ajout de la zone `entree`, séparation des plages horaires par zone/période et formalisation de `binary_sensor.simulation_presence_autorisee` comme primitive d'autorisation d'exécution.
- Bouclage ECS : durcissement des règles d'autorité → restriction explicite des écrivains autorisés sur `switch.prise_bouclage`, autorisation nominative de `script.bouclage_ecs_5_minutes`, interdiction de pilotage par scripts tiers.
- Arsenal Self : clarification de la séparation entre capteurs MQTT bruts et capteurs calculés, enrichissement documentaire autour de `sensor.arsenal_self_audit_age_minutes`.
- Éclairage garage : ajout du contrat d'implémentation `garage_implementation.md`.
- Automatisations : campagne d'harmonisation avec ajout de `mode: single` sur plusieurs automations système/métier (`chauffage`, `electromenager`, `presence`, `sante`, `system`) afin de verrouiller les réentrances implicites.
- Recorder : extension de l'historisation aux capteurs `binary_sensor.fenetre_ouverte_etage` et `binary_sensor.fenetre_ouverte_rdc`.
- Publication GitHub : ajout du document `prompt_contrat_github.md` pour formaliser les règles de génération de contrats publiés.

---

## 🧠 ARSENAL HA — v15.7.1 — STABLE — 2026-05-25
**Tags :** audit_documentaire, alarme, notifications, humidite_relative, publication_github, climatisation, secrets, nettoyage  
**Signal net :**
- Audit documentaire : ajout du marqueur `<!-- audit:scope=doc -->` sur plusieurs changelogs et contrats afin de qualifier explicitement les documents purement documentaires pour les outils d'audit. Publication du contrat `publication/securite_publication_git.md`.
- Alarme intrusion : publication du contrat `50_intrusion_detection.md` → formalisation des automatisations d'intrusion, du délai d'entrée, de la séparation détection/décision et de l'usage direct de `alarm_control_panel.alarm_trigger`.
- Notifications : migration des automations NAS / Bluetti / voiture vers `script.notification_envoyer` avec usage de `cible: input_text.telephone_<prénom>_notify` et `titre:` → centralisation du canal de notification mobile.
- Notifications persistantes : homogénéisation des titres/messages et suppression de timestamps utilisateur dans plusieurs notifications système/métier.
- Coupure Internet : suppression de `persistent_notification.create` dans `script.coupure_internet`.
- Humidité relative intérieure : migration contractuelle vers `none` natif dans les branches d'abstention des templates `sensor.humidite_relative_brute_consolidee_<zone>` en remplacement de `'unknown'`.
- Climatisation UI : remplacement de `sensor.consigne_clim_appliquee_locale` par `sensor.consigne_clim_appliquee` dans les cartes `carte_clim_etat` et `carte_clim_synthese`.
- Déshumidificateur : renommage du `unique_id` `deshum_conformite_execution` → `deshumidificateur_conformite_execution`.
- Configuration système : déplacement de `trusted_proxies`, `external_url` et `internal_url` vers `secrets.yaml`.
- Nettoyage système : correction de `icone:` → `icon:` dans `01_customize/batteries.yaml`, correction d'en-tête `INPUT NUMBER` → `INPUT_NUMBER`, suppression de `12_template_sensors/system/ip_raspberry.yaml`.

---

## 🧠 ARSENAL HA — v15.7.2 — STABLE — 2026-05-26
**Tags :** climatisation, parametres_invalides, notifications, ui_couleurs, netatmo, aeration, m3, m4, diagnostics  
**Signal net :**
- Climatisation : abandon du modèle `offset_on/off` au profit de seuils explicites de déclenchement/extinction → ajout de 4 helpers dédiés (`clim_seuil_declenchement_*`, `clim_seuil_extinction_*`) et mise à jour du dashboard réglages avec nouveau markdown récapitulatif.
- Climatisation : clarification contractuelle de `clim_target_mode` → remplacement des couples `besoin_clim_*` + `autorisation_clim_*` par les primitives consolidées `besoin_clim_*_admissible`.
- Intégrité paramètres : création de `binary_sensor.parametres_invalides_climatisation` avec intégration dans `groups/parametres_invalides.yaml` et dans le contrat central `parametres_invalides.md`.
- Notifications : ajout d'une règle contractuelle imposant un emoji en préfixe des `persistent_notification.create`. Mise à jour des titres utilisateurs (`🚨 Badge inconnu`, `🔋 Audi A3 e-tron`).
- Aération M3/M4 : enrichissement documentaire des helpers de seuils/prolongations (`tiny/medium/high`), clarification des fallbacks runtime autorisés et suppression des anciennes exigences `logbook.log` au profit de traces runtime via helpers/timers.
- UI couleurs : extension de `03_exceptions.md` avec nouvelles catégories d'exceptions (NAV/HUB, visualisations quantitatives, accentuation intermédiaire, palette hydrique). Campagne de réalignement des couleurs UI sur les gris Arsenal canoniques.
- Navigation : mise à jour des couleurs `normal` et `eco` dans `bouton_navigation_dynamique.yaml`.
- Netatmo : refonte des états diagnostics → remplacement de `ko_homekit` / `ko_reseau` par `muet_ping_ok` / `muet_ping_ko`, avec mise à jour cohérente des textes, icônes et couleurs UI.
- Documentation : ajout des changelogs `v15_7.md`, `v15_7_1.md` et remplacement de `prompt_contrat_github.md` par `prompt_contrat_github_v2.md`.

---

## 🧠 ARSENAL HA — v15.7.3 — STABLE — 2026-05-27
**Tags :** climatisation, admissibilite, reconciliation_boot, dry, meteo, palmares_temperature, recorder, contrats  
**Signal net :**
- Climatisation admissibilité : ajout du contrat `capteurs/admissibilite/00_admissibilite.md`, de la chaîne DRY (`dry/admissibilite.yaml`) et des automatisations `reconciliation_boot.yaml` pour COOL, HEAT et DRY → recalculs post-redémarrage Home Assistant et post-rechargement des automatisations, harmonisation des trois chaînes. Mise à jour des contrats décision `10_decision.md`, `20_chaines.md`, `90_observations.md`, `08_securite.md`.
- UI climatisation : `clim_decision_synthetique_72.yaml` lit `sensor.clim_raison_decision` en remplacement de `input_text.climatisation_raison` (helper supprimé), ajout du cas `fenetre_ouverte` dans les blocages UI. Suppressions : `carte_clim_intention.yaml`, helper `climatisation/modes/deshumidificateur.yaml`, automatisation `dry_admissibilite.yaml` (déplacée vers `dry/`).
- Météo palmarès : ajout des sous-systèmes palmarès chaud et froid → contrats `palmares_chaleur.md` / `palmares_froid.md`, helpers `input_number` / `input_text` / `input_datetime`, capteurs template (palmarès chaud, froid, anomalies) et cartes Lovelace dédiées.
- Météo température jardin : ajout de `temperature_max_jardin.yaml` / `temperature_min_jardin.yaml` et des automatisations de clôture, reset, update, snapshot et évaluation min/max.
- Recorder : extension aux nouveaux helpers et capteurs météo, historisation des palmarès température chaud/froid.
- Historisation : intégration du changelog `v15_7_2.md`.

---

## 🧠 ARSENAL HA — v15.8 — STABLE — 2026-05-28
**Tags :** chauffage, geofencing, climatisation, guard, securite, doctrine_registres, hysteresis, contrats  
**Signal net :**
- Inhibition géofencing chauffage : réécriture du contrat `60_absence_inhibition_geofencing.md` et passage à une architecture deux couches → capteur de qualification `binary_sensor.chauffage_inhibition_geofencing_requise` (lecture pure, sans mémoire) et helper d'état `input_boolean.chauffage_inhibition_geofencing` (mémoire d'hystérésis). Abrogation de la règle « une seule activation par cycle d'absence » : le mécanisme devient réactivable. Suppression de la borne de durée maximale au profit d'une sortie gouvernée par hystérésis (offsets ON/OFF). Gating absence délégué à la Décision Centrale (présence évaluée avant inhibition), verrouillé par l'invariant CI `INV-GEO-3`. Suppression du helper `inhibition_geofencing_mode.yaml` et de la tuile `input_boolean.blocage_geofencing` du dashboard réglages.
- Autorisation système chauffage : `binary_sensor.chauffage_autorise_systeme` recentré sur la sécurité système → retrait de `input_boolean.chauffage_standby_force` de la condition d'état, désormais conditionné par le seul `chauffage_blocage_aeration`. Le `standby_force` reste exposé en attribut informatif.
- Doctrine chauffage : ajout de `01_doctrine_registres.md` et d'une série d'amendements aux contrats existants (`00`, `20`, `30`, `40`, `50`, `70`, `90`), réécriture partielle de la table de décision canonique (`80`) et ajout du fichier CI `registres_entites.yaml`.
- Climatisation Guard : retrait des triggers et variables présence/ouvertures → le Guard ne surveille plus que la cohérence interne `target_mode ↔ climate.clim ↔ switch.clim_power`. Remplacement des anciens invariants par INV-1/2/3. Contrat `08_securite.md` v1.3 → v1.4 : introduction du test d'universalité (volets modes/paramètres) comme critère de démarcation Sécurité/Métier, et documentation du recouvrement assumé Guard/Watchdog sur INV-1.
- Raison de décision clim : `sensor.clim_raison_decision` contextualise les blocages chauffage (`blocage_poele`, `blocage_aeration`) au seul contexte HEAT via le calcul `heat_contexte`, `blocage_horaire` et `fenetre_ouverte` restant transversaux.
- Historisation : intégration du changelog `v15_7_3.md`.

---

## 🧠 ARSENAL HA — v15.8.1 — STABLE — 2026-05-29
**Tags :** climatisation, blocages, aeration, cool, dry, diagnostics, ui, contrats, normalisation

**Signal net :**
- Climatisation : ajout du helper `input_boolean.clim_blocage_aeration_etage_actif` et du capteur `binary_sensor.clim_blocage_aeration_etage_reel` afin de dissocier la recommandation d’aération de l’application effective du blocage climatisation.
- Autorisations COOL / DRY : remplacement de la dépendance directe à `binary_sensor.aeration_preferable_etage` par `binary_sensor.clim_blocage_aeration_etage_reel`.
- Réglages climatisation : ajout d’un paramètre utilisateur permettant d’activer ou désactiver le blocage automatique lié à l’aération de l’étage.
- Diagnostics UI : réécriture de la carte d’aération étage pour afficher l’état réel du blocage climatisation et non plus la simple recommandation d’aération.
- Contrats climatisation : ajout de `06_doctrine_blocages.md`, renumérotation des documents suivants et mise à jour de l’index documentaire.
- Chauffage UI : corrections de structure YAML et d’indentation sur plusieurs templates `button-card` sans changement fonctionnel.
- Dépôt : normalisation des fins de ligne et harmonisation éditoriale sur plus de 1000 fichiers du patrimoine sans modification de logique métier.

---

## 🧠 ARSENAL HA — v15.8.2 — STABLE — 2026-05-29
**Tags :** chauffage, decision_centrale, autorisation, cascades, diagnostics, ci, contrats

**Signal net :**
- Décision Centrale chauffage : retrait de la branche Niveau 1 `not chauffage_autorise_systeme` de `desired_mode` et `reason` → la raison `chauffage_non_autorise` n'est plus émise ; le cas blocage post-aération émet `blocage_aeration_en_cours`, `desired_mode` restant `reduced`.
- Autorisation système : `binary_sensor.chauffage_autorise_systeme` passe à l'état constant `on`, réservé à la sécurité système sans cause active ; `input_boolean.chauffage_blocage_aeration` reclassé en cause Niveau 2 portée par la Décision Centrale.
- Diagnostics : même retrait de branche Niveau 1 dans `sensor.chauffage_raison_calculee` et `sensor.chauffage_mode_calcule`, cascades réalignées sur la décision.
- CI région décision : `cli_decision` applique R-COV-1 au runtime sans l'axiome `AX-D2` (`A=()`), import `AXIOMES_D2` retiré ; `AX-D2` conservé pour la fixture `d2_reason_pre_correction.yaml` (inchangée) ; snapshot G2 re-figé à `R-COV-1 == 0` ; assertions de `test_lot_2_1` mises à jour (9 branches).
- Contrat `30_decision_centrale.md` : Niveau 1 marqué réservé sans cause active, `chauffage_non_autorise` réservée, renommage de la raison `absence_protection_thermique` en `stabilisation_absence`.

---

## 🧠 ARSENAL HA — [v15.8.3](changelogs/v15/v15_8_3.md) — STABLE — 2026-05-30
**Tags :** chauffage, ui, raisons, source_unique, charte

**Signal net :**
- Source unique `chauffage_registres_raison` (libellé court/long, icône, couleur par raison) ; les cartes synthèse/décision/diagnostic la consomment → fin des traductions d'affichage dupliquées d'une carte à l'autre.
- Éclatement des causes de sécurité affichées : `aeration_en_cours`, `blocage_aeration_en_cours` et `fenetre_ouverte_maison` distinctes ; `confort_suffisant` promue catégorie métier nominale.

---

## 🧠 ARSENAL HA — [v15.8.4](changelogs/v15/v15_8_4.md) — STABLE — 2026-05-30
**Tags :** climatisation, cool, correctif_runtime, ci, observabilite

**Signal net :**
- Correctif critique extinction COOL (D8) : comparateur `>=` → `<=` dans `binary_sensor.clim_seuil_extinction_cool_atteint` → suppression d'un deadlock thermique (front d'extinction jamais atteignable, chemin réel vers OFF rétabli).
- CI dédiée figeant le sens du comparateur d'extinction COOL (gèle `<=`, interdit le retour `>=`).

---

## 🧠 ARSENAL HA — [v15.8.5](changelogs/v15/v15_8_5.md) — STABLE — 2026-05-30
**Tags :** climatisation, cool, application_consigne, idempotence, restart_safe

**Signal net :**
- Automation `cool/application_consigne.yaml` : applique `sensor.consigne_clim_appliquee` à `climate.clim` en mode COOL (entrée mode, changement de consigne, reconvergence post-boot sous `systeme_stable`).
- Envoi idempotent et robuste (pose seulement si cible valide et actuelle inconnue/différente) ; sélection présence/absence portée en amont par la consigne, pas dans l'automation.

---

## 🧠 ARSENAL HA — [v15.8.6](changelogs/v15/v15_8_6.md) — STABLE — 2026-06-01
**Tags :** vacances, chauffage, decision_centrale, effectivite

**Signal net :**
- Passage à l'effectivité Vacances : `binary_sensor.vacances_actives` remplace `input_select.mode_maison = Vacances` dans la Décision Centrale chauffage (ajout du trigger + diagnostics `mode`/`raison`).
- Retrait de la dépendance Vacances dans `sensor.chauffage_autorisation_cible` ; token technique `mode_maison_vacances` conservé.

---

## 🧠 ARSENAL HA — [v15.8.7](changelogs/v15/v15_8_7.md) — STABLE — 2026-06-01
**Tags :** ecs, vacances, desinfection, timer_finished

**Signal net :**
- Désinfection au retour de vacances : helper `input_boolean.ecs_desinfection_retour_due` + automation `ecs/desinfection_retour_pose_due.yaml`, pilotée par l'événement `timer.finished` (remplace la détection sur `timer.vacances_longues_ecs.remaining`).
- `binary_sensor.ecs_desinfection_retour_vacances_autorisee` mis à jour ; autorisation réinitialisée après consommation du cycle ECS.

---

## 🧠 ARSENAL HA — [v15.8.8](changelogs/v15/v15_8_8.md) — STABLE — 2026-06-02
**Tags :** alarme, sirene, desarmement, nettoyage

**Signal net :**
- Alarme : bip de désarmement restreint aux origines `dashboard`/`clavier`/`badge` (en complément de la garde `mode_test off`) ; suppression des automatisations `sirene/bip_desactivation.yaml` et `sirene/stop.yaml` (delay long).
- Mise à jour d'en-tête `intrusion/ouverture/delai_entree_fin.yaml` + ajustements capteurs et dashboards.

---

## 🧠 ARSENAL HA — [v15.8.9](changelogs/v15/v15_8_9.md) — STABLE — 2026-06-03
**Tags :** chauffage, auto_ajustement, observabilite, contrats, audits

**Signal net :**
- Observabilité de l'auto-ajustement de courbe : ajout du contrat `76_observabilite_auto_ajustement_courbe.md`, de la documentation d'architecture associée et du corpus d'audits dédié.

---

## 🧠 ARSENAL HA — [v15.9](changelogs/v15/v15_9_0.md) — STABLE — 2026-06-03
**Tags :** nas_arsenal, release_diff, mqtt, observabilite, etat_run

**Signal net :**
- `release_diff` (NAS Arsenal) : ajout de `state/release_diff_last_run.json`, écrit en fin de chaque run mené à terme (y compris échec contrôlé), schéma défini par `release_diff_mqtt.md` §5.
- Artefact non patrimonial régénéré à chaque run (hors idempotence et hors régénérabilité de `_diff/releases/`) ; champ `produced[]` = couples produits pendant le run.

---

---

## 🧠 ARSENAL HA — [v15.9.1](changelogs/v15/v15_9_1.md) — STABLE — 2026-06-04
**Tags :** documentation, navigation, audits, contrats, lovelace, ci

**Signal net :**
- Documentation Arsenal : ajout de la navigation documentaire, des index d’architecture/contrats, et d’un lot d’audits couvrant documentation, Lovelace, architecture et perception externe.
- Contrats : ajout des README chauffage/climatisation, renvoi ECS vers le contrat canonique Bouclage, correction `script.bouclage_ecs_5_minutes`.
- Lovelace / CI : ajout du contrôle des includes Lovelace, suppression de `carte_mode_toggle.yaml`, mise à jour des README `modes` et `sante`.

---

## 🧠 ARSENAL HA — [v15.9.2](changelogs/v15/v15_9_2.md) — STABLE — 2026-06-06
**Tags :** documentation, lint, contrats, audits, meteo, navigation, ui

**Signal net :**
- Outillage documentaire : ajout du lint documentaire, des contrôles CI docs, du contrôle des liens et des rapports associés.
- Contrats : corrections et renommages documentaires sur chauffage, boiler, météo, pannes secteur, éclairage garage, UI couleurs et socle UI.
- Audits / navigation : ajout de l’audit documentaire global, du plan d’action documentaire et des vagues de correction immédiates ; mise à jour large de l’index des audits et du changelog.

---

## 🧠 ARSENAL HA — [v15.9.3](changelogs/v15/v15_9_3.md) — STABLE — 2026-06-08
**Tags :** contrats, sommeil, couverture_normative, navigation, documentation

**Signal net :**
- CI Sommeil : ajout du workflow `contracts_sommeil.yml` et du checker `check_sommeil_contracts.py`.
- Contrats : ajout des contrats `reveils.md`, `electromenager.md` et `poele.md` ; mise à jour des contrats Santé / Sommeil.
- Couverture normative : ajout du suivi transverse de couverture des domaines et clôture du chantier documentaire du 06/06/2026.

---

## 🧠 ARSENAL HA — [v16.0.0](changelogs/v16/v16_0_0.md) — STABLE — 2026-06-08
**Tags :** documentation, navigation, contrats, ui, ci

**Signal net :**
- Navigation documentaire : ajout de README dans plusieurs dossiers feuilles et ajout de liens internes dans les index Architecture, Contrats, UI et outils externes.
- Contrats : ajout de README de domaine pour alarme, ECS, météo, pannes, santé, publication, ouvertures, éclairage, imprimerie et déshumidificateur ; mise à jour de `contrats/index.md`.
- CI documentation : ajout du contrôle `DOC-CI-6` sur les pages feuilles de navigation et intégration dans `.github/workflows/docs.yml`.

---

## 🧠 ARSENAL HA — [v16.0.1](changelogs/v16/v16_0_1.md) — STABLE — 2026-06-16
**Tags :** panne_secteur, presence, climatisation, aeration, meteo, ecs, chauffage, recorder, documentation

**Signal net :**
- Panne secteur : réécriture de `binary_sensor.coupure_secteur` (état dérivé par OR de `binary_sensor.critere_ups_sur_batterie` et `binary_sensor.bluetti_secteur_present`, source tension rétrogradée en diagnostic) ; ajout du signal `binary_sensor.panne_secteur_en_cours` et de gardes d'inhibition des remédiations.
- Mode panne : confort conditionné par `choose`, ECS de secours via `script.chauffage_ecs_cycle` (désinfection) bornée SOC, ajout d'un trigger de réconciliation et d'une réinitialisation ECS à la sortie.
- Présence : ajout de `binary_sensor.presence_confort_thermique_stabilisee` ; bascule des consommateurs clim COOL depuis `binary_sensor.presence_famille_unifiee`.
- Climatisation : extension de la cascade de `sensor.clim_raison_decision` (causes `blocage_aeration_etage`, `absence_prolongee`, `exterieur_trop_froid`, garde `heat_contexte`) ; ajout des verdicts par mode (`sensor.clim_verdict_cool/dry/heat`) et cartes associées.
- Aération : réordonnancement `co2_priorite` avant `pluie_recente` dans les recommandations étage/rdc/global ; suppression de réglages et tuiles inutilisés.
- Météo / ECS / Chauffage : ajout d'un capteur de tendance température (+ contrat `meteo/tendance_temperature.md`) ; borne max `input_number.ecs_off_desinfection` portée à 4.0 ; cartes thermostatiques en gris indisponibilité sur source `unknown`/`unavailable`.
- HomeKit / Netatmo : ajout de la garde `input_boolean.systeme_stable == on` sur le reboot des stations (`contrats/homekit_diagnostic.md` v1.2).
- Recorder : ajout de `binary_sensor.presence_confort_thermique_stabilisee` et des entités de la chaîne décisionnelle clim ; suppression de `sensor.withings_temperature_du_corps_local`.
- Documentation : ajout des rapports d'audit (climatisation, ECS, Lovelace, pannes), des documents de conception/chantiers climatisation et de la clôture aération ; mise à jour des contrats pannes secteur, climatisation, aération et des hubs de navigation.

---

## 🧠 ARSENAL HA — [v16.0.2](changelogs/v16/v16_0_2.md) — STABLE — 2026-06-17
**Tags :** navigation, lovelace, prises, commandabilite, notifications, climatisation, panne_secteur, documentation, ci

**Signal net :**
- Navigation Lovelace : passage des chemins de vue aux chemins canoniques `/<dashboard-key>` (suppression des suffixes `/home`, `/0`, `/aeration`, `/chauffage`, `/diagnostics-*`, `/reglages-*`), `/reglages-dashboard/maison` → `/reglages-maison-dashboard`, correction des liens de retour (dashboards, diagnostics, réglages, includes) ; ajout du checker `check_lovelace_navigation_contracts.py` et du workflow `contracts_lovelace_navigation.yml` (clés de dashboards, chemins de retour, culs-de-sac, segments de vue non canoniques).
- Prises / Commandabilité UI : ajout du socle `socle_toggle_confirme_indispo` (consommé par `prise_template`) et du template `prise_secteur_template` ; bascule des prises secteur direct vers `prise_secteur_template`, conservation de `prise_template` pour les prises hors gate secteur ; table de topologie des prises commandables dans `infrastructure_puissance.md`, exclusions `switch.prise_box` et `switch.prise_onduleur` documentées.
- Panne secteur : correction documentaire de l'analyse de `sensor.prise_onduleur_voltage` (« prise alimentée en amont de l'UPS » au lieu de « point secouru UPS »), maintenu en diagnostic secondaire non décisionnel ; mise à jour de l'audit `audit_panne_detection_coupure_secteur.md`, du README contrat `pannes/secteur` et des commentaires de `12_template_sensors/system/coupure_secteur.yaml`.
- Notifications : ajout du test T6 dans `check_notifications_contracts.py` (emoji initial obligatoire sur les titres mobiles statiques de `script.notification_envoyer`/`_famille`/`_avance`, exception pour les titres entièrement dynamiques Jinja, `ℹ` ajouté à la regex) ; ajout de `👶` aux titres des notifications babyphone enfant_a et enfant_b.
- Climatisation UI : `carte_clim_etat` lit `sensor.clim_action_en_cours` au lieu du mode HVAC direct, libellés remappés (`cool_actif`/`dry_actif`/`heat_actif`/`bloquee`/`arret`), gris indisponibilité sur `unknown`/`unavailable`/`none`/vide, couleur par mode HVAC conservée, navigation corrigée vers `/clim-dashboard`.
- Architecture / Doctrine : ajout de la doctrine `architecture/03_doctrines/commandabilite.md`, liée depuis `architecture/README.md`, `architecture/03_doctrines/README.md` et `infrastructure_puissance.md`, et ajoutée aux index Architecture et Doctrines.
- Documentation / Changelog : gel de `v16_0_1.md` et ajout de son entrée d'index, déplacement de `prompt_changelog.md` de `outils_externes/` vers `changelog/` (retrait du README `outils_externes` et de la mention des gabarits d'autoring dans `00_documentation_arsenal/README.md`), réécriture de `historique.md` (convention distinguant faits et interprétation), mise à jour de `docs_lint_exceptions.txt` et de l'exemple d'exception dans `docs_lint.py`.

---

## 🧠 ARSENAL HA — [v16.0.3](changelogs/v16/v16_0_3.md) — STABLE — 2026-06-17
**Tags :** chauffage, climatisation, presence, meteo, aeration, deshumidificateur, recorder, contrats, ci, documentation

**Signal net :**
- Chauffage auto-ajustement : ajout de la garde `input_select.chauffage_representativite_thermique == REPRESENTATIF` (bloquante) dans `auto_ajustement.yaml` (`cycle_actionnable`), raison de cycle `non_representatif` ; historisation Recorder des termes de décision (6 entités : représentativité, gate auto, simulation, pente, parallèle, dernier ajustement).
- Météo tendance : ajout des moyennes glissantes courtes 15 min (`sensor.temperature_<axe>_moyenne_15_min`), grandeur de décision passée à `moyenne_15_min − moyenne_60_min`, seuils 0.4/0.2 → 0.15/0.08 ; contrat `tendance_temperature.md` v1.0 → v1.1 (ajout §18 écart contrat/runtime, `INV-TEND-13`/`INV-TEND-14`).
- Climatisation présence : `autorisation/dry.yaml` et `blocages/absence_longue.yaml` rebranchés de `binary_sensor.presence_famille_unifiee` vers `binary_sensor.presence_confort_thermique_stabilisee` (V2).
- Climatisation UI : `carte_clim_etat` n'affiche plus la consigne (`cool_actif` → « Refroidissement »), suppression de la lecture de `sensor.consigne_clim_appliquee`.
- Déshumidificateur : `cave_rh_cible_on`/`cave_rh_cible_off` — ajout de `initial` (78/73) et resserrement des plages (max OFF 74 < min ON 75) ; `guard.md` §12 « helpers à créer » → « implémentés » ; retrait de l'item H1 du backlog hystérésis.
- Aération UI : `carte_delta_ha` lit `seuils_utilises.ha_min_applique` en lecture seule (suppression du fallback saisonnier JS) ; `carte_aeration_intention_globale` gère `unavailable`/`inconnue`.
- Vannes thermostatiques : ajout du contrat `contrats/chauffage/vannes_thermostatiques_plateaux.md`, suppression du stub `contrats/chauffage/15_capteurs/12_capteurs_observabilite_pure.md`.
- Documentation : ajout du registre `audits/REGISTRE_CHANTIERS.md`, du checker `check_registre_chantiers.py` et du workflow `contracts_registre_chantiers.yml` ; gel de `v16_0_2.md` et ajout de son entrée d'index ; ajout de `19_button_card_templates/README.md`.

---

## 🧠 ARSENAL HA — [v16.0.5](changelogs/v16/v16_0_5.md) — STABLE — 2026-06-21
**Tags :** alarme, presence, securite, contrats, ci, integrite

**Signal net :**
- Alarme / armement : ajout de la projection confirmée d'absence `binary_sensor.presence_famille_securite_absence_confirmee_alarme` (`delay_on: 5 min`, temporisation atomique) ; migration des consommateurs décisionnels (`decision_centrale.yaml`, triggers d'application, `armement_possible.yaml`) ; retrait du trigger sur le signal brut. Corrige la race d'armement immédiat au front OFF.
- Déclassement (phase 1, sans suppression) du trio `absent_depuis_5_min` + `timer.presence_famille_securite_absence` + `presence/absence_5_min.yaml`, conservé en diagnostic.
- Contrats `30_decision_centrale.md` / `20_interfaces_contexte_et_helpers.md` / `presence.md` alignés ; checker `check_presence_contracts.py` R3-b/R2 mis à jour.

---

## 🧠 ARSENAL HA — [v16.0.4](changelogs/v16/v16_0_4.md) — STABLE — 2026-06-18
**Tags :** ui, customize, android_auto, meteo, climatisation, deshumidificateur, lovelace, contrats, documentation

**Signal net :**
- Customize / Android Auto : ajout de la couche `01_customize/` de libellés courts (`friendly_name` seul) — `alarm_control_panel.alarme_maison` « Alarme », `sensor.programme_chauffage` « Chauffage », `binary_sensor.panne_secteur_en_cours` « Panne secteur », `sensor.temperature_moyenne_maison` « Moy. maison », ajout `temperature_min_chambres`/`temperature_max_chambres` ; verrous Lovelace `name:` (`dashboards/alarme.yaml`, `dashboards/chauffage.yaml`).
- Météo tendance : icônes passées au vocabulaire directionnel (`arrow-up-bold`/`arrow-down-bold`/`minus-thick`/`alert-circle-outline`) dans `12_template_sensors/meteo/tendance/temperature.yaml` ; `contrats/meteo/tendance_temperature.md` §7 aligné.
- Palmarès météo (C7) : ajout du dashboard `meteo_palmares.yaml` (clé `meteo-palmares-dashboard`, bouton « Rec. météo ») ; retrait des palmarès de `meteo_precipitations.yaml` et `meteo_temperature_min_max.yaml` ; `meteo-backups-dashboard` renommé « Cohérence capteurs » ; aucune donnée ni capteur modifié.
- Climatisation : `reconciliation_boot.yaml` (cool/dry/heat) — branche d'extinction conditionnée sur `autorisation off` ou seuil d'extinction/humidex atteint (ajout des dépendances de seuil).
- Déshumidificateur : retrait de `initial` sur `cave_rh_cible_on`/`cave_rh_cible_off` (restauration de la dernière valeur réglée au redémarrage) ; plages disjointes conservées.
- Documentation : ajout de la table « lire avant de modifier » (`README.md`), sections d'affichage `01_customize.md`/`18_lovelace.md`, README de dossier (`10_`, `11_`, `12_`, `18_`) ; gel de `v16_0_3.md` et ajout de son entrée d'index ; chantiers C6/C7 tracés au registre.

---

## 🧠 ARSENAL HA — [v16.1.0](changelogs/v16/v16_1_0.md) — STABLE — 2026-06-23
**Tags :** alarme, presence, securite, clim, ventilation, meteo, palmares, lovelace, ui, reseau, resilience, contrats, ci, documentation

**Signal net :**
- Alarme / présence sécurité : projections stabilisées `binary_sensor.presence_famille_securite_confirmee_alarme` (`delay_on: 15 s`, désarmement) et `..._absence_confirmee_alarme` (`delay_on: 5 min`, armement) ; consommateurs décisionnels (`decision_centrale.yaml`, application, `armement_possible.yaml`) migrés du signal brut vers les deux projections ; trio `absence_5_min` déprécié phase 1 (conservé en diagnostic).
- Climatisation — mode nuit : ajout de `input_boolean.clim_mode_nuit_actif` + `binary_sensor.clim_mode_nuit_effectif` ; neutralisation du blocage horaire et bascule en régime absence COOL quand le mode nuit est effectif (aucune consigne « nuit » dédiée) ; contrat `06_doctrine_blocages.md` §9.
- Climatisation — ventilation (fan_mode) : intention persistante (`input_select.clim_fan_mode_cible` + `script.clim_set_fan_mode` + automation `application_mode`), capteurs diagnostic (intensité besoin froid, recommandation, diagnostic, état, origine) sans pilotage, contrats `12/13/14`, garde silencieux globale.
- Résilience intégrations : garde WAN `binary_sensor.contexte_wan_indisponible` + paramètre `wan_entity` inhibant les tentatives de reload cloud (`reset`/`block` conservés) ; contrat v1.0 → v1.1 (invariant 11 + test R13).
- Météo — palmarès nuits chaudes : minimale journalière la plus haute (rangs valeur/date, automation d'évaluation, capteurs + anomalie, contrat `palmares_min_haute.md`, checker + workflow, historisation Recorder).
- Lovelace : reclassement par domaine (`dashboards/<domaine>/<role>.yaml`, includes rangés en sous-dossiers), `dashboards.yaml` re-pointé avec **clés publiques inchangées** ; chemins `!include`, checkers et contrats UI mis à jour.

---

## 🧠 ARSENAL HA — [v16.2.0](changelogs/v16/v16_2_0.md) — STABLE — 2026-06-27
**Tags :** clim, ventilation, arrosage, rain_bird, meteo, pluie, reseau, esp32, recorder, lovelace, ui, contrats, ci

**Signal net :**
- Climatisation — recommandation ventilation (`fan_mode_recommande.yaml`, contrat 14 v2.0) : référentiel unique `x = sensor.clim_intensite_besoin_froid`, grille à deux latches d'hystérésis (`latch_moyen` 1.0/0.6, `latch_fort` 2.0/1.5), plancher `Faible`, frein chambre froide ramené à un cap `Faible` ; abandon du double référentiel ON/OFF ; `Silencieux` n'est plus émis par la recommandation.
- Climatisation — résolution ventilation (`application_mode.yaml`, contrat 12 v2.0) : arbitrage absence → Fort en « Auto Arsenal » (`presence_confort_thermique_stabilisee == off` + `presence_visiteur == off` + clim active), `quiet` borné à `low` hors plage silencieuse, mode `single` → `queued` (max 2), ajout des triggers présence / allumage clim / reprise Airstage / dérive `fan_mode auto`.
- Climatisation — diagnostic : conformité comparée à la cible effective (silence/absence/recommandation), ajout de `raison_arbitrage` ; cartes : `auto` constructeur en orange, affichage cible effective + arbitrage.
- Arrosage : ajout du domaine (pré-runtime, observation v0) — contrats `contrats/arrosage/` (16 fichiers), audits de conception, helpers, scripts supervisés, capteurs pont Rain Bird et canal réservoir sol, statistiques pluie 24/48/72h, dashboards (`arrosage`, `rain_bird`) et button cards, prefix `1027 - arrosage`.
- Supervision réseau : retrait de `binary_sensor.esp32_proxy_2` (reflashé en pont Rain Bird) des groupes ping ; seuil ESP32 critique 3 → 2 proxies KO ; contrat `ping_lan_synthese.md` v1.0 → v1.1.
- Recorder : historisation (lecture seule) du pont Rain Bird, du canal réservoir sol et des cumuls/prévisions de pluie.

---

## 🧠 ARSENAL HA — [v16.3.0](changelogs/v16/v16_3_0.md) — STABLE — 2026-06-28
**Tags :** arrosage, rain_bird, zigbee, resilience, recorder, lovelace, ui, clim, ventilation, contrats, ci, documentation

**Signal net :**
- Arrosage — V1 automatique (décision & action) : ajout de `binary_sensor.arrosage_besoin_sol`, `binary_sensor.arrosage_intention`, `sensor.arrosage_dernier_effectif`, du maître `input_boolean.arrosage_automatique_actif`, des helpers de décision (seuils, fenêtre, durée), de l'automation `declenchement.yaml` (exécution déléguée au script Run supervisé) et de la coexistence `rain_delay` (`coexistence_rain_delay.yaml` + `rain_delay_appliquer.yaml`) ; contrats `16_canal_demande_climatique.md` et `17_decision_v1.md` (arrosage 16 → 18 fichiers).
- Arrosage — exécution supervisée : durée de la station 1 paramétrable via `input_number.arrosage_rainbird_station_1_duree_minutes` (clamp `[1,60]`) ; retrait des drapeaux de recette des préconditions runtime (garde devenue radio/opérationnelle) ; suppression de `tests_terrain.yaml`.
- Arrosage — fraîcheur sur `last_reported` : `pont_donnees_fraiches.yaml` passe de `bridge_heartbeat.last_updated` (18000 s) à `bridge_uptime.last_reported` (10800 s) ; `reservoir_sol.yaml` aligné ; sondes sol jardin intégrées aux périmètres batteries / linkquality.
- Climatisation — silence : `silence.yaml` réasserte le `quiet` sur dérive `climate.clim` `fan_mode == auto` en plage silencieuse.
- Résilience intégrations : `age_des_donnees.yaml` et le contrat `resilience_integrations.md` fondés sur `last_reported` (liveness) ; checker enrichi (R14, R14-arrosage, R6-coexistence).
- Recorder : historisation (lecture seule) de la chaîne décisionnelle V1 arrosage (besoin / intention / dernier effectif / maître / seuil).
- Documentation : carve-out V1 dans les contrats arrosage (Phase 0 / P1–P7 ne bloquent plus la V1 déléguée) ; ajout du hub `navigation/domaines/arrosage.md` (21 → 22 hubs) et de C10 au registre des chantiers.

---

## 🧠 ARSENAL HA — [v16.3.1](changelogs/v16/v16_3_1.md) — STABLE — 2026-06-29
**Tags :** arrosage, rain_bird, alarme, presence, meteo, palmares, lovelace, navigation, ui, contrats, registres, changelog

**Signal net :**
- Arrosage — mode dégradé exploitable (Option A) : disponibilité de `sensor.jardin_humidite_sol_mediane` abaissée de `>= 3` à `>= 2` points frais (médiane = moyenne à 2 points), canal `degrade` (2/3) désormais recevable pour `binary_sensor.arrosage_intention` ; contrats `15`/`17` et README alignés (runtime V1 acté, PR #125) ; coexistence `rain_delay` passée en `mode: queued` ; ajout de la carte `carte_arrosage_intention_raison`.
- Alarme — suppression du trio absence (phase 2, #160) : absence prolongée recalculée inline dans `binary_sensor.alarme_systeme_coherent` (seuil 480 s sur l'âge de `binary_sensor.presence_famille_securite`, sans timer ni projection d'armement) ; retrait des fichiers timer/automation/template et de la constante `ENT_ABSENT_5MIN` du checker ; comportement préservé.
- Météo — badge « récent » des palmarès : seuil figé 7 j remplacé par `input_number.palmares_meteo_fraicheur_jours`, calcul sur la date la plus récente du palmarès (au lieu du seul rang 1).
- Lovelace — navigation à couleurs dynamiques : tuiles Arrosage / Rec. météo / Volets / NAS passées en `bouton_navigation_dynamique` (retrait des couleurs figées) + capteurs d'état pilotant la couleur ; ouverture de l'arbitrage D-NAV-COULEUR.
- Registres et clôtures : C8 (mode nuit clim) et C9 (absence sécurité) déplacés en « Clos récents », C10 arrosage mis à jour ; ajout des changelogs `v16_2_0` / `v16_3_0` à l'index.

---

## 🧠 ARSENAL HA — [v16.3.2](changelogs/v16/v16_3_2.md) — STABLE — 2026-06-30
**Tags :** arrosage, rain_bird, clim, ventilation, sante, lovelace, navigation, ui, helpers, contrats, registres, changelog

**Signal net :**
- Arrosage — dashboard Diagnostic : ajout de `18_lovelace/dashboards/arrosage/diagnostic.yaml` (`/diagnostics-arrosage-dashboard`) + badge diagnostics sur le principal ; lecture causale (observation → interprétation → exécution + canal climatique en observation à blanc), réutilisation des socles/cartes existants.
- Arrosage — canal demande climatique (runtime P3) : ajout de `sensor.arrosage_demande_climatique_et0_journaliere` (ET₀ Hargreaves-Samani), `sensor.arrosage_demande_climatique_vpd_courant`, `sensor.arrosage_demande_climatique_etat` (observation/diagnostic seul, contrat 16) ; notification batterie Rain Bird `10270000000004` (faible/critique) + contrat `18_notification_batterie.md` (arrosage 18 → 19 fichiers).
- Réglages — retrait des clés `initial` sur les `input_number` réglables (arrosage décision V1 / seuils pluie / durée station 1 ; météo fraîcheur palmarès / EWMA jardin) : HA restaure la dernière valeur réglée au lieu de reforcer la valeur d'usine au redémarrage.
- Climatisation — ventilation : ajout du verdict `repos` (clim à l'arrêt → `fan_mode` figé, autorité s'abstient ; couleur gris neutre ; priorité `indisponible` > `repos` > `conforme`/`ecart`) ; triggers `not_to: ['unavailable', 'unknown']` (silence, application_mode) ; garde `from_state` numérique sur la notification batterie ScanWatch.
- Lovelace — navigation : Imprimerie dynamisée (`sensor.etat_imprimerie_dashboard`, `#1E468C` retiré), Prises / Santé / Énergie neutralisées au gris de base NAV ; santé Boiler Bridge / Rain Bird regroupée en grille 2 colonnes ; D-NAV-COULEUR — menu principal soldé, reliquat dormant = section ⚙️ Système.

---

## 🧠 ARSENAL HA — [v16.3.3](changelogs/v16/v16_3_3.md) — STABLE — 2026-07-02
**Tags :** chauffage, courbe, observabilite, clim, ecs, energie, arrosage, helpers, recorder, vmc, ci, doctrines, contrats, registres, changelog

**Signal net :**
- Chauffage — observabilité auto-ajustement courbe (lots L4→L7) : ajout d'une couche lecture seule (helpers `chauffage_courbe_*`, automations `10240000000012` / `10240000000013`, sensors de complétude / effet / persistance, `statistics` de dérive/effet), dashboard de supervision `diagnostics-courbe-dashboard` + template `carte_etat_interprete` ; garde d'étanchéité INV-2 (`check_chauffage_courbe_etancheite_contracts.py`) ; la décision `auto_ajustement.yaml` n'est pas rouverte.
- Climatisation — retrait de la garde INV-3 de `guard.yaml` (instantané « actif + power off » à l'allumage traité à tort comme incohérence, cohérence persistante déléguée au watchdog) ; ajout du réarmement `10030000000111` après récupération de `climate.clim` / `switch.clim_power` ; contrats `08_execution` (v1.4) et `09_securite` (v1.5) mis à jour.
- ECS — durcissement CI : checkers `check_ecs_desinfection_retour_contracts.py` (10 tests) et `check_ecs_offsets_params_contracts.py` (7 tests) + workflows ; hygiène `check_ecs_cycle.py` (7 entités §026), `check_ecs_securite.py`, workflows `contracts_ecs_*` (`setup-python` 3.11 + `python3`).
- Énergie — ajout des proxys `sensor.box_energy_proxy` et `sensor.jardin_energy_proxy` (restent `unavailable` sans source valide), `utility_meter` re-sourcé ; retrait du repli à 0 sur les proxys déshumidificateur / lave-vaisselle / réfrigérateur.
- Helpers — clé `initial` : doctrine `restauration_etat_helpers.md` + checker `check_initial_key_contracts.py` (HINIT) ; retraits de `initial` sur les helpers réglables, marqueur `initial VOULU` sur les valeurs figées ; VMC — garde « relais indisponibles » sur `basse_vitesse` / `haute_vitesse`.
- Documentation — suppression de `changelog/prompt_changelog.md` remplacé par la doctrine `redaction_changelog.md` ; contrat Recorder Populations A/B (bannières + tests T11–T14 en WARN) ; recompte C12 (contrats 290, doctrines 12, checkers 71, workflows 75).

---

## 🧠 ARSENAL HA — [v16.3.4](changelogs/v16/v16_3_4.md) — STABLE — 2026-07-03
**Tags :** automatisations, ids, doctrines, ci, clim, notifications, ecs, recorder, documentation, contrats, registres

**Signal net :**
- Automatisations — migration des IDs 13 → 14 chiffres (AID-006) : 58 identifiants passés au format canonique par insertion d'un `0` après le préfixe (`PPPP + s9` → `PPPP + 0 + s9`), sans changement de logique ; alignement des références (checkers, commentaires helpers / template sensors, contrats).
- Doctrine et CI — `id_automatisations.md` : exception tracée AID-006 (unique, close), longueur 14 exigée en ERROR (AID-003), tolérance 13 retirée ; ajout du checker `check_automation_ids_contracts.py` (AID-001→005) + workflow `contracts_automation_ids.yml`.
- Climatisation — ajout de la notification d'échec `10030000000121` (lecture seule : `persistent_notification.create` / `dismiss` sur `clim_execution_echec` quand `counter.clim_execution_retry_count > 2`) ; 3 tests de non-régression dans `check_climatisation_admissibilite_contracts.py` (`clim_bloquee`, `clim_action_en_cours`, notification) ; C13 ouvert et livré.
- Recorder — ajout de blocs de commentaire d'instrumentation de chantier sur 8 groupes déjà historisés (aucune entité ni seuil modifié) ; audits ECS (auto-ajustement consigne + contre-expertise) et clim (revalidation + plan d'action) sans impact runtime.
- Documentation — ajout de `ecosysteme_depots_satellites.md` et des liens croisés (architecture, navigation domaines, outils externes).

---

## 🧠 ARSENAL HA — [v16.3.5](changelogs/v16/v16_3_5.md) — STABLE — 2026-07-07
**Tags :** arrosage, rain_bird, meteo, pluie, aeration, securite, publication, ci, checkers, lovelace, energie, docs, registres, changelog

**Signal net :**
- Arrosage — supervision des exécutions longues Rain Bird : remplacement du `delay` long par une session persistée (helpers `arrosage_session_*`, `binary_sensor.arrosage_session_en_cours`, `sensor.arrosage_session_etat`) ; fin portée par les automations `10270000000005` (fin observée) et `10270000000006` (watchdog) ; scripts start court + stop supervisé sur preuve du switch natif ; canal demande climatique recâblé sur `sensor.temperature_jardin` / `humidite_relative_jardin`.
- Météo — cumul de pluie : ajout de `sensor.pluie_cumul_24h/48h/72h` (template métier, `0.0` sans pluie), moteurs `statistics` renommés en `sensor.pluie_cumul_*_brut` (usage interne).
- Sécurité de publication — incident P0 Zigbee2MQTT : ajout du checker `check_publication_zigbee2mqtt_contracts.py` (Z1–Z7) + workflow bloquant `security_publication_audit.yml`, scanner `audit_publication_git.py` v1.4.0 (règle S9 clés réseau), contrat `securite_publication_git.md` v1.3.0 ; anonymisation de l'IP du pont Rain Bird.
- Couverture CI des contrats (C14) : ré-ancrage des docstrings de ~62 checkers (source normative), ajout des checkers `check_automation_prefix_domain_contracts.py` (préfixe ↔ domaine, doctrine dédiée + registre d'exceptions), `check_ci_coverage_registry.py` (anti-dérive) et `check_configuration_includes.py` ; `doctrine.yml` et `validation.yml` durcis.
- Aération — déplacement de `disqualification_aeration.yaml` (ouvertures → aeration) et migration d'ID `10170000000010` → `10010000000031` ; ajout des traductions EN (README / index), des changelogs gelés v16.3.3 / v16.3.4 et de 7 captures d'écran.

---

## 🧠 ARSENAL HA — [v16.3.6](changelogs/v16/v16_3_6.md) — STABLE — 2026-07-07
**Tags :** perimetre, sources_exterieures, doctrines, ci, meteo, palmares, lovelace, registres

**Signal net :**
- Périmètre des sources extérieures (frontière Maison / Imprimerie, incident PR #298) : ajout du checker `check_source_isolation_contracts.py` (deny-list de 30 `sensor.*_exterieur` interdits dans les domaines de décision Maison, matching par frontière de token) + workflow `contracts_source_isolation.yml`.
- Doctrine — désambiguïsation du périmètre : `_jardin` = extérieur du domicile, `_exterieur` = site Imprimerie (`nommage_entites.md`) ; nouveau principe §10 « autorisation de source par périmètre » (`principes_generaux.md`) ; contrat arrosage `16_canal_demande_climatique.md` v0.2 (entrées VPD/ET₀ via l'axe `_jardin`).
- Météo — palmarès : ajout de `input_select.palmares_meteo_affichage` (sélecteur d'affichage, contexte d'interface seul), refonte de `meteo_palmares.yaml` (résumé markdown + sélecteur `tile` + 4 blocs `conditional`), ajout de l'emoji de rang 10 sur les 4 cartes.
- Registres — recompte : checkers 78 → 79, workflows 82 → 83, contrats 290 → 291 ; ajout de l'audit frontière Maison / Imprimerie.

---

## 🧠 ARSENAL HA — [v16.3.8](changelogs/v16/v16_3_8.md) — STABLE — 2026-07-15
**Tags :** climatisation, aeration, meteo, pluie, eclairage, notifications, arrosage, rain_bird, ci, checkers, lovelace, registres

**Signal net :**
- Climatisation (C20) — politique d'absence/vacances COOL : remplacement de `timer.absence_longue_clim` par les helpers horodatés `input_datetime.clim_debut_absence` / `input_number.clim_duree_absence_longue` (automation `10030000000122`, réconciliation au boot), et regroupement des causes d'inhibition dans `binary_sensor.clim_veto_absence_vacances` ; contrat `15_absence_vacances_veto_cool.md` ajouté.
- Aération (C19) — clôture d'épisode réconciliée sur état : 5 triggers `reconciliation_*` sur la porte M2, preuve de fermeture prise sur l'état `fenetres_maison_fermees_stable == 'on'`, capteur diagnostic `binary_sensor.chauffage_aeration_cloture_en_retard` (`delay_on 60s`, hors chemin recover).
- Météo (C16/C17) — autorité unique des précipitations : ajout de `binary_sensor.pluie_evidence_active` (`OR` borné Netatmo/SNZB/injection) et du contrat `pluie_production.md` ; refonte de `maj_sensor/on.yaml` et `off.yaml` (backstop 3 h, réconciliation `systeme_stable`) + checker `check_pluie_production_contracts.py`.
- Éclairage (C22) — extinction du séjour sur luminosité : `input_number.sejour_seuil_luminosite_extinction_auto` (0 = off), `binary_sensor.sejour_extinction_luminosite_autorisee`, automation `10070000000035` déléguant à `script.sejour_off`.
- Notifications (C15) — cycle de vie des persistantes : projections d'état dédiées (electroménager, panne secteur) et re-projection au démarrage via `systeme_stable → on` ; push mobile conservé pour l'événement.
- Arrosage (C18) — extension des capteurs d'humidité du sol (3 → 6 points) et retrait du RSSI de l'état de `sensor.rain_bird_pont_sante` (état sur disponibilité/fraîcheur, non-gating), verrou anti-régression dans `check_resilience_integrations_contracts.py`.
- CI — nouveaux checkers `check_lovelace_no_inline_templating_contracts.py` et `check_prefix_id_contracts.py`, self-tests branchés en workflow, renommage `clim_ventilation_contracts.yml` → `contracts_climatisation_ventilation.yml` ; recompte contrats 291 → 293, checkers 79 → 82, workflows 83 → 87.

---

## 🧠 ARSENAL HA — [v16.4.0](changelogs/v16/v16_4_0.md) — STABLE — 2026-07-19
**Tags :** ecs, climatisation, chauffage, meteo, volets, alarme, ui, lovelace, ci, checkers, integrite, registres

**Signal net :**
- ECS (C24) — sécurisation des paramètres : suppression des valeurs fabriquées sur `sensor.ecs_temperature_ballon_securisee` et `sensor.ecs_consigne_chaudiere_securisee` (attribut `provenance`, état `unknown` sans mesure exploitable), garde de fraîcheur en tête de `10_scripts/ecs/cycle.yaml`, test T14 anti-refabrication ; contrats `sensor_ecs_*_securisee.md` ajoutés.
- Climatisation (C28) — besoin indisponible : `availability` sur `binary_sensor.besoin_clim_{cool,heat}`, trigger `extinction_besoin_indisponible` révoquant l'admissibilité, extinction conservatrice au boot ; retrait des replis `float(...)` sur seuils et franchissements.
- Chauffage (C26) — agrégats diagnostic `sensor.vannes_thermostatiques_stabilite_globale` et `sensor.diagnostic_chauffage_thermique_synthese`, référence `sensor.seuil_interieur_on_chauffage_applique` ; priorité indisponibilité (gris indispo `0.1`) sur les cartes intention / synthèse / décision.
- Météo (C27 Lot 2B) — restitution température chambres MIN/MAX : catégories backend `sensor.categorie_thermique_{min,max}_chambres`, abstention des agrégats `temperature_{min,max}_chambres` sans valeur vivante, cartes recâblées sur la catégorie (contrats `bornes_thermiques_*` / `restitution_chambres_etage.md`).
- Alarme (C23) — restitution `triggered` et indisponibilité : cascade exclusive `INDISPONIBILITÉ > TRIGGERED > NOOP > COHÉRENCE > DIVERGENCE` sur les cartes intention et décision.
- Volets — préréglages de position (Exception 9) : `shutter_position.yaml` (pilotage `cover.set_cover_position` 100/75/25/0 %), suppression des spécialisations open/stop/close (Bubendorff `supported_features = 7`).
- UI — deux checkers `check_ui_semantic_colors_contracts.py` (I1, garde d'indisponibilité) et `check_ui_semantic_colors_hierarchy_contracts.py` (I2, anti-masquage) + workflows ; éclatement du dashboard Boiler (`boiler_corps.yaml` + `boiler_{chauffage,ecs}.yaml`) et navigation ECS Maison / Petite maison ; recompte contrats 293 → 297, checkers 82 → 84, workflows 87 → 89.

---

## 🧠 ARSENAL HA — [v16.4.1](changelogs/v16/v16_4_1.md) — STABLE — 2026-07-19
**Tags :** volets, ui, lovelace

**Signal net :**
- Volets — retour aux commandes Ouvrir / Fermer : suppression des préréglages de position (`shutter_position.yaml`) introduits en v16.4.0, ajout de `shutter_open.yaml` / `shutter_close.yaml`, refonte de `dashboards/volets/principal.yaml` (tuiles Ouvrir / Fermer sur `script.ouvrir_*` / `script.fermer_*`).
- UI — Exception 9 renommée « sens de commande des volets » (vert = ouverture, bleu = fermeture, gris neutre = sans sens typé) ; motif du retrait du stop précisé (non exposé en HAP, `supported_features = 7`).

---

## 🧠 ARSENAL HA — [v16.4.2](changelogs/v16/v16_4_2.md) — STABLE — 2026-07-19
**Tags :** climatisation, meteo, presence, imprimerie, lovelace, doctrine, ci, checkers, recorder, registres

**Signal net :**
- Climatisation (C30) — abstention native de l'état rapporté : `availability` sur `clim_mode_local`, `clim_action_en_cours`, `clim_incoherence_decision_reel`, `etat_clim_dashboard` ; suppression des replis `this.state` / `off` ; cartes clim en indisponibilité prioritaire (`rgba(158, 158, 158, 0.1)`).
- Climatisation (C20) — seuils COOL calés sur `binary_sensor.presence_confort_thermique_stabilisee` + `binary_sensor.clim_mode_nuit_effectif`, ajout du trigger `event_template_reloaded`.
- Météo (C29) — abstention native des températures intérieures : `availability` sur `temperature_brute_consolidee_*` et `temperature_stabilisee_*` (6 zones), plus d'émission `unknown` en `state`.
- Présence — gardes de validité GPS sur `binary_sensor.presence_famille_securite` (zone / rayon / trackers), suppression des coordonnées `0,0` fabriquées.
- Doctrine (C31) — ajout de `solvabilite_probatoire.md` (niveaux L1–L5, qualification des réserves) ; CI (C14) — checker et workflow `06_input_selects` (ISS-000 à ISS-007), recompte checkers 84 → 85 / workflows 89 → 90.
- Lovelace — refonte de la section Système de la navigation (12 → 6 tuiles, factorisations « Paramètres » / « Outils Dev », icônes en gris).

---

## 🧠 ARSENAL HA — [v17.0.0](changelogs/v17/v17_0_0.md) — STABLE — 2026-07-20
**Tags :** desidentification, chambres, sommeil, presence, meteo, chauffage, climatisation, volets, lovelace, doctrine, ci, checkers, contrats

**Signal net :**
- Chambres enfants (C32) — restructuration : renommage `chambre_enfant_a` → `chambre_enfants` (pièce partagée) et `chambre_enfant_b` → `salle_de_jeux` (~167 fichiers, comportement préservé) ; périmètre « chambres » réduit de 3 à 2 pièces.
- Sommeil (C32/A1) — fusion du suivi enfants : `presence_enfants`, `input_number.reveils_nocturnes`, `input_text.reveils_heures`, `input_boolean.babyphone` uniques ; 6 automations → 3 (`10110000000005` / `10110000000001` / `10110000000003`) ; contrat `reveils.md` v1.0.0 → v1.1.0.
- Dé-identification des personnes — canon `parent_1` / `parent_2` inscrit à `nommage_entites.md` et appliqué au runtime : `person.<nom>` (×2) → `person.parent_1` / `person.parent_2`, helpers `telephone_<prénom>*` (×2) → `telephone_parent_1*` / `telephone_parent_2*`, `sensor.telephone_*_bssid_dynamic`, cibles de notification.
- Thermique (C32/A2) — Salle de Jeux exclue des agrégats « chambres » et du besoin de chauffe : `temperature_min/max_chambres` sur 2 façades, garde anti-gel COOL et verdict `vannes_thermostatiques_stabilite_globale` à 2 pièces ; contrats `bornes_thermiques_chambres_etage.md` et `climatisation/13_intensite_besoin_froid.md` v1.0 → v1.1.
- Météo — stations Netatmo chambres renommées : `diagnostic_netatmo_enfants` / `diagnostic_netatmo_salle_de_jeux`, prises `switch.prise_chambre_enfants` / `switch.prise_salle_de_jeux`, automations de reboot `10160000000007` / `10160000000008`.
- CI (S7) — verrou de dé-identification dans `audit_publication_git.py` v1.4.0 → v1.6.0 (contrat `securite_publication_git.md` v1.3.0 → v1.5.0) : prénoms enfants `CRITICAL` runtime / `WARNING` doc, extension adultes, détection par frontière de lettre.
- Lovelace — refonte de la section Système de la navigation (12 → 6 tuiles) ; ouverture du chantier C33 (dé-identification des adultes, documentaire) ; solde de D-NAV-COULEUR.

---

## 🧠 ARSENAL HA — [v17.0.1](changelogs/v17/v17_0_1.md) — STABLE — 2026-07-20
**Tags :** registres, migration, instance

**Signal net :**
- Registre HA (C32/L6) — migration d'instance : renommage des entités physiques (Netatmo / Zigbee) au registre Home Assistant (`.storage/core.entity_registry`), historique préservé, sans changement de configuration YAML.

---

## 🧠 ARSENAL HA — [v17.0.2](changelogs/v17/v17_0_2.md) — STABLE — 2026-07-21
**Tags :** voiture, climatisation, meteo, volets, chambres, lovelace, contrats, audits, registres

**Signal net :**
- Voiture (C25) — commande distante de climatisation : `script.audi_climatisation_distante` (bornes 15–30 °C, `comfort` / `economy`, confirmation sur transition observée en ~3 min), helpers `input_select.audi_climatisation_commande_etat` et `input_datetime.audi_climatisation_fin_prevue`, capteurs `binary_sensor.audi_climatisation_active{,_brut}`, automations `10150000000006` / `10150000000007` ; contrat `voiture.md` amendement A1 (INV-CMD-1 à 8).
- Correctifs de rendu — accumulateurs Jinja non persistants sur 7 capteurs : `humidite_relative_max_chambres` / `rdc`, agrégats `temperature_{min,max}_chambres` et RDC, `batteries/faibles.yaml`, résumé fenêtres pluie, bilan mensuel Audi ; branche de repli rendue en permanence corrigée.
- Volets (C32) — commandes groupées de l'étage : `chambres.yaml` remplacé par `etage.yaml` (`script.{ouvrir,fermer}_volets_etage`), « fermer tous les volets » commandait à nouveau la Salle de Jeux ; dashboard volets et en-têtes Enfants alignés.
- Registres — C31 (solvabilité probatoire) clos, C34 (comportement au reboot / reload) ouvert, clôture conditionnelle C25 (réserve E6) ; `audit_publication_git.py` v1.5.0 → v1.6.0 et `securite_publication_git.md` v1.4.0 → v1.5.0 (C33, extension aux adultes) ; ajout des changelogs gelés v17.0.0 et v17.0.1.

---

## 🧠 ARSENAL HA — [v17.0.3](changelogs/v17/v17_0_3.md) — STABLE — 2026-07-23
**Tags :** vmc, aeration, lovelace, contrats, ci, checkers, recorder, registres

**Signal net :**
- VMC (C35) — contrat `vmc.md` v1.3 → v2.4 et refonte de la chaîne de décision : besoins par pièce portés par des machines à état persistantes (`input_boolean.vmc_etat_besoin_*`, automations `10190000000007` / `10190000000008` / `10190000000010`), verdict `vmc_haute_vitesse_requise` réduit à une agrégation pure, intention dérivée de `composition` sans recalcul.
- VMC — frontière de libération modulée : `sensor.vmc_frontiere_liberation_sdb_{parents,enfants}` (`clamp(borne_basse, min(borne_haute, a − b × temperature_jardin))`, bande morte 4,0 points) et observation glissante `sensor.vmc_minimum_glissant_sdb_*` ; helpers par pièce en remplacement de `vmc_seuil_on` / `vmc_seuil_off`.
- VMC — `binary_sensor.aeration_preferable_etage` retiré des entrées décisionnelles (affichage informatif seul) ; capteur `delta_ha_favorable_etage` déplacé vers le domaine aération ; `parametres_invalides_vmc` passe de 2 à 6 invariants.
- Lovelace — sélecteur d'affichage sur les dashboards Réglages (aération, chauffage, climatisation, éclairage) : `input_select.*_reglages_affichage` et blocs `conditional`, cartes reprises sans changement de valeur ; dashboard Réglages VMC à une tuile par ligne.
- CI — ajout de `check_vmc_initialisation_contracts.py` (règles VINIT-000 à 004) et du workflow `contracts_vmc_initialisation.yml` ; contrôles VMC étendus (intention dérivée, absence de verrou d'aération, frontière modulée, redémarrage, UI) ; recompte checkers 85 → 86, workflows 90 → 91.
- Recorder — historisation de 6 entités de la chaîne de décision VMC (verdict, 3 besoins, 2 frontières).

---

## 🧠 ARSENAL HA — [v17.1.0](changelogs/v17/v17_1_0.md) — STABLE — 2026-07-28
**Tags :** vmc, climatisation, chauffage, deshumidificateur, arrosage, lovelace, contrats, doctrines, checkers, registres

**Signal net :**
- Autorité de domaine (C36) — ajout de la doctrine `autorite_de_domaine.md` (INV-AUT-1 à 7) et du régime manuel supervisé sur quatre domaines : helpers `input_select.<domaine>_{titulaire_autorite,consigne_manuelle,autorite_intention}`, décision exécutoire (`binary_sensor.vmc_haute_vitesse_commandee`, `sensor.{chauffage_mode_commande,clim_mode_commande,deshumidificateur_etat_commande}`), primitives `entrer_mode_manuel` / `revenir_mode_automatique`, médiation par deux automations par domaine.
- VMC (pilote C36) — `contrats/vmc.md` v2.4 → v2.6 (§16) ; `gestion_auto.yaml` applique la décision exécutoire, retrait du `default:` de repli en basse vitesse et du bypass `homeassistant: start`, ajout d'un trigger de récupération sur `vmc_coherence_physique` ; `vmc_conformite_decision` jugée contre l'exécutoire avec cause exposée ; relais L1/L2 passés en lecture seule au diagnostic.
- Chauffage (C39) — `contrats/chauffage/85_autorite_de_domaine_chauffage.md` ; `decision_centrale.yaml` n'appelle plus l'écrivain et émet `chauffage_execution_requise` ; ajout de `execution_mode_commande.yaml` (`10240000000028`, allowlist R-CALL-1 modifiée) ; `input_boolean.mode_confort_chauffage` retiré de l'UI et réduit au contexte de panne secteur (`10040000000005`).
- Climatisation (C37 / C38) — contrats 03, 06, 07, 09 et 15 précisés (décision théorique, blocages catégorie A/B, INV-VETO-10, étage 1 vide par dérogation) ; `sensor.clim_target_mode` remplacé par `sensor.clim_mode_commande` dans l'exécution, le Guard, la reprise, le réarmement et la cohérence.
- Déshumidificateur (C40) — activation / désactivation publient `input_select.deshumidificateur_decision_auto` ; ajout de `application.yaml` (`10060000000011`) comme consommateur exécutoire unique, de `convergence_boot.yaml` et de `converger_auto.yaml` ; retries relisent la décision courante ; sortie du registre SwitchBot (`switchbot_transactionnel.md` v2.1.0, 5 helpers supprimés).
- Lovelace — jaune ambré `rgb(255, 193, 7)` ajouté à l'Exception 3 (vigilance) et à `bouton_navigation_dynamique` ; `sensor.etat_arrosage_dashboard` recalculé sur le besoin sol couvert / non couvert ; durée d'arrosage déclarée partagée manuel ↔ automatique ; sections « Autorité & reprise en main » sur les 4 dashboards.
- Registres — C10, C13, C34 et C35 clos ; C36 à C40 ajoutés en clos récents ; contrats 297 → 300, doctrines 13 → 14 ; ajout des changelogs gelés v17.0.2 et v17.0.3 ; `historique.md` complété (phase M réécrite, phase N série v17).

---

## 🧠 ARSENAL HA — [v17.1.1](changelogs/v17/v17_1_1.md) — STABLE — 2026-07-30
**Tags :** arrosage, meteo, vmc, lovelace, voiture, contrats, ci, checkers, recorder, registres

**Signal net :**
- Arrosage (C11 P4) — modulation bornée de la durée : contrat `19_modulation_duree.md`, `sensor.arrosage_modulation_{reco_sol,reco_climat,duree_applicable}` (facteurs 0,95 sol / 1,05 climat, bornage [1,60]), `input_boolean.arrosage_modulation_duree_actif` ; le Run fige la durée en snapshot unique, refuse le lancement sur base inexploitable et trace le motif dans `input_text.arrosage_session_modulation_motif` ; suppression du repli `| int(2)`.
- Arrosage (C41) — arbitrage pluie ↔ besoin : contrat `20_arbitrage_pluie_besoin.md` et `sensor.arrosage_pluie_arbitrage` (6 verdicts) ; `binary_sensor.arrosage_suspension_pluie` réécrit en projection dérivée, `unique_id` et décision V1 inchangés ; nouveaux helpers de crédibilité, d'attente d'infiltration et de tolérance d'échéance.
- Météo — `sensor.pluie_prevue` expose l'attribut `echeances` (faits bruts `{datetime, mm, proba_pct}` bornés à l'horizon, même appel `weather.get_forecasts`) ; `pluie_production.md` consigne l'absence de probabilité horaire native gratuite (`proba_pct` = `null`, INV-PROD-7).
- VMC — `contrats/vmc.md` v2.6 → v2.8 : §17 veto sanitaire d'import sur PM10 / PM2.5 courant ∈ `{4,5,6,7}` en régime automatique (implémenté dans `vmc_haute_vitesse_commandee`, attributs `veto_pollution` / `requise_mais_vetoee`, bannière conditionnelle au dashboard), et durée minimale de descente restreinte au régime automatique — descente immédiate en manuel (`gestion_auto.yaml`).
- Lovelace (CH-LL-CI-2) — règles `R-LL-GRID-1` / `R-LL-GRID-2` dans `ui/pattern_dashboard.md`, checker `check_lovelace_grid_contracts.py` et workflow bloquant `contracts_lovelace_grid.yml` ; dashboard de diagnostic arrosage restructuré en 6 sections à cartes de synthèse XL.
- Correctif — bilan mensuel batterie Audi : `regex_search` renvoyait un booléen, `maxv` valait toujours 1,0 et la perte dégénérait en `(1 − actuel) × 100`.
- Recorder — ajout de `sensor.arrosage_pluie_arbitrage` et du microscope C11 P4 ; retrait des microscopes C16 et C13, chantiers clos (entités conservées vives).
- Registres — C16 clos (2026-07-29), C41 clos (2026-07-30), CH-LL-CI-2 clos ; C11 réveillé puis P4 livré ; contrats 300 → 302, checkers 86 → 87, workflows 91 → 92 ; ajout du changelog gelé v17.1.0.

---

## 🧠 ARSENAL HA — [v17.1.2](changelogs/v17/v17_1_2.md) — STABLE — 2026-08-06
**Tags :** ecs, chauffage, vmc, eclairage, volets, voiture, lovelace, contrats, checkers, architecture, registres

**Signal net :**
- ECS (ECS-DESINF-VAC, lots 1 et 2) — la veille hebdomadaire `10250000000002` exige `input_boolean.ecs_desinfection_active == on`, ce qui inhibe la désinfection hebdomadaire en vacances via le cycle de vie déjà en place ; ajout de `input_select.ecs_desinfection_retour_verdict` (6 états) et de l'automation de verdict `10250000000033`, seul écrivain `off` de la dette et seulement sur `reussite` corrélée ; `10250000000021` devient lanceur et réconciliation au démarrage ; appel unique de `script.bouclage_ecs_5_minutes` sur réussite. Contrats `ecs/05` (§3.2 réécrit, §3.3 et §3.4 ajoutés), `ecs/09`, `ecs/10` et `bouclage.md` amendés ; +13 tests dans `check_ecs_desinfection_retour_contracts.py`, +5 dans `check_ecs_fondations.py`.
- Chauffage — surcote Vacances conditionnée à la saison : `10_scripts/chauffage/consigne_vacances.yaml` lit `input_select.saison` et garantit l'absence de surcote en `Été` (restauration depuis la sauvegarde puis remise à `0`, abstention sinon) ; contrat `66_adaptation_consigne_vacances.md` complété d'un invariant et d'une section « Conditionnement saisonnier ».
- VMC — `contrats/vmc.md` passe en « implémentation livrée et conforme » ; §17 restructuré en `17.1` à `17.9` à contenu inchangé, ajout du §17.10 (veto composé en ligne dans `vmc_haute_vitesse_commandee`, disponibilité inchangée, aucune historisation Recorder).
- Simulation de présence — retrait du §6 « Vigilance hors boucle » du périmètre (mode de défaillance disparu avec le passage des exécutants SwitchBot aux modules Zigbee) ; commentaire de contrainte matérielle du garage mis à jour, pilotage maintenu via `script.garage_toggle`.
- Architecture — ajout de `architecture/volets.md` (pont commercial iDiamant, chaîne et frontière de responsabilité, non contractuel) et de sa ligne d'index ; `ecosysteme_depots_satellites.md` : `bluetti-bt-lib` en `v1.1.0`, `bluetti_bt` en `0.2.2`, constat 3 barré et daté.
- Lovelace — suppression de `section_headers/chambres.yaml` : Étage et Chambres fusionnés sur six dashboards météo, Salle de Jeux et Palier repositionnés ; en-têtes 🪜 → 🔝, 👶 → 🧒, 🧸 → 🎲 propagés au runtime et aux dashboards ; graphe d'autonomie Audi passé de `statistics-graph` à `apexcharts-card` (3 séries nommées min / moyenne / max).
- Paramétrage — alerte température NAS portée de 40 °C / 10 min à 55 °C / 30 min ; suppression du bloc `http:` (`trusted_proxies`) de `configuration.yaml`.
- Registres — ajout de `ECS-DESINF-VAC` au registre des chantiers (code `Cxx` à attribuer, gouvernance seule) ; deux entrées à `audits/index.md` ; ajout du changelog gelé v17.1.1.

---

## 🧠 ARSENAL HA — [v17.1.3](changelogs/v17/v17_1_3.md) — STABLE — 2026-08-10
**Tags :** ci, checkers, ecs, vacances, meteo, imprimerie, systeme, audits, registres

**Signal net :**
- CI — suppression des 86 workflows `contracts_*.yml` et ajout de `contracts_all.yml` : les 86 checkers de contrat tournent dans un job unique via `scripts/ci/run_checkers.py` (sous-processus isolés, selftest auto-détecté, tous lancés, exit 1 si un seul échoue). Motif : ~1 s de calcul utile par checker pour ~25-30 s d'overhead de VM, jusqu'au throttling Actions du 2026-08-06. Aucun checker modifié ; complétude prouvée par `INTEG-1`.
- CI — `push` limité à `branches: [main]` sur les workflows globaux (fin de la double exécution `push` + `pull_request`), bloc `concurrency` avec `cancel-in-progress` sauf sur `main`, et filtres `paths:` ciblés réintroduits sur `validation`, `doctrine` et `docs` ; `contracts_all` reste sans filtre.
- ECS — correctif bloquant du verdict de désinfection de retour : la borne de timeout était armée par l'événement brut `timer.cancelled`, émis par Home Assistant même sur un timer `idle`, alors que `10250000000027` annule la fenêtre d'inertie au démarrage de chaque cycle ; la tentative se posait `timeout` à elle-même, `reussite` était inatteignable et la dette inconsommable. Détection remplacée par la transition d'état `active → idle` avec garde `ecs_cycle_en_cours == on` ; ajout du test T24.
- ECS — chantier `ECS-DESINF-VAC` réouvert, clôture rétractée : la preuve terrain invoquée ne pouvait pas exister (18 min entre le dernier commit runtime et la clôture, sur une chaîne déclenchée par `Vacances → Normal` après un timer de 6 j). Critère de clôture révisé aux scénarios 1 et 4 du §10.10, observés en runtime.
- Vacances — ajout d'une clé `availability:` sur `vacances_demandees`, `vacances_planifiees_actives` et `vacances_actives` : une dépendance template indisponible produit `unavailable` au lieu d'un faux `off` ; `for: "00:00:10"` ajouté au trigger de désactivation. Audit reload-flap consigné, trois chaînes physiques encore exposées, remédiation non appliquée.
- Correctifs — moyennes CO₂ d'étage renvoyant `{{ none }}` au lieu de la chaîne `unknown` ; `redemarrer_box` lance le cycle d'alimentation en détaché, supprimant le faux « connection lost » au dashboard ; archivage atelier Imprimerie gardé capteur par capteur.
- Registres — `REGISTRE_COUVERTURE_VERIFICATION.md` : workflows 92 → 7, `contracts_*` 86 → 1, checkers inchangés à 87, couplage 1:1 abandonné au profit de N:1 ; deux entrées de journal (2026-08-06 et 2026-08-09) ; ajout du changelog gelé v17.1.2.

---

## 🧠 ARSENAL HA — [v17.1.4](changelogs/v17/v17_1_4.md) — STABLE — 2026-08-17
**Tags :** arrosage, climatisation, vmc, aeration, chauffage, voiture, lovelace, contrats, audits, registres

**Signal net :**
- Arrosage — réalignement 6 sondes du gate sol : `contrats/arrosage/17_decision_v1.md` v1.1 → v1.2, le gate porte sur l'exploitabilité de la médiane (publiée dès 2 points frais) et non sur le libellé `sensor.jardin_reservoir_sol_etat`, requalifié diagnostic ; `intention.yaml` lit `mediane_exploitable` dans le `state` et ses attributs de motif.
- Arrosage — coexistence avec le secours Rain Bird : `rain_delay_appliquer.yaml` exige `sol_exploitable` pour neutraliser, et écrit explicitement `rain_delay = 0` quand le canal sol devient inexploitable sur pont sain ; `coexistence_rain_delay.yaml` gagne les triggers de bord `sol_indisponible` / `sol_retour`. Garde `attente_h is not none` ajoutée à la branche d'apport observé de `arbitrage_pluie.yaml`.
- Arrosage (C11 P4) — ré-observation T08 sur un mois plein 6 sondes : `r = −0,74` par phase de séchage, P2 consolidé, réserve « 30 jours purs » levée. Contrat `19` v0.2 → v0.3 : §5.3 corrigé (la réduction sol s'exerce déjà — 24 min ; la limite est l'amplitude face à un sur-remplissage de 14/14 arrosages, pic médian ≈ +20 pts), seuils climatiques requalifiés au haut décile et conservés, vérification runtime du 2026-08-17 ajoutée au §12.
- Arrosage — `modulation_duree.yaml` : `facteur_sol` passe du palier `0,95` à une graduation par la marge sol (`F_SOL_MIN = 0,80`, `MARGE_PLEINE = 6` pts, canal sol pur) ; ajout de l'attribut `marge`.
- Climatisation (C20) — trace §4 du protocole de validation terrain renseignée par analyse L4 : 9 PASS, 0 FAIL ; S7/S8 non exercés (le helper de durée n'a jamais changé), S12 en preuve UI opérateur. Ajout du runbook de geste opérateur S7/S8, seul reste bloquant de la clôture.
- VMC (C35) — réserve §15.1 levée : l'historisation posée par L7.6 rend l'effet mesurable, régime observé ~25,6 h / 13 épisodes contre ~58 h / 8 attendus, écart de −56 % expliqué et confirmé au terrain. Seule subsiste la réserve de calibration fine.
- Aération (C19) — scénario (a) validé sur données réelles : 29 épisodes sur 29 clôturés, aucun collant, 6 reboots en épisode actif tous suivis d'une clôture ; reste le scénario (b), acte opérateur.
- Chauffage — garde d'intégrité d'écriture sur la mémorisation des plateaux TRV (`current_value <= 30`, plage déclarée du helper), consignée au contrat sans qualifier la pertinence métier de l'observation.
- Voiture — dashboard Position : carte `map` bornée à une liste `entities` d'une seule entrée (`auto`, `auto-entities` et `geo_location_sources` interdits, `hours_to_show: 0`) et bouton d'itinéraire Google Maps construit depuis les attributs de position, sans coordonnée en dur.

---

## 🧠 ARSENAL HA — [v17.3.0](changelogs/v17/v17_3_0.md) — STABLE — 2026-08-30
**Tags :** aspirateur, alarme, notifications, lovelace, ci, contrats, registres

**Signal net :**
- Aspirateur — nouveau domaine : contrats `01` à `15` + README, référentiel mono-carte (14 segments sur 3 cartes), moteur `script.aspirateur_lancer_mission` (verdict à 34 valeurs), conduite `script.aspirateur_conduire_mission` (pause/reprise/arrêt/retour, lot L2), entretien `script.aspirateur_declarer_entretien` (4 postes, seuil 10 %, lot M2), 3 dashboards Lovelace et checker `check_aspirateur_contracts.py`.
- Alarme — `50_intrusion_detection.md` I7 : exclusion mouvement recalée sur `vacuum.roborock_q7_max` (`cleaning`/`returning`), l'ancien `binary_sensor.roborock_q7_max_nettoyage` étant faux dans les deux sens (déclenchement réel du 2026-08-24) ; ajout de la garde `systeme_stable` (I8).
- Notifications — règle de frontière opérateur / mécanique interne ajoutée au contrat ; 27 automatisations réécrites en corps compacts, sans architecture interne ni justification contractuelle.
- Navigation — tuile Aspirateur ajoutée (ligne 4), tuile NAS sortie de la grille et déplacée sur le dashboard Système avec un nouveau capteur `sensor.nas_valentin_sante_synthese`.
- Registres — C42 (aspirateur, lot M2) et NOTIF-REDACTION ouverts, code `Cxx` à attribuer aux deux ; contrats 304 → 320, checkers 87 → 88.

---

## 🧠 ARSENAL HA — [v18.0.0](changelogs/v18/v18_0_0.md) — STABLE — 2026-09-10
**Tags :** boiler, chauffage, ecs, aspirateur, nas, recorder, lovelace, checkers, registres

**Signal net :**
- Boiler (C48/C49) — Boilerack devient l'écrivain souverain du bus MQTT chaudière (racine `<prefix>`, topic de commande unique + champ `role`, garde d'exécution composée `binary_sensor.boiler_commandable_<role>`) ; retrait des 12 projections ACK legacy (`*_ts`/`*_correlation`/`*_result`), corrélation transactionnelle désormais évaluée dans les 4 scripts exécutifs.
- Aspirateur (C45) — distinction contractuelle entre mission Arsenal ouverte et session robot active : migration atomique de l'attribut `mission_ouverte` vers `session_robot_active`, nouvelle projection `binary_sensor.aspirateur_mission_arsenal_ouverte`, 6 contrôles CI ajoutés (ASP-CI-43 à 48), restitution de la batterie sans seuil de couleur (C50).
- NAS (C51) — commandabilité transactionnelle Arsenal → NAS : contrat `nas_transactionnel.md`, scripts de demande AUDIT/RELEASE_DIFF, séparation transaction / résultat métier, nouvelle section Lovelace dédiée sur le dashboard système.
- Recorder — réduction du volume écrit sans changement d'état (C43, retrait de 6 attributs redondants) et nouvelle règle de sortie des microscopes à échéance opposable obligatoire (C44, 41 entités requalifiées observabilité permanente).
- Registre des chantiers — contrôle `REG-2` bloquant contre les identifiants non attribués ; chantiers C43 à C52 inscrits, attribution différée de C46 et C47.
- Éclairage — bouton et lampe Chambre Enfants (automation, capteurs MQTT, cartes Lovelace) ; correctifs de comparaison de chemins Windows sur 2 checkers CI.

---

## 🧠 ARSENAL HA — [v18.0.1](changelogs/v18/v18_0_1.md) — STABLE — 2026-09-12
**Tags :** nas, nas_arsenal, contrats, docs, self_audit, lovelace, registres

**Signal net :**
- NAS (C51) — chantier clos : quatre tâches DSM retirées sans remplacement (`Arsenal - Timeline Backups HA`, `Arsenal - Pipeline Watcher`, `Pipeline HA`, `Arsenal - Release Diff`) ; `AUDIT`/`RELEASE_DIFF` déclenchés uniquement à la demande via le canal MQTT `arsenal/nas/admission/command`.
- NAS — `Arsenal - Retention` basculée vers le wrapper `run_retention.sh` (extraction batch puis `retention_manager.py --apply`) ; `timeline_extract.lock` requalifié en verrou partagé permanent entre `AUDIT`, `RELEASE_DIFF` et Retention, `rc=77` documenté comme contention normale entre ces trois chaînes.
- NAS — contrat `nas_transactionnel.md` passé de `proposé / non implémenté` à `actif / implémenté` ; schéma `pipeline_nas_ha.md` et documentation associée (`diff_auto.md`, `diff_release.md`, `release_diff_mqtt.md`, `pipeline_watcher.md`, `ecosysteme_depots_satellites.md`) mis à jour en cohérence.
- Arsenal Self — seuil de péremption `audit_stale` porté de 25 h à 168 h (contrat `arsenal_self.md` v1.0.2, template sensor, commentaires de l'input_number).
- Lovelace — dashboard Système : libellés des boutons de demande NAS raccourcis, grille des cartes de diagnostic transactionnel passée de 2 à 1 colonne.
- Registres — chantier C51 déplacé de ① Actifs à ⑤ Clos récents (`REGISTRE_CHANTIERS.md`, `audits/index.md`).

---

## 🧠 ARSENAL HA — [v18.0.2](changelogs/v18/v18_0_2.md) — STABLE — 2026-09-12
**Tags :** nas, navigation, ui, checkers, docs

**Signal net :**
- NAS — ajout de l'événement `release_diff_partial` et du champ `rejection_summary` (`release_diff_mqtt.md` v1.0.1 → v1.1.0) : `partial` n'est plus confondu avec `release_diff_failed` ; corrige la valeur non contractuelle `anchor_rejected` produite en fallback par le publisher. Alignement du publisher runtime noté hors périmètre.
- Navigation Lovelace — ajout de la taxonomie Classes A–E (`ui/navigation.md` §6) et de l'autorité déclarative `navigation_topology.yaml` (48 relations Classe B, 5 groupes Classe C, 2 ressources Classe D).
- Checker — `check_lovelace_navigation_contracts.py` : ajout des règles bloquantes R6 à R10 vérifiant `navigation_topology.yaml` contre le runtime, dans les deux sens (déclaration → Retour réel, et Retour réel → déclaration).
- Lovelace — Retour contextuel restauré sur `nas-dashboard` (→ `/system-dashboard`) et ajouté sur `meteo-min-max-temperature-dashboard` (→ `/meteo-temperature-dashboard`).
- Système — carte Audit renommée « Audit Système », affiche désormais la version auditée ; nouveau socle `socle_status_label_xl_sans_icone` (80px).

---

## 🧠 ARSENAL HA — [v18.0.3](changelogs/v18/v18_0_3.md) — STABLE — 2026-09-14
**Tags :** meteo, recorder, lovelace, contrats

**Signal net :**
- Météo (tendance température) — contrat `tendance_temperature.md` passé v1.1 → v1.2 : ajout d'une couche de projection statistique ré-échantillonnée (§4.2) corrigeant un faux `indisponible` sur source stable peu bavarde ; six invariants ajoutés (`INV-TEND-15` à `20`).
- Météo (runtime) — ajout de `12_template_sensors/meteo/tendance/projection.yaml` (trois capteurs de projection) ; six capteurs `statistics` 15/60 min repointés sur leur projection ; inclusion Recorder Population A des trois entités.
- Lovelace — carte « Audit & Release Diff » renommée sur le dashboard Système.
- Registre HA — `.storage/core.entity_registry` modifié (diff masqué).

---

## 🧠 ARSENAL HA — [v18.0.4](changelogs/v18/v18_0_4.md) — STABLE — 2026-09-21
**Tags :** aspirateur, notifications, recorder, registres, presence, ci, connectivite, lovelace, git, changelog

**Signal net :**
- Aspirateur (C53) — admissibilité conditionnelle de `idle` au lancement sur carte sans dock accessible (`ASP-INV-100`) et nouveau verdict terminal `CLOTURE/FIN_NOMINALE_HORS_BASE` (`ASP-INV-101`) ; mémoire de mission dédiée (`input_boolean.aspirateur_retour_observe`) ; chantier clos avec réserves (batterie critique non tranchée).
- Notifications — doctrine rédactionnelle formalisée (ponctuation, vocabulaire d'état) ; 4 automations alignées (titres suffixés, ponctuation).
- Présence (C33) — clôture du chantier, critère 4 requalifié : preuve terrain sur un contributeur + preuve statique de symétrie de code ancrée en CI (`check_presence_contracts.py` R4).
- Connectivité — supervision dédiée `sensor.passerelles_ble_synthese` (4 passerelles BLE ESPHome) ; retrait complet des ESP32 de `ping_lan_synthese.md` (v1.2).
- CI — contrat de déploiement des Pull Requests (`pr_deployment_contract.yml`, DEP-001 à DEP-006) ; contrôle REG-3 du registre des chantiers (clôture effective interdite en ① Actifs).
- Registre / doctrine — retrait anticipé du microscope B05 arrosage (C44) ; conventions Git formalisées (commits, branches, worktrees) ; rédaction rétroactive des changelogs v17.3 à v18.0.2.

---

## 🧠 ARSENAL HA — [v18.0.5](changelogs/v18/v18_0_5.md) — STABLE — 2026-10-04
**Tags :** alarme, sirene, volets, volets_pluie, imprimerie, aspirateur, notifications, lovelace, ci, contrats

**Signal net :**
- Alarme (C54, lot 1) — la commande d'arrêt sirène, sonore, n'est plus envoyée au désarmement que si le panneau est `triggered` ; les quatre scripts sirène sonores sont muets en mode test. Validation terrain en attente.
- Volets — `script.volets_fermeture_execute` envoie l'ordre de fermeture sans regarder l'état affiché du volet ; les notifications de pluie annoncent un ordre transmis, sans affirmer que les volets sont fermés (contrat `volets_pluie.md` v2.3.0).
- Imprimerie — ajout de l'automatisation `10180000000007` : alerte si la température ou l'humidité d'un stock reste hors plage 24 h d'affilée.
- Aspirateur (UI) — raccourcis et lancement remontés en haut du panneau, avec un récapitulatif de la composition au-dessus du bouton de lancement.
- Système — notification dédiée pour `release_diff_partial`, distincte de l'échec.
- CI — `check_alarme_contracts.py` : S3, S4, S5 ; `check_volets_pluie_contracts.py` : T13, T14.

---

## 🧠 ARSENAL HA — [v18.0.6](changelogs/v18/v18_0_6.md) — STABLE — 2026-11-23
**Tags :** resilience, presence, bssid, climatisation, ecs, netatmo, recorder, audits, contrats, ci

**Signal net :**
- Résilience des intégrations (C55) — `script.resilience_integration_recover` recharge les entrées une à une par `entry_id`, avant le retrait du rechargement par cible en Home Assistant 2027.4 ; les relances sont reprises après un redémarrage et le blocage au 5ᵉ échec est notifié (contrat v3.5).
- Électroménager (C57) — la fin de cycle est portée par `binary_sensor.lave_vaisselle_fin_cycle_etablie` et `binary_sensor.buanderie_fin_cycle_etablie` ; un redémarrage ne laisse plus un cycle « en cours ». Validation terrain à faire.
- Présence — `binary_sensor.presence_wifi_maison` compare deux BSSID au même format (C58, lot 1 non déployé) ; la notification de présence `10210000000001` ne se relance plus à chaque position reçue.
- Climatisation et ECS — aucune commande de vitesse en mode `dry` ; une publication MQTT refusée ne bloque plus les consignes ECS suivantes (C59).
- Netatmo — `10160000000007` et `10160000000008` rattrapent une station muette depuis 30 min et ne rallument plus une prise coupée.
- Recorder — 363 → 360 entités historisées ; CI — ajout de `check_electromenager_contracts.py`, checkers 88 → 89.

---

## 🧠 ARSENAL HA — [v18.1.0](changelogs/v18/v18_1_0.md) — STABLE — 2026-12-04
**Tags :** zigbee2mqtt, resilience, alarme, bouclage, recorder, lovelace, ci, contrats, registres

**Signal net :**
- Zigbee2MQTT (C60, lot 3a) — ajout d'une sonde toutes les 60 s et de `sensor.zigbee2mqtt_communication_effective` (`verifiee`, `perdue`, `indeterminee`), avec journal, moyen d'essai et carte de diagnostic. Observation seule, sans remédiation.
- Zigbee2MQTT (lot 0) — l'automatisation `10120000000010` redémarre l'add-on installé (`45df7312_zigbee2mqtt`) ; l'ancien identifiant ne lui correspondait pas.
- Alarme (lot 2-A) — un contact d'entrée ou de garage indisponible garde sa dernière valeur valide ; une coupure MQTT ne provoque plus de faux délai d'entrée.
- Contrats — `resilience_integrations.md` v3.8 (communication avec le pont) et `bouclage.md` v2.4.1 (réévaluation au rétablissement, non implémentée).
- CI — contrôles R21 (communication Zigbee2MQTT) et N8 (signaux d'ouverture d'entrée).

---

## 🧠 ARSENAL HA — [v18.2.0](changelogs/v18/v18_2_0.md) — STABLE — 2026-12-26
**Tags :** presence, bssid, ecs, chauffage, meteo, resilience, notifications, checkers, contrats, audits

**Signal net :**
- Présence (C58, L7) — ajout de `binary_sensor.telephone_incoherent_parent_1` / `_2` et de l'automatisation `10120000000035` ; le Wi-Fi d'un téléphone incohérent ne compte plus, un BSSID n'est appris que s'il est apparu après l'arrivée dans la zone et resté stable 2 minutes.
- ECS et chauffage — désinfection de retour soldée seulement si la cible est atteinte (C46) ; cycle vaisselle non refusé après un changement d'année ; retry chauffage armé même si le pont chaudière ne répond pas.
- Correctifs runtime — arrosage (secours Rain Bird rendu actif si Arsenal ne peut pas arroser), volets du séjour sous pluie après `template.reload`, retry du déshumidificateur, alerte VMC, palmarès et humidité relative du jardin, éclairage du jardin le soir.
- Système — retour d'intégration conditionné à la disponibilité (6 chaînes), passage du Bluetti à `offline` notifié, passerelle BLE absente et niveaux de batterie décimaux pris en compte ; notification NAS Imprimerie sous contrat, avec rétablissement (C47).
- Contrats — auto-ajustement de la courbe de chauffe mis à jour d'après le runtime, sans changement de code (`75` v3.0, `76` v1.1).
- CI et audit — contrôles de comportement ajoutés (alarme, UPS, BSSID, ECS, éclairage), lignes commentées ignorées par 7 checkers ; ajout de l'audit transverse du 2026-12-24 (21 arbitrages listés).

---

## 🧠 ARSENAL HA — [v19.0.0](changelogs/v19/v19_0_0.md) — STABLE — 2026-12-30
**Tags :** resilience, panne_secteur, zigbee2mqtt, ecs, boiler, climatisation, vmc, deshumidificateur, netatmo, timers, notifications, presence, ble, ci, contrats

**Signal net :**
- Résilience et pannes — une tentative inhibée par une panne secteur ou un WAN indisponible est reportée de 10 minutes (C56) ; un pont Zigbee2MQTT déjà hors ligne au démarrage est relancé (C60) ; une panne secteur se ferme même si son signal est passé par `unavailable` ; une panne Internet déjà présente au démarrage est traitée.
- ECS et chaudière — cycle interrompu par un arrêt clos au démarrage, retry de consigne corrigé (C59), gardien de consigne réessayé après une panne secteur ou une perte du pont (C61) ; ajout des alertes `10250000000034`, `10250000000035` et `10120000000036`, sans commande.
- Redémarrages — les échéances tombées pendant un arrêt sont reprises (poêle, pluie, alarme, fenêtres, chauffe-eau Petite Maison) ; climatisation, VMC et déshumidificateur relisent la décision courante au retour des équipements ou du courant.
- Netatmo, iDiamant et notifications — rallumage de prise répété jusqu'à cinq fois, redémarrage annoncé seulement s'il est constaté ; les actions passent avant les notifications.
- Présence (C58) — commandes aux téléphones en priorité haute (L8) ; capteurs de mesure (L9) et pilote d'observation BLE (L10, contrat `ble_observation.md`), non lus par la présence ni par l'alarme.
- CI — ajout de `banc_ha.yml`, qui exécute le YAML du dépôt dans un cœur Home Assistant ; checkers 89 → 91. Effets en conditions réelles non constatés pour C56, C59, C60 et C61.

==================================================
FIN INDEX
==================================================