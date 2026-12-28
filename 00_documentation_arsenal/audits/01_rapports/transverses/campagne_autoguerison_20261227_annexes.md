# Campagne d'autoguérison — correctifs soumis à arbitrage

> **NAVIGATION — NON NORMATIF, NON DÉCISIONNEL.** Correctifs essayés en simulation. **Les annexes A, B et C ont été acceptées le 2026-12-28** et ont leur PR en brouillon, qui fait foi. Les autres ne sont appliquées nulle part et attendent une décision de l'opérateur. Un correctif accepté devra encore recevoir sa mise à jour de contrat, sa règle CI et ses essais dans une PR propre.
> Rapport : [`campagne_autoguerison_20261227.md`](campagne_autoguerison_20261227.md) · Index audits : [`../../index.md`](../../index.md)

Chaque extrait s'applique avec `git apply` sur l'arbre qui réunit les PR de la campagne (base `94635b0b`).

---

## Annexe A — Zigbee2MQTT, pont hors ligne

> **Accepté le 2026-12-28 : #953.** Le YAML livré diffère de cet extrait : seul un retour tenu 2 min clôt l'épisode. Ici, un pont qui revenait brièvement remettait le compteur à zéro et dépassait les cinq relances.

**Décision demandée** : corriger maintenant l'axe N1, sans attendre le lot 3b de C60. Le conflit de fusion avec ce lot est certain. Le correctif ne touche ni N2, ni l'échelon E1, ni les gardes de convenance ; il n'ajoute pas l'inhibition pendant une coupure secteur (invariant 8), que le lot 3b prévoit.

| Cas, sur 24 h simulées | Aujourd'hui | Avec le correctif |
|---|---|---|
| Pont déjà hors ligne au démarrage | 0 relance, 0 message | 5 relances, puis blocage notifié |
| Attente entre deux essais finie pendant un arrêt | jamais reprise | reprise jusqu'au plafond |
| `hassio.addon_restart` en erreur | 1 essai, puis silence | 5 essais, puis blocage notifié |
| Retour après blocage | silencieux | « chaîne débloquée » |
| Pont sain rechargé ; module revenu 3 min après le démarrage | 0 relance | 0 relance |

**Clauses** : `resilience_integrations.md`, invariant 7, R-RECOV-4 et R-RECOV-5, applicables malgré l'exception du §7. **Reste non couvert** : un état `unknown` durable.

```diff
diff --git a/11_automations/system/reload_integrations/zigbee.yaml b/11_automations/system/reload_integrations/zigbee.yaml
index 57d12d7b..2697323d 100644
--- a/11_automations/system/reload_integrations/zigbee.yaml
+++ b/11_automations/system/reload_integrations/zigbee.yaml
@@ -44,10 +44,16 @@
     # Hors-ligne avéré (persistant)
     - platform: template
       value_template: >
-        {{ states('binary_sensor.zigbee2mqtt_bridge_connection_state') in ['off','unavailable'] }}
+        {{ states('binary_sensor.zigbee2mqtt_bridge_connection_state') in ['off','unavailable']
+           and is_state('input_boolean.systeme_stable', 'on') }}
       for: "00:05:00"
       id: offline
 
+    # Reprise apres rechargement effectif de ce bloc (bail ou for: perdus)
+    - platform: event
+      event_type: automation_reloaded
+      id: reprise
+
     # Backoff écoulé -> nouvelle tentative si toujours hors-ligne
     - platform: event
       event_type: timer.finished
@@ -93,8 +99,55 @@
               data:
                 value: 0
 
+            - if:
+                - condition: template
+                  value_template: "{{ tentative == 0 }}"
+              then:
+                - stop: "Z2M OK — aucun episode ouvert"
+
+            - service: script.notification_envoyer
+              data:
+                cible: input_text.telephone_parent_1_notify
+                titre: "{{ '✅ Zigbee2MQTT — chaîne débloquée' if plafond else '✅ Zigbee2MQTT — épisode clos' }}"
+                message: >
+                  {{ now().strftime('%d/%m %H:%M') }}
+                  Retour constaté après {{ tentative }} tentative(s)
+                  infructueuse(s). Compteur remis à zéro.
+
             - stop: "Z2M OK — reset"
 
+    # Un timer actif n'est jamais preempte ; incident encore confirme (R-RECOV-5)
+    - choose:
+        - conditions:
+            - condition: template
+              value_template: >
+                {{ trigger.id in ['offline', 'reprise']
+                   and is_state('timer.zigbee2mqtt_reload_backoff', 'active') }}
+          sequence:
+            - stop: "Backoff actif — expiration normale attendue"
+        - conditions:
+            - condition: trigger
+              id: reprise
+          sequence:
+            # Confirmation reprise a zero : le `for:` du bloc recree est perdu.
+            # `stop`, et non `condition` : une condition fausse dans une
+            # branche n'arrete que la branche.
+            - if:
+                - condition: template
+                  value_template: >
+                    {{ states('binary_sensor.zigbee2mqtt_bridge_connection_state') not in ['off', 'unavailable'] }}
+              then:
+                - stop: "Reprise : pont en ligne"
+            - wait_template: >
+                {{ states('binary_sensor.zigbee2mqtt_bridge_connection_state') not in ['off', 'unavailable'] }}
+              timeout: "00:05:00"
+              continue_on_timeout: true
+            - if:
+                - condition: template
+                  value_template: "{{ wait.completed }}"
+              then:
+                - stop: "Reprise : retour avant confirmation"
+
     # ======================================================
     # 🧠 Gardien : si backoff finit mais bridge déjà OK -> annule et stop
     # ======================================================
@@ -132,18 +185,6 @@
 
             - stop: "Plafond atteint"
 
-    # ======================================================
-    # Si on vient d’un nouveau offline, on annule un backoff pendu
-    # ======================================================
-    - choose:
-        - conditions:
-            - condition: trigger
-              id: offline
-          sequence:
-            - service: timer.cancel
-              target:
-                entity_id: timer.zigbee2mqtt_reload_backoff
-
     # ======================================================
     # 📈 Incrément tentatives
     # ======================================================
@@ -156,7 +197,18 @@
     # ======================================================
     # 🔧 Restart add-on Zigbee2MQTT
     # ======================================================
+    # Bail (R-RECOV-4) : arme AVANT l'action. Une execution interrompue
+    # laisse un timer actif, donc une reprise.
+    - service: timer.start
+      target:
+        entity_id: timer.zigbee2mqtt_reload_backoff
+      data:
+        duration: >
+          {% set m = delai_min | int(10) %}
+          {{ '%02d:%02d:%02d' | format((m // 60), (m % 60), 0) }}
+
     - service: hassio.addon_restart
+      continue_on_error: true
       data:
         addon: 45df7312_zigbee2mqtt
 
@@ -191,6 +243,22 @@
                   {{ now().strftime('%d/%m %H:%M') }}
                   Bridge de nouveau en ligne après redémarrage automatique.
 
+        # ⛔ 5e échec : blocage immédiat et notifié (invariant 7)
+        - conditions: "{{ tentative + 1 >= 5 }}"
+          sequence:
+            - service: timer.cancel
+              target:
+                entity_id: timer.zigbee2mqtt_reload_backoff
+
+            - service: script.notification_envoyer
+              data:
+                cible: input_text.telephone_parent_1_notify
+                titre: "⛔ Zigbee2MQTT — blocage sécurité"
+                message: >
+                  {{ now().strftime('%d/%m %H:%M') }}
+                  5 tentatives consécutives échouées.
+                  Relances suspendues jusqu'au retour constaté.
+
       default:
         # ❌ Échec -> backoff + notification
         - service: timer.start
```

---

## Annexe B — VMC, décision perdue pendant l'absence des relais

> **Accepté le 2026-12-28 : #952.** Aucune alerte nouvelle, par décision du propriétaire.

**Décision demandée** : réappliquer la décision courante quand les relais redeviennent disponibles. L'arbitrage A12 de C60 ne réserve que le retour de N2, mais son intention est proche.

| Cas, sur 24 h simulées | Aujourd'hui | Avec le correctif |
|---|---|---|
| Passage en haute vitesse décidé relais absents | jamais appliqué | appliqué dans la minute qui suit le retour |
| Passage en basse vitesse décidé relais absents | jamais appliqué | appliqué, durée minimale respectée |
| Relais absents 1 min pendant l'attente | descente à l'échéance prévue | identique |

La durée minimale est comptée depuis la décision : un retour des relais ne la raccourcit ni ne la rallonge. **Clause** : `vmc.md` §8.4. **Reste non couvert** : deux relais ouverts et une commande sans effet, soit une VMC à l'arrêt sans alerte.

