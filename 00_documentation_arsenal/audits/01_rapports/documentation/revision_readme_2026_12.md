# Rapport — Révision des README (décembre 2026)

> **Nature.** Rapport daté, **non normatif** et **non remédiant** : il accompagne la révision des README et consigne ce qu'elle a constaté. Il ne crée aucune règle et n'ouvre aucun chantier.
>
> **Référence.** Commit `5e77c622` de `main`, 29 décembre 2026. Rapport rédigé le 30 décembre 2026.
>
> **Durée de vie.** Les chiffres et les constats valent à cette référence. Ils ne sont pas à entretenir ici : la [section 2](#2-méthode-de-comptage) permet de les recalculer.

---

## 1. Objet et périmètre

| Révisé | Laissé intact |
|---|---|
| [`README.fr.md`](../../../../README.fr.md), [`README.md`](../../../../README.md), [README du corpus](../../../README.md) et son [aperçu anglais](../../../README.en.md) | runtime, CI, doctrines, contrats, images de `ui/captures/` |

Ce rapport porte ce qui n'a pas sa place dans une porte d'entrée : la méthode de comptage (§2), les captures à refaire (§3) et les incohérences relevées dans les documents propriétaires (§4).

---

## 2. Méthode de comptage

### 2.1 Définitions

Les README précédents annonçaient « 46 domaines, tous sous contrat ». Ce 46 comptait en réalité des périmètres contractualisés. Quatre notions sont désormais séparées :

| Notion | Définition retenue | Valeur |
|---|---|---:|
| **Domaine métier** | Entrée Tier 1 ou Tier 2 de [`carte_domaines.md`](../../../navigation/carte_domaines.md) | 35 (22 + 13) |
| **Périmètre contractualisé** | Dossier de premier niveau de `contrats/`, ou fichier `.md` à sa racine (hors README et index) | 51 (16 + 35) |
| **Fichier de contrat** | Fichier `.md` sous `contrats/`, hors README et index | 301 |
| **Checker** | Fichier `scripts/arsenal_contracts/check_*.py` | 91 |

Trois précautions de lecture :

- « Tous les périmètres sont sous contrat » est vrai **par construction** : ils sont dénombrés à partir des contrats. Ce n'est pas un résultat.
- Le [registre de couverture](../../REGISTRE_COUVERTURE_VERIFICATION.md) compte **325** fichiers, README et index compris. C'est la valeur contrôlée en CI ; les deux sont justes.
- 91 checkers ne signifie pas 91 contrats vérifiés. Le registre le dit lui-même : la couverture est partielle par construction.

Le chiffre de « ~3 900 entités » est retiré des README. Il venait d'un relevé sur l'instance (3 891, le 2026-07-20) et ne peut pas être recalculé depuis le dépôt.

### 2.2 Volumes

« Utiles » : lignes ni vides, ni commençant par `#`. Pour le Markdown, seules les lignes vides sont retirées.

| Ensemble | Fichiers | Lignes | Utiles |
|---|---:|---:|---:|
| YAML, configuration Home Assistant (`01_` à `19_` et fichiers racine) | 1 842 | 167 707 | 80 502 |
| YAML, total du dépôt (avec workflows, ESPHome, registres…) | 1 869 | 170 979 | 82 849 |
| Python d'Arsenal (`scripts/` et `tools/`) | 220 | 84 250 | 62 427 |
| — dont essais (`*/tests/*`) | 64 | 13 195 | 10 128 |
| Python tiers (`custom_components/`), **exclu** des README | 62 | 17 676 | 14 698 |
| Markdown du corpus `00_documentation_arsenal/` | 927 | 201 899 | 148 776 |

Un nombre de lignes mesure un volume, ni une qualité ni un effort. Un peu plus de la moitié du YAML est faite de commentaires et de lignes vides.

### 2.3 Script

Le comptage lit les objets Git d'un commit, pas le dossier de travail : le résultat ne dépend donc pas de la machine. À lancer à la racine d'un clone complet, en une dizaine de secondes : `python3 compte.py 5e77c622`.

```python
import subprocess as sp, sys
from pathlib import PurePosixPath as P
REF = sys.argv[1]
D = "00_documentation_arsenal/"
git = lambda *a: sp.run(["git", *a], capture_output=True, check=True).stdout
noms = [n for n in git("ls-tree", "-r", "-z", "--name-only", REF).decode().split("\0") if n]

def compte(titre, choix, dieses=True):
    f = [n for n in noms if choix(n)]
    tot = utiles = 0
    for n in f:
        for l in git("show", f"{REF}:{n}").decode("utf-8", "replace").splitlines():
            tot += 1
            s = l.strip()
            utiles += bool(s) and not (dieses and s.startswith("#"))
    print(f"{titre:<34}{len(f):>6}{tot:>9}{utiles:>9}")

tiers = lambda n: n.startswith("custom_components/")
yaml = lambda n: n.endswith((".yaml", ".yml"))
config = lambda n: yaml(n) and (n[:2].isdigit() and n[2] == "_" and not n.startswith(D) or n in (
    "configuration.yaml", "recorder.yaml", "logger.yaml", "logbook.yaml", "utility_meter.yaml"))
py = lambda n: n.endswith(".py") and not tiers(n)
test = lambda n: "/tests/" in n
print(f"{'':<34}{'fich.':>6}{'lignes':>9}{'utiles':>9}")
compte("YAML (tout)", yaml)
compte("YAML, configuration HA", config)
compte("Python hors tiers", py)
compte("  dont essais", lambda n: py(n) and test(n))
compte("Python tiers (exclu)", lambda n: n.endswith(".py") and tiers(n))
compte("Markdown du corpus", lambda n: n.startswith(D) and n.endswith(".md"), dieses=False)
c = [P(n[len(D + "contrats/"):]) for n in noms if n.startswith(D + "contrats/") and n.endswith(".md")]
page = lambda p: p.name in ("README.md", "index.md", "README.en.md", "index.en.md")
dossiers = {p.parts[0] for p in c if len(p.parts) > 1}
racine = [p for p in c if len(p.parts) == 1 and not page(p)]
print("contrats/*.md", len(c), "| hors README/index", sum(not page(p) for p in c))
print("périmètres", len(dossiers) + len(racine), "=", len(dossiers), "dossiers +", len(racine), "fichiers racine")
print("checkers", sum(n.startswith("scripts/arsenal_contracts/check_") and n.endswith(".py") for n in noms))
```

Les domaines métier se comptent à la main, dans les tables §1 et §2 de la carte.

### 2.4 Autres valeurs citées

| Valeur | Source |
|---|---|
| 892 tests (Home Assistant 2026.10.4) | Journal du dernier passage de `banc_ha.yml` sur `main` au 2026-12-29 (298 + 297 + 297, trois parts) et `tools/banc_ha/requirements.txt`. **Lu dans les journaux, non rejoué localement.** |
| `main` non protégée | API GitHub, 2026-12-30 : `protected: false`, aucune règle ni *ruleset* |
| Historique de 30 jours | `purge_keep_days` de [`recorder.yaml`](../../../../recorder.yaml) |

---

## 3. Captures à renouveler

Comparaison des onze images de `ui/captures/` au YAML de référence. Le rendu réel de l'instance n'a pas été observé : l'écart est déduit du dépôt.

### 3.1 Liste de prise de vue

Dans l'ordre d'utilité. Format conseillé, celui des captures récentes : environ 2 070 px de large, page entière, **sans** barre d'état du téléphone ni barre de défilement.

| # | Fichier à remplacer | Écran | État souhaité | Pourquoi |
|---:|---|---|---|---|
| 1 | `climatisation-diagnostic.png` | `/diagnostics-climatisation-dashboard` | Climatisation active, ou un blocage en cours | **Mauvais écran** : l'image montre la vue principale. Image retirée des README en attendant |
| 2 | `systeme-boiler-bridge.png` | `/diagnostics-boiler-dashboard` | Chaîne saine, aucune erreur récente, brûleur en marche si possible | Montre l'ancien pont (6 juillet, `v0.5`), avant Boilerack ; la section « Transactions » a été supprimée le 2026-09-06 |
| 3 | `systeme.png` | `/system-dashboard` | Tel quel, sans mise en scène | Bloc « Audit & Release Diff », tuiles NAS et passerelles BLE, intégrations réorganisées |
| 4 | `navigation.png` | `/navigation-dashboard` | Indifférent | Aspirateur ajouté, NAS retiré, « Outils Dev » devenu « Outils », section Système réordonnée |
| 5 | `ecs-principal.png` | `/ecs-dashboard` | Bouclage en cours, courbe avec au moins une chauffe | Bandeau Maison / Petite maison ajouté ; barre de défilement visible |
| 6 | `climatisation-principal.png` | `/clim-dashboard` | Régime automatique, quelques cycles sur 24 h | Écart mineur : l'historique suit désormais le mode, et non plus la marche |

Restent valables : `accueil.png`, `meteo-palmares.png`, `vmc-autorite-auto.png`, `vmc-autorite-manuel.png`, `chauffage-autorite.png`. Reprise facultative des deux dernières, où la barre d'état du téléphone est visible.

Deux captures utiles **n'existent pas** : l'aspirateur (`/aspirateur-dashboard`) et l'aération, dont le README raconte maintenant le pipeline (`/diagnostics-aeration-dashboard`, blocage actif de préférence).

**À vérifier avant publication** : aucun prénom, adresse, SSID, IP, immatriculation ni position à l'écran.

### 3.2 Légendes à adapter au remplacement

- **`climatisation-diagnostic.png`** — image à réintroduire après `climatisation-principal.png`. FR : « Climatisation — diagnostic : décision, seuils et besoins, ventilation, blocages. Même domaine, deux profondeurs de lecture. » EN : « Air conditioning — diagnostic: decision, thresholds and needs, fan, blocks. Same domain, two reading depths. »
- **`systeme-boiler-bridge.png`** — ne pas annoncer d'acquittements visibles : l'écran n'en affiche plus. FR : « Pont chaudière — chaîne de communication, combustion et supervision. L'acquittement des commandes est décrit dans `contrats/boiler/`. »
- **`systeme.png`** — la légende cite « 5 anomalies et deux liens dégradés » : à réécrire selon la nouvelle image.
- **`navigation.png`** — retirer la mention « L'aspirateur y a été ajouté depuis ».

Une capture réelle du diagnostic de climatisation existe déjà dans l'historique : `git show ad22ca7e:00_documentation_arsenal/ui/captures/climatisation-principal.png`. Les deux fichiers semblent avoir été intervertis à cette occasion (2026-07-07). Elle peut servir d'attente, malgré la barre d'état visible.

### 3.3 Légendes corrigées dans cette révision

- **Accueil** : « tous les domaines d'un coup d'œil » dépassait l'image, qui n'en montre qu'une partie.
- **VMC automatique** : l'air extérieur était cité parmi les conditions de la décision. Seul son écart d'humidité est affiché, à titre de contexte ([`vmc.md`](../../../contrats/vmc.md) §10.5) ; la pollution extérieure, elle, peut suspendre la haute vitesse (§17).
- **Eau chaude** : « bouclage supervisé » devient « état du bouclage », seul visible.

---

## 4. Incohérences relevées dans les documents propriétaires

Constatées en vérifiant les README. **Aucune n'est corrigée ici** : chaque correction revient à son document. Numérotation propre à ce rapport.

### 4.1 À trancher — deux textes se contredisent

| # | Document | Constat |
|---|---|---|
| I-1 | [`30_decision_centrale.md`](../../../contrats/chauffage/30_decision_centrale.md) l. 44 et 175 | Fait de la Décision Centrale « le seul appelant légitime » de `chauffage_appliquer_consigne`. Depuis C39, elle ne l'appelle plus : [`85_autorite_de_domaine_chauffage.md`](../../../contrats/chauffage/85_autorite_de_domaine_chauffage.md) et l'[amendement de souveraineté](../../../contrats/chauffage/10_souverainete_execution__amendement.md) énumèrent trois appelants : l'exécuteur `execution_mode_commande.yaml` et deux ré-applicateurs bornés. L'en-tête de `10_scripts/chauffage/decision_centrale.yaml` (l. 15 et 132) porte la même formule périmée |
| I-2 | [`10_souverainete_execution.md`](../../../contrats/chauffage/10_souverainete_execution.md) l. 244 | « Toute commande manuelle est réinterprétée par la Décision Centrale » contredit le régime manuel (contrat 85). [`autorite_de_domaine.md`](../../../architecture/03_doctrines/autorite_de_domaine.md) §9 annonçait cette réconciliation ; elle reste à faire côté chauffage |
| I-3 | Aération : [`README.md`](../../../contrats/aeration_blocage_chauffage/README.md) l. 68, [`01_objet…`](../../../contrats/aeration_blocage_chauffage/socle_transversal/01_objet_perimetre_statut.md) l. 84, [`02_etats…`](../../../contrats/aeration_blocage_chauffage/socle_transversal/02_etats_canons_et_invariants.md) l. 235, [`m4/1`](../../../contrats/aeration_blocage_chauffage/m4_fin_blocage/1_fin_blocage_horaire.md) l. 13 | « Levée du blocage uniquement en M4 », alors que [`06_securite_demarrage.md`](../../../contrats/aeration_blocage_chauffage/socle_transversal/06_securite_demarrage.md) prescrit une coupure par l'automatisation `10010000000022`, conforme au runtime. L'exception est légitime ; l'invariant devrait la nommer |

### 4.2 Contenu périmé

| # | Document | Constat |
|---|---|---|
| I-4 | [`carte_domaines.md`](../../../navigation/carte_domaines.md) | `aspirateur` absent, alors que le domaine a contrat (16 fichiers), audits, runtime et écrans : il répond aux critères Tier 1. Absents aussi : `ble_observation`, `nas_transactionnel`, `passerelles_ble_synthese`, `pont_idiamant`, `resilience_integrations` |
| I-5 | Même carte | Tailles de dossiers dépassées : arrosage 18 → 21, pannes 9 → 11, déshumidificateur 2 → 4, santé 2 → 3, imprimerie 4 → 5, ouvertures 3 → 4. L. 30 : alarme dite absente de `audits/index.md`, où elle a sa section |
| I-6 | [Hub aération](../../../navigation/domaines/aeration_blocage_chauffage.md) l. 18 et 30 | Domaine dit absent de `audits/index.md` ; il y a maintenant une section et le chantier C19 |
| I-7 | [`contrats/aspirateur/README.md`](../../../contrats/aspirateur/README.md) l. 6 à 10 et 37 | « Antérieur au runtime », « Réalisation : aucune » : scripts, automatisations, écrans et checker existent depuis |
| I-8 | [`audits/index.md`](../../index.md), « État du domaine Vacances » | VAC-IMP-5 : « validation runtime en attente ». Le registre (C3) indique quatre scénarios observés le 2026-10-12 et un défaut résiduel |
| I-9 | [`ecosysteme_depots_satellites.md`](../../../architecture/ecosysteme_depots_satellites.md) | `atmofrance` absent, alors que ce fork alimente le veto pollution de la VMC. L. 98 et 362 : « six dépôts » et « cinq autres », pour huit recensés. L. 375 : `requirements` de `bluetti_bt` « redirigée vers le fork », contredit par les fiches 4.1 et 4.2 (PyPI amont). [`architecture/index.md`](../../../architecture/index.md) reprend « les 6 dépôts » |

### 4.3 Références mortes ou inexactes

| # | Document | Constat |
|---|---|---|
| I-10 | [`restauration_etat_helpers.md`](../../../architecture/03_doctrines/restauration_etat_helpers.md) l. 245 · [`prefixe_domaine_automatisations.md`](../../../architecture/03_doctrines/prefixe_domaine_automatisations.md) l. 259 · [`capteurs_couleur.md`](../../../architecture/capteurs_couleur.md) l. 130 (deux) · [`pluie_production.md`](../../../contrats/meteo/pluie_production.md) l. 140 · [hub `ui_lovelace`](../../../navigation/domaines/ui_lovelace.md) l. 43 · [`ui/navigation.md`](../../../ui/navigation.md) l. 192 · [`11_header.md`](../../../ui/socle_ui/11_header.md) l. 68 · [registre de couverture](../../REGISTRE_COUVERTURE_VERIFICATION.md) l. 82, 87, 88 et 89 | Workflows `contracts_*.yml` cités alors qu'ils sont regroupés dans `contracts_all.yml` depuis août 2026 |
| I-11 | [`1_refermeture_apres_reouverture.md`](../../../contrats/aeration_blocage_chauffage/m6_refermeture/1_refermeture_apres_reouverture.md) l. 19 · [`pipeline_aeration.md`](../../../schemas_ascii/pipeline_aeration.md) l. 157 | Nomment `script.aeration_m6_refermeture` ; le script réel est `script.aeration_m6_fermeture_post_reouverture` |
| I-12 | `scripts/ci/run_checkers.py` l. 20 | La docstring nomme le workflow `contracts.yml` au lieu de `contracts_all.yml` |
| I-13 | [`15_absence_vacances_veto_cool.md`](../../../contrats/climatisation/15_absence_vacances_veto_cool.md) l. 166 | Dit que le domaine COOL / absence n'a « aucun checker » et en propose un, jamais créé. Des essais bloquants le couvrent depuis (`tools/arsenal_ci/tests/test_lot_5_1*` et `test_lot_5_2*`) |

### 4.4 Trous de contrôle

| # | Où | Constat |
|---|---|---|
| I-14 | `tools/arsenal_ci/tests/test_lot_4_1_aeration_cloture.py` | Rejoue la porte d'entrée de M2 sur le vrai `pipeline.yaml`, mais aucun des deux workflows qui le lancent ne se déclenche quand l'aération change. Le checker de M2, lui, tourne toujours |
| I-15 | [`recorder.yaml`](../../../../recorder.yaml) | Le [contrat du recorder](../../../architecture/01_recorder/contrat.md) exige une justification explicite pour toute entité de Population B. Le checker signale, sans bloquer, 101 entités rattachées à aucune population |
| I-16 | `scripts/docs_lint/` | Aucune gate ne détecte un lien mort dans le corpus. `docs_ci_navigation_leaf_pages` l'exclut explicitement de sa portée |

---

## 5. Décisions laissées au propriétaire

1. **Protection de `main`.** « CI rouge = interdit » n'est appliqué par aucun verrou GitHub. Les README le disent désormais. Si la branche est protégée un jour, la phrase est à retirer (section « Comment c'est gouverné » et son équivalent anglais).
2. **Analyseurs du chauffage.** `ARSENAL_CI_ENFORCE` vaut `"false"` depuis mai 2026. Les trois analyseurs, rejoués sur le commit de référence, ne signalent aucune violation. Le passage en bloquant reste une décision doctrinale.
3. **Aspirateur.** L'inscrire à la carte crée un vingt-troisième hub, à répercuter dans `navigation/README.md` et les README.

---

## 6. Limites de cette révision

- **Dépôt seulement.** Ni l'instance Home Assistant ni le clone de production n'ont été observés. Ce que les README disent du fonctionnement repose sur le dépôt et ses documents.
- **Dépôts satellites non relus.** Leur rôle est repris des documents propriétaires, des manifestes et des README précédents ; leur contenu actuel n'a pas été ouvert.
- **Aucune gate documentaire ne couvre les README racine.** `docs.yml` ne surveille que `00_documentation_arsenal/`. Leurs liens relatifs et leurs ancres ont été vérifiés par script ; les liens externes ne l'ont pas été.
- **Affirmations du propriétaire reprises telles quelles**, faute de source dans le dépôt : les correctifs des forks proposés en amont, et les domaines anciens contractualisés après coup.

Deux relectures indépendantes ont été menées avant publication, l'une sur les faits et leur portée probatoire, l'autre du point de vue d'une personne extérieure. Leurs constats retenus sont intégrés aux README et à ce rapport.
