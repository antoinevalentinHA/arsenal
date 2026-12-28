# Déploiement de la campagne d'autoguérison — dossier de livraison

- **Type :** plan d'action transverse, **non normatif**. Ne modifie aucun contrat, n'ouvre aucun chantier. Un contrat cité ici prime toujours sur ce texte.
- **Objet :** amener sur l'installation réelle les corrections fusionnées par les PR #928 à #963, sans mémoire de la conversation qui les a produites.
- **Lecteur :** une session Claude Code **locale**, avec accès à l'installation. L'instruction à lui copier est au §12.
- **Sources :** [rapport de campagne](../../01_rapports/transverses/campagne_autoguerison_20261227.md) ; section « Déploiement » de chaque PR ; [`git.md`](../../../architecture/03_doctrines/git.md) ; [`REGISTRE_CHANTIERS.md`](../../REGISTRE_CHANTIERS.md).

## 1. Où en est-on : quatre états à ne jamais confondre

| État | Au 2026-12-28, fin de la session cloud | Preuve |
|---|---|---|
| **1. Fusionné sur GitHub** | **Oui**, commit qualifié `7f2313067654d3ba7fc033a54a040c509bf2f2fe` | CI verte, 848 essais simulés |
| **2. Présent dans le clone local** (`/homeassistant`, alias `/config`) | **Non établi** | à relever, §3 |
| **3. Chargé par Home Assistant** | **Non établi** | à relever, §3 et §4 |
| **4. Qualifié sur l'installation réelle** | **Non** : aucune preuve terrain n'existe | §7 |

La preuve disponible est statique et simulée. Le déploiement a aussi été répété dans Home Assistant 2026.10.4 simulé (§4.4). Rien de cela ne vaut validation terrain.

## 2. Cible et lots

**Commit à déployer : `7f2313067654d3ba7fc033a54a040c509bf2f2fe`.** Les commits suivants de `main` qui ne touchent que la documentation peuvent être pris en plus ; pour le vérifier :

```bash
git diff --name-only 7f2313067654d3ba7fc033a54a040c509bf2f2fe origin/main -- . ':!00_documentation_arsenal' ':!*.md'   # doit être vide
```

`main` a été construit pour que **chaque lot soit une étape de son historique**. Déployer un lot, c'est avancer le clone jusqu'au commit du lot, puis recharger. Aucun redémarrage de Home Assistant n'est nécessaire ; s'il redémarre entre deux lots, il charge un état cohérent. Seule exception, qui demande un redémarrage : le verrou d'eau chaude orphelin du §3.4.

| Lot | Contenu | PR | Du commit | Au commit |
|---|---|---|---|---|
| **0** | Écart antérieur à la campagne, s'il existe | #905 à #927 | relevé au §3 | `94635b0b` |
| — | Outils seuls, rien à recharger | #933, #935 | `94635b0b` | `de28d570` |
| **A** | Relances d'intégrations, panne secteur, Zigbee2MQTT | #928, #930, #944, #929, #942, #953 | `de28d570` | `5c8ec068` |
| **B** | Internet, notifications | #932, #948, #959 | `5c8ec068` | `b9144533` |
| **C** | Eau chaude, chaudière | #936, #951, #949, #954, #955 | `b9144533` | `684f15c5` |
| **D** | Climatisation, VMC, déshumidificateur, fenêtres, minuteries | #938, #945, #940, #952, #946, #958, #956, #939 | `684f15c5` | `7ac81a4d` |
| **E** | Prises électriques, diagnostics, piles, Petite Maison | #941, #957, #960, #943, #931, #934, #937, #961 | `7ac81a4d` | `1a1063dd` |
| — | Textes seuls, rien à recharger | #950, #962, #963 | `1a1063dd` | `7f231306` |

**Dépendances.** L'ordre A → B → C → D → E est obligatoire, puisque chaque commit contient les précédents. Les raisons de fond : #928 et #930 vont ensemble (A) ; #948 suit #932 (B) ; #949 et #955 ont besoin de #936 et #954 (C) ; #958 suit #946 (D) ; #941 a besoin de #930 (A avant E).

**Écart entre deux lots : une nuit au moins** (sauf verrou d'eau chaude orphelin, §3.4). C'est ce qui permet d'attribuer un changement à un lot.

## 3. Avant le premier lot

### 3.1 Repérer les accès, sans rien demander d'abord

Chercher dans l'ordre : la session tourne-t-elle sur la machine de Home Assistant (`/homeassistant` ou `/config` présent) ? Sinon, quel accès déjà configuré existe (SSH, partage, connecteur Home Assistant) ? Il faut trois choses : lire et avancer le clone, appeler l'API de Home Assistant, lire son journal. Dans un terminal de Home Assistant, `$SUPERVISOR_TOKEN` et `http://supervisor/core/api/` suffisent en général. N'écrire aucun jeton ni aucune adresse dans le dépôt : il est public.

| Besoin | Moyen |
|---|---|
| Évaluer un modèle (§4.2, §4.3) | `POST /api/template`, corps `{"template": "…"}`, ou Outils de développement → Modèle |
| Vérifier la configuration | `POST /api/config/core/check_config` → `"result": "valid"` |
| Recharger | `POST /api/services/script/reload` (idem `automation`, `template`, `timer`, `input_text`) |
| Lire la configuration **chargée** | WebSocket `automation/config` et `script/config`, avec `entity_id` |
| Lire les erreurs | WebSocket `system_log/list`, ou `ha core logs` |

### 3.2 Relever l'état du clone

**Deux copies à ne pas mélanger.** Le clone `/homeassistant` **est** la configuration en service. N'y faire ni `git pull`, ni `checkout`, ni `switch`, ni commit : seulement `fetch`, puis `merge --ff-only` vers le commit d'un lot. Un `pull` y mettrait tous les lots d'un coup. Ce dossier, l'outil du §8 et la PR du §11 n'y sont pas encore : travailler dans une **seconde copie** du dépôt, ailleurs.

```bash
git clone https://github.com/antoinevalentinHA/arsenal.git ~/arsenal-livraison   # si aucune autre copie n'existe
cd /homeassistant
git fetch origin main
git status --short --branch      # noter, ne rien nettoyer
git stash list && git worktree list
git rev-parse HEAD               # à consigner au §11
git log --oneline HEAD..7f2313067654d3ba7fc033a54a040c509bf2f2fe
```

- **Modifications locales.** Il en existe déjà, sans rapport avec la campagne (relevé du 2026-11-22, C59 §13). Ne pas y toucher. Elles ne gênent que si elles portent sur un fichier du lot ; le §4.1 le vérifie.
- **Le clone est en retard sur `94635b0b`** : un lot 0 est nécessaire (§5).
- **Le clone est déjà au-delà d'un lot** (quelqu'un a mis `main` à jour) : ne pas revenir en arrière. Traiter en une fois tous les lots déjà sur disque et non chargés : conditions de tous ces lots réunies, puis `input_text` (seulement si le lot 0 en a besoin), `timer`, `script`, `template`, `automation`, puis les contrôles de ces lots. Ce chemin a été répété en simulation.
- **Le clone n'est pas sur `main`**, ou `main` a divergé : s'arrêter et le dire.