```diff
diff --git a/11_automations/vmc/gestion_auto.yaml b/11_automations/vmc/gestion_auto.yaml
index e32cafb3..af67cc1c 100755
--- a/11_automations/vmc/gestion_auto.yaml
+++ b/11_automations/vmc/gestion_auto.yaml
@@ -92,6 +92,18 @@
       for:
         seconds: 5
 
+    # Retour des relais : une décision prise pendant leur indisponibilité
+    # n'a pas pu être appliquée (§8.4).
+    - platform: state
+      id: retour_relais
+      entity_id: binary_sensor.vmc_coherence_physique
+      from:
+        - "unavailable"
+        - "unknown"
+      to: "on"
+      for:
+        seconds: 5
+
     # Démarrage : appliquer une fois la stabilité atteinte (remplace le
     # bypass homeassistant.start ; aucune reprise implicite avant restauration).
     - platform: state
@@ -178,11 +190,11 @@
                     - stop: "Durée minimale illisible : descente suspendue"
 
                 # Délai sur une transition de décision (anti-commutation) et au
-                # retour de la durée. Au démarrage et sur front de récupération :
-                # application immédiate.
+                # retour de la durée ou des relais. Au démarrage et sur front de
+                # récupération : application immédiate.
                 - if:
                     - condition: template
-                      value_template: "{{ trigger.id in ['decision', 'duree_revenue'] }}"
+                      value_template: "{{ trigger.id in ['decision', 'duree_revenue', 'retour_relais'] }}"
                   then:
                     # Temps RESTANT depuis la décision : la durée entière sur une
                     # transition ; jamais raccourcie ni rallongée ensuite.
```

---

## Annexe C — Campagne de remise en route d'Internet

> **Accepté le 2026-12-28 : #948.** YAML identique.

**Décision demandée** : traiter ARB-8 comme une mise en conformité. Aucun nouvel identifiant.

| Cas simulé | Aujourd'hui | Avec le correctif |
|---|---|---|
| Internet perdu pendant une coupure secteur, ou accès déjà `off` quand Home Assistant démarre | aucune campagne | campagne ouverte après 5 min |
| Fin de minuterie perdue pendant un arrêt, à n'importe quel cycle | campagne figée | délai réarmé, sans recouper la box aussitôt |
| Arrêt pendant les 10 s de coupure | box laissée éteinte | box rallumée après 1 min |
| Panne ordinaire | cycles à 5, 7, 67, 187, 428, 1868 min | identiques |

Essais simulés : 9 réussites sur 21 aujourd'hui, 21 sur 21 avec le correctif.

**Limites**

- Une prise de box coupée à la main hors campagne reste coupée au démarrage et au retour du secteur. Home Assistant en marche, la campagne s'ouvre à 5 min et la rallume, comme aujourd'hui.
- Après un redémarrage, la notification persistante « Coupure Internet » n'est pas recréée.
- Les contrats 10 et 20 de `pannes/internet` seront à préciser dans la même PR.

```diff
diff --git a/11_automations/panne/internet/remediation_cadence.yaml b/11_automations/panne/internet/remediation_cadence.yaml
index 8ee2eac7..95f9b976 100644
--- a/11_automations/panne/internet/remediation_cadence.yaml
+++ b/11_automations/panne/internet/remediation_cadence.yaml
@@ -12,6 +12,7 @@
 #     - comptabilise immédiatement le cycle
 #     - calcule le délai suivant selon la table canonique
 #     - redémarre le timer
+#     - reprend une campagne figée en réarmant ce même délai
 #
 # 🧱 CONTRAT
 #
@@ -40,6 +41,21 @@
       event_type: timer.finished
       event_data:
         entity_id: timer.reboot_box
+      id: echeance
+
+    # Campagne figée : échéance perdue (arrêt de HA, panne secteur) ou prise
+    # restée coupée. Un cycle normal dure 10 s : 1 min l'exclut.
+    - platform: template
+      value_template: >
+        {{ is_state('input_boolean.reboot_box_en_cours', 'on')
+           and is_state('binary_sensor.acces_externe', 'off')
+           and is_state('binary_sensor.panne_secteur_en_cours', 'off')
+           and is_state('input_boolean.systeme_stable', 'on')
+           and is_state('script.cycle_alimentation_box', 'off')
+           and (is_state('timer.reboot_box', 'idle')
+                or is_state('switch.prise_box', 'off')) }}
+      for: "00:01:00"
+      id: reprise
 
   condition:
     - condition: state
@@ -56,16 +72,46 @@
       state: "off"
 
   action:
-    - action: script.cycle_alimentation_box
+    - choose:
+        # Reprise, prise restée coupée : rallumer. Ce rallumage achève le cycle
+        # interrompu, donc le compte, sauf si la cadence court déjà.
+        - conditions:
+            - condition: trigger
+              id: reprise
+            - condition: state
+              entity_id: switch.prise_box
+              state: "off"
+          sequence:
+            - action: switch.turn_on
+              target:
+                entity_id: switch.prise_box
+            - if:
+                - condition: state
+                  entity_id: timer.reboot_box
+                  state: "active"
+              then:
+                - stop: "Prise rallumée, cadence déjà en cours"
+            - action: counter.increment
+              target:
+                entity_id: counter.reboot_box_tentatives
+        # Reprise, prise alimentée : le délai seul, jamais une coupure.
+        - conditions:
+            - condition: trigger
+              id: reprise
+          sequence: []
+      default:
+        - action: script.cycle_alimentation_box
 
-    - action: counter.increment
-      target:
-        entity_id: counter.reboot_box_tentatives
+        - action: counter.increment
+          target:
+            entity_id: counter.reboot_box_tentatives
 
     - variables:
         cycle_en_cours: "{{ states('counter.reboot_box_tentatives') | int(0) }}"
         delai_suivant: >
-          {% if cycle_en_cours == 2 %}
+          {% if cycle_en_cours <= 1 %}
+            00:02:00
+          {% elif cycle_en_cours == 2 %}
             01:00:00
           {% elif cycle_en_cours == 3 %}
             02:00:00
@@ -83,6 +129,10 @@
       data:
         duration: "{{ delai_suivant }}"
 
+    # Une reprise ne coupe pas la box : rien à annoncer.
+    - condition: trigger
+      id: echeance
+
     - action: script.notification_envoyer
       data:
         cible: input_text.telephone_parent_1_notify
diff --git a/11_automations/panne/internet/remediation_ouverture.yaml b/11_automations/panne/internet/remediation_ouverture.yaml
index 9b4b7acb..53b81254 100644
--- a/11_automations/panne/internet/remediation_ouverture.yaml
+++ b/11_automations/panne/internet/remediation_ouverture.yaml
@@ -51,6 +51,18 @@
       to: "off"
       for: "00:05:00"
 
+    # Même panne, front manqué : Internet perdu pendant une panne secteur, ou
+    # déjà absent au démarrage. Une prise trouvée coupée sans campagne est
+    # tenue pour volontaire : rien ne s'ouvre par cette voie.
+    - platform: template
+      value_template: >
+        {{ is_state('binary_sensor.acces_externe', 'off')
+           and is_state('binary_sensor.panne_secteur_en_cours', 'off')
+           and is_state('input_boolean.systeme_stable', 'on')
+           and is_state('input_boolean.reboot_box_en_cours', 'off')
+           and not is_state('switch.prise_box', 'off') }}
+      for: "00:05:00"
+
   condition:
     - condition: state
       entity_id: input_boolean.reboot_box_en_cours
```

---

## Annexe D — Fenêtre restée ouverte pendant un redémarrage

**Décision demandée** : amender `contrats/ouvertures/global.md`, « clos et figé », dont le §9 exige une demande explicite pour toute évolution.

Au démarrage, le marqueur de fin de grâce est remis à `off`. Une fenêtre déjà ouverte ne produit aucun passage de `off` à `on` : la grâce ne repart jamais, et le chauffage continue fenêtre ouverte jusqu'à sa fermeture. Le correctif relance une grâce complète à la stabilisation. Essais simulés : 9 réussites sur 18 aujourd'hui, 18 sur 18 avec le correctif.

```diff
diff --git a/11_automations/ouvertures/chambre_parents/start.yaml b/11_automations/ouvertures/chambre_parents/start.yaml
index a92610fd..6411c83d 100644
--- a/11_automations/ouvertures/chambre_parents/start.yaml
+++ b/11_automations/ouvertures/chambre_parents/start.yaml
@@ -30,6 +30,12 @@
 #         • timer.fenetre_chambre_parents_grace
 #       via le script dédié
 #
+#     - Reprise à la stabilisation du système : une fenêtre
+#       restée ouverte pendant un redémarrage ne produit
+#       aucun passage off → on, et le marqueur de grâce
+#       échue est remis à OFF au démarrage. Une grâce
+#       complète est alors relancée.
+#
 #  🚫 CE QUE CETTE AUTOMATION NE FAIT PAS
 #
 #     - Ne décide pas d’éteindre le chauffage
@@ -63,6 +69,30 @@
     - platform: state
       entity_id: binary_sensor.contact_chambre_parents
       to: "on"
+      id: ouverture
+
+    - platform: state
+      entity_id: input_boolean.systeme_stable
+      to: "on"
+      id: systeme_stable
+
+  condition:
+    - condition: or
+      conditions:
+        - condition: trigger
+          id: ouverture
+        # Fenêtre encore ouverte, sans grâce en cours ni grâce échue
+        - condition: and
+          conditions:
+            - condition: state
+              entity_id: binary_sensor.contact_chambre_parents
+              state: "on"
+            - condition: state
+              entity_id: timer.fenetre_chambre_parents_grace
+              state: "idle"
+            - condition: state
+              entity_id: input_boolean.chambre_parents_grace_echue
+              state: "off"
 
   action:
     - action: script.timer_ouverture_chambre_parents_start
\ No newline at end of file
diff --git a/11_automations/ouvertures/sejour/start.yaml b/11_automations/ouvertures/sejour/start.yaml
index 5d441c1a..cfc1e3e9 100644
--- a/11_automations/ouvertures/sejour/start.yaml
+++ b/11_automations/ouvertures/sejour/start.yaml
@@ -30,6 +30,12 @@
 #         • timer.fenetre_sejour_ouverte_grace
 #       via le script dédié
 #
+#     - Reprise à la stabilisation du système : une fenêtre
+#       restée ouverte pendant un redémarrage ne produit
+#       aucun passage off → on, et le marqueur de grâce
+#       échue est remis à OFF au démarrage. Une grâce
+#       complète est alors relancée.
+#
 #  🚫 CE QUE CETTE AUTOMATION NE FAIT PAS
 #
 #     - Ne décide pas d’éteindre le chauffage
@@ -63,6 +69,30 @@
     - platform: state
       entity_id: binary_sensor.contact_sejour
       to: "on"
+      id: ouverture
+
+    - platform: state
+      entity_id: input_boolean.systeme_stable
+      to: "on"
+      id: systeme_stable
+
+  condition:
+    - condition: or
+      conditions:
+        - condition: trigger
+          id: ouverture
+        # Fenêtre encore ouverte, sans grâce en cours ni grâce échue
+        - condition: and
+          conditions:
+            - condition: state
+              entity_id: binary_sensor.contact_sejour
+              state: "on"
+            - condition: state
+              entity_id: timer.fenetre_sejour_ouverte_grace
+              state: "idle"
+            - condition: state
+              entity_id: input_boolean.sejour_grace_echue
+              state: "off"
 
   action:
     - action: script.timer_ouverture_sejour_start
\ No newline at end of file
```

