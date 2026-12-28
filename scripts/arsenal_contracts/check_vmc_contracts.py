#!/usr/bin/env python3

# ==========================================================
# 🧠 ARSENAL — CONTRACT CHECK
# Domaine : VMC
# Contrat (source normative) : 00_documentation_arsenal/contrats/vmc.md
# Vérification des invariants structurels
# ==========================================================

from pathlib import Path
import re
import sys

import yaml
from jinja2 import Environment


ERRORS = []


# ==========================================================
# CONFIGURATION
# ==========================================================

# Racine du dépôt ancrée sur l'emplacement du script (parents[2] =
# scripts/arsenal_contracts/ -> scripts/ -> racine), et NON sur le cwd :
# le checker donne le même verdict quel que soit le répertoire d'appel.
ROOT = Path(__file__).resolve().parents[2]


# ==========================================================
# HELPERS
# ==========================================================

def fail(message: str):
    ERRORS.append(message)


def read(path: Path) -> str:
    texte = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix == ".yaml":
        # Une ligne commentée n'est pas du runtime : elle ne prouve rien.
        texte = "\n".join(
            "" if ligne.lstrip().startswith("#") else ligne
            for ligne in texte.split("\n")
        )
    return texte


# ==========================================================
# TEST 1 — Capteur décisionnel unique
# ==========================================================

matches = []

for path in ROOT.rglob("*.yaml"):

    if not path.is_file():
        continue

    content = read(path)

    if "binary_sensor.vmc_haute_vitesse_requise" in content:
        matches.append(path)

if not matches:
    fail(
        "Capteur décisionnel VMC introuvable : "
        "binary_sensor.vmc_haute_vitesse_requise"
    )

print("✔ Capteur décisionnel présent")


# ==========================================================
# TEST 2 — Scripts VMC sans logique métier
# ==========================================================

for path in ROOT.rglob("*.yaml"):

    if not path.is_file():
        continue

    path_str = str(path.relative_to(ROOT)).lower()

    if "vmc" not in path_str:
        continue

    if "script" not in path_str:
        continue

    content = read(path)

    forbidden_terms = [
        "humidity",
        "humidite",
        "co2",
        "aeration_preferable",
        "vmc_seuil",
    ]

    for term in forbidden_terms:
        if term in content:
            fail(
                f"Logique métier interdite dans script VMC : "
                f"{path} -> '{term}'"
            )

print("✔ Scripts VMC sans logique métier")


# ==========================================================
# TEST 3 — Automatisation VMC avec mode
# ==========================================================

for path in ROOT.rglob("*.yaml"):

    if not path.is_file():
        continue

    path_str = str(path.relative_to(ROOT)).lower()

    if "vmc" not in path_str:
        continue

    if "automation" not in path_str:
        continue

    content = read(path)

    if "- id:" in content and "mode:" not in content:
        fail(
            f"Automatisation VMC sans mode : {path}"
        )

print("✔ Automatisations VMC avec mode")


# ==========================================================
# TEST 4 — Invariant de non-divergence de l'intention (§11.2)
# ==========================================================
#
# Contrat vmc.md §11.2 :
#   « Toute cause exposée doit être calculée à partir des mêmes grandeurs,
#     des mêmes frontières et des mêmes états que la décision. Une
#     approximation retenue pour la lisibilité, susceptible de diverger de
#     la décision réelle, est INTERDITE. »
#
# Le contrôle est COMPORTEMENTAL : le gabarit Jinja de `cause` est extrait du
# fichier contrôlé puis évalué. Aucune logique n'est reproduite ici — une
# copie du gabarit rendrait le test aveugle à toute dérive du fichier.

INTENTION = ROOT / "12_template_sensors" / "vmc" / "intention.yaml"
DECISION = "binary_sensor.vmc_haute_vitesse_requise"

# C36 §16.2 — la couche de commande consomme la DÉCISION EXÉCUTOIRE, qui résout
# la titularité (automatique / manuel) et DÉRIVE du verdict agrégé (DECISION).
EXECUTOIRE = "binary_sensor.vmc_haute_vitesse_commandee"
EXECUTOIRE_FILE = ROOT / "12_template_sensors" / "vmc" / "haute_vitesse_commandee.yaml"


def _gabarit_cause(path: Path) -> str:
    blocs = yaml.safe_load(path.read_text(encoding="utf-8"))
    for bloc in blocs or []:
        for entite in bloc.get("sensor", []) or []:
            if entite.get("unique_id") == "vmc_intention":
                return entite["attributes"]["cause"]
    raise ValueError("attribut `cause` de vmc_intention introuvable")


def _rendre(gabarit: str, etat: str, composition):
    env = Environment()
    return env.from_string(gabarit).render(
        states=lambda e: etat if e == DECISION else "unknown",
        state_attr=lambda e, a: composition
        if (e == DECISION and a == "composition") else None,
    ).strip()


if not INTENTION.is_file():
    fail(f"Capteur d'intention introuvable : {INTENTION}")