### 3.3 Sauvegarde

Faire la sauvegarde manuelle habituelle d'avant release, complète, base de données comprise : `ha backups new --name avant-autoguerison`. Elle est le retour arrière ultime. Sans mot de passe, elle n'est pas chiffrée : le §8 peut donc la relire comme état de référence, sans qu'aucune sauvegarde ne soit faite pour la mesure ([doctrine de solvabilité](../../../architecture/03_doctrines/solvabilite_probatoire.md) §7). Elle contient des secrets : ne pas la sortir de l'installation.

### 3.4 Reliquats des défauts corrigés

Les corrections empêchent ces blocages, mais ne lèvent pas tous ceux qui existent déjà. À lire une fois, avant le lot A.

| À lire | S'il y a un reliquat | PR |
|---|---|---|
| `input_boolean.panne_secteur_active` à `on` alors que le courant est présent depuis plus de 10 min | le remettre à `off`, **ainsi que** `input_boolean.mode_confort_chauffage`, levé par le même épisode | #929 |
| `input_number.*_reload_tentatives` non nul alors que l'équipement répond | le remettre à 0 | #930, #932 |
| `input_boolean.reboot_box_en_cours` à `on` avec `timer.reboot_box` à `idle` depuis plus de 10 min | le remettre à `off` | #948 |
| `input_text.boiler_req_dhw_set_setpoint` non vide hors commande | le vider | #932 |
| **Verrou d'eau chaude orphelin** : `input_boolean.ecs_cycle_en_cours` à `on`, `timer.ecs_cycle_watchdog` à `idle`, `script.chauffage_ecs_cycle` à `off` | **ne pas le lever à la main** : la consigne peut être restée haute. Déployer A, B puis C sans attendre une nuit, et redémarrer Home Assistant une fois après le rechargement du lot C. Le nouveau gardien rabaisse la consigne et lève le verrou en une à deux minutes. | #936 |
| Drapeau de pluie, de poêle ou de blocage d'alarme à `on` avec sa minuterie à `idle` | **ne rien faire** : il se lève seul au premier redémarrage de Home Assistant après le lot D. Ne jamais lever celui de l'alarme à la main : l'alarme pourrait s'armer. | #939 |
| Service nommé dans `input_text.telephone_parent_1_notify` | doit exister ; sinon aucun message ne part. Le signaler au propriétaire, ne pas le changer. | #932 |
| `sensor.batteries_faibles`, attribut `faibles` | à noter : ces piles seront rappelées dès le lendemain du lot E | #937 |

La première remise à zéro a un effet réel : le chauffage quitte le confort forcé et reprend sa décision normale. Les autres ne touchent aucun appareil, mais une réparation qui attendait peut repartir. Les consigner au §11 : le bilan d'autonomie les compte comme interventions.

## 4. Procédure commune à chaque lot

**Quand.** De 14 h 30 à 17 h de préférence : aucune automatisation à heure fixe entre 14 h et 18 h 30. Les créneaux d'eau chaude réglés dans l'interface sont lus par le contrôle du §4.2.

### 4.1 Le clone peut-il avancer ?

```bash
cd /homeassistant
CIBLE=<commit du lot, §2>
AVANT=$(git rev-parse HEAD)      # à consigner : c'est le point de retour
git merge-base --is-ancestor HEAD "$CIBLE" && echo "avance simple possible"
# Doivent être vides tous les deux :
comm -12 <(git diff --name-only HEAD | sort) <(git diff --name-only HEAD "$CIBLE" | sort)
comm -12 <(git ls-files -o | sort) <(git diff --name-only --diff-filter=A HEAD "$CIBLE" | sort)
```

La seconde comparaison compte : Git écrase sans avertir un fichier local **ignoré** qui devient suivi.

### 4.2 Est-ce le moment ? Contrôle avant

Évaluer ce modèle en remplaçant la lettre du lot. Il répond `PRÊT`, ou la liste de ce qui manque. **S'il n'est pas prêt, attendre et le relire toutes les cinq minutes** ; au besoin, le lendemain. Ce n'est pas une anomalie à signaler. Seule exception : le même obstacle tient deux jours de suite. Le dire alors en une phrase au propriétaire, sans passer outre.

Lettres admises : `0`, `A`, `B`, `C`, `D`, `E`, et `E1` pour le lot E arrêté avant #961 (§5).