---

## Annexe E — Rallumage répété d'une prise coupée par Arsenal

**Décision demandée** : amender le §9.1 de `homekit_diagnostic.md` (« Tir unique, aucune boucle ni retry ») et R-PONT-5 de `pont_idiamant.md`.

Si l'ordre de rallumage se perd, la prise reste éteinte. Pour une station, une prise éteinte est ensuite lue comme une coupure volontaire : plus aucune réparation. Le correctif répète le seul ordre de **rallumage**, cinq fois au plus, sans jamais recouper.

| Ordre de rallumage perdu | Aujourd'hui | Avec le correctif |
|---|---|---|
| 1 fois | prise éteinte 30 h après | prise rallumée au 2ᵉ ordre |
| 4 fois | prise éteinte | prise rallumée au 5ᵉ ordre |
| toujours | prise éteinte, 1 ordre | prise éteinte, 5 ordres, avertissement au journal |

**Reste non couvert** : un arrêt de Home Assistant pendant les 8 s de coupure.

**Essai à adapter** : `test_ordre_perdu_signale[on-off]` (#941) vérifie la règle actuelle, un seul ordre. Il échoue avec ce correctif, ce qui est attendu : il devra attendre cinq ordres. Les 16 autres essais de #941 passent.

```diff
diff --git a/10_scripts/meteo/reboot_station.yaml b/10_scripts/meteo/reboot_station.yaml
index 1694c87..21d0157 100644
--- a/10_scripts/meteo/reboot_station.yaml
+++ b/10_scripts/meteo/reboot_station.yaml
@@ -125,13 +125,19 @@ reboot_netatmo:
     - variables:
         _coupee: "{{ is_state(_switch, 'off') }}"
 
-    - service: switch.turn_on
-      target:
-        entity_id: "{{ _switch }}"
+    # Rallumage réaffirmé jusqu'au constat, 5 ordres au plus.
+    # Jamais de seconde coupure.
+    - repeat:
+        sequence:
+          - service: switch.turn_on
+            continue_on_error: true
+            target:
+              entity_id: "{{ _switch }}"
 
-    - wait_template: "{{ is_state(_switch, 'on') }}"
-      timeout: "00:00:10"
-      continue_on_timeout: true
+          - wait_template: "{{ is_state(_switch, 'on') }}"
+            timeout: "00:00:10"
+            continue_on_timeout: true
+        until: "{{ is_state(_switch, 'on') or repeat.index >= 5 }}"
 
     - if:
         - condition: template
```

---

## Annexe F — Cinquième tentative interrompue, blocage muet

**Aucun arbitrage demandé.** Ce correctif touche les fichiers de #928, #930 et #932 : à publier en PR après leur fusion.

Si un arrêt interrompt la 5ᵉ relance d'une intégration, la chaîne se bloque sans message, contre R-RECOV-6. Le correctif ajoute une notification et une ligne de journal. Il ne change ni relance, ni seuil, ni compteur.

```diff
diff --git a/00_documentation_arsenal/contrats/resilience_integrations.md b/00_documentation_arsenal/contrats/resilience_integrations.md
index b8868bdf..bd9efda3 100644
--- a/00_documentation_arsenal/contrats/resilience_integrations.md
+++ b/00_documentation_arsenal/contrats/resilience_integrations.md
@@ -1,7 +1,7 @@
 # ARSENAL — Contrat de résilience des intégrations
 
 **Composant :** `arsenal-ha`
-**Version :** v3.11
+**Version :** v3.12
 **Scope :** Détection et relance automatique des intégrations critiques (gel des données, indisponibilité des entités, échec de configuration d'une entrée) ; pour Zigbee2MQTT, communication effective avec le pont (§7.1).
 **Maille de couverture :** l'**entrée de configuration** (*config entry*) — voir §12.
 **Mode d'application :** report-only — voir §10 et le registre.
@@ -192,6 +192,11 @@ l'épisode, elles ne le referment pas.
 > se lève par retour constaté (R-RECOV-2) ; le second par correction du
 > périmètre, la relance étant alors déclenchée par l'opérateur (déclenchement de
 > l'automatisation de la chaîne) ou par la reprise au démarrage.
+>
+> Une **5ᵉ tentative interrompue** (redémarrage, rechargement des scripts) n'a pas
+> de verdict : le blocage est alors annoncé et journalisé à l'expiration de son
+> bail, ou à la reprise si le bail a expiré pendant l'arrêt. Il peut être annoncé
+> de nouveau à un redémarrage ultérieur, tant que la chaîne reste bloquée.
 
 > **R-RECOV-7 (opposable) — exclusivité par chaîne.** Le script canon refuse
 > tout appel qui n'émane pas de l'exécution **en cours** de l'automatisation de
@@ -460,6 +465,8 @@ Le contrat s'applique en **mode report-only** : les écarts connus inscrits au r
 
 Le contrôle **R20-reset** (v3.10) rejoue le script canon avec les données de chaque appel `op: reset` : compteur remis à zéro et timer arrêté, quel que soit l'état des gardes (R-RECOV-2).
 
+Le contrôle **R20-plafond** (v3.12) rejoue de même les appels `attempt` et `reprise` au plafond : le blocage est annoncé et journalisé si le bail a expiré, jamais s'il a été annulé par un 5ᵉ échec prononcé (R-RECOV-6).
+
 Le contrôle **R22-retour** (v3.10) rend le binaire « retour OK » réel des chaînes à `axe_fraicheur: false` : jamais de retour si aucun membre du groupe ne répond, un seul membre suffit, temporisation présente (R-RECOV-2).
 
 ### 10.1 Dette de migration vers la maille « entrée » (v2.0)
@@ -1102,6 +1109,7 @@ Cette leçon **ne désigne aucune remédiation** pour le pont concerné. Elle é
 
 ## 16. Historique de version
 
+- **v3.12** — **Blocage annoncé après une 5ᵉ tentative interrompue.** Le bail relançait bien la chaîne, mais le script s'arrêtait au plafond en supposant le blocage déjà notifié. R-RECOV-6 complétée, contrôle **R20-plafond** ajouté. Une notification et une ligne de journal ; aucune relance, aucun seuil ni compteur ne change.
 - **v3.11** — **Un retour bref n'est pas un retour constaté.** Le binaire « retour OK » lisait l'indisponibilité franche, qui attend 5 minutes, et l'âge des données, qui se fige bas. Un retour d'une seconde refermait donc l'épisode 2 minutes plus tard, intégration absente, avec une notification de clôture et un budget de relances neuf. Les sept chaînes à axe fraîcheur (Netatmo, Airstage, Overkiz, les deux stations HomeKit, SwitchBot Cloud, Synology) lisent désormais leurs membres. Invariant 5 précisé, contrôle **R22-presence** ajouté. Aucun seuil, délai ni plafond ne change.
 - **v3.10** — **Un retour constaté referme l'épisode sur toutes les chaînes.** La garde de cohérence des axes, introduite avec `axe_fraicheur: false` (v2.3), arrêtait aussi `op: reset`. SwitchBot BLE et le pont iDiamant, seules chaînes concernées, ne remettaient leur compteur à zéro que si le retour survenait dans le délai d'attente d'une tentative. Le reset étant désormais accepté, le retour OK de ces deux chaînes exige aussi qu'un membre réponde pendant toute la temporisation : un retour d'une seconde ne referme plus rien. R-RECOV-2 et R-AXE1-3 précisés, contrôles **R20-reset** et **R22-retour** ajoutés. Aucun seuil, délai ni plafond ne change.
 - **v3.9** — **Report d'une tentative inhibée** (chantier C56). Ajout de **R-RECOV-8** : une garde d'inhibition (panne secteur, WAN) arme le timer de backoff de la chaîne au lieu d'arrêter la tentative sans suite ; §2, invariants 8 et 11, §11.4 et R20 alignés. Les bornes ne changent pas : même backoff, même plafond, aucune action sous garde. La chaîne Zigbee2MQTT, hors script canon, n'est pas concernée (R-Z2M-8, chantier C60).
@@ -1130,4 +1138,4 @@ Cette leçon **ne désigne aucune remédiation** pour le pont concerné. Elle é
 
 ---
 
-*Arsenal — document contractuel · résilience des intégrations · maille entrée de configuration · v3.11*
+*Arsenal — document contractuel · résilience des intégrations · maille entrée de configuration · v3.12*
diff --git a/10_scripts/system/resilience_integration_recover.yaml b/10_scripts/system/resilience_integration_recover.yaml
index 79ed7714..24eb1723 100644
--- a/10_scripts/system/resilience_integration_recover.yaml
+++ b/10_scripts/system/resilience_integration_recover.yaml
@@ -286,12 +286,38 @@ resilience_integration_recover:
     # =========================
 
     # ⛔ Plafond : la chaîne est déjà bloquée par épuisement, et ce blocage a
-    # été notifié au 5ᵉ échec (R-RECOV-6). Rien à faire jusqu'au retour
-    # constaté (R-RECOV-2).
+    # été notifié au 5ᵉ échec (R-RECOV-6), sauf 5ᵉ tentative interrompue.
+    # Aucune relance jusqu'au retour constaté (R-RECOV-2).
     - if:
         - condition: template
           value_template: "{{ plafond }}"
       then:
+        # Un 5ᵉ échec prononcé annule le bail (`cancelled`). Un bail expiré
+        # (`finished`) prouve donc que la 5ᵉ tentative a été interrompue avant
+        # son verdict : le blocage n'a jamais été annoncé (R-RECOV-6). Annoncé à
+        # l'expiration, ou à la reprise si elle est survenue pendant l'arrêt.
+        - if:
+            - condition: template
+              value_template: >
+                {{ state_attr(backoff_timer, 'last_transition') == 'finished'
+                   and (op == 'reprise'
+                        or now() - states[backoff_timer].last_changed < timedelta(seconds=10)) }}
+          then:
+            - service: logbook.log
+              data:
+                name: "Résilience intégration"
+                message: >
+                  chaine={{ prefix }} op={{ op }} issue=blocage_epuisement
+                  tentative={{ tentative }} motif=tentative_interrompue
+            - service: script.notification_envoyer
+              data:
+                cible: input_text.telephone_parent_1_notify
+                titre: "⛔ {{ prefix }} — blocage sécurité"
+                message: >
+                  {{ now().strftime('%d/%m %H:%M') }}
+                  {{ plafond_n }} tentatives faites, la dernière interrompue
+                  avant son verdict. Relances automatiques arrêtées jusqu'au
+                  retour de l'intégration.
         - stop: "Chaîne bloquée par épuisement — relances suspendues jusqu'au retour constaté"
 
     # 🔁 Reprise après stabilisation : un backoff actif n'est jamais préempté,
diff --git a/scripts/arsenal_contracts/check_resilience_integrations_contracts.py b/scripts/arsenal_contracts/check_resilience_integrations_contracts.py
index 4d655e3b..a8f32137 100644
--- a/scripts/arsenal_contracts/check_resilience_integrations_contracts.py
+++ b/scripts/arsenal_contracts/check_resilience_integrations_contracts.py
@@ -785,9 +785,9 @@ MONDES_RESET = ("on", "off", "unavailable")
 class _EtatsHA:
     """`states` d'un template HA : toute entité vaut `valeur`, contexte de l'appelant."""
 
-    def __init__(self, valeur, contexte):
+    def __init__(self, valeur, contexte, change):
         self.valeur = valeur
-        self.objet = type("Etat", (), {"state": valeur, "context": contexte})()
+        self.objet = type("Etat", (), {"state": valeur, "context": contexte, "last_changed": change})()
 
     def __call__(self, _entite, *_a):
         return self.valeur
@@ -796,12 +796,13 @@ class _EtatsHA:
         return self.objet
 
 
-def _rejouer_canon(sequence, donnees, valeur):
+def _rejouer_canon(sequence, donnees, valeur, transition=None, age_s=0):
     """Exécute la séquence jusqu'au premier arrêt. Retourne (services appelés, motif d'arrêt)."""
     contexte = type("Contexte", (), {"id": "ctx"})()
     env = _environnement_jinja()
-    ctx = dict(donnees, context=contexte, states=_EtatsHA(valeur, contexte),
-               is_state=lambda _e, v: v == valeur)
+    change = env.globals["now"]() - env.globals["timedelta"](seconds=age_s)
+    ctx = dict(donnees, context=contexte, states=_EtatsHA(valeur, contexte, change),
+               is_state=lambda _e, v: v == valeur, state_attr=lambda _e, _a: transition)
     effets = []
 
     def rendre(g):
@@ -867,6 +868,32 @@ def violations_reset(doc, appels):
     return sorted(problemes)
 
 
+# R20-plafond — (dernière transition du bail, son âge, opérations qui annoncent le blocage)
+CAS_PLAFOND = (("finished", 0, ("attempt", "reprise")), ("finished", 3600, ("reprise",)),
+               ("cancelled", 0, ()))
+
+
+def violations_plafond(doc, appels):
+    """R20-plafond : au plafond, seul un bail expiré fait annoncer le blocage (R-RECOV-6)."""
+    script = (doc or {}).get("resilience_integration_recover") if isinstance(doc, dict) else None
+    if not isinstance(script, dict):
+        return ["script canon introuvable ou illisible"]
+    problemes = set()
+    for donnees in appels:
+        if donnees.get("op") not in ("attempt", "reprise"):
+            continue
+        for transition, age_s, annonce in CAS_PLAFOND:
+            attendu = ["logbook.log", "script.notification_envoyer"] if donnees["op"] in annonce else []
+            try:
+                effets, motif = _rejouer_canon(script.get("sequence", []), donnees, "5", transition, age_s)
+            except ValueError as err:
+                effets, motif = [("rejeu impossible",)], str(err)
+            if [e[0] for e in effets] != attendu:
+                problemes.add(f"{donnees.get('notify_title_prefix')} : op {donnees['op']} au plafond, bail "
+                              f"{transition} depuis {age_s} s : {[e[0] for e in effets]} (« {motif} »)")
+    return sorted(problemes)
+
+
 # R22-retour — sur une chaîne sans axe fraîcheur, le retour OK lit les membres du
 # groupe (R-RECOV-2). Le binaire d'indisponibilité ne repasse à `on` qu'après sa
 # propre temporisation : seul, il laisse un retour d'une seconde refermer
@@ -2375,6 +2402,13 @@ def main():
                f"{sum(1 for a in appels_chaines if a.get('op') == 'reset')} appels op: reset rejoués : "
                f"compteur remis à zéro et timer arrêté, quel que soit l'état des gardes (R-RECOV-2)")
 
+    viol_plafond = violations_plafond(load_yaml(FILE_SCRIPT_CANON), appels_chaines)
+    if viol_plafond:
+        record("Action canon", "R20-plafond", FAIL, " ; ".join(viol_plafond))
+    else:
+        record("Action canon", "R20-plafond", PASS,
+               "5ᵉ tentative interrompue : blocage annoncé et journalisé ; déjà annoncé, il ne l'est plus (R-RECOV-6)")
+
     autorises = {FILE_SCRIPT_CANON.relative_to(ROOT).as_posix()}
     autorises |= {i["automation"]["fichier"] for i in chaines}
     hors = references_canon_hors_chaines(autorises)
@@ -2714,6 +2748,23 @@ def selftest():
     }.items():
         assert violations_reset(doc, appel_reset), f"selftest R20-reset: « {nom} » non détecté"
 
+    # ── R20-plafond — annoncé si et seulement si le bail a expiré ──
+    def script_plafond(garde):
+        return {"resilience_integration_recover": {"sequence": [
+            {"if": [{"condition": "template", "value_template": garde}],
+             "then": [{"service": "logbook.log"}, {"service": "script.notification_envoyer"}]},
+            {"stop": "plafond"}]}}
+    expire = "state_attr(backoff_timer, 'last_transition') == 'finished'"
+    recent = "now() - states[backoff_timer].last_changed < timedelta(seconds=10)"
+    appels_plafond = [{"op": op, "backoff_timer": "timer.x"} for op in ("attempt", "reprise")]
+    assert violations_plafond(script_plafond(f"{{{{ {expire} and (op == 'reprise' or {recent}) }}}}"),
+                              appels_plafond) == [], "selftest R20-plafond: faux positif"
+    for nom, garde in {"muet": "false", "répété à chaque appel": expire,
+                       "sans la reprise": f"{expire} and {recent}",
+                       "blocage déjà annoncé": f"op == 'reprise' or {recent}"}.items():
+        assert violations_plafond(script_plafond(f"{{{{ {garde} }}}}"), appels_plafond), \
+            f"selftest R20-plafond: « {nom} » non détecté"
+
     # ── R22-retour — un binaire temporisé ne prouve pas la présence à l'instant ──
     def retour_x(lecture, delai="00:02:00"):
         return [{"binary_sensor": [{"unique_id": "ok_x", "delay_on": delai, "state":
```

---

## Annexe G — Eau chaude, cycle interrompu exploité comme valide

> **Retirée le 2026-12-28 : ne pas appliquer.** Le tableau suppose que la chaudière s'arrête avec Home Assistant. Rejoué avec une chaudière qui garde sa consigne, le défaut disparaît presque (0,2 à 0,4 °C, comme un cycle normal), et ce correctif déclare en échec des désinfections réussies.

**Décision demandée** : autoriser le gel `10250000000026` à refuser un cycle dont la session n'a jamais été fermée. Le watchdog, figé par `arbitrage_watchdog_ecs.md` §4, n'est pas modifié.

| Cas simulé : redémarrage court pendant un cycle | Aujourd'hui | Avec le correctif |
|---|---|---|
| Cycle 35 → 50 °C coupé à 42 °C | réglage de 3,2 à 1,2 °C | réglage inchangé |
| Désinfection de retour interrompue | peut être déclarée réussie, dette effacée | échec, dette conservée |
| Cycle normal | appris (3,2 → 4,0) | appris (3,2 → 4,0) |

**Limites**

- Une désinfection de plus de 30 min, encore en cours au moment du gel, ne serait plus apprise.
- Le signal de fin de cycle reste émis après un watchdog, contrairement à `ecs_fin_de_cycle.md` §7.3.
- Les contrats `11` §3.3 et `automation_10250000000026.md` seront à amender dans la même PR.

```diff
diff --git a/11_automations/ecs/inertie/gel.yaml b/11_automations/ecs/inertie/gel.yaml
--- a/11_automations/ecs/inertie/gel.yaml
+++ b/11_automations/ecs/inertie/gel.yaml
@@ -82,7 +82,8 @@
           {% set t0 = (parts[3] | float(0)) if (parts | length >= 4) else none %}
           {% set delta_min = 0.5 %}
           {% set ok =
-               duree > 0
+               is_state('input_boolean.ecs_pipeline_en_cours', 'off')
+               and duree > 0
                and temp_max_reelle > 0
                and (t0 is not none)
                and (temp_max_reelle - (t0 | float(0))) >= delta_min
```

---

## Annexe H — Eau chaude, réponse passée prise pour une confirmation

> **Toujours en attente.** #951 répare le retry existant sans toucher à ce point, et dépend du comportement actuel : ne pas livrer cet extrait sans les Lots 1 et 2.

**Décision demandée** : le GO des Lots 1 et 2 de C59, ensemble, avec le mode N-2. Ce correctif en est la première brique : il répond au défaut D7 (A-AC-1, A-CF-2).

Le script pont rend le résultat de sa propre commande, et `script.ecs_appliquer_consigne_confirmee` ne lit plus que lui. Neuf essais avec le capteur MQTT réel du dépôt : 7 échecs sur `main`, 9 réussites avec le correctif.

**À ne pas livrer seul.** Le cycle se fermerait en moins d'une minute, toujours sans alerte, et la relance ne s'armerait pas (ARB-11). Aujourd'hui, le boost rattrape en partie une commande perdue, par hasard.

**Règle CI à prévoir** dans `check_ecs_securite.py` : le script confirmé ne lit pas `sensor.boiler_ack_dhw_set_setpoint_status`. **Reste non couvert** : le gardien post-prélèvement `10250000000005` fait la même lecture ; lui rendre le résultat du pont le ferait alerter à tort après chaque cycle réussi.

```diff
diff --git a/10_scripts/ecs/appliquer_consigne_bridge.yaml b/10_scripts/ecs/appliquer_consigne_bridge.yaml
index eb615305..3c79c100 100644
--- a/10_scripts/ecs/appliquer_consigne_bridge.yaml
+++ b/10_scripts/ecs/appliquer_consigne_bridge.yaml
@@ -180,6 +180,10 @@ ecs_appliquer_consigne_bridge:
           step: 1
           mode: box
           unit_of_measurement: "°C"
+    transaction_obligatoire:
+      name: Transaction obligatoire
+      description: "Envoyer la commande même si la consigne lue est déjà la bonne"
+      required: false
 
   sequence:
     # ======================================================
@@ -187,6 +191,8 @@ ecs_appliquer_consigne_bridge:
     # ======================================================
     - variables:
         effective_target_temp: "{{ target_temp | int(none) }}"
+        # Rendu à l'appelant : la réponse à CETTE commande, jamais une réponse passée.
+        sans_commande: {resultat: aborted, motif: "aucune commande envoyée"}
 
     # ======================================================
     # ETAPE 1 : PRECHECK
@@ -198,6 +204,7 @@ ecs_appliquer_consigne_bridge:
                 {{ not is_state('binary_sensor.boiler_commandable_dhw_setpoint', 'on') }}
           sequence:
             - stop: "Capacite d execution indisponible pour le role dhw_setpoint — aborted"
+              response_variable: sans_commande
 
         - conditions:
             - condition: template
@@ -205,6 +212,7 @@ ecs_appliquer_consigne_bridge:
                 {{ states('input_text.boiler_req_dhw_set_setpoint') | trim != '' }}
           sequence:
             - stop: "Helper transactionnel residuel non vide — aborted"
+              response_variable: sans_commande
 
         - conditions:
             - condition: template
@@ -216,6 +224,7 @@ ecs_appliquer_consigne_bridge:
                 }}
           sequence:
             - stop: "Consigne ECS invalide — aborted"
+              response_variable: sans_commande
 
     # ======================================================
     # ETAPE 2 : NO-OP LOCAL SI DEJA CONFORME
@@ -226,9 +235,11 @@ ecs_appliquer_consigne_bridge:
             {{
               is_number(states('sensor.boiler_dhw_setpoint'))
               and (states('sensor.boiler_dhw_setpoint') | int) == effective_target_temp
+              and not (transaction_obligatoire | default(false) | bool)
             }}
       then:
         - stop: "Consigne ECS deja appliquee — no-op local"
+          response_variable: sans_commande
 
     # ======================================================
     # ETAPE 3 : VARIABLES D'EMISSION
@@ -269,6 +280,7 @@ ecs_appliquer_consigne_bridge:
               data:
                 value: ""
             - stop: "Post-ecriture helper echouee — aborted"
+              response_variable: sans_commande
 
     # ======================================================
     # ETAPE 6 : PUBLICATION MQTT
@@ -361,6 +373,15 @@ ecs_appliquer_consigne_bridge:
               ECS timeout local HA — bridge:
               {{ states('binary_sensor.boiler_bridge_online') }}
 
+    - variables:
+        conclusion:
+          resultat: >-
+            {% if states('sensor.boiler_ack_dhw_set_setpoint_request_id') == boiler_request_id
+                  and states('sensor.boiler_ack_dhw_set_setpoint_status') in ['applied', 'rejected'] %}
+              {{ states('sensor.boiler_ack_dhw_set_setpoint_status') }}
+            {% else %}timeout{% endif %}
+          motif: "{{ states('sensor.boiler_ack_dhw_set_setpoint_reason') }}"
+
     # ======================================================
     # ETAPE 9 : LIBERATION TRANSACTIONNELLE
     # ======================================================
@@ -368,4 +389,7 @@ ecs_appliquer_consigne_bridge:
       target:
         entity_id: input_text.boiler_req_dhw_set_setpoint
       data:
-        value: ""
\ No newline at end of file
+        value: ""
+
+    - stop: "Transaction conclue"
+      response_variable: conclusion
diff --git a/10_scripts/ecs/appliquer_consigne_confirmee.yaml b/10_scripts/ecs/appliquer_consigne_confirmee.yaml
index f7a2a3e1..8451e69f 100644
--- a/10_scripts/ecs/appliquer_consigne_confirmee.yaml
+++ b/10_scripts/ecs/appliquer_consigne_confirmee.yaml
@@ -79,19 +79,21 @@ ecs_appliquer_consigne_confirmee:
 
     # ======================================================
     # 📤 ETAPE 2 : Appel bridge ECS
-    # Seul target_temp est transmis au bridge.
+    # Le bridge rend le résultat de la commande envoyée.
     # Le contexte est interne à cet exécuteur.
     # ======================================================
     - action: script.ecs_appliquer_consigne_bridge
       data:
         target_temp: "{{ target_temp | int }}"
+        transaction_obligatoire: true
+      response_variable: conclusion
 
     # ======================================================
     # 📥 ETAPE 3 : Lire le résultat ACK
     # ======================================================
     - variables:
-        ack_status: "{{ states('sensor.boiler_ack_dhw_set_setpoint_status') }}"
-        ack_reason: "{{ states('sensor.boiler_ack_dhw_set_setpoint_reason') }}"
+        ack_status: "{{ conclusion.resultat | default('aborted') }}"
+        ack_reason: "{{ conclusion.motif | default('commande ignorée') }}"
 
     # ======================================================
     # ✅ ETAPE 4 : Ecrire le statut final normalisé
```

---

## Annexe I — Déshumidificateur, arrêt perdu au redémarrage et commandes sans mesure

**Décisions demandées**, indépendantes l'une de l'autre :

1. **Au démarrage, réévaluer la décision au lieu de recopier l'état réel** (chantier C40, INV-AUT-6). Aujourd'hui, si le besoin a disparu pendant l'arrêt de Home Assistant, l'appareil tourne encore six heures plus tard et la conformité affiche `on`. Effet à accepter : l'appareil peut s'arrêter 5 minutes après un redémarrage, durée minimale de marche échue.
2. **N'émettre aucune commande quand la prise de mesure est illisible** (C34, lot P4 n° 4). Aujourd'hui, après une coupure de plus de 30 minutes avec le SwitchBot joignable, deux commandes partent vers un appareil sans courant, puis plus rien au retour. Effet à accepter : prise muette, aucune mise en marche, même manuelle, jusqu'à son retour ; en manuel, la consigne est alors à donner de nouveau.

Cinquante-cinq essais simulés réussis, dont les 49 de la PR et 6 nouveaux. Contrat, règle CI et essais sont déjà dans l'extrait.

**À appliquer après la PR du déshumidificateur.** Sans elle, rien ne relance l'appareil au retour de la prise, et la décision 2 perdrait des mises en marche.

```diff
diff --git a/00_documentation_arsenal/contrats/deshumidificateur/autorite_de_domaine.md b/00_documentation_arsenal/contrats/deshumidificateur/autorite_de_domaine.md
index e10ee442..e85676a6 100644
--- a/00_documentation_arsenal/contrats/deshumidificateur/autorite_de_domaine.md
+++ b/00_documentation_arsenal/contrats/deshumidificateur/autorite_de_domaine.md
@@ -101,4 +101,4 @@ gate (v1.1), durée de stabilité déjà exigée du besoin ([`deshumidificateur.
 
-En automatique, la convergence au démarrage recopie l'état réel, sauf besoin non servi, qu'elle publie `on` :
-elle ne reprend donc pas un **arrêt** en attente au moment du redémarrage. Un redémarrage relance
+En automatique, la convergence au démarrage **réévalue** la décision, durées minimales de marche et d'arrêt
+comprises : elle reprend une marche comme un **arrêt** en attente. Un redémarrage relance
 l'application même après un échec déjà qualifié : le plafond de deux corrections vaut pour **chaque**
@@ -120,5 +120,6 @@ nouveau l'état voulu. Le redémarrage suivant l'applique aussi, si les deux son
 
-**Mesure absente (v1.1).** La convergence n'agit jamais sans mesure lisible, au démarrage comme au retour.
-Cette garde ne couvre qu'elle : sans mesure, l'état réel vaut `off` (repli retenu, C34 vague 1, § 10.5), et
-une décision ordinaire ou un retry peut encore émettre une commande.
+**Mesure absente (v1.1).** Sans mesure lisible, l'état réel vaut `off` (repli retenu, C34 vague 1, § 10.5).
+Ni la convergence ni l'écrivain n'agissent alors, dans les deux régimes : aucune mise en marche n'est
+possible avant le retour de la prise. Ce retour reprend la décision en automatique ; en manuel, la consigne
+est à donner de nouveau.
 
diff --git a/10_scripts/deshumidificateur/forcer_etat.yaml b/10_scripts/deshumidificateur/forcer_etat.yaml
index c072c310..02902af3 100644
--- a/10_scripts/deshumidificateur/forcer_etat.yaml
+++ b/10_scripts/deshumidificateur/forcer_etat.yaml
@@ -46,6 +46,8 @@
 #     Si l'émission lève une erreur, `continue_on_error` laisse la séquence
 #     atteindre le guard : l'échec est qualifié et compte dans les deux
 #     corrections, au lieu d'avorter sans verdict.
+#   - Sans mesure lisible, `binary_sensor.deshumidificateur_actif` vaut `off` :
+#     la prise est donc lue ici, et aucune commande n'est émise à l'aveugle.
 #   - Toute validation repose exclusivement sur le guard.
 #   - La synchronisation avec le guard repose sur l'écriture de
 #     input_text.deshum_guard_last_ts.
@@ -81,7 +83,8 @@ set_deshumidificateur_state:
         - conditions:
             - condition: template
               value_template: >
-                {{ current_real_state in ['unknown', 'unavailable'] }}
+                {{ current_real_state in ['unknown', 'unavailable']
+                   or not is_number(states('sensor.prise_deshumidificateur_power')) }}
           sequence:
             - stop: "Source de verite indisponible"
 
diff --git a/11_automations/deshumidificateur/convergence_boot.yaml b/11_automations/deshumidificateur/convergence_boot.yaml
index a6ffaff7..0bc0eeb3 100644
--- a/11_automations/deshumidificateur/convergence_boot.yaml
+++ b/11_automations/deshumidificateur/convergence_boot.yaml
@@ -33,8 +33,8 @@
 #        budget (deux corrections au plus) ;
 #     2. titulaire AUTO :
 #          avant = decision_auto RESTAURÉ (scalaire connu, lu AVANT) ;
-#          converger_auto publie D et le retourne (boot : conservateur ;
-#          retour : politique complète, durées minimales comprises) ;
+#          converger_auto publie D et le retourne (politique complète, durées
+#          minimales comprises, au démarrage comme au retour) ;
 #          exclusivité A/B sur valeurs connues (aucune relecture du template sensor) :
 #            D ∉ {on,off}  → abstention (etat_commande indisponible) ;
 #            D != avant    → le changement d'état portera l'impulsion (trigger A) ;
@@ -151,10 +151,9 @@
                 avant: "{{ states('input_select.deshumidificateur_decision_auto') }}"
             - service: script.deshumidificateur_converger_auto
               data:
-                # Boot : conservateur (recopie l'état réel, sauf besoin non
-                # servi : un arrêt en attente n'est pas repris). Retour de disponibilité : politique
-                # complète, durées minimales de marche et d'arrêt comprises.
-                contexte: "{{ 'boot' if trigger.id == 'demarrage' else 'restitution' }}"
+                # Politique complète dans les deux cas : un arrêt en attente est
+                # repris, durées minimales de marche et d'arrêt comprises.
+                contexte: restitution
               response_variable: conv
             # Exclusivité A/B : événement SEULEMENT si l'exécutoire ne change pas.
             - choose:
diff --git a/scripts/arsenal_contracts/check_deshumidificateur_metier_contracts.py b/scripts/arsenal_contracts/check_deshumidificateur_metier_contracts.py
index 9f0a1094..0053f7a8 100644
--- a/scripts/arsenal_contracts/check_deshumidificateur_metier_contracts.py
+++ b/scripts/arsenal_contracts/check_deshumidificateur_metier_contracts.py
@@ -324,8 +324,8 @@ def test_convergence_part_sur_des_fronts():
         "Convergence : un besoin sans décision suit les exigences de l'activation ordinaire",
     )
     assert_ok(
-        "'boot' if trigger.id == 'demarrage' else 'restitution'" in actions,
-        "Convergence : le retour de disponibilité doit appliquer la politique complète",
+        "'contexte': 'restitution'" in actions and actions.count("'contexte'") == 1,
+        "Convergence : démarrage et retour doivent appliquer la politique complète",
     )
 
     gel = yaml.safe_load(read(require_file("08_timers/deshumidificateur/blocage.yaml")))