else:
    try:
        gabarit = _gabarit_cause(INTENTION)

        # 4a — aucune source indépendante de la décision.
        for interdit in ("sensor.humidite_relative_", "input_number.vmc_seuil",
                         "input_number.vmc_co2_seuil", "sensor.co2_sejour",
                         "aeration_preferable"):
            if interdit in gabarit:
                fail(
                    "§11.2 — la cause de l'intention lit une source "
                    f"indépendante de la décision : '{interdit}'"
                )

        # 4b — la cause dérive bien de l'attribut autoritatif.
        if "composition" not in gabarit:
            fail(
                "§11.2 — la cause de l'intention ne dérive pas de l'attribut "
                f"`composition` de {DECISION}"
            )

        # 4c — comportement, cas par cas.
        cas = [
            ("décision `on`, composition à une pièce",
             "on", "SdB parents", "SdB parents", "Séjour"),
            ("décision `on`, composition à deux pièces",
             "on", "SdB parents + SdB enfants", "SdB enfants", "Séjour"),
            ("décision `on`, composition contenant le séjour",
             "on", "CO₂ séjour", "séjour", None),
            ("décision `off`", "off", "Aucun besoin actif", None, "Séjour"),
        ]
        for libelle, etat, composition, attendu, interdit in cas:
            rendu = _rendre(gabarit, etat, composition)
            if not rendu:
                fail(f"§11.2 — cause vide ({libelle})")
                continue
            if attendu and attendu not in rendu:
                fail(
                    f"§11.2 — cause ne restitue pas la composition "
                    f"autoritative ({libelle}) : {rendu!r}"
                )
            if interdit and interdit in rendu:
                fail(
                    f"§11.2 — cause mentionne « {interdit} » alors que la "
                    f"composition autoritative ne le contient pas "
                    f"({libelle}) : {rendu!r}"
                )

        # 4d — comportement défini quand la source manque.
        for libelle, etat, composition in [
            ("composition absente", "on", None),
            ("composition vide", "on", "  "),
            ("décision indisponible", "unavailable", None),
            ("décision inconnue", "unknown", "SdB parents"),
        ]:
            rendu = _rendre(gabarit, etat, composition)
            if not rendu:
                fail(f"§11.2 — cause vide, comportement non défini ({libelle})")
            elif "Séjour" in rendu or "SdB" in rendu:
                fail(
                    f"§11.2 — cause invente une pièce en l'absence de source "
                    f"autoritative ({libelle}) : {rendu!r}"
                )

    except Exception as exc:                              # noqa: BLE001
        fail(f"§11.2 — contrôle de l'intention impossible : {exc}")

if not [e for e in ERRORS if "§11.2" in e]:
    print("✔ Intention dérivée de la décision, sans recalcul (§11.2)")


# ==========================================================
# TEST 5 — Aucun verrou d'aération dans la voie de décision (§4.3, §1.2)
# ==========================================================
#
# Contrat vmc.md §4.3 : le verdict d'aération est NON DÉCISIONNEL. Il évalue
# l'opportunité d'ouvrir des fenêtres, à l'échelle d'un VOLUME et sur une
# échelle de temps LONGUE : il relève de O3, et le §1.2 interdit qu'un critère
# servant O3 conditionne une extraction locale.
#
# L6 avait établi que le critère de clôture 8 de C35 « ne se vérifie pas seul » :
# la liste des consommateurs légitimes du checker d'aération n'interdit que les
# fichiers NON listés, de sorte qu'y laisser une entrée périmée ne fait échouer
# aucun contrôle. Ce test ferme ce trou PAR L'AUTRE BOUT : il interdit la
# consommation dans la voie de décision VMC, quelle que soit l'allowlist.

VERDICT_AERATION = "aeration_preferable_etage"

VOIE_DECISION = [
    ROOT / "12_template_sensors" / "vmc" / "haute_vitesse_requise.yaml",
    ROOT / "12_template_sensors" / "vmc" / "besoins",
    ROOT / "12_template_sensors" / "vmc" / "intention.yaml",
    ROOT / "11_automations" / "vmc",
    ROOT / "10_scripts" / "vmc",
]


def _fichiers(cible: Path):
    if cible.is_dir():
        return sorted(p for p in cible.rglob("*.yaml") if p.is_file())
    return [cible] if cible.is_file() else []


controles = 0
for cible in VOIE_DECISION:
    for path in _fichiers(cible):
        controles += 1
        if VERDICT_AERATION in read(path):
            fail(
                "§4.3 — le verdict d'aération est consommé dans la voie de "
                f"décision VMC : {path.relative_to(ROOT)}. Un critère servant "
                "O3 ne peut pas conditionner une extraction locale (§1.2)"
            )

if not [e for e in ERRORS if "§4.3" in e]:
    print(f"✔ Voie de décision VMC sans verrou d'aération "
          f"({controles} fichiers, §4.3)")


# ==========================================================
# TEST 6 — Observation glissante exposée et bornée (§2.2 bis, §10.2)
# ==========================================================
#
# Contrat vmc.md §2.2 bis : l'observation glissante est admissible comme
# condition d'ENTRÉE uniquement, bornée, et ne participe ni au maintien ni à
# la libération. §10.2 exigences 11 à 19 : elle doit être exposable.
#
# C35 L7.4 — la voie est DEVENUE DÉCISIONNELLE. Le contrôle « la référence
# glissante n'entre pas dans `state` », posé par L7.3 et explicitement daté,
# est RETIRÉ : il a rempli son office, qui était d'empêcher une
# décisionnalisation prématurée tant que la libération se confondait avec la
# frontière d'entrée.
#
# Ce qui subsiste :
#   - l'exposition des exigences 11 à 19 EXISTE ;
#   - l'évolution demeure une condition d'ENTRÉE : elle ne doit apparaître ni
#     dans la libération, ni dans le maintien (§2.2 bis).

BESOINS = ROOT / "12_template_sensors" / "vmc" / "besoins"
REFERENCE_GLISSANTE = "vmc_minimum_glissant"