```jinja
{% set lot = 'A' %}
{% set commun = {
  'input_boolean.systeme_stable': 'on',
  'binary_sensor.coupure_secteur': 'off',
  'binary_sensor.panne_secteur_en_cours': 'off',
  'input_boolean.panne_secteur_active': 'off',
  'script.mode_panne_coupure_secteur': 'off',
  'binary_sensor.acces_externe': 'on',
  'input_boolean.reboot_box_en_cours': 'off',
  'timer.ecs_cycle_watchdog': 'idle',
  'script.chauffage_ecs_cycle': 'off',
  'binary_sensor.arrosage_session_en_cours': 'off',
  'script.resilience_integration_recover': 'off'
} %}
{% set modeles = {
  'alarm_control_panel.alarme_maison': 'disarmed',
  'script.clim_execution': 'off',
  'timer.clim_retry': 'idle'
} %}
{% set propres = {
  '0': modeles,
  'A': dict(modeles, **{
    'binary_sensor.zigbee2mqtt_bridge_connection_state': 'on',
    'timer.zigbee2mqtt_reload_backoff': 'idle'}),
  'B': {
    'script.redemarrer_box': 'off',
    'script.cycle_alimentation_box': 'off',
    'timer.reboot_box': 'idle',
    'script.lancer_vaisselle_et_bouclage': 'off'},
  'C': {
    'binary_sensor.ecs_consigne_hors_cycle_incoherente': 'off'},
  'D': {
    'script.clim_execution': 'off',
    'timer.clim_retry': 'idle',
    'binary_sensor.clim_incoherence_decision_reel': 'off',
    'binary_sensor.vmc_haute_vitesse_commandee': 'off',
    'binary_sensor.vmc_conformite_decision': 'on',
    'script.set_deshumidificateur_state': 'off'},
  'E': dict(modeles, **{
    'script.reboot_netatmo': 'off',
    'sensor.diagnostic_netatmo_enfants': 'ok',
    'sensor.diagnostic_netatmo_salle_de_jeux': 'ok',
    'script.ecs_petite_maison_mode_eco': 'off',
    'script.ecs_petite_maison_arret_absence': 'off'})
}[lot[0]] %}
{% set orphelin = is_state('input_boolean.ecs_cycle_en_cours', 'on') %}
{% set ns = namespace(ko=[]) %}
{% for e, v in dict(commun, **propres).items() if states(e) != v %}
  {% set ns.ko = ns.ko + [e ~ ' = ' ~ states(e) ~ ' (attendu : ' ~ v ~ ')'] %}
{% endfor %}
{% set stable = states.input_boolean.systeme_stable %}
{% if stable and (now() - stable.last_changed).total_seconds() < 300 %}
  {% set ns.ko = ns.ko + ['systeme_stable depuis moins de 5 minutes'] %}
{% endif %}
{% for t in states.input_number if t.entity_id.endswith('_reload_tentatives') and t.state | float(0) > 0 %}
  {% set ns.ko = ns.ko + [t.entity_id ~ ' = ' ~ t.state ~ ' (attendu : 0)'] %}
{% endfor %}
{% set jour = ['monday', 'tuesday', 'wednesday', 'thursday', 'friday', 'saturday', 'sunday'][now().weekday()] %}
{% for h in ['ecs_' ~ jour ~ '_matin_heure', 'ecs_' ~ jour ~ '_soir_heure', 'ecs_desinfection_heure'] %}
  {% set heure = states('input_datetime.' ~ h) %}
  {% if heure not in ['unknown', 'unavailable', 'none', ''] %}
    {% set dans = (today_at(heure[0:5]) - now()).total_seconds() %}
    {% if -300 < dans < 900 %}
      {% set ns.ko = ns.ko + ['créneau d’eau chaude à ' ~ heure[0:5]] %}
    {% endif %}
  {% endif %}
{% endfor %}
{% if lot == 'B' and states('input_text.boiler_req_dhw_set_setpoint') not in ['', 'unknown'] %}
  {% set ns.ko = ns.ko + ['commande d’eau chaude en attente'] %}
{% endif %}
{% if lot == 'C' %}
  {% if not orphelin and states('sensor.boiler_dhw_setpoint') | float(0) != 10 %}
    {% set ns.ko = ns.ko + ['consigne d’eau chaude à ' ~ states('sensor.boiler_dhw_setpoint') ~ ' (attendu : 10)'] %}
  {% endif %}
  {% set ids = states.automation | map(attribute='attributes.id', default='') | map('string') | list %}
  {% for i in ['10120000000036', '10250000000034', '10250000000035'] if i in ids %}
    {% set ns.ko = ns.ko + ['identifiant ' ~ i ~ ' déjà pris : ne pas déployer, le signaler'] %}
  {% endfor %}
{% endif %}
{% if lot[0] == 'E' %}
  {% if not (now().hour < 23 and now().hour > 0) %}
    {% set ns.ko = ns.ko + ['trop près de minuit (fin de séjour)'] %}
  {% endif %}
  {% if lot == 'E' and is_state('input_boolean.ecs_petite_maison_programmation', 'off')
        and state_attr('water_heater.petite_maison', 'away_mode') != 'on' %}
    {% set ns.ko = ns.ko + ['away_mode de water_heater.petite_maison = '
        ~ state_attr('water_heater.petite_maison', 'away_mode') ~ ' hors séjour (attendu : on)'] %}
  {% endif %}
{% endif %}
{{ 'PRÊT' if not ns.ko else ns.ko | join('\n') }}
{{ 'Verrou d’eau chaude orphelin : suivre le §3.4' if orphelin else '' }}
```

### 4.3 Avancer, recharger, contrôler

1. `git merge --ff-only "$CIBLE"`.
2. Vérifier la configuration. **Non valide : ne rien recharger**, revenir en arrière (§6), s'arrêter.
3. Relire le contrôle avant : s'il n'est plus `PRÊT`, attendre. Les fichiers déjà sur disque ne changent rien tant que rien n'est rechargé.
4. Recharger **dans l'ordre indiqué pour le lot** (§5), sans pause.
5. Après deux minutes, évaluer le contrôle après. Attendu : `CONFORME`.
6. Prouver l'état 3 : pour chaque automatisation et chaque script du lot (§5), la configuration lue par WebSocket est identique au bloc YAML du clone. Pour les modèles, le rechargement sans erreur au journal suffit.
7. Lire les erreurs apparues depuis le rechargement. Suivre un quart d'heure : aucune commande inattendue, aucune notification.
8. Remplir le §11.

