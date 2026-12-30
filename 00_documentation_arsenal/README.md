# 🧠 ARSENAL — DOCUMENTATION DE RÉFÉRENCE

> 🇬🇧 **English overview: [README.en.md](./README.en.md)**

---

## 🎯 OBJET

Ce dossier contient la **documentation fonctionnelle, architecturale et historique**
du système **Arsenal**.

Il ne s'agit **ni** d'une aide Home Assistant,
**ni** d'un tutoriel,
**ni** d'un journal de commits Git.

Cette documentation décrit :

- ce que le système **doit faire** (contrats),
- **comment** et **pourquoi** il est construit ainsi (architecture),
- comment il a **évolué** dans le temps (changelog, historique),
- comment il est **audité** et gouverné (audits),
- comment il s'**interface** avec des outils externes,
- comment il se **navigue** transversalement (navigation).

Elle constitue la **référence de vérité** du système Arsenal.

> **Règle d'or.** Ce qui n'est pas documenté ici n'existe pas fonctionnellement.
> Inversement, ce qui est documenté ici doit pouvoir être retrouvé dans le système.

---

## 🧱 PHILOSOPHIE GÉNÉRALE

Arsenal repose sur une séparation stricte entre :

- **Intention utilisateur**
- **Règles métier**
- **Décisions observables**
- **Actions matérielles**

La documentation reflète cette séparation. En particulier, le **contrat** (ce que
le système doit faire) est distinct de l'**architecture** (comment il le fait) :
si une implémentation contredit un contrat, c'est l'implémentation qui est fausse.

---

## 📁 STRUCTURE RÉELLE DU DOSSIER

Le dossier est organisé en **neuf zones de premier rang**, plus ce README et son
aperçu anglais.

```
00_documentation_arsenal/
│
├── README.md                ← ce fichier
├── README.en.md             ← aperçu en anglais
│
├── architecture/            ← référence d'implémentation (comment / pourquoi)
├── audits/                  ← cycle de vie d'audit par domaine
├── changelog/               ← évolution versionnée + récit historique
├── contrats/                ← référence normative (ce que le système doit faire)
├── evolutions_futures/      ← fiches prospectives (sas)
├── navigation/              ← orientation inter-familles (hubs, carte, pivots)
├── outils_externes/         ← supervision d'outils hors Home Assistant
├── schemas_ascii/           ← diagrammes ASCII de pipelines
└── ui/                      ← charte couleurs + socle de cartes Lovelace
```

---

## 📂 LES NEUF ZONES

### 🏗️ `architecture/`
Décrit **comment** le système est construit et **pourquoi** : doctrines transverses
(`03_doctrines/`), structure des includes (`00_structure_includes/`), recorder,
étiquettes, et documents d'architecture par sous-système.
👉 Référence d'implémentation. **N'introduit aucune règle métier.**
👉 Point d'entrée : [`architecture/index.md`](architecture/index.md).

### 🔍 `audits/`
Trace le **cycle de vie d'audit** par domaine, en étapes successives :
`01_rapports/` → `02_{arbitrages, conception, constats, contre_expertises}/` →
`03_plans_action/` → `04_chantiers/` → `05_clotures/`.
👉 Point d'entrée : [`audits/index.md`](audits/index.md).
👉 Ce qui est ouvert : [`audits/REGISTRE_CHANTIERS.md`](audits/REGISTRE_CHANTIERS.md).
👉 Ce qui est vérifié en CI, et ce qui ne l'est pas :
[`audits/REGISTRE_COUVERTURE_VERIFICATION.md`](audits/REGISTRE_COUVERTURE_VERIFICATION.md).

### 📜 `changelog/`
Trace **l'évolution du système** dans le temps. Versionnage atomique et diffable
sous `changelogs/vXX/`, changelogs de chantiers sous `chantiers/`, récit
rétrospectif des inflexions dans `historique.md`.
👉 Point d'entrée : [`changelog/index.md`](changelog/index.md).
👉 Récit : [`changelog/historique.md`](changelog/historique.md).

### 📘 `contrats/`
Définit **ce que chaque sous-système DOIT faire** : intention utilisateur, règles
métier, invariants, dérives interdites. Domaines folderisés (`chauffage/`,
`climatisation/`, `alarme/`, `ecs/`, `meteo/`, `aeration_blocage_chauffage/`,
`boiler/`, `aspirateur/`, `pannes/`…) et contrats à la racine, de domaine ou transverses.
👉 Principe : **le contrat précède l'implémentation.**
👉 Point d'entrée : [`contrats/index.md`](contrats/index.md).