@@ -341,6 +341,12 @@ def test_convergence_part_sur_des_fronts():
         "Ecrivain : une erreur de commande doit atteindre le guard (continue_on_error)",
     )
 
+    assert_ok(
+        re.search(r"or not is_number\(states\('sensor\.prise_deshumidificateur_power'\)\) \}\}\n"
+                  r"\s+sequence:\n\s+- stop:", ecrivain) is not None,
+        "Ecrivain : aucune commande sans mesure lisible",
+    )
+
     print("✔ convergence declenchee par des fronts, retour de disponibilite garde")
 
 
diff --git a/tools/banc_ha/tests/test_deshum_convergence.py b/tools/banc_ha/tests/test_deshum_convergence.py
index 534245d3..6b931ca1 100644
--- a/tools/banc_ha/tests/test_deshum_convergence.py
+++ b/tools/banc_ha/tests/test_deshum_convergence.py
@@ -134,6 +134,21 @@ async def test_demarrage_conforme(banc, marche):
     assert (appareil.marche, appareil.commandes) == (marche, [])
 
 
+@pytest.mark.parametrize("stabilisation", ["premiere", "derniere"])
+@pytest.mark.parametrize("deja_decide", [False, True])
+async def test_demarrage_arret_en_attente(banc, deja_decide, stabilisation):
+    """Le besoin a disparu pendant l'arrêt de HA, ou l'arrêt était décidé sans SwitchBot."""
+    b, appareil = await _monter(banc, marche=True)
+    if deja_decide:
+        await appareil.changer(bot=False)
+        await b.poser(CRITERE, "off")
+        await b.avancer(minutes=10)
+        appareil.bot = True
+    await _redemarrer(b, appareil, "off", stabilisation=stabilisation)
+    await b.avancer(minutes=9)
+    assert (appareil.marche, appareil.commandes) == (False, ["off"])
+
+
 @pytest.mark.parametrize("bot_absent", [False, True])
 async def test_demarrage_besoin_revise(banc, bot_absent):
     """Un besoin restauré, démenti 30 s après la stabilité, ne lance pas de cycle."""