```jinja
{% set lot = 'A' %}
{% set autos = {
  'A': ['10250000000009', '10040000000002', '10120000000010'],
  'B': ['10250000000005', '10120000000024', '10120000000022'],
  'C': ['10250000000034', '10250000000035', '10250000000006', '10250000000022',
        '10250000000028', '10250000000030', '10120000000036'],
  'D': ['10020000000034', '10030000000111', '10030000000105', '10030000000106',
        '10060000000012', '10060000000009', '10060000000005', '10160000000006',
        '10170000000007', '10170000000005', '10100000000001', '10100000000002',
        '10190000000001'],
  'E': ['10050000000001', '10050000000002', '10160000000007', '10160000000008',
        '10120000000001', '10120000000030']
}[lot[0]] %}
{% set scripts = {
  'A': ['mode_panne_coupure_secteur', 'resilience_integration_recover'],
  'B': ['arrosage_rain_bird_station_1_courte_supervisee', 'arrosage_rain_bird_stop_supervise',
        'lancer_vaisselle_et_bouclage', 'redemarrer_box', 'resilience_integration_recover'],
  'C': ['chauffage_ecs_cycle'],
  'D': ['clim_execution', 'deshumidificateur_converger_auto', 'set_deshumidificateur_state',
        'deshumidificateur_revenir_mode_automatique'],
  'E': ['ecs_petite_maison_arret_absence', 'ecs_petite_maison_mode_eco', 'reboot_netatmo']
}[lot[0]] %}
{% set ns = namespace(ko=[]) %}
{% for i in autos %}
  {% set a = states.automation | selectattr('attributes.id', 'defined')
             | selectattr('attributes.id', 'eq', i) | list %}
  {% if a | count != 1 %}
    {% set ns.ko = ns.ko + ['automatisation ' ~ i ~ ' : ' ~ a | count ~ ' entité(s) (attendu : 1)'] %}
  {% elif a[0].state != 'on' %}
    {% set ns.ko = ns.ko + [a[0].entity_id ~ ' = ' ~ a[0].state ~ ' (attendu : on)'] %}
  {% endif %}
{% endfor %}
{% for s in scripts if states('script.' ~ s) != 'off' %}
  {% set ns.ko = ns.ko + ['script.' ~ s ~ ' = ' ~ states('script.' ~ s) ~ ' (attendu : off)'] %}
{% endfor %}
{% for e in (states.automation | list) + (states.script | list) if e.state == 'unavailable' and not e.attributes.get('restored', false) %}
  {% set ns.ko = ns.ko + [e.entity_id ~ ' refusé par Home Assistant'] %}
{% endfor %}
{% if lot == 'A' %}
  {% set r = states.binary_sensor | selectattr('entity_id', 'search', '^binary_sensor.retour_ok_') | list %}
  {% if r | count != 11 or r | selectattr('state', 'ne', 'off') | list %}
    {% set ns.ko = ns.ko + ['retour_ok : ' ~ r | count ~ ' capteur(s), dont '
        ~ r | selectattr('state', 'ne', 'off') | list | count ~ ' pas à off (attendu : 11, tous off)'] %}
  {% endif %}
{% elif lot == 'C' and states('sensor.boiler_dhw_setpoint') | float(0) != 10 %}
  {% set ns.ko = ns.ko + ['consigne d’eau chaude à ' ~ states('sensor.boiler_dhw_setpoint')] %}
{% elif lot == 'D' and not state_attr('timer.deshumidificateur_blocage_redemarrage', 'restore') %}
  {% set ns.ko = ns.ko + ['minuterie du déshumidificateur non restaurable'] %}
{% elif lot[0] == 'E' and (state_attr('script.reboot_netatmo', 'mode') != 'queued'
                           or state_attr('script.reboot_netatmo', 'max') != 3) %}
  {% set ns.ko = ns.ko + ['script.reboot_netatmo sans file d’attente de 3'] %}
{% endif %}
{{ 'CONFORME' if not ns.ko else ns.ko | join('\n') }}
```

Une automatisation que le propriétaire avait lui-même désactivée avant le lot reste `off` : ce n'est pas un écart, ne pas l'activer. Une entité `unavailable` avec l'attribut `restored` est un reste d'une automatisation supprimée autrefois ; le modèle l'ignore.

### 4.4 Ce que la répétition simulée a montré

Le déploiement a été répété le 2026-12-28 dans Home Assistant 2026.10.4 simulé, avec toute la configuration du dépôt et les deux modèles ci-dessus, dans un état de maison saine. Home Assistant lit les dossiers dans l'ordre du disque, propre à chaque machine : les lots, le retour arrière et le déploiement en une fois ont été répétés dans les deux sens, avec le même résultat.

| Essai | Résultat |
|---|---|
| Lots A à E, l'un après l'autre | Contrôle avant `PRÊT`, contrôle après `CONFORME`. Configuration chargée identique aux fichiers à chaque lot. Seuls les blocs du §5 sont recréés ; les autres gardent leurs attentes en cours. |
| Un quart d'heure après chaque rechargement, climatisation et déshumidificateur à l'arrêt | Aucun ordre à un appareil, aucune notification. |
| Retour arrière, de E à A | Configuration chargée identique au lot précédent à chaque pas. |
| Tout en une fois, depuis `94635b0b` | Cinq contrôles `CONFORME`. |
| Chaque condition du contrôle avant faussée une à une | Le modèle la signale. |
| Verrou d'eau chaude orphelin, consigne à 60 °C, lot C puis redémarrage | Ordre de retour à 10 °C, verrou levé en une minute, un seul message. |
| Créneau d'eau chaude proche, reste d'automatisation supprimée, `away_mode` inattendu, box en cours de coupure | Chaque contrôle répond comme écrit. |
| Commandes Git du §4.1 et du §6 | Modifications locales conservées à l'aller et au retour ; avance refusée si un fichier du lot est modifié ; fichier ignoré qui serait écrasé bien listé. |

**Limites.** Les appareils, les intégrations et MQTT sont simulés. L'installation a ses propres états : c'est le rôle des deux contrôles de les lire.

**Deux effets normaux de `template.reload`** (lots A et E). Ils existaient avant la campagne et ne sont pas des conditions d'arrêt.

- **Un appareil peut s'arrêter.** Entre leurs deux seuils, les besoins de la climatisation et du déshumidificateur se souviennent de leur dernier état. Le rechargement efface ce souvenir (essayé), comme tout redémarrage. L'appareil s'arrête alors, puis repart au prochain seuil. Pour l'éviter, préférer un moment où ils sont à l'arrêt. Le contrôle avant refuse seulement une commande de climatisation en cours ou à reprendre : recharger les modèles à ce moment pourrait avancer sa dernière reprise.
- **Un message d'erreur peut apparaître.** Au lot A, `template.reload` peut écrire « Error rendering state template for `sensor.point_de_rosee_…` ». C'est un défaut ancien : il signifie que ces capteurs étaient **déjà** muets. #934 le corrige au lot E. Un capteur qui fonctionnait survit au rechargement (essayé).

## 5. Les lots

Chaque PR garde dans sa section « Déploiement » le détail de ses préconditions et de son retour arrière. Elle décrit la PR seule ; pour **l'ordre des rechargements**, c'est ce §5 qui prime : il tient compte du lot entier et c'est lui qui a été répété. Les scripts passent d'abord, parce que les nouvelles automatisations les appellent.

### Lot 0 — écart antérieur à la campagne

**Seulement si** le clone est en retard sur `94635b0b`, ou si la configuration chargée diffère des fichiers du clone.

- **Lire** `git log --oneline HEAD..94635b0b` et la section « Déploiement » de chaque PR listée (dépôt public). Les PR #905 à #927 demandent, réunies : `input_text.reload` (seulement si les trois fichiers de `04_input_texts/ecs/backups/` étaient absents), puis `script.reload`, `template.reload`, `automation.reload`.
- **Précaution propre à #905** : comparer `04_input_texts/ecs/backups/` avant d'avancer. Ces fichiers étaient ignorés par Git ; une modification locale serait écrasée.
- **Précaution propre à #906** : aucune désinfection de retour en cours (`input_select.ecs_desinfection_retour_verdict` différent de `en_cours`).
- **Un retard plus ancien que `f91dc3c7`** peut contenir des changements qui demandent un redémarrage ou un geste : lire toutes les PR avant d'avancer.
- **Contrôle après** : aucune automatisation ni aucun script `unavailable`, aucune erreur nouvelle au journal, et les validations de chaque PR.