### 🌱 `evolutions_futures/`
Sas de **fiches prospectives**. Une fiche y séjourne tant qu'elle n'est pas
formalisée ; une fois actée, elle migre vers `contrats/` ou `outils_externes/`.
👉 Voir [`evolutions_futures/README.md`](evolutions_futures/README.md).

### 🧰 `outils_externes/`
Documente la **supervision d'outils hors Home Assistant** : ancien pont chaudière,
dont la surveillance externe (`guard`) reste en service (`boiler_pi/`), outillage NAS Arsenal
(`nas_arsenal/`), NAS Imprimerie (`nas_imprimerie/`).
👉 Voir [`outils_externes/README.md`](outils_externes/README.md).

### 🧭 `navigation/`
Couche d'**orientation inter-familles** : carte des domaines (`carte_domaines.md`),
22 hubs Tier-1 (un par domaine, point d'entrée transversal), pivots thématiques.
👉 **Non normative** — oriente sans redéfinir. Porte d'entrée : [`navigation/README.md`](navigation/README.md).
👉 Routeur des 22 hubs de domaine : [`navigation/carte_domaines.md`](navigation/carte_domaines.md).

### 🗺️ `schemas_ascii/`
Diagrammes **ASCII** de pipelines (aération, NAS↔HA, régulation thermique),
destinés à une lecture rapide en texte brut.
👉 Voir [`schemas_ascii/README.md`](schemas_ascii/README.md).

### 🎨 `ui/`
**Charte couleurs** (`couleurs/`) et **socle de cartes** Lovelace (`socle_ui/`),
plus les documents d'architecture UI transverse.
👉 Voir [`ui/README.md`](ui/README.md).

---

## 🧭 OÙ CHERCHER QUOI

| Question | Zone |
|---|---|
| « Que **doit** faire ce domaine ? » | `contrats/` |
| « **Comment** est-ce implémenté, et pourquoi ? » | `architecture/` |
| « **Qu'est-ce qui a changé** et quand ? » | `changelog/` |
| « Cet état a-t-il été **audité** ? » | `audits/` |
| « **Qu'est-ce qui est ouvert** aujourd'hui ? » | `audits/REGISTRE_CHANTIERS.md` |
| « Cette règle est-elle **vérifiée en CI** ? » | `audits/REGISTRE_COUVERTURE_VERIFICATION.md` |
| « Comment Arsenal parle à un **outil externe** ? » | `outils_externes/` |
| « À quoi ressemble le **pipeline** ? » | `schemas_ascii/` |
| « Quelle **couleur / carte** UI utiliser ? » | `ui/` |
| « Une **idée** pas encore formalisée ? » | `evolutions_futures/` |
| « **Comment naviguer** dans la documentation ? » | `navigation/` |

---

## 🚦 AVANT DE PROPOSER OU MODIFIER — IA & CONTRIBUTEURS

> **Pointeur d'orientation, non normatif.** Cette section ne redéfinit rien et ne
> duplique pas la table ci-dessus : elle **route** vers les documents propriétaires.
> En cas de divergence, le document de famille fait foi.

Avant de proposer un changement — qu'on soit humain ou IA — s'assurer d'avoir
intégré les points suivants :

- **Un seul propriétaire par vérité ; aucune vérité concurrente.** Une décision a
  un décideur unique, un fait a un document propriétaire unique ; ne pas recréer
  ailleurs une vérité déjà détenue. Voir
  [`architecture/03_doctrines/principes_generaux.md`](architecture/03_doctrines/principes_generaux.md)
  (autorité unique par domaine).
- **Contrat / doctrine avant runtime.** Le contrat précède l'implémentation : si le
  YAML contredit le contrat, c'est l'implémentation qui est fausse.

**Lire la doc canonique applicable _avant_ de créer ou modifier — jamais se fonder
sur un fichier voisin ou une intuition.** Selon ce qu'on modifie, lire d'abord :

| Type de modification | Doc(s) canonique(s) à lire avant patch | Contrôles propres à ce type |
|---|---|---|
| Runtime YAML (tout include) | [`00_structure_includes/index.md`](architecture/00_structure_includes/index.md) — carte dossier → document | `check_configuration_includes` + checker de domaine ; banc d'essai Home Assistant pour `02_` à `12_` |
| Customize (`01_`), groupes (`02_`) | [`01_customize.md`](architecture/00_structure_includes/01_customize.md) · [`02_groups.md`](architecture/00_structure_includes/02_groups.md) | `check_01_customize_contracts` · `check_02_groups_contracts` |
| Helpers `input_*`, timers, compteurs (`03_` à `09_`) | document du dossier dans [`00_structure_includes/`](architecture/00_structure_includes/index.md) | `check_03_input_numbers_contracts` · `check_input_texts_contracts` · `check_input_booleans_contracts` · `check_06_input_selects_contracts` · `check_input_datetimes_contracts` · `check_timers_contracts` · `check_counters_contracts` |
| Helpers `input_*` / `counter` (clé `initial`) | [`restauration_etat_helpers.md`](architecture/03_doctrines/restauration_etat_helpers.md) — restauration d'état, marqueur `initial VOULU` | `check_initial_key_contracts` |
| Scripts (`10_`) | [`10_scripts.md`](architecture/00_structure_includes/10_scripts.md) + [`separation_decision_action.md`](architecture/03_doctrines/separation_decision_action.md) | `check_notifications_contracts` (tout envoi) + checker de domaine |
| Automations (`11_`) | [`11_automations.md`](architecture/00_structure_includes/11_automations.md) + [`id_automatisations.md`](architecture/03_doctrines/id_automatisations.md) + [`prefixe_domaine_automatisations.md`](architecture/03_doctrines/prefixe_domaine_automatisations.md) | `check_automation_ids_contracts` · `check_automation_prefix_domain_contracts` · `check_prefix_id_contracts` (nouveau préfixe) · `check_notifications_contracts` (tout envoi) · `doctrine.yml` (clé `mode:`) |
| Template sensors (`12_`) | [`12_template_sensors.md`](architecture/00_structure_includes/12_template_sensors.md) | `doctrine.yml` (syntaxe `platform: template` interdite) + checker de domaine |
| Capteurs par plateforme et MQTT (`13_` à `15_`) | [`13_sensor_platforms.md`](architecture/00_structure_includes/13_sensor_platforms.md) · [`14_mqtt_sensors.md`](architecture/00_structure_includes/14_mqtt_sensors.md) · [`15_mqtt_binary_sensors.md`](architecture/00_structure_includes/15_mqtt_binary_sensors.md) | checker de domaine |
| Zones (`17_`) | [`17_zones.md`](architecture/00_structure_includes/17_zones.md) | `check_zones_contracts` |
| Lovelace (`18_`) | [`18_lovelace.md`](architecture/00_structure_includes/18_lovelace.md) + [`pattern_dashboard.md`](ui/pattern_dashboard.md) | `check_lovelace_includes_contracts` · `check_lovelace_navigation_contracts` · `check_lovelace_grid_contracts` · `check_lovelace_section_headers_contracts` · `check_lovelace_no_inline_templating_contracts` |
| Button-card templates (`19_`) | [`button_card_templates.md`](architecture/00_structure_includes/button_card_templates.md) + [`socle_ui/index.md`](ui/socle_ui/index.md) | `check_19_button_card_templates_contracts` |
| **UI couleurs** | **corpus `ui/couleurs/` à lire _intégralement_** : [`README.md`](ui/couleurs/README.md) + `01_principes` → `05_regles` (pas seulement le README) | `check_ui_couleurs_contracts` · `check_ui_runtime_colors_contracts` · `check_ui_semantic_colors_contracts` · `check_ui_semantic_colors_hierarchy_contracts` |
| Recorder | [`contrat.md`](architecture/01_recorder/contrat.md) + [`fiche_decision.md`](architecture/01_recorder/fiche_decision.md) | `check_recorder_contracts` |
| Notifications | [`notifications.md`](contrats/notifications.md) + [`notifications_mobiles.md`](architecture/notifications_mobiles.md) | `check_notifications_contracts` |
| Tout document du corpus | la page d'entrée de sa zone | `docs_lint` (titre en première ligne, pas d'espace dans les chemins) · `docs_ci_naming` · `docs_ci_navigation_leaf_pages`. **Aucun contrôle ne détecte un lien mort** : à vérifier à la main |
| Doc métier / contrats | [`contrats/index.md`](contrats/index.md) | `docs_ci_contract_counts` ; compteurs du [registre de couverture](audits/REGISTRE_COUVERTURE_VERIFICATION.md) : `check_ci_coverage_registry` |
| Rapports et chantiers d'audit | [`audits/index.md`](audits/index.md) | `docs_ci_orphan_report` (tout rapport ou chantier est indexé) |
| Changelog / release | [`architecture/03_doctrines/redaction_changelog.md`](architecture/03_doctrines/redaction_changelog.md) | `docs_ci_changelog_index` (en PR seulement) |
| Navigation documentaire | [`navigation/README.md`](navigation/README.md) — règles R1–R8 | `docs_ci_navigation_leaf_pages` |
| Registre des chantiers | [`REGISTRE_CHANTIERS.md`](audits/REGISTRE_CHANTIERS.md) — gouvernance, co-commit, identifiants attribués | `check_registre_chantiers` |
| Checkers et workflows CI | [`REGISTRE_COUVERTURE_VERIFICATION.md`](audits/REGISTRE_COUVERTURE_VERIFICATION.md) — co-commit à chaque ajout ou retrait | `check_ci_coverage_registry` (aucun checker orphelin, compteurs à jour) |