@@ -388,6 +403,36 @@ async def test_longue_coupure_en_marche(banc):
     assert (appareil.marche, appareil.commandes) == (True, ["on"])
 
 
+async def test_longue_coupure_switchbot_joignable(banc):
+    """SwitchBot sur pile : aucune commande sans mesure, puis reprise au retour du courant."""
+    b, appareil = await _monter(banc, marche=True)
+    appareil.obeit = False
+    await appareil.changer(marche=False, prise=False)
+    await b.avancer(hours=2)
+    assert appareil.commandes == []
+    appareil.obeit = True
+    await appareil.changer(prise=True)
+    await b.avancer(minutes=3)
+    assert (appareil.marche, appareil.commandes) == (True, ["on"])
+
+
+async def test_manuel_marche_demandee_sans_mesure(banc):
+    """Effet accepté : la consigne reste sans effet et doit être donnée de nouveau."""
+    b, appareil = await _monter(banc)
+    await _manuel(b, "off")
+    await appareil.changer(prise=False)
+    await b.avancer(minutes=5)
+    await _choisir(b, "consigne_manuelle", "on")
+    await b.avancer(hours=1)
+    await appareil.changer(prise=True)
+    await b.avancer(hours=1)
+    assert appareil.commandes == []
+    for choix in ("off", "on"):
+        await _choisir(b, "consigne_manuelle", choix)
+        await b.avancer(minutes=1)
+    assert (appareil.marche, appareil.commandes) == (True, ["on"])
+
+
 async def test_besoin_disparu_pendant_l_absence(banc):
     """La décision est réévaluée au retour, pas rejouée. Les clignotements sont neutres."""
     b, appareil = await _monter(banc)