### Lot A — relances d'intégrations, panne secteur, Zigbee2MQTT

| | |
|---|---|
| **Ce qui change** | Une relance refusée pendant une coupure est refaite après. L'épisode de panne secteur se referme toujours. Un retour bref n'est plus pris pour un retour. Un pont Zigbee2MQTT hors ligne est relancé dans tous les cas. |
| **Fichiers** | `10_scripts/system/coupure_secteur.yaml`, `10_scripts/system/resilience_integration_recover.yaml`, `11_automations/ecs/log/debut.yaml`, `11_automations/panne/secteur/desactivation_mode_panne.yaml`, `11_automations/system/reload_integrations/zigbee.yaml`, `12_template_sensors/system/integrations/etat.yaml` |
| **Recharger** | `script.reload` → `template.reload` → `automation.reload` |
| **À savoir** | `template.reload` recrée **tous** les modèles de la maison : les confirmations en cours repartent de zéro, et une intégration absente à cet instant peut recevoir une relance de plus. Une pile déjà faible peut être annoncée de nouveau. Une climatisation ou un déshumidificateur en marche peut s'arrêter puis repartir (§4.4). |
| **Retour arrière** | mêmes rechargements, même ordre |

### Lot B — Internet, notifications

| | |
|---|---|
| **Ce qui change** | Une notification impossible n'arrête plus une réparation. La campagne Internet s'ouvre et reprend sur l'état réel. Si seul le nom d'accès est en panne, la box n'est redémarrée qu'une fois. |
| **Fichiers** | `10_scripts/arrosage/station_1_courte_supervisee.yaml`, `10_scripts/arrosage/stop_supervise.yaml`, `10_scripts/ecs/vaisselle/vaisselle_bouclage.yaml`, `10_scripts/system/coupure_internet.yaml`, `10_scripts/system/resilience_integration_recover.yaml`, `11_automations/ecs/consigne_10/applique_consigne_post_delai.yaml`, `11_automations/panne/internet/remediation_cadence.yaml`, `11_automations/panne/internet/remediation_ouverture.yaml` |
| **Recharger** | `script.reload` → `automation.reload` |
| **À savoir** | Un cycle de box coupé pendant ses dix secondes d'arrêt laisserait la box éteinte : ne jamais recharger si le contrôle avant n'est pas `PRÊT`. |
| **Retour arrière** | mêmes rechargements, même ordre |

### Lot C — eau chaude, chaudière

| | |
|---|---|
| **Ce qui change** | Un cycle interrompu est soldé au démarrage. Une consigne perdue est renvoyée à la bonne valeur. La consigne haute est rabaissée après une panne. Trois messages de dernier recours : chaudière non commandable depuis 30 minutes, chauffe sans effet, consigne restée haute. |
| **Fichiers** | `10_scripts/ecs/cycle.yaml`, `11_automations/ecs/alerte_chauffe_sans_effet.yaml` (nouveau), `11_automations/ecs/consigne_10/alerte_consigne_haute.yaml` (nouveau), `11_automations/ecs/consigne_10/gardien_consigne_reduite.yaml`, `11_automations/ecs/reset_verrou_cycle.yaml`, `11_automations/ecs/retry_transactionnel/armement.yaml`, `11_automations/ecs/retry_transactionnel/declenchement.yaml`, `11_automations/system/pont_chaudiere_alerte.yaml` (nouveau) |
| **Recharger** | `script.reload` → `automation.reload`. **L'ordre compte** : avec les automatisations seules, un retour perdu serait renvoyé à la consigne haute. |
| **À savoir** | Les trois automatisations nouvelles portent `10120000000036`, `10250000000034` et `10250000000035`. Le contrôle avant vérifie que ces identifiants sont libres : inutile d'ouvrir le tableau de bord. |
| **Retour arrière** | `automation.reload` → **puis** `script.reload`, hors cycle. Retirer à la main une notification restée affichée. |

### Lot D — climatisation, VMC, déshumidificateur, fenêtres, minuteries

| | |
|---|---|
| **Ce qui change** | Une décision prise pendant une coupure, un redémarrage ou l'absence d'un appareil est appliquée au retour. Une minuterie finie pendant un arrêt ne laisse plus un drapeau levé. |
| **Fichiers** | `06_input_selects/deshumidificateur/decision_auto.yaml` (commentaire seul), `08_timers/deshumidificateur/blocage.yaml`, `10_scripts/climatisation/execution_mode_cible.yaml`, `10_scripts/deshumidificateur/` (trois fichiers), `11_automations/alarme/watchdog.yaml`, `11_automations/climatisation/` (trois), `11_automations/deshumidificateur/` (trois), `11_automations/meteo/pluie/impulsion/fin.yaml`, `11_automations/ouvertures/` (deux), `11_automations/poele/` (deux), `11_automations/vmc/gestion_auto.yaml`, `recorder.yaml` |
| **Recharger** | `timer.reload` → `script.reload` → `automation.reload` |
| **À savoir** | Une descente de VMC en attente serait perdue au rechargement : d'où la condition « basse vitesse et conforme ». `timer.reload` n'arrête aucune minuterie. `recorder.yaml` n'est lu qu'au démarrage : une entité de plus sera enregistrée à partir du prochain redémarrage naturel. **Ne pas redémarrer pour cela.** |
| **Retour arrière** | mêmes rechargements, même ordre |

### Lot E — prises électriques, diagnostics, piles, Petite Maison

| | |
|---|---|
| **Ce qui change** | Une prise coupée par Arsenal est rallumée avec insistance. Une station n'est coupée qu'une fois par silence. Une entrée de santé manquante est signalée. Une pile faible est rappelée chaque jour. À la Petite Maison, l'eau chaude du début et de la fin de séjour est vérifiée. |
| **Fichiers** | `10_scripts/cumulus/absence.yaml`, `10_scripts/cumulus/presence.yaml`, `10_scripts/meteo/reboot_station.yaml`, `11_automations/cumulus_studio/programmation_debut.yaml`, `11_automations/cumulus_studio/programmation_fin.yaml`, `11_automations/meteo/reboot_station/enfants.yaml`, `11_automations/meteo/reboot_station/salle_de_jeux.yaml`, `11_automations/system/batteries/notification.yaml`, `11_automations/system/reload_integrations/homekit_prise_control_escalade.yaml`, `12_template_sensors/boiler/sante.yaml`, `12_template_sensors/imprimerie/nas/nas_sante_synthese.yaml`, `12_template_sensors/meteo/mesures/point_de_rosee/base.yaml` |
| **Recharger** | `script.reload` → `template.reload` → `automation.reload` |
| **À savoir** | Recharger `script.reboot_netatmo` pendant un cycle laisserait une prise éteinte. #961 est la dernière PR du lot : si `away_mode` ne vaut pas `on` pendant une absence, déployer le lot jusqu'au commit `ebe52b9b`, qui contient tout sauf #961, avec la lettre `E1` dans les deux contrôles, et le signaler. |
| **Contrôle en plus** | Les 16 `sensor.point_de_rosee_*` sont numériques après une nouvelle mesure. `sensor.nas_imprimerie_sante_synthese` et `sensor.boiler_bridge_sante` gardent leur valeur d'avant si tout est nominal ; une panne déjà présente et jusque-là muette est notifiée dans les 13 minutes. |
| **Retour arrière** | mêmes rechargements, même ordre |