EXPOSITIONS = [
    "evolution_fenetre_nominale",        # 11
    "evolution_profondeur_disponible",   # 12
    "evolution_valeur_courante",         # 13
    "evolution_valeur_reference",        # 14
    "evolution_calculee",                # 15
    "evolution_frontiere",               # 16
    "evolution_calculable",              # 17
    "evolution_satisfaite",              # 18
    "evolution_cause_non_calculable",    # 19
]

besoins = sorted(BESOINS.glob("*.yaml")) if BESOINS.is_dir() else []

# Les exigences 11 à 19 sont propres à l'observation glissante, donc à la
# VOIE HUMIDITÉ. Le §5.2 pose que « les voies peuvent avoir des critères
# internes différents » : la voie CO₂ n'a pas de critère d'évolution, et le
# §10.2 conditionne ces exigences au cas « lorsqu'un critère d'évolution est
# retenu ». Les y soumettre serait exiger l'exposition d'un critère inexistant.
besoins_humidite = [p for p in besoins if p.name.startswith("humidite_")]

if not besoins:
    fail("§2.2 bis — aucun besoin local trouvé")
if not besoins_humidite:
    fail("§2.2 bis — aucun besoin de la voie humidité trouvé")

for path in besoins_humidite:
    try:
        blocs = yaml.safe_load(path.read_text(encoding="utf-8"))
        entite = blocs[0]["binary_sensor"][0]
    except Exception as exc:                              # noqa: BLE001
        fail(f"§2.2 bis — besoin illisible : {path.name} ({exc})")
        continue

    attributs = entite.get("attributes") or {}
    manquants = [e for e in EXPOSITIONS if e not in attributs]
    if manquants:
        fail(
            f"§10.2 — exigences 11 à 19 non exposées par {path.name} : "
            f"{manquants}"
        )

    # §2.2 bis — l'observation glissante est une condition d'ENTRÉE
    # uniquement : elle ne participe ni au maintien ni à la libération.
    attributs = entite.get("attributes") or {}
    for cle in ("condition_liberation", "condition_maintien"):
        if REFERENCE_GLISSANTE in str(attributs.get(cle, "")):
            fail(
                f"§2.2 bis — la référence glissante intervient dans "
                f"`{cle}` de {path.name} : elle est une condition d'ENTRÉE "
                "uniquement et ne participe ni au maintien ni à la libération"
            )

if not [e for e in ERRORS if "§2.2 bis" in e or "§10.2" in e]:
    print(f"✔ Observation glissante exposée, condition d'entrée seule "
          f"({len(besoins_humidite)} besoins humidité, §2.2 bis / §10.2)")


# ==========================================================
# TEST 7 — Machine hystérétique et frontière modulée (§7.4 bis, §10.4)
# ==========================================================
#
# Contrat vmc.md §7.4 bis : la frontière modulée doit être bornée à double
# sens, exposable, et son indisponibilité doit MAINTENIR le besoin actif.
# §10.4 : toute frontière exposée doit être celle que le système consomme.
#
# Engagement L7.0 §2 bis : `A`, `B` et `H` sont des constantes versionnées,
# DÉFINIES UNE SEULE FOIS et exposées PAR L'ENTITÉ QUI CALCULE.

FRONTIERES = ROOT / "12_template_sensors" / "vmc" / "frontieres"
MACHINES = sorted((ROOT / "11_automations" / "vmc").glob("machine_besoin_*.yaml"))

EXPOSITIONS_FRONTIERE = [
    "grandeur_modulante",     # 20
    "valeur_modulante",       # 21
    "borne_basse",            # 23
    "borne_haute",            # 23
    "calculable",             # 24
    "cause_non_calculable",   # 24
    "constante_a",
    "constante_b",
    "bande_morte_h",
    "plancher_evolution",
]

frontieres = sorted(FRONTIERES.glob("*.yaml")) if FRONTIERES.is_dir() else []

if not frontieres:
    fail("§7.4 bis — aucune frontière de libération trouvée")
if not MACHINES:
    fail("§6 — aucune machine hystérétique trouvée")

for path in frontieres:
    try:
        entite = yaml.safe_load(path.read_text(encoding="utf-8"))[0]["sensor"][0]
    except Exception as exc:                              # noqa: BLE001
        fail(f"§7.4 bis — frontière illisible : {path.name} ({exc})")
        continue
    attributs = entite.get("attributes") or {}
    manquants = [e for e in EXPOSITIONS_FRONTIERE if e not in attributs]
    if manquants:
        fail(
            f"§10.2 exigences 20 à 24 — non exposées par {path.name} : "
            f"{manquants}"
        )
    # La frontière ne doit lire AUCUNE mesure de pièce (§6.4 : seule la
    # mesure comparée est celle de la pièce ; la frontière est un point de
    # comparaison).
    if "humidite_relative_sdb" in read(path):
        fail(
            f"§6.4 — la frontière {path.name} lit une mesure de pièce : elle "
            "est un point de comparaison, pas une grandeur comparée"
        )

# Les constantes ne doivent être définies QUE dans les frontières.
CONSTANTES = ("constante_a", "constante_b", "bande_morte_h")
for cible in (ROOT / "12_template_sensors" / "vmc",
              ROOT / "11_automations" / "vmc"):
    for path in _fichiers(cible):
        if path.parent.name == "frontieres":
            continue
        contenu = read(path)
        for c in CONSTANTES:
            if f"{c}:" in contenu:
                fail(
                    f"Engagement L7.0 — la constante `{c}` est redéfinie hors "
                    f"de l'entité calculatrice : {path.relative_to(ROOT)}. "
                    "Une seule définition autoritative est admise"
                )