```

---

## Annexe J — Déshumidificateur, décision réappliquée à chaque changement du besoin

**Décision demandée** : l'automatisation `10060000000011` ne doit-elle réagir qu'à une nouvelle décision, au prix d'un rattrapage accidentel en régime manuel ? Aujourd'hui, elle réagit aussi aux attributs de `sensor.deshumidificateur_etat_commande`. L'un d'eux recopie le besoin : chaque changement du besoin réapplique la décision en cours.

**Ce qu'on gagne.** Le plafond de deux corrections est tenu : un appareil qui n'obéit pas ne reçoit plus deux commandes à chaque changement du besoin. Une marche en attente ne part plus au moment où le besoin disparaît, ni un arrêt au moment où il revient. En manuel, un appareil arrêté ou lancé à son bouton n'est plus repris par un changement du besoin.

**Ce qu'on perd.** Une consigne manuelle donnée pendant l'absence du SwitchBot, ou un arrêt manuel donné pendant celle de la prise, n'est plus appliqué au changement suivant du besoin. Il faut choisir l'autre état, puis de nouveau l'état voulu. La conformité affiche `on` dans ce cas, aujourd'hui comme avec le correctif : rien ne prévient. En automatique, aucune perte dans les dix cas essayés ; après un échec, la reprise attend que le besoin revienne et tienne 5 minutes.

**Recommandation** : accepter, sans urgence. Le rattrapage perdu est un hasard, à une heure imprévisible, et le même mécanisme défait les gestes au bouton.

Le correctif touche aussi `script.deshumidificateur_entrer_mode_manuel`. Sans cet ajout, choisir « marche » sur un appareil arrêté à son bouton n'aurait plus d'effet quand la décision automatique est déjà la marche. Cinquante-huit essais simulés réussis, contre 15 échecs sans le correctif. Contrat, règle CI et essais sont déjà dans l'extrait.

**À appliquer après la PR du déshumidificateur** : sans elle, une décision en attente au retour du SwitchBot n'aurait plus aucun rattrapage avant une nouvelle décision. L'extrait s'applique seul ou avec l'annexe précédente, dans un ordre ou dans l'autre : 64 essais réussis ensemble.

```diff
diff --git a/00_documentation_arsenal/contrats/deshumidificateur/autorite_de_domaine.md b/00_documentation_arsenal/contrats/deshumidificateur/autorite_de_domaine.md
index e10ee442..29418cd3 100644
--- a/00_documentation_arsenal/contrats/deshumidificateur/autorite_de_domaine.md
+++ b/00_documentation_arsenal/contrats/deshumidificateur/autorite_de_domaine.md
@@ -83,3 +83,4 @@ silencieuse**. **Entrée en manuel — atomique et supervisée** : (1) valider l
 à défaut abstention + cause ; (2) écrire la consigne ; (3) transférer l'autorité (titulaire → manuel) ;