**Où tournent ces contrôles :**

| Workflow | Ce qu'il lance | Quand |
|---|---|---|
| [`contracts_all.yml`](../.github/workflows/contracts_all.yml) | tous les `check_*` ci-dessus, sauf `check_configuration_includes` | à chaque PR et sur `main`, sans filtre |
| [`validation.yml`](../.github/workflows/validation.yml) | `check_configuration_includes` (bloquant), style YAML (informatif) | YAML modifié |
| [`banc_ha.yml`](../.github/workflows/banc_ha.yml) | le [banc d'essai](../tools/banc_ha/README.md) : automatisations, scripts, templates et helpers réels, exécutés dans un cœur Home Assistant épinglé | tout `.yaml`, ou le banc, modifié |
| [`doctrine.yml`](../.github/workflows/doctrine.yml) | les deux interdits de forme sur `11_` et `12_` | `11_` ou `12_` modifié |
| [`docs.yml`](../.github/workflows/docs.yml) | les gates `docs_*` | corpus modifié |
| [`arsenal-ci-chauffage.yml`](../.github/workflows/arsenal-ci-chauffage.yml) | les trois analyseurs du chauffage : leurs essais bloquent, leur verdict sur le runtime est **informatif** | chauffage ou `tools/arsenal_ci/` modifié |
| [`arsenal-ci-climatisation.yml`](../.github/workflows/arsenal-ci-climatisation.yml) | les essais `tools/arsenal_ci/` et `tools/autonomie/`, **bloquants** | climatisation, mais aussi présence, BSSID, ECS, déshumidificateur, aération, `recorder.yaml` |

S'y ajoutent l'audit de publication (`security_publication_audit.yml`, bloquant sur un
constat critique) et le contrôle du corps de PR (`pr_deployment_contract.yml`).

> Pointeur, non normatif : ces tables **routent** vers les documents propriétaires, qui
> font foi. Elles ne recopient ni règle, ni seuil. « checker de domaine » = le checker
> du domaine fonctionnel touché (cf. `scripts/arsenal_contracts/`) ; tous les domaines
> n'en ont pas : voir le registre de couverture.

- **Ce qui est réellement ouvert aujourd'hui.** Consulter le cockpit
  [`audits/REGISTRE_CHANTIERS.md`](audits/REGISTRE_CHANTIERS.md) — statut des
  chantiers, à ne pas confondre avec la navigation.
- **S'orienter par domaine.** Entrer par
  [`navigation/carte_domaines.md`](navigation/carte_domaines.md) (registre des
  domaines et hubs) plutôt que par un fichier isolé.
- **Identifier les checkers CI applicables _avant_ le patch**, à l'aide des tables
  ci-dessus. Ils se lancent en local : `python scripts/arsenal_contracts/check_<nom>.py`,
  et `scripts/docs_lint/` pour les gates `docs_*`.
- **Une CI rouge interdit la fusion, par règle.** Le contrôle signale ; c'est un humain
  qui s'abstient de fusionner. Une CI verte rend le changement admissible, elle ne le
  valide pas.
- **Un test vert n'est pas une validation terrain.** Se demander d'abord si la preuve
  attendue peut être produite, puis où elle sera conservée. Voir
  [`architecture/03_doctrines/solvabilite_probatoire.md`](architecture/03_doctrines/solvabilite_probatoire.md).
- **Discipline de commit.** Respecter la frontière patrimoine / runtime et les
  règles de commit. Voir
  [`architecture/03_doctrines/git.md`](architecture/03_doctrines/git.md).

---

## 🚫 CE QUE CETTE DOCUMENTATION N'EST PAS

- ❌ un dump de configuration Home Assistant
- ❌ une documentation utilisateur finale
- ❌ un journal de commits Git
- ❌ un espace de notes temporaires

---

## 📌 STATUT

- Portée : **système Arsenal**
- Nature : **documentation de référence**
- Autorité : **contrats fonctionnels** (prioritaires sur le code)
- Mise à jour : volontaire, réfléchie, tracée dans le changelog

---

## ✍️ NOTE FINALE

Cette documentation n'est pas figée, mais elle ne doit évoluer **que** lorsqu'une
intention utilisateur, une décision d'architecture ou un fait d'évolution le
justifie. Toute modification doit être **consciente, explicitée et tracée**.