# §9.1 — l'état restauré doit être confronté aux mesures dès le démarrage.
# Sans déclencheur `homeassistant.start`, un état restauré incohérent avec la
# mesure subsisterait jusqu'à la publication suivante du capteur, alors que les
# cas 1 et 2 du §9.1 « priment inconditionnellement ».
for path in MACHINES:
    try:
        auto_m = yaml.safe_load(path.read_text(encoding="utf-8"))[0]
    except Exception as exc:                              # noqa: BLE001
        fail(f"§9.1 — machine illisible : {path.name} ({exc})")
        continue
    declencheurs = auto_m.get("trigger") or auto_m.get("triggers") or []
    if not any(t.get("platform") == "homeassistant"
               or t.get("trigger") == "homeassistant" for t in declencheurs):
        fail(
            f"§9.1 — {path.name} ne réévalue pas l'état restauré au "
            "démarrage : un état incohérent avec la mesure subsisterait "
            "jusqu'à la publication suivante, alors que les cas 1 et 2 "
            "priment inconditionnellement"
        )

# La machine ne doit jamais libérer sur une frontière non calculable.
for path in MACHINES:
    contenu = read(path)
    if "liberation:" not in contenu:
        fail(f"§6.4 — {path.name} n'expose aucune condition de libération")
        continue
    bloc = contenu.split("liberation:", 1)[1].split("\n\n", 1)[0]
    if "is not none" not in bloc:
        fail(
            f"§7.4 bis condition 4 — la libération de {path.name} ne vérifie "
            "pas que la frontière est calculable : `unknown` vaudrait "
            "libération"
        )
    if "float(" in bloc and "float(none)" not in bloc and "| float(none)" not in contenu:
        fail(
            f"§7.4 bis — repli numérique silencieux dans la libération de "
            f"{path.name}"
        )

# ==========================================================
# TEST 8 — Indisponibilité et reconstruction (§4.4, §9.1 cas 4, §10.2)
# ==========================================================
#
# §4.4 : un besoin actif est MAINTENU sur mesure inexploitable. §12.3 range
# parmi les non-conformités « la libération d'un besoin actif sur mesure
# inexploitable » et « un besoin maintenu faute de mesure présenté comme un
# besoin observé ».
#
# §9.1 cas 4 : lorsqu'aucun état valide n'a pu être restauré, le besoin est
# initialisé inactif, et la situation doit être EXPOSABLE (§10.2 exigence 10).

EXPOSITIONS_INDISPONIBILITE = [
    "maintenu_faute_de_mesure",      # §10.2 exigence 8, §4.4 cas 2
    "maintenu_faute_de_frontiere",   # §10.2 exigence 8, §7.4 bis
    "mesure_exploitable",
]

# §10.2 exigence 10 — situation de reconstruction (§9.1 cas 4) : NON SERVIE.
# Vérifié sur les 38 bases (`arsenal-runtime` 704a056) : un `input_boolean`
# sans état restaurable apparaît à `off`, jamais à `unknown`/`unavailable` —
# 0 occurrence sur 21 964 lignes d'état. Le cas 4 n'est donc pas détectable
# avec ce porteur, et aucun indicateur n'est exigé ici : un indicateur qui ne
# se déclencherait jamais serait une affirmation non fondée.
#
# Ce test GARDE l'absence : aucun indicateur de reconstruction ne doit être
# réintroduit sans une preuve de détectabilité.
INDICATEUR_NON_FONDE = "vmc_reconstruction_"

for path in besoins:
    try:
        entite = yaml.safe_load(path.read_text(encoding="utf-8"))[0]["binary_sensor"][0]
    except Exception:                                     # noqa: BLE001
        continue
    attributs = entite.get("attributes") or {}
    manquants = [e for e in EXPOSITIONS_INDISPONIBILITE if e not in attributs]
    if manquants:
        fail(
            f"§4.4 / §9.1 — situations d'indisponibilité non exposées par "
            f"{path.name} : {manquants}"
        )

# Aucun indicateur de reconstruction ne doit être écrit : il ne pourrait pas
# se déclencher, et afficherait donc en permanence une absence non établie.
for path in MACHINES:
    contenu = read(path)
    for ligne in contenu.splitlines():
        nu = ligne.strip()
        if nu.startswith("#"):
            continue
        if INDICATEUR_NON_FONDE in nu:
            fail(
                f"§10.2 exigence 10 — {path.name} écrit un indicateur de "
                "reconstruction alors que le cas 4 n'est pas détectable avec "
                "un porteur `input_boolean` (arsenal-runtime 704a056). Un "
                "indicateur qui ne se déclenche jamais est une affirmation "
                "non fondée, pas une exposition"
            )
            break
    if "mesure_exploitable" not in contenu:
        fail(
            f"§4.4 — {path.name} ne rend pas explicite l'exploitabilité de la "
            "mesure : le maintien serait subi plutôt que construit"
        )

# Aucun dispositif de sortie temporel ne doit libérer un besoin maintenu :
# le §8.3 interdit qu'une durée tienne lieu de condition métier.
for path in MACHINES:
    contenu = read(path)
    if "for:" in contenu or "delay:" in contenu:
        fail(
            f"§8.3 — {path.name} emploie une durée dans la machine de besoin : "
            "une durée ne peut pas tenir lieu de condition métier"
        )

if not [e for e in ERRORS if "§4.4" in e or "§9.1 cas 4" in e or "§8.3" in e]:
    print(f"✔ Indisponibilité exposée, sans dispositif temporel ni "
          f"indicateur non fondé ({len(besoins)} besoins, §4.4 / §8.3)")