-(4) convergence par la décision exécutoire unique (§2). L'UI **appelle** ces primitives sans orchestrer.
+(4) convergence par la décision exécutoire unique (§2), par une impulsion unique si le transfert ne change
+pas sa valeur (v1.1). L'UI **appelle** ces primitives sans orchestrer.
 **Médiation par intention** (patron clim/VMC/chauffage) : le sélecteur écrit un **porteur d'intention de
@@ -117,4 +118,5 @@ appareil arrêté ou lancé à son propre bouton, et ce geste prime. **Une consi
 SwitchBot ou la mesure est absent peut donc rester sans effet**, comme celle qu'une coupure de courant a
-interrompue ou qu'un redémarrage n'a pas pu appliquer. Pour l'appliquer : choisir l'autre état, puis de
-nouveau l'état voulu. Le redémarrage suivant l'applique aussi, si les deux sont alors présents.
+interrompue ou qu'un redémarrage n'a pas pu appliquer ; un changement du besoin ne l'applique pas (§8).
+Pour l'appliquer : choisir l'autre état, puis de nouveau l'état voulu. Le redémarrage suivant l'applique
+aussi, si les deux sont alors présents.
 
@@ -178,3 +180,5 @@ Le retry (`retry_on`/`retry_off`) **relit la décision exécutoire courante avan
   l'**unique appelant fonctionnel** de `set_deshumidificateur_state` (hors retry, §7). `reconciliation_demarrage`
-  est **absorbée** par la convergence boot de l'application.
+  est **absorbée** par la convergence boot de l'application. Elle réagit à l'**état** de la décision
+  exécutoire, **jamais à ses attributs** (v1.1) : l'un d'eux recopie le besoin, et une variation du besoin
+  n'est pas une décision.
 - La **convergence** (démarrage et retour de disponibilité, §4) n'appelle pas l'écrivain : elle fait
diff --git a/00_documentation_arsenal/contrats/deshumidificateur/deshumidificateur.md b/00_documentation_arsenal/contrats/deshumidificateur/deshumidificateur.md
index a7da6cff..9c003f9b 100644
--- a/00_documentation_arsenal/contrats/deshumidificateur/deshumidificateur.md
+++ b/00_documentation_arsenal/contrats/deshumidificateur/deshumidificateur.md
@@ -434,8 +434,9 @@ Ces deux tentatives sont distinctes et portées par des composants différents.
 Une tentative empêchée par l'absence de l'entité de commande n'émet rien : elle ne
 compte pas. Le retour de disponibilité permet alors la tentative initiale
 ([`autorite_de_domaine.md`](autorite_de_domaine.md) §4). Après un échec qualifié
-(`not_confirmed`), il ne relance rien sur la même cible. Un redémarrage de Home
-Assistant, lui, rouvre deux corrections.
+(`not_confirmed`), il ne relance rien sur la même cible. Un changement du besoin n'en
+rouvre qu'une fois tenu, par une nouvelle décision. Un redémarrage de Home Assistant,
+lui, rouvre deux corrections.
 
 Aucun autre composant n'est autorisé à agir sur le bouton physique.
 
diff --git a/10_scripts/deshumidificateur/entrer_mode_manuel.yaml b/10_scripts/deshumidificateur/entrer_mode_manuel.yaml
index 0492a7ae..0f6c015d 100644
--- a/10_scripts/deshumidificateur/entrer_mode_manuel.yaml
+++ b/10_scripts/deshumidificateur/entrer_mode_manuel.yaml
@@ -8,6 +8,8 @@
 #     1. valider l'état demandé (on/off)
 #     2. écrire la consigne
 #     3. transférer l'autorité (titulaire → manuel)
+#     4. au transfert, si l'exécutoire garde la même valeur : impulsion unique
+#        `deshumidificateur_application_requise` (sinon son changement la porte)
 #   La consigne est écrite AVANT le transfert : à l'instant où le titulaire
 #   devient manuel, la consigne porte déjà la valeur voulue.
 #
@@ -53,6 +55,11 @@ deshumidificateur_entrer_mode_manuel:
                   (titulaire et consigne inchangés).
       # Consigne valide → séquence ATOMIQUE : consigne AVANT autorité
       default:
+        # Exécutoire et titulaire AVANT le transfert (scalaires connus).
+        - variables:
+            avant: "{{ states('sensor.deshumidificateur_etat_commande') }}"
+            transfert: "{{ is_state('input_select.deshumidificateur_titulaire_autorite', 'automatique') }}"
+
         - service: input_select.select_option
           target:
             entity_id: input_select.deshumidificateur_consigne_manuelle
@@ -64,3 +71,12 @@ deshumidificateur_entrer_mode_manuel:
             entity_id: input_select.deshumidificateur_titulaire_autorite
           data:
             option: manuel
+
+        # Même forme que `revenir_mode_automatique` : l'application ignore les
+        # attributs, elle ne verrait donc pas un transfert à valeur égale.
+        - choose:
+            - conditions:
+                - condition: template
+                  value_template: "{{ transfert and consigne == avant }}"
+              sequence:
+                - event: deshumidificateur_application_requise
diff --git a/11_automations/deshumidificateur/application.yaml b/11_automations/deshumidificateur/application.yaml
index 768fd4b3..42437e85 100644
--- a/11_automations/deshumidificateur/application.yaml
+++ b/11_automations/deshumidificateur/application.yaml
@@ -16,7 +16,9 @@
 #
 #  🔔 IMPULSION UNIQUE (§ exclusivité A/B)
 #     - trigger A : changement d'état de `sensor.deshumidificateur_etat_commande`
