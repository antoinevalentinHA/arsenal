#!/usr/bin/env python3
"""
Arsenal — Validation contractuelle : UPS / Arrêt Home Assistant
Contrat (source normative) : 00_documentation_arsenal/contrats/ups_arret_ha.md
Script  : scripts/arsenal_contracts/check_ups_arret_ha_contracts.py
"""

import re
import sys
from pathlib import Path

import yaml
from jinja2 import Environment

# ---------------------------------------------------------------------------
# Racine du repo Arsenal
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# Fichiers canoniques du domaine
# ---------------------------------------------------------------------------
F_AUTOMATION     = REPO_ROOT / "11_automations/system/ha_shutdown_ups.yaml"
F_TEMPLATE_UPS   = REPO_ROOT / "12_template_sensors/system/ups.yaml"

# Dossiers à scanner pour les interdictions d'écriture hors périmètre
DIR_SCRIPTS      = REPO_ROOT / "10_scripts"
DIR_AUTOMATIONS  = REPO_ROOT / "11_automations"

# Seuil normatif AHC (§3.2)
AHC_SEUIL = 600

# Délai CD normatif (§3.1, I-2)
CD_DELAI = "00:01:00"

ERRORS: list[str] = []


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def read(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def yaml_files(directory: Path) -> list[Path]:
    if not directory.is_dir():
        return []
    return [p for p in directory.rglob("*.yaml") if p.is_file()]


# ---------------------------------------------------------------------------
# T1 — Déclaration des binary_sensors critères UPS
#
# Invariant structurel : les deux critères binaires doivent être déclarés
# dans le fichier template sensors UPS via unique_id: (pattern template sensor).
# ---------------------------------------------------------------------------

REQUIRED_BINARY_SENSORS = [
    "critere_ups_sur_batterie",
    "critere_ups_batterie_faible",
    # Agrégat souverain — encapsule la règle CD AND (AHC OR SBF)
    # Runtime v1.1 : la décision est déléguée à ce sensor, pas répartie dans l'automation
    "ups_arret_ha_recommande",
]

def test_binary_sensors_declared() -> None:
    content = read(F_TEMPLATE_UPS)
    if not content:
        ERRORS.append(
            f"T1 — Fichier template UPS manquant : {F_TEMPLATE_UPS.relative_to(REPO_ROOT)}"
        )
        return
    all_ok = True
    for uid in REQUIRED_BINARY_SENSORS:
        pattern = rf"unique_id\s*:\s*{re.escape(uid)}\b"
        if not re.search(pattern, content):
            ERRORS.append(
                f"T1 — binary_sensor '{uid}' non déclaré (unique_id absent) dans "
                f"{F_TEMPLATE_UPS.relative_to(REPO_ROOT)}"
            )
            all_ok = False
    if all_ok:
        print("✔ T1 — binary_sensors critères UPS déclarés (unique_id)")


# ---------------------------------------------------------------------------
# T2 — Présence du fichier canonique d'arrêt HA
#
# Invariant structurel : l'automation d'arrêt doit exister à son chemin
# canonique. Son absence est une régression contractuelle immédiate.
# ---------------------------------------------------------------------------

def test_automation_file_present() -> None:
    if not F_AUTOMATION.is_file():
        ERRORS.append(
            f"T2 — Fichier canonique d'arrêt HA manquant : "
            f"{F_AUTOMATION.relative_to(REPO_ROOT)}"
        )
    else:
        print("✔ T2 — Fichier canonique d'arrêt HA présent")


# ---------------------------------------------------------------------------
# T3 — Délai CD de 60 s présent dans l'automation (I-2)
#
# Invariant (§3.1, I-2) : le critère temporel CD appartient exclusivement
# à l'automation via for: "00:01:00". Toute substitution par un timer
# externe ou un template sensor est une déviation contractuelle.
# Scope : fichier canonique uniquement.
# ---------------------------------------------------------------------------

def test_cd_delay_present() -> None:
    content = read(F_AUTOMATION)
    if not content:
        ERRORS.append(
            f"T3 — Fichier inaccessible : {F_AUTOMATION.relative_to(REPO_ROOT)}"
        )
        return
    # Le délai doit apparaître sous la forme for: "00:01:00"
    found = bool(re.search(
        rf'for\s*:\s*["\']?{re.escape(CD_DELAI)}["\']?',
        content
    ))
    if not found:
        ERRORS.append(
            f"T3 — Délai CD '{CD_DELAI}' absent de "
            f"{F_AUTOMATION.relative_to(REPO_ROOT)} "
            f"(I-2 : critère temporel obligatoire dans l'automation via for:)"
        )
    else:
        print(f"✔ T3 — Délai CD for: \"{CD_DELAI}\" présent dans l'automation")


# ---------------------------------------------------------------------------
# T4 — Seuil AHC = 600 s présent dans le template sensor UPS (§3.2)
#
# Invariant (§3.2) : le seuil d'autonomie critique HA est de 600 s.
# Runtime v1.1 : la logique AHC est encapsulée dans ups_arret_ha_recommande
# (12_template_sensors/system/ups.yaml), pas dans l'automation.
# Le seuil doit être encodé dans le fichier template sensors UPS.
# Méthode : présence de la valeur 600 dans le fichier template.
# Scope : F_TEMPLATE_UPS uniquement.
# ---------------------------------------------------------------------------

def test_ahc_seuil_present() -> None:
    content = read(F_TEMPLATE_UPS)
    if not content:
        ERRORS.append(
            f"T4 — Fichier inaccessible : {F_TEMPLATE_UPS.relative_to(REPO_ROOT)}"
        )
        return
    if str(AHC_SEUIL) not in content:
        ERRORS.append(
            f"T4 — Seuil AHC ({AHC_SEUIL} s) absent de "
            f"{F_TEMPLATE_UPS.relative_to(REPO_ROOT)} (§3.2)"
        )
    else:
        print(f"✔ T4 — Seuil AHC {AHC_SEUIL} s présent dans le template sensor UPS")


# ---------------------------------------------------------------------------
# T5 — Triggers de l'automation : CD + agrégat souverain (I-1)
#
# Invariant (I-1) : aucun arrêt immédiat au passage sur batterie.
# Runtime v1.1 : deux triggers coexistent —
#   - critere_ups_sur_batterie avec for: "00:01:00" (CD)
#   - ups_arret_ha_recommande (agrégat souverain AHC/SBF)
# La condition redondante sur critere_ups_sur_batterie + for: dans la
# section condition: garantit que CD est toujours requis.
# Scope : fichier canonique uniquement.
# ---------------------------------------------------------------------------

def test_cd_trigger_is_binary_sensor() -> None:
    content = read(F_AUTOMATION)
    if not content:
        ERRORS.append(
            f"T5 — Fichier inaccessible : {F_AUTOMATION.relative_to(REPO_ROOT)}"
        )
        return

    has_cd_entity  = "critere_ups_sur_batterie" in content
    has_for_delay  = bool(re.search(
        rf'for\s*:\s*["\']?{re.escape(CD_DELAI)}["\']?', content
    ))
    has_recommande = "ups_arret_ha_recommande" in content

    if not has_cd_entity:
        ERRORS.append(
            f"T5 — binary_sensor.critere_ups_sur_batterie absent de "
            f"{F_AUTOMATION.relative_to(REPO_ROOT)}"
        )
    elif not has_for_delay:
        ERRORS.append(
            f"T5 — critere_ups_sur_batterie présent mais délai for: absent — "
            f"arrêt immédiat possible (violation I-1)"
        )
    elif not has_recommande:
        ERRORS.append(
            f"T5 — binary_sensor.ups_arret_ha_recommande absent de "
            f"{F_AUTOMATION.relative_to(REPO_ROOT)} "
            f"(agrégat souverain AHC/SBF non consommé)"
        )
    else:
        print(
            "✔ T5 — Triggers CD (with for:) + agrégat ups_arret_ha_recommande "
            "présents (pas d'arrêt immédiat)"
        )


# ---------------------------------------------------------------------------
# T6 — hassio.host_shutdown confiné au fichier canonique
#
# Invariant (§2.2) : hassio.host_shutdown est l'unique action autorisée,
# et elle ne doit être appelée que depuis l'automation canonique.
# Toute occurrence dans un autre fichier de 11_automations/ ou 10_scripts/
# est une violation contractuelle.
# Exclusion explicite : le fichier canonique lui-même.
# ---------------------------------------------------------------------------

def test_shutdown_confined_to_canonical() -> None:
    violations = []
    canonical_rel = F_AUTOMATION.relative_to(REPO_ROOT)

    for directory in [DIR_AUTOMATIONS, DIR_SCRIPTS]:
        for path in yaml_files(directory):
            # Exclure le fichier canonique
            if path == F_AUTOMATION:
                continue
            content = read(path)
            # Cherche un appel réel : service: hassio.host_shutdown
            # Exclut les mentions en commentaire (ligne commençant par #)
            for line in content.splitlines():
                stripped = line.strip()
                if stripped.startswith("#"):
                    continue
                if "hassio.host_shutdown" in stripped:
                    violations.append(
                        f"{path.relative_to(REPO_ROOT)} : "
                        f"hassio.host_shutdown hors fichier canonique "
                        f"({canonical_rel})"
                    )
                    break  # une violation par fichier suffit

    if violations:
        for v in violations:
            ERRORS.append(f"T6 — Confinement violé : {v}")
    else:
        print(
            "✔ T6 — hassio.host_shutdown confiné au fichier canonique "
            f"({F_AUTOMATION.relative_to(REPO_ROOT)})"
        )


# ---------------------------------------------------------------------------
# T7 — Absence de hassio.host_shutdown dans les sensors / helpers
#
# Invariant complémentaire : les dossiers de déclaration d'entités
# (12_template_sensors/, 05_input_booleans/, etc.) ne doivent jamais
# contenir d'appel à hassio.host_shutdown — ce serait une architecture
# inversée (sensor qui agit).
# Scope : 12_template_sensors/ uniquement (le plus à risque).
# ---------------------------------------------------------------------------

DIR_TEMPLATE_SENSORS = REPO_ROOT / "12_template_sensors"

def test_shutdown_absent_from_sensors() -> None:
    violations = []
    for path in yaml_files(DIR_TEMPLATE_SENSORS):
        content = read(path)
        for line in content.splitlines():
            if line.strip().startswith("#"):
                continue
            if "hassio.host_shutdown" in line:
                violations.append(path.relative_to(REPO_ROOT))
                break
    if violations:
        for v in violations:
            ERRORS.append(
                f"T7 — hassio.host_shutdown dans un template sensor : {v}"
            )
    else:
        print("✔ T7 — hassio.host_shutdown absent des template sensors")


# ---------------------------------------------------------------------------
# T8 — Structure de l'automation : gardes et action (§2.2, §4, I-1, I-2)
#
# T3 et T5 cherchent des chaînes n'importe où dans le fichier : elles restent
# vraies si la section `condition:` disparaît, puisque le trigger les porte
# aussi. Or c'est la condition qui rend CD obligatoire quand l'arrêt est
# déclenché par l'agrégat. Vérification sur le YAML analysé.
# ---------------------------------------------------------------------------

def _liste(valeur) -> list:
    return valeur if isinstance(valeur, list) else [valeur] if valeur else []


def test_structure_automation() -> None:
    try:
        docs = _liste(yaml.safe_load(read(F_AUTOMATION)))
    except yaml.YAMLError as exc:
        ERRORS.append(f"T8 — YAML illisible : {exc}")
        return
    if len(docs) != 1 or not isinstance(docs[0], dict):
        ERRORS.append("T8 — Une seule automation attendue dans le fichier canonique")
        return
    auto = docs[0]
    conditions = _liste(auto.get("condition", auto.get("conditions")))
    actions = _liste(auto.get("action", auto.get("actions")))
    avant = len(ERRORS)

    def exige(entity_id: str, duree: str | None) -> bool:
        return any(
            isinstance(c, dict)
            and c.get("condition") == "state"
            and c.get("entity_id") == entity_id
            and str(c.get("state")) == "on"
            and c.get("enabled", True) is True
            and (duree is None or c.get("for") == duree)
            for c in conditions
        )

    if not exige("binary_sensor.critere_ups_sur_batterie", CD_DELAI):
        ERRORS.append(
            f"T8 — Condition CD absente : critere_ups_sur_batterie == on depuis "
            f"{CD_DELAI} (I-1, I-2)"
        )
    if not exige("binary_sensor.ups_arret_ha_recommande", None):
        ERRORS.append("T8 — Condition ups_arret_ha_recommande == on absente (§4)")
    services = [
        a.get("service", a.get("action")) for a in actions if isinstance(a, dict)
    ]
    if services != ["hassio.host_shutdown"]:
        ERRORS.append(
            f"T8 — Action attendue : hassio.host_shutdown seule (§2.2) ; trouvé : {services}"
        )
    if len(ERRORS) == avant:
        print("✔ T8 — Conditions CD + recommandation, action unique host_shutdown")


# ---------------------------------------------------------------------------
# T9 — Comportement des critères : table de décision §4 et fail-safe I-3
#
# Les gabarits réels sont évalués, et non cherchés comme texte : un
# opérateur inversé ou un `true` par défaut est détecté.
# ---------------------------------------------------------------------------

_ETAT, _AUT, _SEUIL = (
    "sensor.ups_code_d_etat",
    "sensor.ups_autonomie_de_la_batterie",
    "sensor.ups_autonomie_de_la_batterie_faible",
)


def _evaluer(etats: dict) -> dict:
    """Rend les critères (dans l'ordre du fichier) puis renvoie {unique_id: bool}."""
    etats = dict(etats)
    env = Environment()
    env.globals["states"] = lambda e: etats.get(e, "unknown")
    env.globals["is_state"] = lambda e, v: etats.get(e, "unknown") == v
    resultat = {}
    for bloc in _liste(yaml.safe_load(read(F_TEMPLATE_UPS))):
        for capteur in _liste(bloc.get("binary_sensor")):
            uid = capteur["unique_id"]
            rendu = env.from_string(str(capteur["state"])).render().strip().lower()
            resultat[uid] = rendu == "true"
            etats[f"binary_sensor.{uid}"] = "on" if resultat[uid] else "off"
    return resultat


def test_comportement_criteres() -> None:
    cas = [
        # (code d'état, autonomie, seuil bas, sur_batterie, recommandé)
        ("OL", "3000", "120", False, False),
        ("OB DISCHRG", "3000", "120", True, False),
        ("OB DISCHRG", "600", "120", True, False),   # AHC strict : < 600
        ("OB DISCHRG", "599", "120", True, True),    # AHC
        ("OB DISCHRG", "700", "700", True, True),    # SBF seul
        ("unavailable", "unavailable", "unavailable", False, False),  # I-3
        ("unknown", "unknown", "120", False, False),                  # I-3
    ]
    avant = len(ERRORS)
    for code, autonomie, seuil, sur_batterie, recommande in cas:
        try:
            r = _evaluer({_ETAT: code, _AUT: autonomie, _SEUIL: seuil})
        except Exception as exc:  # gabarit illisible : jamais « conforme »
            ERRORS.append(f"T9 — Gabarit UPS non évaluable : {exc}")
            return
        attendu = {"critere_ups_sur_batterie": sur_batterie,
                   "ups_arret_ha_recommande": recommande}
        for uid, valeur in attendu.items():
            if r.get(uid) is not valeur:
                ERRORS.append(
                    f"T9 — {uid} = {r.get(uid)}, attendu {valeur} pour état={code}, "
                    f"autonomie={autonomie}, seuil={seuil} (§3, §4, I-3)"
                )
    if len(ERRORS) == avant:
        print(f"✔ T9 — Critères UPS conformes sur {len(cas)} situations (§4, I-3)")


# ---------------------------------------------------------------------------
# Registre des tests
# ---------------------------------------------------------------------------

TESTS = [
    test_binary_sensors_declared,
    test_automation_file_present,
    test_cd_delay_present,
    test_ahc_seuil_present,
    test_cd_trigger_is_binary_sensor,
    test_shutdown_confined_to_canonical,
    test_shutdown_absent_from_sensors,
    test_structure_automation,
    test_comportement_criteres,
]

# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    print("Arsenal — Validation contractuelle : UPS / Arrêt HA v1.0\n")

    for test_fn in TESTS:
        test_fn()

    if ERRORS:
        print("\n❌ CONTRAT UPS ARRÊT HA NON CONFORME\n")
        for err in ERRORS:
            print(f"  • {err}")
        sys.exit(1)
    else:
        print("\n✅ CONTRAT UPS ARRÊT HA CONFORME")