# ==========================================================
# TEST 9 — La commande ne reconstruit aucune décision (§2.1, §8.2, §8.4)
# ==========================================================
#
# Contrat vmc.md : l'application de la décision est une couche d'EXÉCUTION.
# §8.4 pose que le reflet n'alimente pas la décision, et le §12.3 range parmi
# les non-conformités « une décision lisant l'état physique de l'actionneur ».
#
# La contrepartie doit être vraie dans l'autre sens : la couche d'exécution ne
# doit RIEN RECONSTRUIRE de la décision. Elle lit le verdict agrégé, et rien
# de ce qui a servi à le former.

COMMANDE = ROOT / "11_automations" / "vmc" / "gestion_auto.yaml"

# Grandeurs et paramètres qui ont servi à FORMER la décision. Les relire dans
# la couche de commande serait la reconstruire.
INGREDIENTS_DECISION = (
    "sensor.humidite_relative_",
    "sensor.co2_sejour",
    "sensor.vmc_minimum_glissant_",
    "sensor.vmc_frontiere_liberation_",
    "input_number.vmc_seuil_on",
    "input_number.vmc_evolution_",
    "input_number.vmc_fenetre_",
    "input_number.vmc_borne_",
    "input_number.vmc_co2_seuil",
    "input_boolean.vmc_etat_besoin_",
    "binary_sensor.vmc_besoin_",
    "aeration_preferable",
)

if not COMMANDE.is_file():
    fail(f"§8.2 — automatisation de commande introuvable : {COMMANDE}")
else:
    contenu_cmd = read(COMMANDE)
    for ingredient in INGREDIENTS_DECISION:
        if ingredient in contenu_cmd:
            fail(
                f"§8.2 — la couche de commande reconstruit la décision : "
                f"{COMMANDE.name} lit '{ingredient}', qui a servi à la former. "
                "Elle ne doit lire que le verdict agrégé"
            )
    # C36 §16.2 — la commande lit la DÉCISION EXÉCUTOIRE (titularité résolue),
    # et non plus le verdict agrégé directement.
    if EXECUTOIRE not in contenu_cmd:
        fail(
            f"§16.2 — {COMMANDE.name} ne lit pas la décision exécutoire "
            f"{EXECUTOIRE} : la commande ne serait rattachée à aucune décision"
        )
    # La décision exécutoire doit DÉRIVER du verdict agrégé : la chaîne
    # commande → exécutoire → verdict reste ainsi tracée (§16.2).
    if EXECUTOIRE_FILE.is_file():
        contenu_exec = read(EXECUTOIRE_FILE)
        if DECISION not in contenu_exec:
            fail(
                f"§16.2 — {EXECUTOIRE_FILE.name} (décision exécutoire) ne dérive "
                f"pas du verdict agrégé {DECISION} : la chaîne "
                "commande → exécutoire → verdict serait rompue"
            )
    else:
        fail(f"§16.2 — décision exécutoire introuvable : {EXECUTOIRE_FILE}")
    # §8.4 — le reflet ne doit pas remonter dans la commande.
    if "input_boolean.vmc_haute_vitesse" in contenu_cmd:
        fail(
            f"§8.4 — {COMMANDE.name} lit le reflet d'exécution : le sens est "
            "unique, le reflet n'alimente ni la décision ni la commande"
        )

    # §8.3 — durée minimale illisible : descente suspendue. Une `condition`
    # fausse n'arrête que la branche de `choose` qui la porte, et la descente
    # placée après partirait sans délai. Seul un `stop` arrête la séquence.
    garde_duree = re.search(
        r"- if:\s*- condition: template\s*"
        r'value_template: "\{\{ not duree_min_lisible \}\}"\s*'
        r"then:\s*- stop:",
        contenu_cmd,
    )
    if not garde_duree or not (
        garde_duree.start()
        < contenu_cmd.find("- delay:")
        < contenu_cmd.find("script.vmc_basse_vitesse")
    ):
        fail(
            f"§8.3 — {COMMANDE.name} : une durée minimale illisible doit arrêter "
            "la séquence par un `stop`, avant le délai et la descente"
        )

    # §8.3, §16.5 — deux cas ne produisent AUCUNE transition de la décision, et
    # laisseraient la VMC en haute vitesse sans limite : la prise manuelle quand
    # la décision vaut déjà `off`, et le retour d'une durée illisible.
    commande = yaml.safe_load(contenu_cmd)[0]
    declencheurs = {d.get("id"): d for d in commande["trigger"]}
    conditions = " ".join(str(c.get("value_template", ""))
                          for c in commande["condition"])
    prise = declencheurs.get("prise_manuelle", {})
    if (prise.get("platform"), prise.get("entity_id"), prise.get("attribute"),
            prise.get("to")) != ("state", EXECUTOIRE, "titulaire", "manuel"):
        fail(
            f"§16.5 — {COMMANDE.name} : une prise manuelle doit rendre la "
            "descente immédiate même si la décision valait déjà `off` "
            "(déclencheur `prise_manuelle` sur l'attribut `titulaire`)"
        )
    if not re.search(
        r"trigger\.id != 'prise_manuelle'\s*or \(trigger\.from_state\.state == 'off' "
        r"and trigger\.to_state\.state == 'off'\)", conditions,
    ):
        fail(
            f"§16.5 — {COMMANDE.name} : `prise_manuelle` doit s'effacer quand "
            "l'état change aussi ; `decision` part déjà, et un second passage "
            "couperait le script de vitesse entre ses deux relais"
        )
    retour = declencheurs.get("duree_revenue", {})
    if retour.get("platform") != "template" or not re.search(
        r"states\('input_number\.vmc_duree_min_haute'\) \| float\(0\) > 0",
        retour.get("value_template", ""),
    ):
        fail(
            f"§8.3 — {COMMANDE.name} : une descente suspendue doit reprendre "
            "quand la durée redevient lisible (déclencheur `duree_revenue`)"
        )
    if not re.search(
        r"trigger\.id in \['decision', 'duree_revenue'[^\]]*\] \}\}\"\s*"
        r"then:\s*- delay:\s*seconds: >\s*\{\{ \[0, duree_min_minutes \* 60\s*"
        r"- \(now\(\) - states\." + re.escape(EXECUTOIRE)
        + r"\.last_changed\)\.total_seconds\(\)\]\s*\| max",
        contenu_cmd,
    ):
        fail(
            f"§8.3 — {COMMANDE.name} : le délai doit être le temps restant "
            "depuis la décision, sur une transition comme au retour de la durée"
        )