-#       (chemin normal — producteur/convergence a modifié l'exécutoire) ;
+#       (chemin normal — producteur/convergence a modifié l'exécutoire). Les
+#       attributs sont ignorés (`to: null`) : `etat_theorique` recopie le besoin,
+#       et chaque variation du besoin réappliquait la décision ;
 #     - trigger B : événement `deshumidificateur_application_requise` — émis par
 #       l'orchestrateur UNIQUEMENT quand l'exécutoire NE change PAS mais qu'une
 #       convergence physique doit être vérifiée.
@@ -53,6 +55,7 @@
   trigger:
     - platform: state
       entity_id: sensor.deshumidificateur_etat_commande
+      to: null
       id: "etat_commande"
     - platform: event
       event_type: deshumidificateur_application_requise
diff --git a/scripts/arsenal_contracts/check_deshumidificateur_metier_contracts.py b/scripts/arsenal_contracts/check_deshumidificateur_metier_contracts.py
index 9f0a1094..9b6ea70d 100644
--- a/scripts/arsenal_contracts/check_deshumidificateur_metier_contracts.py
+++ b/scripts/arsenal_contracts/check_deshumidificateur_metier_contracts.py
@@ -344,6 +344,34 @@ def test_convergence_part_sur_des_fronts():
     print("✔ convergence declenchee par des fronts, retour de disponibilite garde")
 
 
+def test_application_reagit_a_l_etat_seul():
+    """`to: null` : un attribut de la décision exécutoire recopie le besoin, dont chaque
+    variation réappliquait la décision, au-delà des deux corrections. Le passage en manuel
+    à valeur égale, que seul un attribut signalait, émet donc l'impulsion unique."""
+    auto = yaml.safe_load(read(require_file("11_automations/deshumidificateur/application.yaml")))[0]
+    declencheurs = [{k: v for k, v in t.items() if k != "id"} for t in auto.get("trigger", [])]
+    etat = {"platform": "state", "entity_id": "sensor.deshumidificateur_etat_commande", "to": None}
+    impulsion = {"platform": "event", "event_type": "deshumidificateur_application_requise"}
+    assert_ok(
+        len(declencheurs) == 2 and etat in declencheurs and impulsion in declencheurs,
+        "Application : déclencheurs admis, l'état de la décision exécutoire (`to: null`, "
+        "attributs ignorés) et l'impulsion",
+    )
+
+    script = yaml.safe_load(read(require_file("10_scripts/deshumidificateur/entrer_mode_manuel.yaml")))
+    etapes = script["deshumidificateur_entrer_mode_manuel"]["sequence"][0].get("default", [])
+    attendu = {"choose": [{
+        "conditions": [{"condition": "template", "value_template": "{{ transfert and consigne == avant }}"}],
+        "sequence": [{"event": "deshumidificateur_application_requise"}]}]}
+    assert_ok(
+        len(etapes) == 4 and set(etapes[0].get("variables", {})) == {"avant", "transfert"}
+        and etapes[-1] == attendu,
+        "Passage en manuel : à valeur exécutoire égale, l'impulsion unique est requise",
+    )
+
+    print("✔ application sur etat ou impulsion, jamais sur attribut")
+
+
 def test_test_registry_matches_functions():
     defined = {
         name for name, value in globals().items()
@@ -370,6 +398,7 @@ TESTS = [
     "test_timers_are_explicitly_used_by_discipline",
     "test_automations_do_not_write_physical_switch_directly",
     "test_convergence_part_sur_des_fronts",
+    "test_application_reagit_a_l_etat_seul",
     "test_test_registry_matches_functions",
 ]
 
diff --git a/tools/banc_ha/tests/test_deshum_convergence.py b/tools/banc_ha/tests/test_deshum_convergence.py
index 534245d3..fb513004 100644
--- a/tools/banc_ha/tests/test_deshum_convergence.py
+++ b/tools/banc_ha/tests/test_deshum_convergence.py
@@ -14,7 +14,7 @@ AUTOMATISATIONS = [
     "10060000000007", "10060000000008", "10060000000009", "10060000000011",
     "10060000000012", STABILISATION]
 SCRIPTS = ["set_deshumidificateur_state", "guard_deshumidificateur",
-           "deshumidificateur_converger_auto"]
+           "deshumidificateur_converger_auto", "deshumidificateur_entrer_mode_manuel"]
 MODELES = [f"deshumidificateur/{nom}.yaml" for nom in (
     "etat", "etat_commande", "demarrage_recommande", "conformite_execution")]
 
@@ -207,6 +207,13 @@ async def test_decision_prise_sans_switchbot(banc, decision):
     assert appareil.commandes == [decision]
 
 
+async def _varier(b, fois, minutes):
+    """Le besoin change plusieurs fois."""
+    for _ in range(fois):
+        await b.poser(CRITERE, "off" if b.lire(CRITERE) == "on" else "on")
+        await b.avancer(minutes=minutes)
+
+
 async def _manuel(b, consigne):
     await _choisir(b, "consigne_manuelle", consigne)
     await _choisir(b, "titulaire_autorite", "manuel")
@@ -216,7 +223,8 @@ async def _manuel(b, consigne):
 @pytest.mark.parametrize("absents", [("bot",), ("prise",), ("bot", "prise")])
 @pytest.mark.parametrize("consigne", ["on", "off"])
 async def test_manuel_geste_au_bouton_respecte(banc, consigne, absents):
-    """Consigne appliquée, puis geste au bouton de l'appareil : aucun clignotement ne le défait."""
+    """Consigne appliquée, puis geste au bouton de l'appareil : ni un clignotement du SwitchBot
+    ou de la prise, ni un changement du besoin ne le défait."""
     b, appareil = await _monter(banc, marche=consigne == "on")
     await _manuel(b, consigne)
     await appareil.changer(marche=consigne == "off")
@@ -226,6 +234,7 @@ async def test_manuel_geste_au_bouton_respecte(banc, consigne, absents):
         await b.avancer(minutes=1)
         await appareil.changer(**dict.fromkeys(absents, True))
         await b.avancer(minutes=5)
+    await _varier(b, 2, 60)
     assert (appareil.marche, appareil.commandes) == (consigne == "off", [])
 
 
@@ -248,6 +257,7 @@ async def test_manuel_aucune_reprise_au_retour(banc, cas):
         await b.avancer(minutes=20)
     await appareil.changer(bot=True, prise=True)
     await b.avancer(hours=1)
+    await _varier(b, 2, 60)
     assert (appareil.marche, appareil.commandes) == (vers == "off", [])
     for choix in (autre, vers):
         await _choisir(b, "consigne_manuelle", choix)
@@ -416,3 +426,59 @@ async def test_decision_ordinaire_inchangee(banc):
     assert appareil.commandes == []
     await b.avancer(seconds=40)
     assert (appareil.marche, appareil.commandes) == (True, ["on"])
+
+
+# -- application : l'état de la décision, jamais ses attributs ------------------
+
+async def _echouer(b, appareil, decision):
+    """Commande et retry sans effet : l'échec est qualifié."""
+    appareil.obeit = False
+    await b.poser(CRITERE, decision)
+    await b.avancer(minutes=15)
+    assert appareil.commandes == [decision] * 2
+
+
+@pytest.mark.parametrize("decision", ["on", "off"])
+async def test_besoin_variable_sans_decision(banc, decision):
+    """Un besoin qui varie sans tenir 5 min ne rouvre aucune correction."""
+    b, appareil = await _monter(banc, marche=decision == "off")
+    await _echouer(b, appareil, decision)
+    await _varier(b, 6, 4)
+    assert appareil.commandes == [decision] * 2
+
+
+@pytest.mark.parametrize("decision", ["on", "off"])
+async def test_echec_repris_par_une_nouvelle_decision(banc, decision):
+    """Le besoin s'inverse, puis revient et tient 5 min : une commande, jamais à contretemps."""
+    b, appareil = await _monter(banc, marche=decision == "off")
+    await _echouer(b, appareil, decision)
+    appareil.obeit = True
+    await _varier(b, 1, 60)
+    assert (appareil.marche, len(appareil.commandes)) == (decision == "off", 2)
+    await _varier(b, 1, 10)
+    assert (appareil.marche, appareil.commandes) == (decision == "on", [decision] * 3)
+
+
+async def test_marche_en_attente_besoin_disparu(banc):
+    """Le besoin disparaît dans les 2 min qui suivent le retour : aucune marche inutile."""
+    b, appareil = await _monter(banc)
+    await appareil.changer(bot=False)
+    await b.poser(CRITERE, "on")
+    await b.avancer(minutes=10)
+    await appareil.changer(bot=True)
+    await b.avancer(minutes=1)
+    await b.poser(CRITERE, "off")
+    await b.avancer(hours=1)
+    assert (appareil.marche, appareil.commandes) == (False, [])
+
+
+@pytest.mark.parametrize("consigne", ["on", "off"])
+@pytest.mark.parametrize("decision", ["on", "off"])
+async def test_passage_en_manuel(banc, consigne, decision):
+    """La consigne est appliquée une fois, même égale à la décision automatique en cours."""
+    b, appareil = await _monter(banc, marche=decision == "on")
+    await appareil.changer(marche=consigne == "off")
+    for _ in range(2):
+        await b.appeler("script.deshumidificateur_entrer_mode_manuel", {"consigne": consigne})
+        await b.avancer(minutes=5)
+    assert (appareil.marche, appareil.commandes) == (consigne == "on", [consigne])
```