## 6. S'arrêter, revenir en arrière

**Conditions d'arrêt.** Revenir au commit précédent, recharger, consigner, puis prévenir le propriétaire :

- la configuration n'est pas valide après l'avancée du clone ;
- le contrôle après n'est pas `CONFORME` dix minutes après le rechargement ;
- un appareil est commandé sans raison identifiable, ou une notification inattendue se répète ;
- une erreur nouvelle au journal cite un bloc du lot.

Les deux effets normaux de `template.reload` décrits au §4.4 n'en sont pas.

**S'arrêter sans avancer**, et prévenir : un fichier du lot est modifié localement ; un identifiant du lot C est déjà pris ; le clone n'est pas sur `main` ou a divergé.

```bash
cd /homeassistant
git reset --keep "$AVANT"        # garde les modifications locales ; refuse plutôt que d'en écraser une
```

**Avant de recharger pour revenir**, ce modèle doit rendre `[]`. Sinon, attendre la fin de l'action : recharger au milieu d'une coupure de prise la laisserait éteinte.

```jinja
{{ ['script.reboot_netatmo', 'script.redemarrer_box', 'script.cycle_alimentation_box',
    'input_boolean.reboot_box_en_cours',
    'script.chauffage_ecs_cycle', 'script.mode_panne_coupure_secteur', 'script.clim_execution',
    'script.set_deshumidificateur_state', 'script.resilience_integration_recover']
   | reject('is_state', 'off') | list }}
```

Puis les rechargements du lot, dans l'ordre de retour arrière. Cette commande ne change que le clone : pour un retrait durable, ouvrir une PR de `git revert` sur la PR fautive, la qualifier, puis reprendre les lots depuis le nouveau `main`. Dernier recours : la sauvegarde du §3.3.

**Un lot en échec arrête les suivants**, puisqu'ils le contiennent.

## 7. Observations différées et critères d'acceptation

**Ne provoquer aucune panne pour obtenir une preuve.** Un évènement qui ne s'est pas produit est consigné « non survenu », sans date limite, et ne bloque pas l'acceptation.

**Où est la preuve.** Le Recorder est volontairement limité ([contrat](../../../architecture/01_recorder/contrat.md)). Chaque preuve a été confrontée à ce qu'il garde réellement, pendant 30 jours :

- **É** : états de la liste blanche ;
- **A** : appels de service, gardés hors liste blanche (R-L2-1). Ils datent un ordre, une relance, une minuterie ou une notification. Ils ne donnent pas l'effet ;
- **D** : relevé direct, dans les heures qui suivent. Rien n'est conservé.

Toutes ces preuves sont des réserves **non bloquantes** : *différées solvables* pour les deux premières lignes C et la première ligne D, *opportunistes* pour les autres (R-VERROU-1). Trois issues, à ne pas confondre : non survenu ; survenu, preuve insuffisante ; survenu et contraire à l'attendu. Seule la troisième est un échec.

| Lot | Occasion | Attendu | Preuve |
|---|---|---|---|
| A | Coupure secteur ou Internet de plus de 5 min | Compteurs `*_reload_tentatives` à 0 pendant la garde ; intégrations absentes relancées 10 min au plus après sa levée ; épisode de panne refermé 6 min au plus après le retour du courant. | É `binary_sensor.coupure_secteur`, `binary_sensor.internet_disponible` ; A compteurs, relances, `panne_secteur_active` |
| A | Redémarrage de Home Assistant, pont Zigbee2MQTT sain | Aucune relance du pont dans les 15 min. | A `homeassistant_start`, puis aucun redémarrage d'add-on |
| A | Panne réelle du pont Zigbee2MQTT | Une relance, puis un message d'échec ou de clôture. Rapprocher de P2 (C60) tout échec de sonde du même moment. | É `sensor.zigbee2mqtt_communication_effective` ; A relance, notification |
| B | Panne Internet de plus de 5 min | La cadence reste armée tant que la campagne dure. | É `binary_sensor.internet_disponible` ; A `timer.start` sur `timer.reboot_box` |
| B | Panne du seul nom d'accès | Une seule coupure de `switch.prise_box`. Noter le temps que met la box à redémarrer : moins de 8 min attendu. | A coupure et rallumage ; É `binary_sensor.internet_disponible` pour la durée |
| C | Sept jours de chauffes normales, désinfection comprise | Consigne revenue à 10 °C après chaque cycle ; aucune alerte ; aucun renvoi de consigne sans « ECS timeout » au journal ; aucune commande du gardien à consigne déjà basse. | É `sensor.ecs_consigne_chaudiere_securisee`, `binary_sensor.ecs_chauffe_en_cours_local` ; A ordres et notifications |
| C | Un mois | Aucune alerte « Commande impossible » hors vraie panne. | A notifications |
| C | Arrêt de Home Assistant de plus de 30 min pendant un cycle | Dans les 2 min qui suivent la stabilisation : verrou levé et un message « Cycle interrompu clos ». | A `homeassistant_start`, `ecs_cycle_en_cours`, notification ; É consigne |
| D | Redémarrage de Home Assistant | Une minute après la stabilisation, aucun drapeau à `on` avec sa minuterie `idle` ; climatisation conforme sans commande ; déshumidificateur conforme au tableau de #946 après 10 min. | É `switch.clim_power`, `sensor.clim_target_mode`, `binary_sensor.deshumidificateur_actif` ; A ordres ; D drapeaux |
| D | Fenêtre du séjour ou de la chambre parents ouverte pendant un redémarrage | Délai de grâce relancé dès la stabilisation, puis `binary_sensor.fenetre_ouverte_maison_avec_delai` à `on`. | É `binary_sensor.fenetre_ouverte_rdc`, `_etage` ; A `timer.start` puis drapeau de grâce échue |
| D | Absence des relais de VMC avec changement de décision | Bonne vitesse dans la minute qui suit leur retour, ou au terme de la durée minimale pour une descente. | É `binary_sensor.vmc_conformite_decision`, **enregistré à partir du premier redémarrage qui suit le lot D** ; A ordres |
| D | Coupure de courant avec besoin d'assécher la cave | Aucun ordre tant que la prise est muette, reprise environ 2 min après son retour. | É `sensor.prise_deshumidificateur_energy`, muet avec la prise ; A ordres |
| E | Gel d'une station Netatmo | Un seul `off` puis `on` sur sa prise, un seul message. | É températures de la station ; A coupure, notification |
| E | Absence naturelle de remontée du NAS Imprimerie | Une notification, puis le retour à `ok`. | A notification ; D retour |
| E | Pile faible | Rappel à 08:30 chaque jour jusqu'au remplacement. | A notifications |
| E | Prochain séjour à la Petite Maison | Eau chaude le matin de l'arrivée ; `away_mode` à `on` après 23:55 le dernier jour. | É `sensor.ecs_petite_maison_temperature_eau_locale` et `_chauffe_en_cours_locale` ; A ordres ; D `away_mode` |