if not [e for e in ERRORS
        if "§8.2" in e or "§8.3" in e or "§8.4" in e or "§16.2" in e
        or "§16.5" in e]:
    print("✔ Commande rattachée à la décision exécutoire (dérivée du verdict "
          "agrégé), sans reconstruction (§16.2, §8.2, §8.4)")


# ==========================================================
# TEST 9 bis — Retour des relais, VMC à l'arrêt (§8.4, §13.10)
# ==========================================================
#
# Une décision prise pendant l'indisponibilité des relais n'a pas pu être
# appliquée, et aucune transition ne la rappelle : leur retour doit suffire.
# Deux relais ouverts rendent la conformité INDÉTERMINÉE : sans motif propre,
# l'alerte de non-conformité reste muette alors que la VMC est arrêtée.
#
# Les gabarits du dépôt sont évalués sur des situations nommées, puis les mêmes
# règles sont rejouées sur des variantes fautives, qu'elles doivent refuser.

ALERTE = ROOT / "11_automations" / "vmc" / "alerte_nc_decision.yaml"
COHERENCE = "binary_sensor.vmc_coherence_physique"
CONFORMITE = "binary_sensor.vmc_conformite_decision"


def _situation(l1, l2, coherence, conformite, cause="none"):
    return {"switch.vmc_l1": l1, "switch.vmc_l2": l2, COHERENCE: coherence,
            CONFORMITE: conformite, "cause_indetermination": cause}


SITUATIONS = {
    "arret": _situation("off", "off", "off", "off", "XOR relais invalide"),
    "deux relais fermés": _situation("on", "on", "off", "off", "XOR relais invalide"),
    "bascule normale": _situation("off", "off", "on", "on", "XOR relais invalide"),
    "conforme": _situation("off", "on", "on", "on"),
    "ecart": _situation("off", "on", "on", "off"),
    "un relais illisible": _situation(
        "unavailable", "off", "unavailable", "unavailable", None),
}


def _vrai(gabarit, declencheur="", situation="conforme"):
    monde = SITUATIONS[situation]
    return Environment().from_string(str(gabarit)).render(
        trigger={"id": declencheur},
        is_state=lambda e, v: monde.get(e) == v,
        states=lambda e: monde.get(e, "unknown"),
        state_attr=lambda e, a: monde.get(a) if e == CONFORMITE else None,
    ).strip() == "True"


def _etapes(noeud):
    """Tous les dictionnaires d'une séquence, à toute profondeur."""
    if isinstance(noeud, dict):
        yield noeud
    for enfant in (noeud.values() if isinstance(noeud, dict)
                   else noeud if isinstance(noeud, list) else ()):
        yield from _etapes(enfant)


def _ecarts_retour(contenu):
    """§8.4 — réapplication au retour des relais, durée minimale respectée."""
    commande = yaml.safe_load(contenu)[0]
    ecarts = []
    if {"platform": "state", "id": "retour_relais", "entity_id": COHERENCE,
            "from": ["unavailable", "unknown"], "to": "on",
            "for": {"seconds": 5}} not in commande["trigger"]:
        ecarts.append(
            "le retour des relais (cohérence physique `unavailable` ou `unknown` "
            "→ `on`, stable 5 s) doit réappliquer la décision courante")
    if not all(_vrai(c["value_template"], "retour_relais")
               for c in commande["condition"] if c.get("condition") == "template"):
        ecarts.append("une condition écarte le retour des relais")
    gardes = [e["if"][0]["value_template"] for e in _etapes(commande["action"])
              if "if" in e and "delay" in e["then"][0]]
    for declencheur, attendu in (("decision", True), ("duree_revenue", True),
                                 ("retour_relais", True), ("recuperation", False),
                                 ("demarrage", False)):
        if [_vrai(g, declencheur) for g in gardes] != [attendu]:
            ecarts.append(
                f"descente sur `{declencheur}` : la durée minimale "
                + ("doit être respectée" if attendu else "ne s'applique pas"))
    return ecarts


