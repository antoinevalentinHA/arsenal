# Rapport — Révision des README (décembre 2026)

> **Nature.** Rapport daté, **non normatif** et **non remédiant** : il accompagne la révision des README et consigne ce qu'elle a constaté. Il ne crée aucune règle et n'ouvre aucun chantier.
>
> **Référence.** Commit `5e77c622` de `main`, 29 décembre 2026. Rapport rédigé le 30 décembre 2026.
>
> **Durée de vie.** Les chiffres et les constats valent à cette référence. Ils ne sont pas à entretenir ici : la [section 2](#2-méthode-de-comptage) permet de les recalculer.
>
> **Addendum.** Les sections 7 et 8 ont été ajoutées le 30 décembre 2026, après la fusion de la révision (#971). Les sections 1 à 6 sont inchangées.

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

---

## 7. Addendum du 30 décembre 2026 — I-17, reprise des timers par M6

> **Référence.** Commit `11118e3f`. Constat relevé en vérifiant la description de M6 dans les README. Il s'ajoute aux seize constats du §4 sans les modifier. Aucun contrat, script ou essai du dépôt n'est changé, et aucun chantier n'est ouvert.

**En bref.** À la refermeture, le contrat demande de reprendre l'analyse ΔT sur le temps qui lui restait. Le script la relance toujours pour un délai de stabilisation complet. Cet écart protège le cycle : rejouée au banc, la formule du contrat **fait perdre l'analyse ΔT**. Il ne faut donc pas aligner le script sur le contrat sans revoir aussi le garde-fou de M3.

Dans la suite, **C** désigne `input_number.delai_stabilisation_capteurs` (1 à 30 min). M2 pose deux échéances : l'analyse à M2 + C, la fin de blocage à M2 + C + 1 min.

### 7.1 Exigence contractuelle

| Source | Exigence |
|---|---|
| [`m6/1`](../../../contrats/aeration_blocage_chauffage/m6_refermeture/1_refermeture_apres_reouverture.md) l. 71 à 85 | Durée de chaque timer = échéance − maintenant. Si l'échéance est expirée : C pour l'analyse, C + 1 min pour le blocage |
| Même contrat, l. 93 à 95 | M6 ne modifie aucune échéance et ne prolonge jamais un blocage |
| [`socle 05`](../../../contrats/aeration_blocage_chauffage/socle_transversal/05_timers_v3_pro_regles_monotones.md) §9 | Durée = `max(0, échéance - now)`. Aucun minimum n'est prévu, contrairement à `m6/1` |
| [`m5/2`](../../../contrats/aeration_blocage_chauffage/m5_reouverture/2_interaction_avec_m3.md) l. 22 à 33 | M3 est refusé tant que C ne s'est pas écoulé depuis la dernière réouverture |

### 7.2 Comportement effectif du script

Dans `10_scripts/aeration/m6_fermeture_post_reouverture.yaml` :

- **Temps restant de l'analyse** : calculé l. 74 à 82 (`analyse_restant_s`), puis jamais relu. La durée retenue l. 89 est `analyse_min_s`, donc toujours C.
- **Temps restant du blocage** : calculé et utilisé. La durée retenue l. 90 est le plus grand de C + 1 min et du temps restant.
- **Échéances** : relues, jamais modifiées.
- **Autres variables inutilisées** : `fin_blocage_dt`, `analyse_dt` et `now_dt`.

Le choix est annoncé dans le script (l. 13 à 18 et 86) et dans le [changelog v10](../../../changelog/changelogs/v10/v10.md) : « analyse = délai stabilisation ». Le texte actuel du contrat et cette formule datent du même commit (`81117744`, 2026-03-01). Rien n'indique pourquoi le calcul inutilisé a été conservé.

### 7.3 Quand les deux divergent

| À la refermeture | Contrat | Script |
|---|---|---|
| Échéances pas encore atteintes | analyse : temps restant, inférieur à C ; blocage : temps restant, inférieur à C + 1 min | C ; C + 1 min |
| Les deux échéances expirées | C ; C + 1 min | identique |
| Analyse expirée, blocage à au moins C + 1 min de sa fin | C ; temps restant | identique |
| Analyse expirée, blocage à moins de C + 1 min de sa fin | C ; temps restant | C ; C + 1 min |
| C réduit entre M2 et la refermeture | analyse : temps restant, parfois supérieur au nouveau C | nouveau C |

### 7.4 Conséquences établies au banc

Script réel et formule du contrat, rejoués avec l'essai du §7.8. C = 16 min ; les instants sont en minutes après M2.

| Réouverture → refermeture | ΔT | Script actuel | Formule du contrat |
|---|---:|---|---|
| 4 → 7 | 0,6 °C | M3 à 23, levée à 83 | **M3 refusé**, levée à 17 |
| 4 → 7 | 0,1 °C | M3 à 23, levée à 24 | **M3 refusé**, levée à 17 |
| 4 → 30, échéances expirées | 0,6 °C | M3 à 46, levée à 106 | identique |
| 60 → 70, blocage prolongé jusqu'à 76 | 0,6 °C | M3 à 86, levée à 146 | M4 refusé car l'analyse court encore ; levée à 76 par la remédiation M0, sans nouvelle analyse |
| 4 → 7, C réduit à 6 min entre-temps | 0,6 °C | M3 à 13, levée à 73 | M3 à 16, levée à 76 |

1. **La perte de l'analyse est systématique dans le premier cas du §7.3.** Le timer expirerait à M2 + C. La réouverture étant postérieure à M2, moins de C se serait alors écoulé et le garde-fou refuserait M3. L'événement serait consommé et rien ne le relancerait. Seule exception : C réduit entre-temps. N'aligner que le timer d'analyse produit la même perte.
2. **Le script actuel retarde l'analyse et la fin du blocage** par rapport aux échéances. Dans ce premier cas, le retard est le temps écoulé entre M2 et la refermeture (ici 7 min), donc moins de C.
3. **L'échéance affichée peut être dépassée alors que le blocage court encore**, puisque M6 ne la déplace pas. Un redémarrage dans cet intervalle lève aussitôt le blocage, sans analyse (automatisation `10010000000022`). Vérifié pour une refermeture à 7 et un redémarrage à 18. La formule du contrat a la même faiblesse quand les échéances sont expirées (refermeture à 30, redémarrage à 35).

**Portée.** Preuve simulée, sur le YAML du dépôt. Les ouvertures et les ΔT sont posés directement, et le processus est supposé à l'heure locale (§7.6).

### 7.5 Conséquences supposées, non établies

- **Confort et consommation** : le chauffage reste retenu un peu au-delà de l'échéance (§7.4). L'effet réel n'est pas mesuré.
- **ΔT mesuré plus tard**, donc parfois un autre palier de prolongation. Le sens de l'écart est inconnu : la pièce peut s'être réchauffée ou avoir continué à refroidir.
- **Écran climatisation** : « Fin prévue » devrait afficher une heure passée pendant ce dépassement. Déduit de la carte, non observé.
- **Fréquence** : inconnue. Il faut rouvrir puis refermer dans les C minutes qui suivent M2, et la valeur de C sur l'instance n'est pas dans le dépôt. Le Recorder ne conserve ni les timers ni la suspension. Les appels `timer.start` peuvent subsister dans ses événements ([solvabilité probatoire](../../../architecture/03_doctrines/solvabilite_probatoire.md) §1.1) ; cette piste n'a pas été explorée.

### 7.6 Couverture par les contrôles

| Contrôle | Ce qu'il voit de M6 |
|---|---|
| `check_aeration_m6_contracts.py` | Relecture des deux échéances, démarrage des deux timers, fin de suspension, absence des actions interdites. **Aucune durée** |
| `check_aeration_m1` et `m2` | M6 n'écrit ni le blocage, ni l'armement du pipeline, ni les échéances, ni les références thermiques |
| `tools/arsenal_ci` | Rien : l'essai d'aération porte sur l'entrée de M2 (voir aussi I-14) |
| Banc d'essai | La syntaxe seulement. Un seul essai charge le pipeline d'aération (`test_grace_fenetre_redemarrage.py`) ; il ne rejoue ni M5 ni M6 |
| Terrain | Aucune preuve trouvée dans le dépôt |

**Vérifié par mutation.** Les 91 checkers restent verts sur trois copies modifiées : analyse alignée sur le contrat, les deux timers alignés, et les deux timers forcés à une seconde.

**Précaution pour un futur essai.** M6 et le garde-fou de M3 lisent des dates sans fuseau, que Home Assistant interprète à l'heure du processus. Le banc règle le fuseau de Home Assistant, pas celui du processus. Lancé en UTC, il fausse ces durées d'une heure en hiver et M3 est refusé à tort : il faut fixer `TZ=Europe/Paris`. Le fuseau du processus sur l'instance n'est pas vérifiable depuis le dépôt.

### 7.7 Arbitrage attendu

| Option | Effet |
|---|---|
| **a. Amender les contrats** `m6/1` et `socle 05` §9, ainsi que le [schéma ASCII](../../../schemas_ascii/pipeline_aeration.md) (l. 162 et 181), pour décrire la règle réelle | Comportement conservé, aucun déploiement |
| **b. Aligner le script** sur les échéances | Impose de revoir aussi le garde-fou de M3 et l'ordre analyse / blocage ; déploiement nécessaire |
| **c. Ne rien changer** | Le contrat continue de prescrire une formule qui fait perdre l'analyse |

**Recommandation : a**, avec un essai de M6 au banc. Le retrait des quatre variables inutilisées peut suivre, avec un prochain déploiement.

Les deux README racine disent que M6 « réarme les timers sur les échéances existantes ». C'est exact pour le blocage, pas pour l'analyse, toujours relancée pour C. Phrase à reprendre une fois l'arbitrage rendu.

### 7.8 Essai

À copier sous le nom `test_essai_m6.py` dans `tools/banc_ha/tests/` d'un clone **jetable**, puis à lancer avec l'environnement du [banc](../../../../tools/banc_ha/README.md) : `TZ=Europe/Paris python -m pytest -s -c tools/banc_ha/pytest.ini tools/banc_ha/tests/test_essai_m6.py`. Il observe et affiche ; il ne juge pas.

```python
"""Usage : TZ=Europe/Paris, dans tools/banc_ha/tests/ d'un clone jetable, `pytest -s`."""
import pytest
from datetime import timedelta
from banc_ha import Banc
C, M6 = 16, "aeration_m6_fermeture_post_reouverture"
AUTOS = [f"100100000000{n}" for n in (22, 23, 24, 29)]
FENETRES = [f"binary_sensor.{x}" for x in ("fenetre_ouverte_maison", "fenetre_ouverte_maison_avec_delai",
            "contact_fenetres_maison", "ouverture_qualifiee_maison")]
PIECES = "entree sejour chambre_enfants salle_de_jeux chambre_parents palier".split()
REGLAGES = dict(delai_stabilisation_capteurs=C, aeration_m3_seuil_tiny=.4, aeration_m3_seuil_medium=.8,
                aeration_m3_seuil_high=1.2, aeration_m3_prolongation_tiny=60)
FORMULES = {"runtime": {}, "analyse_seule": {"analyse_final_s": "analyse"},
            "contrat": {"analyse_final_s": "analyse", "blocage_final_s": "blocage"}}
# (réouverture, refermeture en minutes après M2, ΔT, délai réduit, redémarrage)
CAS = [(4, 7, .6, 0, 0), (4, 7, .1, 0, 0), (4, 30, .6, 0, 0), (60, 70, .6, 0, 0), (4, 7, .6, 6, 0), (4, 7, .6, 0, 18), (4, 30, .6, 0, 35)]

@pytest.mark.parametrize("cas", CAS, ids=str)
@pytest.mark.parametrize("formule", FORMULES)
async def test_reprise_m6(banc, monkeypatch, formule, cas):
    ouvre, ferme, deltat, delai, reboot = cas
    composer = Banc._composer
    def variante(self):
        cfg = composer(self)
        for cle, t in FORMULES[formule].items():
            cfg["script"][M6]["sequence"][0]["variables"][cle] = f"{{{{ {t}_restant_s if {t}_restant_s > 0 else {t}_min_s }}}}"
        return cfg
    monkeypatch.setattr(Banc, "_composer", variante)
    etats = {f: "off" for f in FENETRES} | {f"sensor.deltat_{p}": deltat for p in PIECES}
    b = await banc(automatisations=AUTOS, etats=etats,
                   templates=["ouvertures/fermeture_fenetres_stable.yaml", "aeration/coherence.yaml"])
    regler = lambda n, v: b.appeler("input_number.set_value", {"entity_id": f"input_number.{n}", "value": v})
    async def bascule(nom, etat="on"):
        await b.appeler(f"input_boolean.turn_{etat}", {"entity_id": f"input_boolean.{nom}"})
    async def fenetres(etat):
        for f in FENETRES:
            await b.poser(f, etat)
        await b.avancer(seconds=2.02 if etat == "off" else 0)
    for n, v in REGLAGES.items():
        await regler(n, v)
    for n in ("blocage_chauffage_aeration_active", "systeme_stable"):
        await bascule(n)
    await fenetres("on"); await bascule("aeration_confirmee")
    await b.avancer(minutes=10); await fenetres("off")
    t0, suite = b.maintenant, []
    def noter(e):
        nom = e.data["service"] if e.data["domain"] == "script" else ""
        if nom[:12] in ("aeration_m0_", "aeration_m3_", "aeration_m4_"):
            suite.append((nom[9:], round((b.maintenant - t0).total_seconds() / 60)))
    b.hass.bus.async_listen("call_service", noter)
    await b.avancer(minutes=ouvre); await fenetres("on")
    if delai:
        await regler("delai_stabilisation_capteurs", delai)
    await b.avancer(minutes=ferme - ouvre); await fenetres("off")
    if reboot:
        await b.avancer(minutes=reboot - ferme); await bascule("systeme_stable", "off")
        suite.append(("blocage avant arrêt", b.lire("input_boolean.chauffage_blocage_aeration")))
        await b.redemarrer(arret=timedelta(minutes=1), etats=etats); await bascule("systeme_stable")
        suite.append(("blocage au retour", b.lire("input_boolean.chauffage_blocage_aeration")))
    else:
        await b.avancer(hours=4)
    print("\n>>", formule, cas, suite, "ΔT retenu", b.lire("input_number.delta_t_max_decisionnel_aeration"))
```

---

## 8. Proposition de lots pour les dix-sept constats

> **Non arbitrée.** Rien n'est ouvert ni inscrit au registre. Les rattachements cités sont des pistes.

Aucun des dix-sept constats n'établit un dysfonctionnement en cours. La gravité mesure donc ce que le constat peut provoquer :

- **forte** : conduire à une correction fautive, ou laisser un doute sur qui commande ;
- **moyenne** : contrôle absent, règle incomplète ou statut trompeur ;
- **faible** : repère inexact, sans effet sur une décision.

| Lot | Constats | Nature | Gravité | Décision préalable | Runtime touché |
|---|---|---|---|---|---|
| **A. Aération** | I-17, I-3, I-11, I-14 | Contrat et script divergents, exception non nommée, nom de script erroné, essai non déclenché | I-17 forte ; I-3 et I-14 moyenne ; I-11 faible | Option du §7.7 | Non avec l'option a |
| **B. Souveraineté du chauffage** | I-1, I-2 | Contrats qui se contredisent | Forte | Confirmer que le contrat 85 et l'amendement priment | Un en-tête de script, sans effet fonctionnel |
| **C. Références et liens** | I-10, I-12, I-13, I-16 | Références mortes, contrôle absent | I-16 moyenne ; les autres faible | Portée du contrôle de liens (I-16) | Non |
| **D. Cartographie et statuts** | I-4 à I-9 | Contenu périmé | I-4, I-7 et I-8 moyenne ; les autres faible | Hub aspirateur (§5, point 3) | Non |
| **E. Recorder** | I-15 | Justifications manquantes | Moyenne | Population de chacune des 101 entités | `recorder.yaml`, donc déploiement |

**Ordre proposé : A, B, C, D, E.** Les lots sont indépendants entre eux ; l'ordre compte surtout à l'intérieur de chacun.

- **A.** Commencer par I-14, pour que l'essai de M2 se déclenche avant toute autre retouche de l'aération. Rendre ensuite l'arbitrage I-17, puis corriger I-17, I-3 et I-11 ensemble : ils touchent les mêmes contrats. Finir par l'essai de M6. À coordonner avec ARB-2 de l'[audit transverse](../transverses/audit_transverse_domaines_20261224.md) §4.1 (blocage sans fin si le front de refermeture est manqué), qui propose un prolongement de C19.
- **B.** Contrats d'abord, en-tête de `decision_centrale.yaml` ensuite.
- **C.** I-10, I-12 et I-13 sont mécaniques. I-16 vient en dernier : un relevé rapide trouve 14 liens morts sur 5 180 liens relatifs du corpus, et un contrôle bloquant serait rouge dès sa création. Ce contrôle ne verrait pas les noms de workflows de I-10, écrits en texte simple. Rattachement possible : C14.
- **D.** I-7 avant I-4 : fixer le statut de l'aspirateur, puis l'inscrire à la carte. I-4 change le nombre de domaines annoncé dans les README. I-9 demande d'ouvrir les dépôts satellites.
- **E.** Le plus long, sans urgence. Il peut avancer par domaine.

---

## 9. Suite du 30 décembre 2026 — lot A traité

> **Arbitrage rendu : option a du §7.7.** Le comportement actuel de M6 est celui voulu ; les contrats sont amendés pour le décrire. Aucun fichier du runtime n'est modifié, aucun déploiement n'est nécessaire. ARB-2 reste distinct et non tranché. Les §4, §7 et §8 décrivent l'état d'avant ce lot et ne sont pas réécrits.

| Constat | Traitement |
|---|---|
| **I-17** | [`m6/1`](../../../contrats/aeration_blocage_chauffage/m6_refermeture/1_refermeture_apres_reouverture.md) fixe les deux durées de reprise et explique pourquoi le garde-fou de M3 impose un délai complet. Les autres contrats du domaine, le schéma ASCII et les deux README racine sont mis en accord |
| **I-3** | La [sécurité démarrage](../../../contrats/aeration_blocage_chauffage/socle_transversal/06_securite_demarrage.md) est nommée partout comme seule exception à la levée par M4 |
| **I-11** | Le nom réel du script de M6 est rétabli dans le contrat et dans le schéma ASCII |
| **I-14** | Modifier `11_automations/aeration/` déclenche désormais l'essai de l'entrée de M2. Un essai vérifie ce déclenchement |

**Contrôles ajoutés**

| Contrôle | Ce qu'il apporte |
|---|---|
| `check_aeration_m6_contracts.py` | Rend les gabarits réels de M6 et du garde-fou de M3 : analyse = C, blocage = le plus long de C + 1 min et du temps restant, M3 refusé avant C et accepté à C. Vérifie aussi que M3 et M6 n'ont, dans le pipeline, que les conditions de leur contrat. 34 altérations refusées en `--selftest` |
| `check_aeration_m4_contracts.py` | Seuls M4 et la sécurité démarrage coupent le blocage, sans condition interne ; seuls le pipeline et M0 appellent M4 ; la sécurité reste dans les bornes de son contrat. 27 altérations refusées |
| `check_aeration_m5_contracts.py` | M5 annule les deux timers et n'en redémarre aucun |
| `test_aeration_reprise_m6.py` (banc) | Déroule des épisodes complets, de l'ouverture à la levée : 17 essais, dont 6 négatifs et 3 redémarrages |

Les trois copies du §7.6 qui laissaient les 91 checkers verts, dont celle aux deux timers à une seconde, sont maintenant refusées par le checker de M6 et par le banc. L'essai du §7.8 est remplacé par celui du banc.

**Reste ouvert, non traité par ce lot**

- **ARB-2** : les trois cas de l'[audit transverse](../transverses/audit_transverse_domaines_20261224.md) §4.1, inchangés.
- **Analyse réarmée mais perdue** : C augmenté avant la fin de l'analyse, ou Home Assistant arrêté quand le timer expire. Limites inscrites dans `m6/1`.
- **Fuseau horaire** : M6 et le garde-fou de M3 relisent des dates sans fuseau, à l'heure du processus. Si ce fuseau diffère de celui de Home Assistant, les durées sont décalées. Limite inscrite dans `m6/1` ; le banc force `Europe/Paris`.
- **Résidu de la sécurité démarrage** : elle ne remet pas `aeration_suspension_active` à OFF.
- **Journalisation** : les contrats `06` et `09` demandent une entrée logbook que les deux garde-fous n'écrivent pas.
- **Calculs inutilisés** : quatre variables dans M6, et tout le calcul de durées de M5. À retirer lors d'un prochain déploiement.
- **Essais `arsenal_ci` qui parcourent tout le dépôt** (`test_bascule_c40.py`, `test_lot3_verrou_ci_parametres_invalides.py`) : ils ne se lancent que si un chemin surveillé change.
- **I-6** reste rattaché au lot D. Les lots B à E ne sont pas engagés.

---

## 10. Suite du 30 décembre 2026 — premières captures renouvelées

Quatre captures de la liste du §3 sont publiées, avec leurs légendes en français et en anglais.

| Fichier | Nature |
|---|---|
| `climatisation-diagnostic.png` | Remplacée : elle montre maintenant le bon écran, et revient dans les README |
| `systeme.png` | Remplacée ; la légende décrit la nouvelle image |
| `aspirateur-principal.png` | Nouvelle |
| `aeration-diagnostic.png` | Nouvelle, prise au repos : aucun blocage actif |

**Restent à reprendre** : `climatisation-principal.png`, `ecs-principal.png`, `systeme-boiler-bridge.png` et `navigation.png`. Les images de juillet restent en place, et les indications du §3 valent toujours pour elles.