**Une seule entité a dû être ajoutée** au Recorder : `binary_sensor.vmc_conformite_decision` (#952). C'est un microscope, à retirer au plus tard le **2027-06-30** (C60 §7.4, échéance suivie en C44). Tout le reste était déjà relisible.

**La livraison est acceptée quand** :

1. le clone contient `7f2313067654d3ba7fc033a54a040c509bf2f2fe` et la configuration chargée lui est identique ;
2. les cinq contrôles après sont `CONFORME` ;
3. sept jours se sont écoulés après le lot E sans condition d'arrêt ;
4. le tableau ci-dessus est rempli, « non survenu » et « preuve insuffisante » compris ;
5. le second bilan du §8 est fait.

Les points 1 à 3 valent acceptation du déploiement. L'efficacité des réparations ne se prouve qu'aux points 4 et 5.

## 8. Mesurer les bénéfices

Outil : `tools/autonomie/bilan_autonomie.py` (#935, [mode d'emploi](../../../../tools/autonomie/README.md)). Hors ligne, il lit une **copie** de la base ; ne jamais viser la base en service. Le lancer depuis la seconde copie du dépôt (§3.2).

1. **Référence.** Extraire la base de la sauvegarde du §3.3 et lancer l'outil, avec `--json`. La base garde 30 jours : elle décrit le mois d'avant.
2. **Mesure comparable.** Refaire la même chose sur la première sauvegarde lisible datée d'**au moins 30 jours après le lot E** : plus aucun jour d'avant n'y figure. Prendre celle d'une release suivante, ou une sauvegarde automatique téléchargée déchiffrée. Ne pas en créer une pour la mesure. Si `jours_couverts` diffère, ramener les nombres à 30 jours.
3. **Garder les fichiers JSON hors du dépôt**, et supprimer la base extraite : elle contient des données personnelles. Ne reporter ici que les nombres.

| Mesure | Où la lire dans le JSON | Avant | Après |
|---|---|---|---|
| Durée couverte (jours) | `base.jours_couverts` | 30,7 | |
| Incidents détectés | `synthese.episodes` + `synthese.pannes_franches_sans_tentative` | 55 (55 + 0) | |
| Remédiations entreprises | somme de `chaines.*.tentatives.total` ; `campagnes.*.essais` ; `transactions.*.declenchees` | 56 (54 + 2 + 0) | |
| Rétablissements constatés | somme de `retour_dans_la_fenetre_d_action` et `retour_hors_fenetre` | 55 (55 + 0) | |
| Faux rétablissements | `synthese.clotures_a_tort` (et `clotures_non_mesurables`) | 0 (9 non mesurables) | |
| Reprises perdues | `synthese.inhibes_sans_reprise` (et `inhibes_indetermines`) | 0 (1 indéterminée) | |
| Blocages | `synthese.bloques` (dont `bloques_en_silence`) | 0 (0) | |
| Récidives | somme de `recidives_24h` | 31 | |
| Interventions humaines | `interventions.total`, par nature ; somme de `remise_a_zero_manuelle` | 0 ; 0 | |

**Comment lire.**

- **Les faux rétablissements d'abord.** Tant qu'il y en a, une même panne compte pour plusieurs : le nombre d'incidents, les récidives et les durées ne se comparent pas.
- **Les reprises perdues avec les indéterminées.** Une baisse des unes avec une hausse des autres ne prouve rien.
- **Moins d'incidents ne prouve pas un bénéfice** : le mois peut avoir été plus calme. Comparer des proportions, pas seulement des nombres.
- **Un geste physique ou un rechargement depuis la page Intégrations ne laisse aucune trace.** Zéro intervention mesurée n'est pas zéro intervention.
- Les remises à zéro du §3.4 tombent dans la période intermédiaire : elles ne figurent ni dans l'une ni dans l'autre mesure si les délais ci-dessus sont tenus.

## 9. Ce qui revient au propriétaire

Rien de tout cela ne conditionne les lots, sauf mention contraire.

| Quoi | Quand | Pourquoi |
|---|---|---|
| NAS de la maison : « Redémarrer automatiquement après une panne d'alimentation » cochée (Panneau de configuration, Matériel et alimentation, Général) | à tout moment | Sinon le NAS, et Home Assistant avec lui, peut rester éteint après une longue coupure. |
| NAS de la maison : notifications activées, pannes de disque et de volume comprises | à tout moment | Arsenal ne les signale pas : décision du 2026-12-28. |
| Petite Maison, hors séjour : demander « Mode Éco », puis « Absence » | après le lot E, facultatif | Constat immédiat au lieu d'attendre le prochain séjour. Commande un vrai chauffe-eau : la session locale ne le fait pas seule. |
| Décider de la suite | seulement si une condition d'arrêt du §6 survient | |

## 10. Risques acceptés, à ne pas rouvrir

Le détail est dans chaque PR ; les décisions sont au §4 du rapport de campagne.

- **A** : une intégration qui disparaît une seconde plus souvent que toutes les deux minutes n'est jamais déclarée revenue ; Airstage y est la plus exposée. Un arrêt pendant l'attente de la cinquième relance laisse la chaîne bloquée sans message (correctif prêt en annexe F du rapport, non publié).
- **B** : une box qui met plus de huit minutes à redémarrer est coupée une seconde fois. Une coupure inutile est admise quand le nom est en panne ailleurs.
- **C** : un boost appliqué dont la réponse se perd est annulé par le renvoi ; le ballon finit jusqu'à 1 °C sous la cible. Les Lots 1 et 2 de C59 restent à décider.
- **D** : aucune mise en marche du déshumidificateur, même manuelle, tant que sa prise est muette. Une VMC arrêtée par ses deux relais reste sans message.
- **E** : un arrêt de Home Assistant pendant les huit secondes de coupure laisse la prise éteinte. Un séjour saisi le jour même après 00:05 ne démarre pas seul.
- **Alimentation secourue** : si le NAS s'arrête avant les dix dernières minutes de batterie, Home Assistant est probablement coupé net (contrat `ups_arret_ha.md` §6.1).

**Verrous inchangés** : les lots 3b et 3c de C60 attendent toujours P2 à P7 ; le watchdog d'eau chaude reste figé par son arbitrage.

## 11. Journal de déploiement

À remplir par la session locale dans la seconde copie du dépôt (§3.2), puis à proposer en **une** PR de documentation, avec la mise à jour des lignes C56, C59, C60 et C61 du registre (elles disent « non déployé »). Ne jamais écrire « validé » pour un lot seulement chargé.

| Lot | Point de retour | Clone au commit (état 2) | Chargé le, preuve (état 3) | Contrôle après | Constaté en réel (état 4) |
|---|---|---|---|---|---|
| 0 | sans objet | `94635b0b`, déjà présent | déjà chargé ; 15 automatisations et 2 scripts identiques aux fichiers | sans objet | non relevé |
| A | `94635b0b` | `5c8ec068` | 2026-12-28 ; 5 blocs sur 5 identiques, modèles rechargés | `CONFORME` | non constaté |
| B | `5c8ec068` | `b9144533` | 2026-12-28 ; 8 blocs sur 8 identiques | `CONFORME` | non constaté |
| C | `b9144533` | `684f15c5` | 2026-12-28 ; 8 blocs sur 8 identiques | `CONFORME` | non constaté |
| D | `684f15c5` | `7ac81a4d` | 2026-12-28 ; 17 blocs sur 17 identiques, minuterie restaurable | `CONFORME` | non constaté |
| E | `7ac81a4d` | `1a1063dd` | 2026-12-28 ; 9 blocs sur 9 identiques, modèles rechargés | `CONFORME` | non constaté |

Commit final dans le clone : `7f231306` (textes seuls après le lot E). Vérification globale sur ce commit : 47 blocs chargés sur 47 identiques aux fichiers, cinq contrôles après `CONFORME`, configuration valide.

**Reliquats levés (§3.4)** : aucun ; il n'y en avait pas. Aucun redémarrage de Home Assistant.

**Écarts et décisions**

- **Cinq lots le même jour.** Le propriétaire a levé l'écart d'une nuit (§2) et le suivi d'un quart d'heure (§4.3) : ils servaient à attribuer un changement à un lot, aucun contrat ne les impose. L'ordre, les contrôles avant et après et la comparaison des configurations ont été tenus. **Conséquence** : un écart apparu plus tard s'attribue par la trace du bloc en cause, plus par la date du lot.
- **Contrôle après lu sans attendre deux minutes** pour B à E, puis relu pour les cinq lots à la fin.
- **`automation.reload` des lots A et E lancé séparément**, juste après le contrôle qui suit `template.reload`.
- **Version** : Home Assistant 2026.12.3 sur l'installation, 2026.10.4 dans la répétition simulée.
- **Seule erreur nouvelle au journal** : la connexion du navigateur utilisé pour déployer, coupée par Home Assistant pendant `template.reload` (trop de mises à jour d'un coup). Elle ne vient d'aucun bloc du lot.

**Pour refaire la comparaison du §4.3, point 6** : Home Assistant rend `action:` là où le fichier écrit `service:`. Normaliser les deux côtés, sinon des blocs identiques paraissent différents.

**Acceptation (§7)** : points 1 et 2 acquis le 2026-12-28 ; point 3 (sept jours sans condition d'arrêt) au plus tôt le 2027-01-04 ; points 4 et 5 ouverts. Second bilan : première sauvegarde lisible datée du 2027-01-27 ou après.

## 12. Instruction d'amorçage, à copier dans la session locale

```text
Déploie la campagne d'autoguérison d'Arsenal sur mon installation Home Assistant.

Tout est dans le dépôt antoinevalentinHA/arsenal, branche main :
00_documentation_arsenal/audits/03_plans_action/transverses/deploiement_campagne_autoguerison.md
Travaille dans une copie du dépôt SÉPARÉE. /homeassistant est ma configuration en service :
n'y fais jamais de pull, de checkout ni de commit.
Commence par CLAUDE.md, puis lis ce dossier en entier. Tu n'as pas la mémoire de la session
qui l'a écrit : s'il manque quelque chose, cherche-le dans les PR #928 à #963, pas dans des
suppositions.

Commit à déployer : 7f2313067654d3ba7fc033a54a040c509bf2f2fe

Je t'autorise, sans me redemander :
- à avancer le clone /homeassistant (alias /config) commit par commit, comme écrit au §2 ;
- à faire une sauvegarde complète avant de commencer ;
- à lever les reliquats du §3.4, et eux seuls ;
- à recharger scripts, modèles, automatisations, minuteries et textes, dans l'ordre du §5 ;
- à redémarrer Home Assistant une fois, seulement dans le cas du verrou d'eau chaude du §3.4 ;
- à revenir au commit précédent si une condition d'arrêt du §6 survient ;
- à ouvrir une PR de documentation pour remplir le journal du §11, le tableau du §8 et le registre.

Je ne t'autorise pas :
- à modifier une règle métier, un seuil ou un réglage ;
- à commander toi-même un appareil (chauffage, eau chaude, prises, volets, climatisation, alarme),
  ni à toucher à un drapeau de l'alarme ;
- à provoquer une panne ou une coupure pour obtenir une preuve ;
- à toucher à mes modifications locales du clone ;
- à écrire dans le dépôt, qui est public, une adresse, un jeton ou un horaire de présence.

Déroulé : repère tes accès, relève l'état réel du clone et de ce qui est chargé, fais la
sauvegarde et le premier bilan d'autonomie, puis déploie les lots un par un avec une nuit au
moins entre deux, sauf le cas prévu au §3.4. Si le contrôle avant dit que ce n'est pas le
moment, attends et réessaie.
Programme tes reprises toi-même si tu le peux ; sinon, dis-moi en une phrase quand te relancer.

Ne me sollicite que pour : un accès que tu n'as pas, une condition d'arrêt, un obstacle qui dure
deux jours, ou la fin.

Dans chaque compte rendu, distingue toujours : 1. fusionné sur GitHub, 2. présent dans le
clone, 3. chargé par Home Assistant, 4. constaté en réel. N'annonce jamais l'un pour l'autre.
```