def _ecarts_alerte(contenu):
    """§13.10 — deux relais ouverts depuis 3 min : signalés, sans autre effet."""
    alerte = yaml.safe_load(contenu)[0]
    if alerte.get("condition") or any("enabled" in e for e in _etapes(alerte)):
        return ["une condition générale ou un `enabled` peut rendre l'alerte muette"]
    gabarits, demarrage = {}, None
    for rang, d in enumerate(alerte["trigger"]):
        nom = d.get("id", str(rang))
        if d["platform"] == "template":
            vraies = {s for s in SITUATIONS if _vrai(d["value_template"], situation=s)}
            gabarits[nom] = (vraies, d.get("for"))
        elif (d.get("entity_id"), d.get("to")) == ("input_boolean.systeme_stable", "on"):
            demarrage = nom
    noms = {
        "arret": ({"arret"}, "00:03:00"),
        "fin de l'arrêt": (set(SITUATIONS) - {"arret"}, None),
        "ecart": ({"ecart"}, "00:03:00"),
        "fin de l'écart": (set(SITUATIONS) - {"ecart"}, None),
    }
    ids = {motif: next((n for n, g in gabarits.items() if g == attendu), None)
           for motif, attendu in noms.items()}
    ids["demarrage"] = demarrage
    ecarts = [f"déclencheur « {motif} » absent ou inexact"
              for motif, nom in ids.items() if nom is None]
    if ecarts:
        return ecarts

    def _suite(motif, situation):
        for branche in alerte["action"][0]["choose"]:
            if all(_vrai(c["value_template"], ids[motif], situation)
                   for c in branche["conditions"]):
                etape = branche["sequence"][0]
                message = etape["data"].get("message", "")
                return ("arret" if "arrêtée" in message
                        else "ecart" if "ne suit pas" in message else "retrait")
        return None

    for motif, situation, attendu in (
        ("arret", "arret", "arret"),
        ("demarrage", "arret", "arret"),
        ("fin de l'écart", "arret", "retrait"),
        ("fin de l'arrêt", "ecart", "retrait"),
        ("fin de l'arrêt", "conforme", "retrait"),
        ("fin de l'arrêt", "un relais illisible", "retrait"),
        ("ecart", "ecart", "ecart"),
        ("demarrage", "ecart", "ecart"),
        ("demarrage", "conforme", "retrait"),
        ("fin de l'écart", "conforme", "retrait"),
    ):
        obtenu = _suite(motif, situation)
        if obtenu != attendu:
            ecarts.append(f"déclencheur « {motif} », situation « {situation} » : "
                          f"{attendu} attendu, {obtenu} obtenu")
    services = {e.get("service") or e.get("action") for e in _etapes(alerte["action"])
                if "data" in e}
    if services != {"persistent_notification.create", "persistent_notification.dismiss"}:
        ecarts.append(f"notification persistante seulement, trouvé {sorted(services)}")
    if len({e["notification_id"] for e in _etapes(alerte["action"])
            if "notification_id" in e}) != 1:
        ecarts.append("les deux motifs s'excluent : une seule notification attendue")
    return ecarts


_OUVERTS = ("""is_state('switch.vmc_l1', 'off')
           and is_state('switch.vmc_l2', 'off') }}""")

REGLES_RELAIS = (
    ("§8.4", COMMANDE, _ecarts_retour, (
        ("retour des relais ignoré", "      id: retour_relais", "      id: autre"),
        ("retour depuis `unknown` ignoré", '        - "unknown"\n', ""),
        ("retour non stabilisé", "seconds: 5\n\n    # Dém", "seconds: 0\n\n    # Dém"),
        ("descente sans délai au retour", ", 'retour_relais']", "]"),
        ("délai sur récupération", "'retour_relais']", "'retour_relais', 'recuperation']"),
    )),
    ("§13.10", ALERTE, _ecarts_alerte, (
        ("arrêt non surveillé", "      id: arret\n      value_template: >",
         "      id: arret\n      value_template: >\n        {{ false }}"),
        ("un seul relais ouvert suffit", _OUVERTS, _OUVERTS.replace("and", "or")),
        ("bascule normale prise pour un arrêt",
         "{{ is_state('binary_sensor.vmc_coherence_physique', 'off')\n           and ", "{{ "),
        ("délai changé", '      for: "00:03:00"\n\n    # Fin de', '      for: "00:30:00"\n\n    # Fin de'),
        ("arrêt muet au démarrage", "['arret', 'demarrage']", "['arret']"),
        ("attente de 3 min perdue", "trigger.id in ['arret', 'demarrage']", "true"),
        ("écart signalé sans attendre", "trigger.id == 'fin_arret'", "false"),
        ("alerte jamais retirée", "      id: fin_arret\n      value_template: >",
         "      id: fin_arret\n      value_template: >\n        {{ false }}"),
        ("déclencheur désactivé", "      id: arret\n", "      id: arret\n      enabled: false\n"),
        ("seconde notification", '"vmc_non_conformite_decision"', '"vmc_arret"'),
        ("alerte mobile", "persistent_notification.create", "script.notification_envoyer"),
    )),
)

for clause, fichier, regle, fautes in REGLES_RELAIS:
    if not fichier.is_file():
        fail(f"{clause} — fichier introuvable : {fichier}")
        continue
    brut = fichier.read_text(encoding="utf-8")
    ecarts = regle(brut)
    for ecart in ecarts:
        fail(f"{clause} — {fichier.name} : {ecart}")
    if ecarts:
        continue
    for libelle, avant, apres in fautes:
        if avant not in brut:
            fail(f"{clause} — variante fautive à adapter au fichier : {libelle}")
        elif not regle(brut.replace(avant, apres, 1)):
            fail(f"{clause} — contrôle inopérant, variante fautive acceptée : {libelle}")
    print(f"✔ {fichier.name} : règle {clause} respectée, "
          f"{len(fautes)} variantes fautives refusées")


if not [e for e in ERRORS if "§7.4 bis" in e or "Engagement L7.0" in e
        or "§6.4" in e or "§6 —" in e or "§9.1 —" in e]:
    print(f"✔ Frontière modulée exposée, constantes uniques, libération "
          f"gardée, état réévalué au démarrage "
          f"({len(frontieres)} frontières, {len(MACHINES)} machines)")


# ==========================================================
# TEST 10 — Conformité UI des dashboards VMC
# ==========================================================
#
# Doctrine : `00_documentation_arsenal/ui/pattern_dashboard.md` et
# `pattern_dashboard_reglages.md`.
#
# Deux gardes, nées de défauts constatés au déploiement de C35 :
#
#   a) DIAGNOSTIC — aucune carte HA native directe. Le texte de
#      `pattern_dashboard.md` liste `entities` comme autorisé, mais la
#      PRATIQUE du dépôt est plus stricte : sur 13 dashboards de diagnostic,
#      seul VMC en employait — 3 cartes ajoutées par C35 L7.7, sans que la
#      doctrine UI ait été lue. L'écart texte / pratique est consigné à part
#      et relève d'un arbitrage ; en attendant, la pratique fait foi.
#
#   b) RÉGLAGES — aucune grille de plus de 2 colonnes. Aucun autre dashboard
#      de réglage du dépôt ne dépasse 2 colonnes ; à 3, une tuile à contrôle
#      `numeric-input` tombe sous ~160 px en colonne masonry et tronque.
#
# Le `markdown` demeure autorisé, mais EXTERNALISÉ dans un include : c'est la
# forme canonique de la carte « effet réel » (§🔎 du pattern réglages).

DASH_VMC = ROOT / "18_lovelace" / "dashboards" / "vmc"
CARTES_NATIVES_INTERDITES = ("type: entities", "type: markdown")
COLONNES_MAX_REGLAGES = 2

diag = DASH_VMC / "diagnostic.yaml"
regl = DASH_VMC / "reglages.yaml"

if not diag.is_file():
    fail("§UI — dashboard de diagnostic VMC introuvable")
else:
    contenu = read(diag)
    for interdite in CARTES_NATIVES_INTERDITES:
        if interdite in contenu:
            fail(
                f"§UI — carte HA native `{interdite.split(': ')[1]}` dans "
                f"{diag.name} : la pratique Arsenal impose `custom:button-card` "
                "sur socles et templates existants ; un `markdown` n'est "
                "toléré qu'externalisé dans un include"
            )

if not regl.is_file():
    fail("§UI — dashboard de réglages VMC introuvable")
else:
    for ligne in read(regl).splitlines():
        nu = ligne.strip()
        if nu.startswith("#") or not nu.startswith("columns:"):
            continue
        try:
            n = int(nu.split(":", 1)[1].strip())
        except ValueError:
            continue
        if n > COLONNES_MAX_REGLAGES:
            fail(
                f"§UI — grille à {n} colonnes dans {regl.name} : au-delà de "
                f"{COLONNES_MAX_REGLAGES}, une tuile à contrôle numérique "
                "tombe sous ~160 px en colonne masonry et tronque ses "
                "libellés"
            )

# ----------------------------------------------------------------------
# §UI (c) — toute carte porte un fond de la palette officielle.
# ----------------------------------------------------------------------
# `ui/couleurs/02_palette.md` définit SEPT couleurs : vert, rouge, orange,
# jaune, bleu, gris neutre, gris indisponibilité. **Le blanc n'en fait pas
# partie.**
#
# Un socle Arsenal définit une FORME (hauteur, typographie), pas une couleur.
# L'appeler directement depuis un dashboard produit une carte au fond de
# thème — blanche en clair — c'est-à-dire HORS DOCTRINE : une carte sans fond
# n'est pas « neutre », le gris neutre étant `rgba(158,158,158,0.2)` et le
# gris indisponibilité `rgba(158,158,158,0.1)`.
#
# La convention du dépôt place la couleur dans un TEMPLATE DE DOMAINE
# spécialisant le socle — 15 templates procèdent ainsi. Ce contrôle vérifie
# que chaque template appelé par un dashboard VMC résout, par héritage, vers
# un `background-color`.

TEMPLATES_DIR = ROOT / "19_button_card_templates"
_HERITE = re.compile(r"template:\s*-?\s*([a-z_0-9]+)")


def _corps_template(nom: str):
    for path in TEMPLATES_DIR.rglob("*.yaml"):
        contenu = read(path)
        m = re.search(rf"^{re.escape(nom)}:", contenu, re.M)
        if m:
            return contenu[m.start():]
    return None


def _porte_un_fond(nom: str, vus: set | None = None) -> bool:
    vus = vus or set()
    if nom in vus:
        return False
    vus.add(nom)
    corps = _corps_template(nom)
    if corps is None:
        return False
    if "background-color" in corps:
        return True
    parent = _HERITE.search(corps)
    return _porte_un_fond(parent.group(1), vus) if parent else False


for dash in sorted(DASH_VMC.glob("*.yaml")):
    for nom in sorted(set(re.findall(r"template: ([a-z_0-9]+)", read(dash)))):
        if nom.startswith("bouton_") or "header" in nom:
            continue                      # badges et en-têtes : pas de fond
        if not _porte_un_fond(nom):
            fail(
                f"§UI — `{nom}` appelé par {dash.name} ne porte aucun "
                "`background-color` : la carte tombe sur le fond de thème, "
                "or le blanc ne figure pas dans la palette officielle. "
                "Spécialiser le socle dans un template de domaine"
            )

if not [e for e in ERRORS if "§UI" in e]:
    print("✔ Dashboards VMC — aucune carte native directe, grilles ≤ 2 "
          "colonnes, tout fond issu de la palette (doctrine `ui/`)")


# ==========================================================
# RESULTAT
# ==========================================================

if ERRORS:

    print("\n❌ CONTRAT VMC NON CONFORME\n")

    for error in ERRORS:
        print(f"- {error}")

    sys.exit(1)

print("\n✅ CONTRAT VMC CONFORME")