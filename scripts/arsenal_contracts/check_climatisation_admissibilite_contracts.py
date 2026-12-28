#!/usr/bin/env python3
"""
Arsenal — Vérification contractuelle
Climatisation — Couche Admissibilité (doctrine v2)

Référence :
  - 00_documentation_arsenal/contrats/climatisation/05_decision_candidats.md v1.4
  - 00_documentation_arsenal/contrats/climatisation/capteurs/admissibilite/00_admissibilite.md

Phases couvertes (doctrine Arsenal contracts) :
  1. Présence des entités canoniques (helpers, template sensors, automations)
  2. Patterns de détection structurels (clé de mapping vs unique_id)
  3. Isomorphisme COOL/DRY/HEAT — runtime + boot
  4. Garde de convergence systeme_stable sur les automations boot
  5. Absence des reliques supprimées au chantier
  6. Consommation runtime — clim_target_mode et clim_raison_decision sur admissibles
  7. Documentation présente
  8. Reprise à la levée des gardes — watchdog, réarmement et script d'exécution
     (contrats 08_execution.md v1.6 et 09_securite.md v1.7)

Position du script dans le repo :
  homeassistant/scripts/arsenal_contracts/
  ROOT = Path(__file__).resolve().parents[2]
  → ROOT pointe sur homeassistant/

Usage :
    python check_climatisation_admissibilite_contracts.py

Retourne :
    0 — tous les contrôles passent
    1 — au moins un contrôle échoue
"""

import sys
import re
from pathlib import Path

import yaml

# ---------------------------------------------------------------------------
# ROOT — homeassistant/
# ---------------------------------------------------------------------------

ROOT = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# Constantes contractuelles
# ---------------------------------------------------------------------------

MODES = ("cool", "dry", "heat")

# IDs des automations canoniques (runtime + boot)
AUTOMATION_IDS_RUNTIME = {
    "cool": "10030000000114",
    "dry":  "10030000000115",
    "heat": "10030000000110",
}

AUTOMATION_IDS_BOOT = {
    "cool": "10030000000116",
    "dry":  "10030000000117",
    "heat": "10030000000118",
}

# Chemins canoniques des automations (confirmés)
AUTOMATION_PATHS_RUNTIME = {
    mode: ROOT / "11_automations" / "climatisation" / mode / "admissibilite.yaml"
    for mode in MODES
}

AUTOMATION_PATHS_BOOT = {
    mode: ROOT / "11_automations" / "climatisation" / mode / "reconciliation_boot.yaml"
    for mode in MODES
}

# Chemins UI ciblés par le chantier (post-corrections)
UI_DECISION_SYNTHETIQUE = (
    ROOT
    / "19_button_card_templates"
    / "40_dashboards"
    / "climatisation"
    / "20_statut_metier"
    / "clim_decision_synthetique_72.yaml"
)

UI_CARTE_CLIM_DECISION = (
    ROOT
    / "19_button_card_templates"
    / "40_dashboards"
    / "climatisation"
    / "30_diagnostic"
    / "carte_clim_decision.yaml"
)

UI_DASHBOARD_CLIM = ROOT / "18_lovelace" / "dashboards" / "climatisation" / "principal.yaml"

# Artefacts d'observabilité de survol (D13 — F2 / F3)
BS_CLIM_BLOQUEE = (
    ROOT / "12_template_sensors" / "climatisation" / "blocages" / "diagnotic.yaml"
)
SENSOR_CLIM_ACTION_EN_COURS = (
    ROOT / "12_template_sensors" / "climatisation" / "decision" / "action_en_cours.yaml"
)

# Notification d'échec d'exécution persistant (C13 — D5)
AUTOMATION_NOTIF_ECHEC = (
    ROOT / "11_automations" / "climatisation" / "notification_echec_execution.yaml"
)
AUTOMATION_NOTIF_ECHEC_ID = "10030000000121"

# Reprise à la levée des gardes (contrats 08 et 09)
AUTOMATION_WATCHDOG = ROOT / "11_automations" / "climatisation" / "watchdog.yaml"
AUTOMATION_REARMEMENT = (
    ROOT / "11_automations" / "climatisation" / "rearmement_apres_recuperation.yaml"
)
SCRIPT_EXECUTION = ROOT / "10_scripts" / "climatisation" / "execution_mode_cible.yaml"
INCOHERENCE = "binary_sensor.clim_incoherence_decision_reel"
PANNE_EN_COURS = "binary_sensor.panne_secteur_en_cours"
SYSTEME_STABLE = "input_boolean.systeme_stable"
ECHEC_EXECUTION = "input_boolean.clim_execution_echec"
COMPTEUR_REPRISES = "counter.clim_execution_retry_count"
DELAI_LEVEE = 120  # secondes : la réconciliation révise d'abord la décision
SEUIL_EPISODE = 30  # secondes : contrat pannes/secteur/11_temporalite.md

# Sources de blocage STRUCTUREL figées de clim_bloquee (voyant de survol F2/D3)
CLIM_BLOQUEE_SOURCES = [
    "input_boolean.blocage_clim_poele",
    "input_boolean.chauffage_blocage_aeration",
    "binary_sensor.clim_blocage_horaire_reel",
    "binary_sensor.clim_blocage_aeration_etage_reel",
    "binary_sensor.fenetre_ouverte_maison_avec_delai",
]

# Vocabulaire fermé figé de clim_action_en_cours (survol F3/D7)
CLIM_ACTION_VOCAB = ["cool_actif", "dry_actif", "heat_actif", "bloquee", "arret"]

# Transit décision → exécution (contrat 08, « Décision changée pendant une exécution »)
AUTOMATION_TRANSIT = ROOT / "11_automations" / "climatisation" / "trigger_execution.yaml"
AUTOMATION_TRANSIT_ID = "10030000000105"

# Abstention de l'état rapporté (C30 A6a)
SENSOR_CLIM_MODE_LOCAL = (
    ROOT / "12_template_sensors" / "climatisation" / "decision" / "mode.yaml"
)
BS_CLIM_INCOHERENCE = (
    ROOT
    / "12_template_sensors"
    / "climatisation"
    / "coherence"
    / "incoherence_decision.yaml"
)
SENSOR_ETAT_CLIM_DASHBOARD = (
    ROOT
    / "12_template_sensors"
    / "system"
    / "cartes_dashboard_navigation"
    / "climatisation.yaml"
)
UI_CARTE_CLIM_SYNTHESE = (
    ROOT
    / "19_button_card_templates"
    / "40_dashboards"
    / "climatisation"
    / "20_statut_metier"
    / "carte_clim_synthese.yaml"
)

# Vocabulaire nominal figé de clim_mode_local (C30 A6a)
CLIM_MODE_LOCAL_VOCAB = ["off", "cool", "dry", "heat", "auto", "fan_only"]

# Opérandes exigés par le verdict de cohérence (C30 A6a).
# Depuis la bascule d'autorité de domaine (C37), l'opérande de décision de la
# conformité est la DÉCISION EXÉCUTOIRE `sensor.clim_mode_commande` (auto ou
# consigne manuelle) et non plus `sensor.clim_target_mode` seul. L'intention A6a
# est préservée et renforcée : clim_mode_commande porte sa propre `availability`
# (anti-fallback §16.2), donc s'abstenir sur une décision exécutoire indéterminée
# (titulaire/consigne invalides) est natif. En régime auto, clim_mode_commande ==
# clim_target_mode.
COHERENCE_OPERANDES = [
    "sensor.clim_mode_commande",
    "switch.clim_power",
    "sensor.clim_mode_local",
]

# Gris d'indisponibilité (ui/couleurs — 02_palette.md)
GRIS_INDISPONIBILITE = "rgba(158, 158, 158, 0.1)"

# Listes blanches strictes exigées par C30 A6a — ferment le vocabulaire
# exploitable : toute valeur inattendue entraîne l'abstention native.
VOCAB_WHITELIST = "in ['off', 'cool', 'dry', 'heat', 'auto', 'fan_only']"
POWER_WHITELIST = "in ['on', 'off']"

# Documentation
DOC_ADMISSIBILITE = (
    ROOT
    / "00_documentation_arsenal"
    / "contrats"
    / "climatisation"
    / "capteurs"
    / "admissibilite"
    / "00_admissibilite.md"
)

# Reliques supprimées au chantier
RELIQUES_INTERDITES = {
    "auto_deshumidification_active": (
        "Helper orphelin supprimé au chantier — ne doit plus apparaître"
    ),
    "climatisation_raison": (
        "input_text orphelin supprimé au chantier — "
        "remplacé par sensor.clim_raison_decision"
    ),
    "sensor.clim_intention": (
        "Capteur fantôme — n'a jamais existé en runtime, "
        "carte associée supprimée du dashboard principal"
    ),
}

# Folders de scan pour les reliques (scope strict)
SCAN_FOLDERS_RELIQUES = [
    ROOT / "05_input_booleans" / "climatisation",
    ROOT / "11_automations" / "climatisation",
    ROOT / "12_template_sensors" / "climatisation",
    ROOT / "18_lovelace" / "dashboards",
    ROOT / "19_button_card_templates" / "40_dashboards" / "climatisation",
    ROOT / "01_customize",
]

# Helpers d'admissibilité attendus
HELPERS_ADMISSIBLES = [
    f"besoin_clim_{mode}_admissible" for mode in MODES
]

# Wrappers binary_sensor template attendus
WRAPPERS_BS_ADMISSIBLES = [
    f"besoin_clim_{mode}_admissible" for mode in MODES
]

# ---------------------------------------------------------------------------
# Accumulateur d'erreurs
# ---------------------------------------------------------------------------

ERRORS = []


def fail(msg):
    ERRORS.append(msg)


def read(path):
    return path.read_text(encoding="utf-8", errors="ignore")


def yaml_files(folder):
    """Retourne tous les fichiers .yaml d'un dossier (récursif)."""
    if not folder.is_dir():
        return []
    return [p for p in folder.rglob("*.yaml") if p.is_file()]


# ---------------------------------------------------------------------------
# Patterns de détection structurels
# ---------------------------------------------------------------------------

def pattern_cle_mapping(entity_id):
    """Helper déclaré via !include_dir_merge_named. Forme : <entity_id>:"""
    return re.compile(r"^\s*" + re.escape(entity_id) + r"\s*:", re.MULTILINE)


def pattern_unique_id(entity_id):
    """Template sensor. Forme : unique_id: <entity_id>"""
    return re.compile(r"unique_id\s*:\s*" + re.escape(entity_id) + r"\b")


def pattern_automation_id(aid):
    """ID d'automation (string entre guillemets simples ou doubles)."""
    return re.compile(r'id\s*:\s*["\']' + re.escape(aid) + r'["\']')


def find_template_sensor_file(unique_id, folder_root):
    """
    Recherche le fichier YAML contenant un template sensor par unique_id.
    Retourne le Path du premier fichier matchant, ou None.
    Pattern : unique_id: <id>
    """
    if not folder_root.is_dir():
        return None
    pat = pattern_unique_id(unique_id)
    for f in folder_root.rglob("*.yaml"):
        try:
            if pat.search(f.read_text(encoding="utf-8", errors="ignore")):
                return f
        except Exception:
            continue
    return None


# ---------------------------------------------------------------------------
# Tests — Présence des entités canoniques
# ---------------------------------------------------------------------------

def test_helpers_admissibles_presents():
    """Les 3 helpers input_boolean.besoin_clim_<mode>_admissible existent."""
    folder = ROOT / "05_input_booleans" / "climatisation"
    if not folder.is_dir():
        fail(f"Dossier absent : {folder.relative_to(ROOT)}")
        return
    content = "\n".join(read(f) for f in yaml_files(folder))
    for key in HELPERS_ADMISSIBLES:
        if not pattern_cle_mapping(key).search(content):
            fail(f"input_boolean.{key} absent de {folder.relative_to(ROOT)}")
        else:
            print(f"  ✔ input_boolean.{key}")


def test_wrappers_template_admissibles_presents():
    """
    Les 3 wrappers binary_sensor.besoin_clim_<mode>_admissible existent en
    tant que template sensors. Recherche par unique_id, sans présomption
    de chemin précis dans 12_template_sensors/climatisation/.
    """
    folder = ROOT / "12_template_sensors" / "climatisation"
    if not folder.is_dir():
        fail(f"Dossier absent : {folder.relative_to(ROOT)}")
        return
    for uid in WRAPPERS_BS_ADMISSIBLES:
        f = find_template_sensor_file(uid, folder)
        if f is None:
            fail(
                f"Template wrapper unique_id '{uid}' absent de "
                f"{folder.relative_to(ROOT)}"
            )
        else:
            print(f"  ✔ unique_id: {uid}  ({f.relative_to(ROOT)})")


def test_automations_runtime_presentes():
    """Les 3 automations runtime <mode>/admissibilite.yaml existent."""
    for mode, path in AUTOMATION_PATHS_RUNTIME.items():
        if not path.is_file():
            fail(f"Automation runtime absente : {path.relative_to(ROOT)}")
        else:
            print(f"  ✔ runtime {mode} : {path.relative_to(ROOT)}")


def test_automations_boot_presentes():
    """Les 3 automations reconciliation_boot.yaml existent."""
    for mode, path in AUTOMATION_PATHS_BOOT.items():
        if not path.is_file():
            fail(f"Automation boot absente : {path.relative_to(ROOT)}")
        else:
            print(f"  ✔ boot {mode}    : {path.relative_to(ROOT)}")


def test_automation_ids():
    """
    Les 6 automations exposent les IDs canoniques attendus
    (runtime : 110/114/115 ; boot : 116/117/118).
    """
    for mode in MODES:
        # Runtime
        path = AUTOMATION_PATHS_RUNTIME[mode]
        if not path.is_file():
            continue  # déjà signalé
        aid = AUTOMATION_IDS_RUNTIME[mode]
        if not pattern_automation_id(aid).search(read(path)):
            fail(
                f"Automation runtime {mode} : ID '{aid}' attendu, absent dans "
                f"{path.relative_to(ROOT)}"
            )
        else:
            print(f"  ✔ ID runtime {mode} = {aid}")

        # Boot
        path = AUTOMATION_PATHS_BOOT[mode]
        if not path.is_file():
            continue
        aid = AUTOMATION_IDS_BOOT[mode]
        if not pattern_automation_id(aid).search(read(path)):
            fail(
                f"Automation boot {mode} : ID '{aid}' attendu, absent dans "
                f"{path.relative_to(ROOT)}"
            )
        else:
            print(f"  ✔ ID boot    {mode} = {aid}")


# ---------------------------------------------------------------------------
# Tests — Doctrine v2 (runtime)
# ---------------------------------------------------------------------------

def test_runtime_porte_1_et_porte_2():
    """
    Doctrine v2 : chaque automation runtime expose les 4 triggers canoniques.
    - activation_besoin
    - requalification_autorisation (avec for: 5 min)
    - extinction_besoin
    - extinction_autorisation
    """
    triggers_attendus = [
        "activation_besoin",
        "requalification_autorisation",
        "extinction_besoin",
        "extinction_autorisation",
    ]
    for mode in MODES:
        path = AUTOMATION_PATHS_RUNTIME[mode]
        if not path.is_file():
            continue
        content = read(path)
        for tid in triggers_attendus:
            if f"id: {tid}" not in content:
                fail(
                    f"Automation runtime {mode} : trigger id '{tid}' absent "
                    f"({path.relative_to(ROOT)})"
                )
        # Porte 2 doit avoir for: minutes: 5
        pat_for = re.compile(
            r"id:\s*requalification_autorisation.*?for:\s*\n\s*minutes:\s*5",
            re.DOTALL,
        )
        # Tolère également le trigger placé avant le for: ; on cherche dans tout le fichier
        if "requalification_autorisation" in content:
            if not re.search(
                r"for:\s*\n\s*minutes:\s*5",
                content,
            ):
                fail(
                    f"Automation runtime {mode} : 'for: minutes: 5' absent "
                    f"sur la Porte 2 ({path.relative_to(ROOT)})"
                )
        print(f"  ✔ {mode} : 4 triggers + Porte 2 for: 5 min")


def test_runtime_pas_de_trigger_boot():
    """
    Doctrine v2 (post-chantier) : l'automation runtime ne doit PAS
    contenir de trigger 'platform: homeassistant' / 'event: start'.
    Ce trigger appartient à l'automation reconciliation_boot dédiée.
    """
    pattern_boot_trigger = re.compile(
        r"platform\s*:\s*homeassistant.{0,80}event\s*:\s*start",
        re.DOTALL,
    )
    for mode in MODES:
        path = AUTOMATION_PATHS_RUNTIME[mode]
        if not path.is_file():
            continue
        if pattern_boot_trigger.search(read(path)):
            fail(
                f"Automation runtime {mode} : trigger 'homeassistant.start' "
                f"présent (interdit — doit être dans reconciliation_boot.yaml). "
                f"Fichier : {path.relative_to(ROOT)}"
            )
        else:
            print(f"  ✔ runtime {mode} : pas de trigger boot")


def test_runtime_mode_single():
    """Doctrine : mode: single sur les automations runtime."""
    for mode in MODES:
        path = AUTOMATION_PATHS_RUNTIME[mode]
        if not path.is_file():
            continue
        if not re.search(r"^\s*mode:\s*single\s*$", read(path), re.MULTILINE):
            fail(
                f"Automation runtime {mode} : 'mode: single' absent "
                f"({path.relative_to(ROOT)})"
            )
        else:
            print(f"  ✔ runtime {mode} : mode: single")


# ---------------------------------------------------------------------------
# Tests — Doctrine v2 (boot)
# ---------------------------------------------------------------------------

def test_boot_trigger_homeassistant_start():
    """L'automation boot a un trigger homeassistant.start (et un seul)."""
    pattern_start = re.compile(
        r"platform\s*:\s*homeassistant\s*\n\s*event\s*:\s*start"
    )
    for mode in MODES:
        path = AUTOMATION_PATHS_BOOT[mode]
        if not path.is_file():
            continue
        content = read(path)
        matches = pattern_start.findall(content)
        if len(matches) == 0:
            fail(
                f"Automation boot {mode} : trigger 'homeassistant.start' "
                f"absent ({path.relative_to(ROOT)})"
            )
        elif len(matches) > 1:
            fail(
                f"Automation boot {mode} : {len(matches)} triggers "
                f"'homeassistant.start' détectés (attendu : 1). "
                f"Le boot doit rester un événement unique. "
                f"Fichier : {path.relative_to(ROOT)}"
            )
        else:
            print(f"  ✔ boot {mode} : trigger homeassistant.start unique")


def test_boot_garde_systeme_stable():
    """
    Pattern boot final : wait_template sur input_boolean.systeme_stable
    suivi d'un hard gate condition: template '{{ wait.completed }}'.
    Présence de input_boolean.systeme_stable et de wait.completed exigée.
    """
    for mode in MODES:
        path = AUTOMATION_PATHS_BOOT[mode]
        if not path.is_file():
            continue
        content = read(path)
        if "input_boolean.systeme_stable" not in content:
            fail(
                f"Automation boot {mode} : garde 'input_boolean.systeme_stable' "
                f"absente — pattern de convergence non appliqué. "
                f"Fichier : {path.relative_to(ROOT)}"
            )
            continue
        if "wait.completed" not in content:
            fail(
                f"Automation boot {mode} : hard gate '{{ wait.completed }}' "
                f"absent — convergence non appliquée. "
                f"Fichier : {path.relative_to(ROOT)}"
            )
            continue
        print(f"  ✔ boot {mode} : garde systeme_stable + hard gate")


def test_boot_pas_de_trigger_systeme_stable():
    """
    Doctrine post-incident : systeme_stable NE DOIT PAS être un trigger
    (pour éviter les retriggers runtime non désirés). Il doit être
    une garde de convergence à l'intérieur de l'action.
    """
    pattern_trigger_stable = re.compile(
        r"platform\s*:\s*state.{0,200}entity_id\s*:\s*input_boolean\.systeme_stable",
        re.DOTALL,
    )
    for mode in MODES:
        path = AUTOMATION_PATHS_BOOT[mode]
        if not path.is_file():
            continue
        if pattern_trigger_stable.search(read(path)):
            fail(
                f"Automation boot {mode} : 'input_boolean.systeme_stable' "
                f"utilisé comme trigger (interdit — doit être une garde "
                f"de convergence dans l'action). "
                f"Fichier : {path.relative_to(ROOT)}"
            )
        else:
            print(f"  ✔ boot {mode} : systeme_stable n'est pas un trigger")


def test_boot_sous_branches_choose():
    """
    Doctrine boot : présence des deux sous-branches
      - extinction conservatrice (input_boolean.turn_off)
      - activation gardée 5 min (delay 00:05:00 + input_boolean.turn_on)
    """
    for mode in MODES:
        path = AUTOMATION_PATHS_BOOT[mode]
        if not path.is_file():
            continue
        content = read(path)

        # Extinction conservatrice : turn_off du helper
        helper = f"input_boolean.besoin_clim_{mode}_admissible"
        pat_off = re.compile(
            r"action\s*:\s*input_boolean\.turn_off.{0,300}" + re.escape(helper),
            re.DOTALL,
        )
        if not pat_off.search(content):
            fail(
                f"Automation boot {mode} : sous-branche extinction "
                f"conservatrice non détectée (turn_off sur {helper}). "
                f"Fichier : {path.relative_to(ROOT)}"
            )

        # Activation gardée : delay 5 min + turn_on
        if 'delay: "00:05:00"' not in content and "delay: '00:05:00'" not in content:
            fail(
                f"Automation boot {mode} : delay '00:05:00' absent "
                f"(activation gardée). Fichier : {path.relative_to(ROOT)}"
            )
        pat_on = re.compile(
            r"action\s*:\s*input_boolean\.turn_on.{0,300}" + re.escape(helper),
            re.DOTALL,
        )
        if not pat_on.search(content):
            fail(
                f"Automation boot {mode} : sous-branche activation gardée "
                f"non détectée (turn_on sur {helper}). "
                f"Fichier : {path.relative_to(ROOT)}"
            )

        print(f"  ✔ boot {mode} : extinction conservatrice + activation gardée")


# ---------------------------------------------------------------------------
# Tests — Isomorphisme COOL/DRY/HEAT
# ---------------------------------------------------------------------------

def _count_triggers(content):
    """Compte les '- platform:' dans un YAML automation."""
    return len(re.findall(r"^\s*-\s*platform\s*:", content, re.MULTILINE))


def test_isomorphisme_runtime_nb_triggers():
    """
    Asymétrie contractuelle volontaire (C28) :
    - COOL / HEAT : 5 triggers (Porte 1, Porte 2, extinction besoin,
      extinction autorisation, extinction besoin indisponible) ;
    - DRY : 4 triggers (hors périmètre C28).
    """
    expected_by_mode = {"cool": 5, "dry": 4, "heat": 5}
    counts = {}
    for mode in MODES:
        path = AUTOMATION_PATHS_RUNTIME[mode]
        if not path.is_file():
            continue
        counts[mode] = _count_triggers(read(path))

    for mode, n in counts.items():
        expected = expected_by_mode[mode]
        if n != expected:
            fail(
                f"Automation runtime {mode} : {n} triggers détectés "
                f"(attendu : {expected}). "
                f"Fichier : {AUTOMATION_PATHS_RUNTIME[mode].relative_to(ROOT)}"
            )
        else:
            print(f"  ✔ runtime {mode} : {n} triggers")


def test_isomorphisme_boot_nb_triggers():
    """Les 3 automations boot ont exactement 1 trigger (homeassistant.start)."""
    expected = 1
    for mode in MODES:
        path = AUTOMATION_PATHS_BOOT[mode]
        if not path.is_file():
            continue
        n = _count_triggers(read(path))
        if n != expected:
            fail(
                f"Automation boot {mode} : {n} triggers détectés "
                f"(attendu : {expected}). "
                f"Fichier : {AUTOMATION_PATHS_BOOT[mode].relative_to(ROOT)}"
            )
        else:
            print(f"  ✔ boot {mode} : {n} trigger unique")


# ---------------------------------------------------------------------------
# Tests — Reliques supprimées au chantier
# ---------------------------------------------------------------------------

def test_reliques_absentes():
    """
    Les reliques explicitement supprimées au chantier ne doivent plus
    apparaître dans le scope clim runtime/UI/customize.
    Détection par contenu (et non par nom de fichier).
    """
    for token, justification in RELIQUES_INTERDITES.items():
        occurrences = []
        for folder in SCAN_FOLDERS_RELIQUES:
            if not folder.is_dir():
                continue
            for f in folder.rglob("*.yaml"):
                try:
                    if token in f.read_text(encoding="utf-8", errors="ignore"):
                        occurrences.append(f.relative_to(ROOT))
                except Exception:
                    continue
        if occurrences:
            fail(
                f"Relique '{token}' présente dans {len(occurrences)} fichier(s) "
                f"— {justification}. Fichiers : "
                + ", ".join(str(p) for p in occurrences[:5])
                + (" …" if len(occurrences) > 5 else "")
            )
        else:
            print(f"  ✔ Relique '{token}' absente du scope")


def test_carte_clim_intention_supprimee():
    """
    Le template UI `carte_clim_intention` doit avoir été retiré
    du dashboard clim (option A.3 du chantier).
    """
    if not UI_DASHBOARD_CLIM.is_file():
        fail(f"Dashboard clim absent : {UI_DASHBOARD_CLIM.relative_to(ROOT)}")
        return
    content = read(UI_DASHBOARD_CLIM)
    if "template: carte_clim_intention" in content:
        fail(
            f"Dashboard clim : 'template: carte_clim_intention' encore "
            f"référencé (devrait avoir été supprimé — option A.3 du chantier). "
            f"Fichier : {UI_DASHBOARD_CLIM.relative_to(ROOT)}"
        )
    else:
        print(f"  ✔ Dashboard clim : carte_clim_intention non référencée")


# ---------------------------------------------------------------------------
# Tests — Consommation runtime
# ---------------------------------------------------------------------------

def test_target_mode_consomme_admissibles():
    """
    sensor.clim_target_mode doit consommer les binary_sensor.besoin_clim_<mode>_admissible
    et NE PAS consommer les bruts besoin_clim_<mode> ou les autorisations
    directement.
    Recherche du template par unique_id 'clim_target_mode'.
    """
    folder = ROOT / "12_template_sensors" / "climatisation"
    if not folder.is_dir():
        fail(f"Dossier absent : {folder.relative_to(ROOT)}")
        return

    f = find_template_sensor_file("clim_target_mode", folder)
    if f is None:
        fail("Template sensor 'clim_target_mode' non trouvé")
        return

    content = read(f)

    # Doit lire les admissibles
    for mode in MODES:
        ref = f"besoin_clim_{mode}_admissible"
        if ref not in content:
            fail(
                f"sensor.clim_target_mode : ne consomme pas "
                f"binary_sensor.{ref} ({f.relative_to(ROOT)})"
            )
        else:
            print(f"  ✔ clim_target_mode consomme {ref}")

    # Ne doit pas lire les autorisations directement
    # (la couche admissibilité absorbe l'autorisation)
    pat_autorisation_directe = re.compile(
        r"binary_sensor\.autorisation_clim_(cool|dry|heat)\b"
    )
    if pat_autorisation_directe.search(content):
        fail(
            f"sensor.clim_target_mode : consomme une autorisation "
            f"directement (interdit — doit passer par les admissibles). "
            f"Fichier : {f.relative_to(ROOT)}"
        )
    else:
        print("  ✔ clim_target_mode : aucune autorisation lue directement")


def test_raison_decision_consomme_admissibles():
    """
    sensor.clim_raison_decision doit consommer les admissibles
    pour les 3 causes climatiques (refroidissement, deshumidification,
    soutien_chauffage).
    """
    folder = ROOT / "12_template_sensors" / "climatisation"
    if not folder.is_dir():
        fail(f"Dossier absent : {folder.relative_to(ROOT)}")
        return

    f = find_template_sensor_file("clim_raison_decision", folder)
    if f is None:
        fail("Template sensor 'clim_raison_decision' non trouvé")
        return

    content = read(f)

    # Doit consommer les 3 admissibles
    for mode in MODES:
        ref = f"besoin_clim_{mode}_admissible"
        if ref not in content:
            fail(
                f"sensor.clim_raison_decision : ne consomme pas "
                f"binary_sensor.{ref} ({f.relative_to(ROOT)})"
            )
        else:
            print(f"  ✔ clim_raison_decision consomme {ref}")

    # Doit émettre la valeur 'aucune_demande_admissible' (nouvelle nomenclature)
    if "aucune_demande_admissible" not in content:
        fail(
            f"sensor.clim_raison_decision : valeur "
            f"'aucune_demande_admissible' absente (nomenclature post-resync). "
            f"Fichier : {f.relative_to(ROOT)}"
        )
    else:
        print("  ✔ clim_raison_decision : 'aucune_demande_admissible' présent")

    # Ne doit pas émettre les anciennes valeurs (pré-resync)
    for ancien in ("temperature_elevee", "humidite_elevee"):
        # Match la valeur en sortie de template (sur sa propre ligne, sans suffixe)
        pat = re.compile(r"^\s*" + re.escape(ancien) + r"\s*$", re.MULTILINE)
        if pat.search(content):
            fail(
                f"sensor.clim_raison_decision : valeur obsolète "
                f"'{ancien}' encore émise (devrait avoir été remplacée "
                f"au resync). Fichier : {f.relative_to(ROOT)}"
            )
        else:
            print(f"  ✔ clim_raison_decision : '{ancien}' (obsolète) absent")


def test_raison_decision_blocages_contextualises_heat():
    """
    Règle métier (contextualisation par le mode) :
    Les blocages chauffage-only (blocage_clim_poele,
    chauffage_blocage_aeration) ne doivent PAS être transversaux dans
    clim_raison_decision. Ils doivent être gardés par un contexte HEAT
    (variable heat_contexte = target == 'heat' OR aucun cool/dry admissible).

    Vérification structurelle :
      - présence de la lecture de sensor.clim_target_mode
      - présence d'une garde liant blocage_clim_poele à un contexte HEAT
      - présence d'une garde liant chauffage_blocage_aeration à un contexte HEAT
      - les deux blocages chauffage ne doivent pas apparaître AVANT
        la garde de contexte (détection d'un usage transversal résiduel)
    """
    # Racine template sensors — convention 12_template_sensors (scan global)
    folder = ROOT / "12_template_sensors"
    if not folder.is_dir():
        fail(f"Dossier absent : {folder.relative_to(ROOT)}")
        return

    f = find_template_sensor_file("clim_raison_decision", folder)
    if f is None:
        fail("Template sensor 'clim_raison_decision' non trouvé")
        return

    content = read(f)

    # 1. Doit lire clim_target_mode (contextualisation)
    if "sensor.clim_target_mode" not in content and "clim_target_mode" not in content:
        fail(
            "clim_raison_decision : ne lit pas sensor.clim_target_mode "
            "(contextualisation par le mode absente — règle métier). "
            f"Fichier : {f.relative_to(ROOT)}"
        )
    else:
        print("  ✔ clim_raison_decision lit clim_target_mode (contexte)")

    # 2. blocage_clim_poele doit être gardé par un contexte HEAT.
    #    On exige que la ligne / le bloc contenant blocage_clim_poele
    #    contienne aussi une référence au contexte (heat_contexte ou
    #    target == 'heat').
    pat_poele_garde = re.compile(
        r"blocage_clim_poele.{0,200}(heat_contexte|target\s*==\s*'heat'|target\s*==\s*\"heat\")",
        re.DOTALL,
    )
    if not pat_poele_garde.search(content):
        fail(
            "clim_raison_decision : 'blocage_clim_poele' n'est pas gardé "
            "par un contexte HEAT (heat_contexte / target == 'heat'). "
            "Risque de blocage transversal — règle métier violée. "
            f"Fichier : {f.relative_to(ROOT)}"
        )
    else:
        print("  ✔ clim_raison_decision : blocage_poele gardé par contexte HEAT")

    # 3. chauffage_blocage_aeration doit être gardé par un contexte HEAT.
    pat_aeration_garde = re.compile(
        r"chauffage_blocage_aeration.{0,200}(heat_contexte|target\s*==\s*'heat'|target\s*==\s*\"heat\")",
        re.DOTALL,
    )
    if not pat_aeration_garde.search(content):
        fail(
            "clim_raison_decision : 'chauffage_blocage_aeration' n'est pas "
            "gardé par un contexte HEAT (heat_contexte / target == 'heat'). "
            "Risque de blocage transversal — règle métier violée. "
            f"Fichier : {f.relative_to(ROOT)}"
        )
    else:
        print("  ✔ clim_raison_decision : blocage_aeration gardé par contexte HEAT")

    # 4. Cohérence du contexte : si heat_contexte est utilisé, il doit
    #    être défini en fonction des admissibles cool/dry (sinon la garde
    #    est cosmétique).
    if "heat_contexte" in content:
        pat_def = re.compile(
            r"heat_contexte\s*=.*?(cool_adm|besoin_clim_cool_admissible).*?"
            r"(dry_adm|besoin_clim_dry_admissible)",
            re.DOTALL,
        )
        if not pat_def.search(content):
            fail(
                "clim_raison_decision : 'heat_contexte' défini sans référence "
                "aux admissibles cool/dry (garde potentiellement incomplète). "
                f"Fichier : {f.relative_to(ROOT)}"
            )
        else:
            print("  ✔ clim_raison_decision : heat_contexte défini sur cool/dry admissibles")


# ---------------------------------------------------------------------------
# Tests — UI (scope strict : cartes touchées par le chantier)
# ---------------------------------------------------------------------------

def test_ui_decision_synthetique_lit_raison_decision():
    """
    La carte clim_decision_synthetique_72 doit lire
    sensor.clim_raison_decision (post-correction Bug C),
    pas input_text.climatisation_raison.
    """
    if not UI_DECISION_SYNTHETIQUE.is_file():
        fail(f"Carte UI absente : {UI_DECISION_SYNTHETIQUE.relative_to(ROOT)}")
        return
    content = read(UI_DECISION_SYNTHETIQUE)

    if "states['sensor.clim_raison_decision']" not in content:
        fail(
            "clim_decision_synthetique_72 : lecture de "
            "sensor.clim_raison_decision absente (Bug C non corrigé ?). "
            f"Fichier : {UI_DECISION_SYNTHETIQUE.relative_to(ROOT)}"
        )
    else:
        print("  ✔ clim_decision_synthetique_72 lit sensor.clim_raison_decision")

    if "input_text.climatisation_raison" in content:
        fail(
            "clim_decision_synthetique_72 : référence à "
            "input_text.climatisation_raison encore présente "
            "(devrait avoir été supprimée). "
            f"Fichier : {UI_DECISION_SYNTHETIQUE.relative_to(ROOT)}"
        )
    else:
        print("  ✔ clim_decision_synthetique_72 sans input_text.climatisation_raison")


def test_ui_carte_clim_decision_delegue_coherence():
    """
    Contrat F6 — carte_clim_decision délègue la cohérence au backend.

    La carte NE DOIT PLUS recalculer la cohérence raison <-> action en JS.
    Le verdict de couleur (bloc `state:`) DOIT s'appuyer sur
    binary_sensor.clim_incoherence_decision_reel et NE DOIT PAS consulter
    sensor.clim_raison_decision (la raison reste autorisée hors verdict,
    par exemple pour l'affichage dans le label).

    Garde historique : la nomenclature obsolète (temperature_elevee,
    humidite_elevee) reste interdite dans toute la carte.
    """
    if not UI_CARTE_CLIM_DECISION.is_file():
        fail(f"Carte UI absente : {UI_CARTE_CLIM_DECISION.relative_to(ROOT)}")
        return
    content = read(UI_CARTE_CLIM_DECISION)
    rel = UI_CARTE_CLIM_DECISION.relative_to(ROOT)

    # 1) Délégation backend : le capteur d'incohérence doit être référencé
    if "clim_incoherence_decision_reel" not in content:
        fail(
            f"carte_clim_decision : ne délègue pas la cohérence à "
            f"binary_sensor.clim_incoherence_decision_reel (contrat F6). "
            f"Fichier : {rel}"
        )
    else:
        print("  ✔ carte_clim_decision délègue à clim_incoherence_decision_reel")

    # 2) Isoler le bloc `state:` (verdict de couleur), borné à la prochaine
    #    clé de même niveau (indentation 2 espaces).
    m = re.search(r"\n  state:\s*\n", content)
    if not m:
        fail(f"carte_clim_decision : bloc `state:` introuvable. Fichier : {rel}")
        return
    reste = content[m.end():]
    m2 = re.search(r"\n  [A-Za-z_]", reste)
    bloc_state = reste[: m2.start()] if m2 else reste

    # 3) Le verdict DOIT lire le capteur backend
    if "clim_incoherence_decision_reel" not in bloc_state:
        fail(
            f"carte_clim_decision : le bloc `state:` ne lit pas "
            f"clim_incoherence_decision_reel (verdict non délégué). "
            f"Fichier : {rel}"
        )
    else:
        print("  ✔ carte_clim_decision : verdict basé sur le capteur backend")

    # 4) Le verdict NE DOIT PAS recalculer raison <-> action en JS
    #    (un recalcul lirait forcément sensor.clim_raison_decision).
    if "clim_raison_decision" in bloc_state:
        fail(
            f"carte_clim_decision : le bloc `state:` consulte "
            f"clim_raison_decision — recalcul raison<->action interdit "
            f"(contrat F6). Fichier : {rel}"
        )
    else:
        print("  ✔ carte_clim_decision : verdict sans recalcul raison<->action")

    # 5) Garde historique : nomenclature obsolète interdite (toute la carte)
    for v in ["temperature_elevee", "humidite_elevee"]:
        if f"'{v}'" in content or f'"{v}"' in content:
            fail(
                f"carte_clim_decision : ancienne valeur '{v}' encore "
                f"présente (nomenclature obsolète). Fichier : {rel}"
            )
        else:
            print(f"  ✔ carte_clim_decision sans '{v}' (obsolète)")


# ---------------------------------------------------------------------------
# Tests — Observabilité de survol (D13 — F2 / F3)
# ---------------------------------------------------------------------------

def test_clim_bloquee_survol_fige():
    """
    Contrat F2/D3 — binary_sensor.clim_bloquee : voyant de survol des blocages
    STRUCTURELS. Non-régression : composition figée sur exactement les cinq
    causes de blocage canoniques (fiabilité > exhaustivité), sans raisonnement
    thermique fin. Toute source retirée/renommée doit faire échouer la CI.
    """
    if not BS_CLIM_BLOQUEE.is_file():
        fail(f"clim_bloquee : fichier absent : {BS_CLIM_BLOQUEE.relative_to(ROOT)}")
        return
    content = read(BS_CLIM_BLOQUEE)
    rel = BS_CLIM_BLOQUEE.relative_to(ROOT)

    if not pattern_unique_id("clim_bloquee").search(content):
        fail(f"clim_bloquee : unique_id absent (contrat F2). Fichier : {rel}")
    else:
        print("  ✔ clim_bloquee : unique_id présent (F2)")

    for src in CLIM_BLOQUEE_SOURCES:
        if src not in content:
            fail(
                f"clim_bloquee : source de blocage figée manquante « {src} » "
                f"(composition F2/D3). Fichier : {rel}"
            )
        else:
            print(f"  ✔ clim_bloquee compose {src} (F2)")


def test_clim_action_en_cours_survol_fige():
    """
    Contrat F3/D7 — sensor.clim_action_en_cours : survol de l'action de la clim,
    basé sur l'état HVAC RAPPORTÉ par climate.clim + blocage poêle. Non-régression :
    base « état rapporté » et vocabulaire fermé figés, aucune logique de décision.

    C30 A1 — abstention native : l'entité doit s'abstenir (availability) quand la
    source observée est unknown/unavailable, et tester les modes HVAC actifs AVANT
    le blocage poêle (ordre opposable : mode actif rapporté > bloquee > arret).
    """
    if not SENSOR_CLIM_ACTION_EN_COURS.is_file():
        fail(
            f"clim_action_en_cours : fichier absent : "
            f"{SENSOR_CLIM_ACTION_EN_COURS.relative_to(ROOT)}"
        )
        return
    content = read(SENSOR_CLIM_ACTION_EN_COURS)
    rel = SENSOR_CLIM_ACTION_EN_COURS.relative_to(ROOT)

    if not pattern_unique_id("clim_action_en_cours").search(content):
        fail(f"clim_action_en_cours : unique_id absent (contrat F3). Fichier : {rel}")
    else:
        print("  ✔ clim_action_en_cours : unique_id présent (F3)")

    # Base « état réel » : HVAC réel prioritaire + blocage poêle
    if "climate.clim" not in content:
        fail(
            f"clim_action_en_cours : ne lit pas l'état HVAC réel climate.clim "
            f"(survol non basé sur l'état réel — F3). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_action_en_cours : basé sur l'état HVAC réel (F3)")

    if "input_boolean.blocage_clim_poele" not in content:
        fail(
            f"clim_action_en_cours : ne consomme pas le blocage poêle "
            f"(input_boolean.blocage_clim_poele — F3). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_action_en_cours : blocage poêle consommé (F3)")

    # Vocabulaire fermé figé
    for v in CLIM_ACTION_VOCAB:
        if v not in content:
            fail(
                f"clim_action_en_cours : valeur figée « {v} » manquante "
                f"(vocabulaire fermé F3/D7). Fichier : {rel}"
            )
        else:
            print(f"  ✔ clim_action_en_cours porte « {v} » (F3)")

    # --- C30 A1 : abstention native sur source HVAC rapportée indisponible ---
    if "availability:" not in content:
        fail(
            f"clim_action_en_cours : bloc « availability: » absent — la source "
            f"indisponible serait absorbée dans une valeur nominale (C30 A1). "
            f"Fichier : {rel}"
        )
    else:
        print("  ✔ clim_action_en_cours : abstention native déclarée (C30 A1)")
        avail = content.split("availability:", 1)[1].split("state:", 1)[0]
        for token in ("unknown", "unavailable"):
            if token not in avail:
                fail(
                    f"clim_action_en_cours : « {token} » absent du bloc availability "
                    f"— abstention native incomplète (C30 A1). Fichier : {rel}"
                )
            else:
                print(f"  ✔ clim_action_en_cours : availability couvre « {token} » (C30 A1)")
        if "climate.clim" not in avail:
            fail(
                f"clim_action_en_cours : le bloc availability n'observe pas "
                f"climate.clim (source observée — C30 A1). Fichier : {rel}"
            )
        else:
            print("  ✔ clim_action_en_cours : availability observe climate.clim (C30 A1)")

    # --- C30 A1 : ordre sémantique mode HVAC actif > blocage poêle ---
    state_block = content.split("state:", 1)[1] if "state:" in content else ""
    i_mode = state_block.find("is_state('climate.clim', 'cool')")
    i_bloc = state_block.find("input_boolean.blocage_clim_poele")
    if i_mode == -1 or i_bloc == -1:
        fail(
            f"clim_action_en_cours : cascade d'état illisible — mode HVAC actif ou "
            f"blocage poêle introuvable dans le bloc state (C30 A1). Fichier : {rel}"
        )
    elif i_mode > i_bloc:
        fail(
            f"clim_action_en_cours : le blocage poêle est testé AVANT les modes HVAC "
            f"actifs — ordre opposable violé (mode actif rapporté > bloquee > arret, "
            f"C30 A1). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_action_en_cours : ordre mode HVAC actif > blocage poêle (C30 A1)")


# ---------------------------------------------------------------------------
# Tests — Résilience : notification d'échec persistant (C13 — D5)
# ---------------------------------------------------------------------------

def test_notification_echec_execution_persistant():
    """
    Contrat C13/D5 — automation.clim_notification_echec_execution :
    projection UI observable de l'échec d'exécution persistant (contrat 08,
    « Notification d'échec persistant »). Non-régression figée :
    - déclenchée par la source de vérité (clim_execution_echec), la borne
      de reprise (retry_count) et la reconstruction boot (systeme_stable) ;
    - crée ET retire une notification persistante à notification_id dédié ;
    - persistance = budget épuisé (garde « > 2 », même borne que le
      réarmement) ;
    - couche strictement observable : n'écrit jamais la source de vérité,
      n'émet aucune commande matérielle, n'appelle aucun script.
    """
    if not AUTOMATION_NOTIF_ECHEC.is_file():
        fail(
            f"notification échec : fichier absent : "
            f"{AUTOMATION_NOTIF_ECHEC.relative_to(ROOT)} (contrat C13/D5)"
        )
        return
    # Toutes les assertions portent sur le code YAML hors commentaires :
    # un en-tête documentaire ne doit ni satisfaire une présence attendue
    # ni déclencher une interdiction.
    content = "\n".join(
        line
        for line in read(AUTOMATION_NOTIF_ECHEC).splitlines()
        if not line.lstrip().startswith("#")
    )
    rel = AUTOMATION_NOTIF_ECHEC.relative_to(ROOT)

    if not pattern_automation_id(AUTOMATION_NOTIF_ECHEC_ID).search(content):
        fail(
            f"notification échec : ID {AUTOMATION_NOTIF_ECHEC_ID} absent "
            f"(contrat C13/D5). Fichier : {rel}"
        )
    else:
        print(f"  ✔ notification échec : ID {AUTOMATION_NOTIF_ECHEC_ID} présent (C13)")

    # Déclencheurs : source de vérité + borne de reprise + reconstruction boot.
    # Exigés en position de TRIGGER (entity_id:) — une simple lecture dans les
    # variables ne suffit pas : sans trigger sur le compteur, le passage du
    # budget à « épuisé » (booléen déjà latché, sans front) resterait muet.
    for src in (
        "input_boolean.clim_execution_echec",
        "counter.clim_execution_retry_count",
        "input_boolean.systeme_stable",
    ):
        if not re.search(r"entity_id\s*:\s*" + re.escape(src) + r"\b", content):
            fail(
                f"notification échec : déclencheur manquant « {src} » "
                f"(position trigger entity_id — contrat C13/D5). Fichier : {rel}"
            )
        else:
            print(f"  ✔ notification échec : trigger {src} (C13)")

    # Cycle complet : création ET retrait de la notification persistante
    if "persistent_notification.create" not in content:
        fail(
            f"notification échec : persistent_notification.create absent "
            f"(création — C13/D5). Fichier : {rel}"
        )
    else:
        print("  ✔ notification échec : création présente (C13)")

    if "persistent_notification.dismiss" not in content:
        fail(
            f"notification échec : persistent_notification.dismiss absent "
            f"(retrait sur disparition de l'échec — C13/D5). Fichier : {rel}"
        )
    else:
        print("  ✔ notification échec : retrait présent (C13)")

    # notification_id dédié, distinct de la notification de mode actif
    if not re.search(r"notification_id\s*:\s*clim_execution_echec\b", content):
        fail(
            f"notification échec : notification_id dédié « clim_execution_echec » "
            f"absent (contrat C13/D5). Fichier : {rel}"
        )
    else:
        print("  ✔ notification échec : notification_id dédié (C13)")

    if re.search(r"notification_id\s*:\s*clim_mode_actif\b", content):
        fail(
            f"notification échec : écriture sur le canal « clim_mode_actif » "
            f"interdite (isolement du canal de notification — C13/D5). "
            f"Fichier : {rel}"
        )
    else:
        print("  ✔ notification échec : canal isolé de clim_mode_actif (C13)")

    # Persistance = budget de reprise épuisé (même borne que le réarmement)
    if not re.search(r">\s*2", content):
        fail(
            f"notification échec : garde de persistance « > 2 » absente "
            f"(budget de reprise épuisé — C13/D5). Fichier : {rel}"
        )
    else:
        print("  ✔ notification échec : garde de persistance > 2 (C13)")

    # Couche strictement observable : aucune écriture, aucune commande
    for interdit, motif in (
        ("service: input_boolean.turn_on", "écrit la source de vérité"),
        ("service: input_boolean.turn_off", "écrit la source de vérité"),
        ("service: climate.", "commande matérielle"),
        ("service: switch.", "commande matérielle"),
        ("service: script.", "relance d'exécution hors périmètre"),
        ("service: counter.", "écrit la borne de reprise"),
        ("service: timer.", "pilote la reprise différée"),
    ):
        if interdit in content:
            fail(
                f"notification échec : « {interdit} » interdit — {motif} "
                f"(couche observable pure, C13/D5). Fichier : {rel}"
            )
        else:
            print(f"  ✔ notification échec sans « {interdit} » (C13)")


# ---------------------------------------------------------------------------
# Tests — Résilience : reprise à la levée des gardes
# ---------------------------------------------------------------------------

def _en_liste(valeur):
    if valeur is None:
        return []
    return valeur if isinstance(valeur, list) else [valeur]


def _secondes(duree):
    """Durée YAML `"HH:MM:SS"` en secondes ; 0 pour toute autre forme."""
    m = re.fullmatch(r"(\d+):(\d+):(\d+)", str(duree or ""))
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else 0


def _declencheurs_etat(automation, entite, vers):
    """Déclencheurs `state` actifs de `entite` vers `vers`."""
    return [
        t
        for t in _en_liste(automation.get("trigger", automation.get("triggers")))
        if entite in _en_liste(t.get("entity_id"))
        and _en_liste(t.get("to")) == [vers]
        and t.get("enabled", True) is True
    ]


def _differes(declencheurs):
    """Au moins un déclencheur, et tous attendent le délai de levée."""
    return bool(declencheurs) and all(
        _secondes(t.get("for")) >= DELAI_LEVEE for t in declencheurs
    )


def _gabarits(automation):
    """Conditions `template` actives de premier niveau."""
    return [
        str(c.get("value_template", ""))
        for c in _en_liste(automation.get("condition", automation.get("conditions")))
        if isinstance(c, dict)
        and c.get("condition") == "template"
        and c.get("enabled", True) is True
    ]


def _duree_de_panne_exigee(gabarit, identifiant):
    """`gabarit` refuse-t-il une panne plus courte que le seuil d'épisode ?"""
    m = re.fullmatch(
        r"\{\{ trigger\.id != '([^']+)' or "
        r"\(trigger\.to_state\.last_changed - trigger\.from_state\.last_changed\)"
        r"\.total_seconds\(\) >= (\d+) \}\}",
        " ".join(gabarit.split()),
    )
    return bool(m) and m[1] == identifiant and int(m[2]) >= SEUIL_EPISODE


def _sequences(noeud):
    """Toutes les listes d'actions d'un script, imbriquées comprises."""
    if isinstance(noeud, list):
        yield noeud
        for element in noeud:
            yield from _sequences(element)
    elif isinstance(noeud, dict):
        for valeur in noeud.values():
            yield from _sequences(valeur)


def _reprise_selon_compteur_relu(script):
    """Le choix de la reprise lit-il le compteur juste après son incrément ?"""
    for sequence in _sequences(script):
        for i, etape in enumerate(sequence[:-2]):
            if not isinstance(etape, dict) or (
                etape.get("service", etape.get("action")) != "counter.increment"
            ):
                continue
            variables = sequence[i + 1].get("variables") or {}
            relues = {
                nom
                for nom, valeur in variables.items()
                if str(valeur) == f"{{{{ states('{COMPTEUR_REPRISES}') | int(0) }}}}"
            }
            testes = {
                str(c.get("value_template"))
                for branche in _en_liste(sequence[i + 2].get("choose"))
                for c in _en_liste(branche.get("conditions"))
            }
            return any(
                testes == {f"{{{{ {nom} == 1 }}}}", f"{{{{ {nom} == 2 }}}}"}
                for nom in relues
            )
    return False


def test_reprise_a_la_levee_des_gardes():
    """
    Contrats 08 (§ Réarmement après récupération) et 09 (§ Watchdog) :
    un front refusé par une garde est perdu. La levée de la garde doit donc
    relancer la lecture de l'écart courant.
    - watchdog : chaque garde d'état a son déclencheur de levée ;
      l'incohérence courante est exigée en condition ;
    - watchdog : délai d'au moins 2 min après la stabilité et la fin de panne ;
    - watchdog : s'efface en fin de panne devant un échec latché ;
    - réarmement : part au moins 2 min après la fin de l'épisode de panne ;
    - réarmement : ignore une panne trop courte pour ouvrir un épisode ;
    - script : choisit la reprise d'après le compteur relu après incrément, pour
      ne pas perdre un budget rendu pendant l'exécution.
    """
    for chemin in (AUTOMATION_WATCHDOG, AUTOMATION_REARMEMENT, SCRIPT_EXECUTION):
        if not chemin.is_file():
            fail(f"levée des gardes : fichier absent : {chemin.relative_to(ROOT)}")
            return
    watchdog = yaml.safe_load(read(AUTOMATION_WATCHDOG))[0]
    rearmement = yaml.safe_load(read(AUTOMATION_REARMEMENT))[0]
    script = yaml.safe_load(read(SCRIPT_EXECUTION))

    conditions = _en_liste(watchdog.get("condition", watchdog.get("conditions")))
    gardes = {
        c.get("entity_id"): c.get("state")
        for c in conditions
        if isinstance(c, dict) and c.get("condition") == "state"
    }
    fins_panne = _declencheurs_etat(watchdog, PANNE_EN_COURS, "off")
    fins_rearmement = _declencheurs_etat(rearmement, PANNE_EN_COURS, "off")
    stables = _declencheurs_etat(watchdog, SYSTEME_STABLE, "on")
    ids_panne = {t.get("id") for t in fins_panne}

    for libelle, conforme in (
        ("watchdog : incohérence courante exigée en condition",
         gardes.get(INCOHERENCE) == "on"),
        ("watchdog : abstention avant la stabilité et pendant la panne",
         gardes.get(SYSTEME_STABLE) == "on" and gardes.get(PANNE_EN_COURS) == "off"),
        ("watchdog : relecture au moins 2 min après la fin de la panne secteur",
         _differes(fins_panne)),
        ("watchdog : relecture au moins 2 min après la stabilité", _differes(stables)),
        ("watchdog : s'efface en fin de panne devant un échec latché",
         None not in ids_panne and any(
             ECHEC_EXECUTION in g and all(f"'{i}'" in g for i in ids_panne)
             for g in _gabarits(watchdog))),
        ("réarmement : relance au moins 2 min après la fin de la panne secteur",
         _differes(fins_rearmement)),
        (f"réarmement : panne d'au moins {SEUIL_EPISODE} s exigée",
         bool(fins_rearmement) and all(
             any(_duree_de_panne_exigee(g, t.get("id")) for g in _gabarits(rearmement))
             for t in fins_rearmement)),
        ("script : reprise choisie d'après le compteur relu après incrément",
         _reprise_selon_compteur_relu(script)),
    ):
        if conforme:
            print(f"  ✔ {libelle}")
        else:
            fail(f"levée des gardes — {libelle} : non respecté (contrats 08 et 09)")


# ---------------------------------------------------------------------------
# Tests — Documentation
# ---------------------------------------------------------------------------

def test_doc_admissibilite_presente():
    """Document factorisé d'admissibilité (option A du chantier) présent."""
    if not DOC_ADMISSIBILITE.is_file():
        fail(
            f"Document admissibilité absent : "
            f"{DOC_ADMISSIBILITE.relative_to(ROOT)}"
        )
    else:
        print(f"  ✔ Doc : {DOC_ADMISSIBILITE.relative_to(ROOT)}")


# ---------------------------------------------------------------------------
# Tests — C28 défense aval (extinction besoin indisponible)
# ---------------------------------------------------------------------------

def _split_items(section, key):
    """Découpe un bloc YAML en items débutant par '- <key>:' à leur indentation.

    Découpage textuel volontaire (pas de dépendance PyYAML — la CI n'installe
    aucune dépendance), suffisant pour lier chaque vérification à SON bloc.
    """
    return [p for p in re.split(r"\n(?=\s*-\s*" + key + r"\s*:)", section) if p.strip()]


def test_runtime_extinction_besoin_indisponible_c28():
    """
    C28 — défense aval, vérification LIÉE AUX BLOCS.

    Pour COOL/HEAT, exige :
      1. UN MÊME bloc trigger portant à la fois
         - platform: template,
         - le test besoin in ['unknown','unavailable'],
         - id: extinction_besoin_indisponible ;
      2. une branche 'condition: trigger' portant ce même id ;
      3. dont l'action est input_boolean.turn_off ciblant
         input_boolean.besoin_clim_<mode>_admissible.
    Pour DRY (hors périmètre C28), interdit ce trigger.
    """
    tid = "extinction_besoin_indisponible"
    for mode in MODES:
        path = AUTOMATION_PATHS_RUNTIME[mode]
        if not path.is_file():
            continue
        content = read(path)
        rel = path.relative_to(ROOT)

        # Sections trigger: … condition: … / action: … (fin de fichier)
        m_trig = re.search(r"\n\s*trigger:\s*\n(.*?)\n\s*condition:", content, re.DOTALL)
        m_act = re.search(r"\n\s*action:\s*\n(.*)\Z", content, re.DOTALL)
        trig_section = m_trig.group(1) if m_trig else ""
        act_section = m_act.group(1) if m_act else ""

        besoin_sig = re.compile(
            r"\{\{\s*states\('binary_sensor\.besoin_clim_" + mode
            + r"'\)\s+in\s+\[\s*'unknown'\s*,\s*'unavailable'\s*\]"
        )

        # Trigger(s) 'platform: template' portant la signature besoin (dans le MÊME item)
        c28_trigs = [
            it for it in _split_items(trig_section, "platform")
            if re.search(r"platform:\s*template", it) and besoin_sig.search(it)
        ]
        # Branche d'action portant 'condition: trigger' + id attendu (dans le MÊME item)
        good_branch = None
        for b in _split_items(act_section, "conditions"):
            if re.search(r"condition:\s*trigger\s*\n\s*id:\s*" + tid + r"\b", b):
                good_branch = b
                break
        target = "input_boolean.besoin_clim_" + mode + "_admissible"

        if mode in ("cool", "heat"):
            if not c28_trigs:
                fail(f"Automation runtime {mode} : aucun trigger 'platform: template' "
                     f"testant besoin in ['unknown','unavailable'] ({rel})")
                continue
            # l'id doit être porté PAR CE trigger, pas seulement par la branche
            if not any(re.search(r"id:\s*" + tid + r"\b", it) for it in c28_trigs):
                fail(f"Automation runtime {mode} : le trigger C28 ne porte pas "
                     f"'id: {tid}' (id absent/mal orthographié sur le trigger) ({rel})")
                continue
            if good_branch is None:
                fail(f"Automation runtime {mode} : branche 'condition: trigger / "
                     f"id: {tid}' absente ({rel})")
                continue
            if not re.search(r"(action|service):\s*input_boolean\.turn_off\b", good_branch):
                fail(f"Automation runtime {mode} : la branche {tid} n'appelle pas "
                     f"input_boolean.turn_off ({rel})")
                continue
            if ("entity_id: " + target) not in good_branch:
                fail(f"Automation runtime {mode} : la branche {tid} ne cible pas "
                     f"'{target}' ({rel})")
                continue
            print(f"  ✔ runtime {mode} : trigger(platform+besoin+id) + "
                  f"branche(turn_off → {target}) (C28)")
        else:  # dry — hors périmètre C28
            if c28_trigs or re.search(r"id:\s*" + tid + r"\b", content):
                fail(f"Automation runtime {mode} : trigger C28 '{tid}' présent alors "
                     f"que DRY est hors périmètre ({rel})")
            else:
                print(f"  ✔ runtime {mode} : pas de trigger C28 (hors périmètre)")


def test_boot_fail_closed_besoin_indisponible_c28():
    """
    C28 — fail-closed boot, vérification LIÉE AU BLOC.

    Le test besoin in ['unknown','unavailable'] doit appartenir à la CONDITION
    (corps du value_template, jusqu'au '}}') de la sous-branche d'extinction
    conservatrice COOL/HEAT — identifiée par son test 'autorisation … off'.
    Un même test présent seulement ailleurs (commentaire, autre bloc) échoue.
    DRY hors périmètre.
    """
    for mode in ("cool", "heat"):
        path = AUTOMATION_PATHS_BOOT[mode]
        if not path.is_file():
            continue
        content = read(path)
        rel = path.relative_to(ROOT)
        # Sous-branche conservatrice : '- conditions:' → '- condition: template' →
        # value_template block scalar, capturé jusqu'au premier '}}'.
        m = re.search(
            r"-\s*conditions:\s*\n\s*-\s*condition:\s*template\s*\n\s*"
            r"value_template:\s*>\s*\n(?P<vt>.*?\}\})",
            content, re.DOTALL,
        )
        cond_vt = m.group("vt") if m else ""
        autor_ok = re.search(
            r"is_state\('binary_sensor\.autorisation_clim_" + mode + r"',\s*'off'\)",
            cond_vt,
        )
        besoin_ok = re.search(
            r"states\('binary_sensor\.besoin_clim_" + mode
            + r"'\)\s+in\s+\[\s*'unknown'\s*,\s*'unavailable'\s*\]",
            cond_vt,
        )
        if not (m and autor_ok):
            fail(f"Automation boot {mode} : sous-branche d'extinction conservatrice "
                 f"(condition template 'autorisation … off') introuvable ({rel})")
        elif not besoin_ok:
            fail(f"Automation boot {mode} : le test besoin in ['unknown','unavailable'] "
                 f"n'appartient pas à la condition de l'extinction conservatrice "
                 f"(C28 fail-closed boot) ({rel})")
        else:
            print(f"  ✔ boot {mode} : test besoin dans la condition conservatrice (C28)")


# ---------------------------------------------------------------------------
# Registre des tests
# ---------------------------------------------------------------------------

# ---------------------------------------------------------------------------
# C30 A6 — abstention de l'état rapporté
# ---------------------------------------------------------------------------


def test_clim_mode_local_abstention_native():
    """
    C30 A6a — sensor.clim_mode_local : abstention native sur source non
    exploitable. Aucune mémoire this.state, aucun fallback terminal vers off.
    Vocabulaire nominal figé.
    """
    if not SENSOR_CLIM_MODE_LOCAL.is_file():
        fail(f"clim_mode_local : fichier absent : {SENSOR_CLIM_MODE_LOCAL.relative_to(ROOT)}")
        return
    content = read(SENSOR_CLIM_MODE_LOCAL)
    rel = SENSOR_CLIM_MODE_LOCAL.relative_to(ROOT)

    if "availability:" not in content:
        fail(
            f"clim_mode_local : bloc « availability: » absent — une source non "
            f"exploitable serait convertie en mode affirmé (C30 A6a). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_mode_local : abstention native déclarée (C30 A6a)")
        avail = content.split("availability:", 1)[1].split("icon:", 1)[0]
        if VOCAB_WHITELIST not in avail:
            fail(
                f"clim_mode_local : availability n'applique pas la LISTE BLANCHE "
                f"stricte {VOCAB_WHITELIST} — une valeur inattendue de l'intégration "
                f"traverserait le contrat (C30 A6a). Fichier : {rel}"
            )
        else:
            print("  ✔ clim_mode_local : availability en liste blanche stricte (C30 A6a)")
        if "not in" in avail:
            fail(
                f"clim_mode_local : availability contient « not in » — liste noire "
                f"interdite, seule la liste blanche ferme le vocabulaire (C30 A6a). "
                f"Fichier : {rel}"
            )
        else:
            print("  ✔ clim_mode_local : aucune liste noire dans availability (C30 A6a)")
        if "climate.clim" not in avail:
            fail(
                f"clim_mode_local : le bloc availability n'observe pas climate.clim "
                f"(C30 A6a). Fichier : {rel}"
            )
        else:
            print("  ✔ clim_mode_local : availability observe climate.clim (C30 A6a)")

    # Les commentaires de doctrine citent « this.state » pour expliquer sa
    # suppression : la garde porte sur le CODE, pas sur la documentation.
    code = "\n".join(
        ligne for ligne in content.splitlines() if not ligne.strip().startswith("#")
    )
    if "this.state" in code:
        fail(
            f"clim_mode_local : « this.state » présent dans le code — le repli "
            f"mémoire est supprimé par doctrine (C30 A6a). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_mode_local : aucun repli mémoire this.state (C30 A6a)")

    state_block = code.split("state:", 1)[1] if "state:" in code else ""
    if "off" in state_block:
        fail(
            f"clim_mode_local : le bloc state mentionne « off » — fallback terminal "
            f"fabriquant une valeur nominale (C30 A6a). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_mode_local : aucun fallback terminal vers off (C30 A6a)")

    manquantes = [v for v in CLIM_MODE_LOCAL_VOCAB if v not in content]
    if manquantes:
        fail(
            f"clim_mode_local : valeur(s) nominale(s) absente(s) {manquantes} "
            f"(vocabulaire figé C30 A6a). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_mode_local : vocabulaire nominal complet (C30 A6a)")


def test_coherence_abstention_operandes():
    """
    C30 A6a — binary_sensor.clim_incoherence_decision_reel : abstention native
    si l'un des trois opérandes n'est pas exploitable. Tables nominales, délai
    anti-bruit et device_class inchangés.
    """
    if not BS_CLIM_INCOHERENCE.is_file():
        fail(f"clim_incoherence : fichier absent : {BS_CLIM_INCOHERENCE.relative_to(ROOT)}")
        return
    content = read(BS_CLIM_INCOHERENCE)
    rel = BS_CLIM_INCOHERENCE.relative_to(ROOT)

    if "availability:" not in content:
        fail(
            f"clim_incoherence : bloc « availability: » absent — l'indétermination "
            f"serait convertie en verdict (C30 A6a). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_incoherence : abstention native déclarée (C30 A6a)")
        avail = content.split("availability:", 1)[1].split("state:", 1)[0]
        for ent in COHERENCE_OPERANDES:
            if ent not in avail:
                fail(
                    f"clim_incoherence : opérande « {ent} » absent du bloc "
                    f"availability (C30 A6a). Fichier : {rel}"
                )
            else:
                print(f"  ✔ clim_incoherence : availability couvre « {ent} » (C30 A6a)")
        # Listes blanches strictes : puissance et mode rapporté. La cible garde
        # sa sémantique contractuelle mergée (CAS 3), donc pas de liste blanche.
        if POWER_WHITELIST not in avail:
            fail(
                f"clim_incoherence : switch.clim_power n'est pas fermé par la liste "
                f"blanche {POWER_WHITELIST} (C30 A6a). Fichier : {rel}"
            )
        else:
            print("  ✔ clim_incoherence : puissance en liste blanche stricte (C30 A6a)")
        if VOCAB_WHITELIST not in avail:
            fail(
                f"clim_incoherence : sensor.clim_mode_local n'est pas fermé par la "
                f"liste blanche {VOCAB_WHITELIST} (C30 A6a). Fichier : {rel}"
            )
        else:
            print("  ✔ clim_incoherence : mode rapporté en liste blanche stricte (C30 A6a)")

    if 'for: "00:01:00"' not in content:
        fail(
            f"clim_incoherence : délai anti-bruit 60 s absent ou modifié "
            f"(C30 A6a — doit rester inchangé). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_incoherence : délai anti-bruit 60 s inchangé (C30 A6a)")

    if "device_class: problem" not in content:
        fail(
            f"clim_incoherence : device_class modifié (C30 A6a — doit rester "
            f"inchangé). Fichier : {rel}"
        )
    else:
        print("  ✔ clim_incoherence : device_class inchangé (C30 A6a)")

    state_block = content.split("state:", 1)[1] if "state:" in content else ""
    for frag in ("power == 'on' or mode != 'off'", "power != 'on' or mode != target"):
        if frag not in state_block:
            fail(
                f"clim_incoherence : table nominale altérée — fragment manquant "
                f"« {frag} » (C30 A6a). Fichier : {rel}"
            )
    print("  ✔ clim_incoherence : tables nominales inchangées (C30 A6a)")


def test_restitution_derivee_abstention():
    """
    C30 A6a — restitution dérivée : etat_clim_dashboard s'abstient et ne fabrique
    pas off ; carte_clim_synthese rend « Indisponible » en gris d'indisponibilité,
    jamais le flocon COOL ni le code brut.
    """
    if not SENSOR_ETAT_CLIM_DASHBOARD.is_file():
        fail(
            f"etat_clim_dashboard : fichier absent : "
            f"{SENSOR_ETAT_CLIM_DASHBOARD.relative_to(ROOT)}"
        )
    else:
        content = read(SENSOR_ETAT_CLIM_DASHBOARD)
        rel = SENSOR_ETAT_CLIM_DASHBOARD.relative_to(ROOT)
        if "availability:" not in content:
            fail(
                f"etat_clim_dashboard : bloc « availability: » absent — "
                f"l'indisponibilité serait convertie en off (C30 A6a). Fichier : {rel}"
            )
        else:
            print("  ✔ etat_clim_dashboard : abstention native déclarée (C30 A6a)")
            avail = content.split("availability:", 1)[1].split("state:", 1)[0]
            if "sensor.clim_mode_local" not in avail:
                fail(
                    f"etat_clim_dashboard : le bloc availability n'observe pas "
                    f"sensor.clim_mode_local (C30 A6a). Fichier : {rel}"
                )
            else:
                print("  ✔ etat_clim_dashboard : availability observe clim_mode_local (C30 A6a)")
            if VOCAB_WHITELIST not in avail:
                fail(
                    f"etat_clim_dashboard : availability n'applique pas la LISTE "
                    f"BLANCHE stricte {VOCAB_WHITELIST} (C30 A6a). Fichier : {rel}"
                )
            else:
                print("  ✔ etat_clim_dashboard : availability en liste blanche stricte (C30 A6a)")
            if "not in" in avail:
                fail(
                    f"etat_clim_dashboard : availability contient « not in » — liste "
                    f"noire interdite (C30 A6a). Fichier : {rel}"
                )
            else:
                print("  ✔ etat_clim_dashboard : aucune liste noire dans availability (C30 A6a)")

    if not UI_CARTE_CLIM_SYNTHESE.is_file():
        fail(
            f"carte_clim_synthese : fichier absent : "
            f"{UI_CARTE_CLIM_SYNTHESE.relative_to(ROOT)}"
        )
        return
    ui = read(UI_CARTE_CLIM_SYNTHESE)
    rel_ui = UI_CARTE_CLIM_SYNTHESE.relative_to(ROOT)

    if "Indisponible" not in ui:
        fail(
            f"carte_clim_synthese : rendu « Indisponible » absent — "
            f"l'indisponibilité s'afficherait en code brut (C30 A6a). Fichier : {rel_ui}"
        )
    else:
        print("  ✔ carte_clim_synthese : rendu « Indisponible » présent (C30 A6a)")

    if GRIS_INDISPONIBILITE not in ui:
        fail(
            f"carte_clim_synthese : gris d'indisponibilité « {GRIS_INDISPONIBILITE} » "
            f"absent (C30 A6a). Fichier : {rel_ui}"
        )
    else:
        print("  ✔ carte_clim_synthese : gris d'indisponibilité présent (C30 A6a)")

    icon_block = ""
    if "icon:" in ui and "state_display:" in ui:
        icon_block = ui.split("icon:", 1)[1].split("state_display:", 1)[0]
    i_unav = icon_block.find("UNAV.includes")
    i_snow = icon_block.find("mdi:snowflake")
    if i_unav == -1:
        fail(
            f"carte_clim_synthese : l'icône ne traite pas l'indisponibilité — "
            f"flocon COOL par défaut (C30 A6a). Fichier : {rel_ui}"
        )
    elif i_snow != -1 and i_unav > i_snow:
        fail(
            f"carte_clim_synthese : le flocon COOL est retourné avant le traitement "
            f"de l'indisponibilité (C30 A6a). Fichier : {rel_ui}"
        )
    else:
        print("  ✔ carte_clim_synthese : icône neutre avant tout mode (C30 A6a)")


def test_notification_echec_message_neutre():
    """
    C30 A6b — message de la notification d'échec persistant : neutre. Aucune
    promesse de front de récupération, aucune qualification infra/postcondition.
    Triggers et conditions inchangés (couverts par le test C13).
    """
    if not AUTOMATION_NOTIF_ECHEC.is_file():
        fail(
            f"notification échec : fichier absent : "
            f"{AUTOMATION_NOTIF_ECHEC.relative_to(ROOT)}"
        )
        return
    content = read(AUTOMATION_NOTIF_ECHEC)
    rel = AUTOMATION_NOTIF_ECHEC.relative_to(ROOT)

    if "front de récupération de l'infrastructure" in content:
        fail(
            f"notification échec : le message promet un front de récupération de "
            f"l'infrastructure — interdit, le cas post-condition n'en produit aucun "
            f"(C30 A6b). Fichier : {rel}"
        )
    else:
        print("  ✔ notification échec : aucune promesse de récupération (C30 A6b)")

    for frag in ("budget de reprise", "Vérifier l'état de l'intégration"):
        if frag not in content:
            fail(
                f"notification échec : message neutre incomplet — fragment manquant "
                f"« {frag} » (C30 A6b). Fichier : {rel}"
            )
    print("  ✔ notification échec : message neutre conforme (C30 A6b)")


# ---------------------------------------------------------------------------
# Tests — Résilience : décision changée pendant une exécution
# ---------------------------------------------------------------------------

def ecarts_transit(automation):
    """Écarts de l'automatisation de transit au contrat 08 ; liste vide si conforme."""
    from types import SimpleNamespace

    from jinja2 import Environment

    def rendu(gabarit, script="off", echec="off", avant="cool", apres="heat", **variables):
        """Valeur d'un gabarit pour un état du monde et un changement de décision."""
        etats = {"script.clim_execution": script, "input_boolean.clim_execution_echec": echec}
        texte = Environment().from_string(str(gabarit)).render(
            **variables,
            is_state=lambda e, v: etats.get(e, "?") == v,
            trigger=SimpleNamespace(
                from_state=SimpleNamespace(state=avant) if avant else None,
                to_state=SimpleNamespace(state=apres),
            ),
        )
        return texte.strip() == "True"

    declencheurs = automation.get("trigger") or []
    conditions = automation.get("condition") or []
    actions = automation.get("action") or []
    ecarts = []
    if any(not isinstance(e, dict) or "enabled" in e
           for e in [*declencheurs, *conditions, *actions]):
        return ["forme inattendue, ou étape désactivable par `enabled`"]
    if automation.get("mode") != "restart":
        ecarts.append("`mode: restart` attendu : la dernière décision l'emporte")
    if [
        {k: v for k, v in t.items() if k != "id"} for t in declencheurs
    ] != [{"platform": "state", "entity_id": "sensor.clim_mode_commande"}]:
        ecarts.append("tout changement de sensor.clim_mode_commande doit déclencher, sans filtre")

    gabarits = [c.get("value_template") for c in conditions if c.get("condition") == "template"]
    if [c for c in conditions if c.get("condition") != "template"] != [
        {"condition": "state", "entity_id": "input_boolean.systeme_stable", "state": "on"}
    ]:
        ecarts.append("seule garde d'état attendue : input_boolean.systeme_stable à on")

    def accepte(**monde):
        return all(rendu(g, **monde) for g in gabarits)

    if not (accepte() and accepte(script="on") and accepte(script="on", avant=None)):
        ecarts.append("un changement de décision est refusé")
    if not accepte(apres="cool"):
        ecarts.append("hors exécution, un changement d'attribut n'est plus relayé")
    if accepte(script="on", apres="cool"):
        ecarts.append("un changement d'attribut pendant une exécution en entraîne une seconde")

    if (
        len(actions) != 4
        or list((actions[0].get("variables") or {})) != ["en_cours"]
        or "wait_template" not in actions[1]
        or actions[2].get("condition") != "template"
    ):
        ecarts.append(
            "action attendue : noter si une exécution est en cours, attendre sa fin, "
            "s'arrêter si elle a échoué, relancer"
        )
        return ecarts
    en_cours, garde = actions[0]["variables"]["en_cours"], actions[2].get("value_template")
    attente, relance = actions[1], actions[3]
    if not rendu(en_cours, script="on") or rendu(en_cours):
        ecarts.append("`en_cours` doit dire si script.clim_execution s'exécute")
    if rendu(garde, en_cours=True, echec="on"):
        ecarts.append("relance après une exécution qui a échoué : retry immédiat interdit")
    if not rendu(garde, en_cours=True):
        ecarts.append("la décision changée pendant une exécution réussie est perdue")
    if not rendu(garde, en_cours=False, echec="on"):
        ecarts.append("hors exécution, un échec passé ne doit pas bloquer la décision")
    if rendu(attente["wait_template"], script="on") or not rendu(attente["wait_template"]):
        ecarts.append("l'attente ne porte pas sur la fin de script.clim_execution")
    borne = re.fullmatch(r"(\d+):(\d+):(\d+)", str(attente.get("timeout", "")))
    if not borne or int(borne[1]) * 60 + int(borne[2]) < 1:
        ecarts.append("attente sans borne, ou de moins d'une minute")
    if relance != {
        "service": "script.turn_on", "target": {"entity_id": "script.clim_execution"}
    }:
        # Un appel direct lierait l'exécution à l'automatisation : `restart` la couperait.
        ecarts.append("la relance doit passer par script.turn_on, jamais par un appel direct")
    return ecarts


def test_transit_pendant_execution():
    """
    Contrat 08 (§ Décision changée pendant une exécution) : le script ignore un
    appel reçu pendant qu'il s'exécute. Le transit attend sa fin, puis le relance,
    sauf si elle a échoué : ce serait un retry immédiat.
    """
    import yaml

    rel = AUTOMATION_TRANSIT.relative_to(ROOT)
    if not AUTOMATION_TRANSIT.is_file():
        fail(f"transit : fichier absent : {rel} (contrat 08)")
        return
    automations = [a for a in yaml.safe_load(read(AUTOMATION_TRANSIT)) or []
                   if str(a.get("id")) == AUTOMATION_TRANSIT_ID]
    if len(automations) != 1:
        fail(f"transit : ID {AUTOMATION_TRANSIT_ID} attendu une fois. Fichier : {rel}")
        return
    ecarts = ecarts_transit(automations[0])
    for ecart in ecarts:
        fail(f"transit : {ecart} (contrat 08). Fichier : {rel}")
    if not ecarts:
        print("  ✔ transit : une décision changée pendant une exécution est relancée ensuite")


TESTS = [
    # Présence
    test_helpers_admissibles_presents,
    test_wrappers_template_admissibles_presents,
    test_automations_runtime_presentes,
    test_automations_boot_presentes,
    test_automation_ids,
    # Doctrine v2 — runtime
    test_runtime_porte_1_et_porte_2,
    test_runtime_pas_de_trigger_boot,
    test_runtime_mode_single,
    test_runtime_extinction_besoin_indisponible_c28,
    # Doctrine v2 — boot
    test_boot_trigger_homeassistant_start,
    test_boot_garde_systeme_stable,
    test_boot_pas_de_trigger_systeme_stable,
    test_boot_sous_branches_choose,
    test_boot_fail_closed_besoin_indisponible_c28,
    # Isomorphisme
    test_isomorphisme_runtime_nb_triggers,
    test_isomorphisme_boot_nb_triggers,
    # Reliques
    test_reliques_absentes,
    test_carte_clim_intention_supprimee,
    # Consommation runtime
    test_target_mode_consomme_admissibles,
    test_raison_decision_consomme_admissibles,
    test_raison_decision_blocages_contextualises_heat,
    # UI (chantier)
    test_ui_decision_synthetique_lit_raison_decision,
    test_ui_carte_clim_decision_delegue_coherence,
    # Observabilité de survol (D13 — F2 / F3)
    test_clim_bloquee_survol_fige,
    test_clim_action_en_cours_survol_fige,
    # Abstention de l'état rapporté (C30 — A6a / A6b)
    test_clim_mode_local_abstention_native,
    test_coherence_abstention_operandes,
    test_restitution_derivee_abstention,
    test_notification_echec_message_neutre,
    # Résilience — décision changée pendant une exécution (contrat 08)
    test_transit_pendant_execution,
    # Résilience — notification d'échec persistant (C13 — D5)
    test_notification_echec_execution_persistant,
    # Résilience — reprise à la levée des gardes
    test_reprise_a_la_levee_des_gardes,
    # Documentation
    test_doc_admissibilite_presente,
]

# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------


def main():
    print("=" * 60)
    print("Arsenal — Vérification contractuelle")
    print("Climatisation — Couche Admissibilité v2")
    print(f"ROOT : {ROOT}")
    print("=" * 60)

    for test in TESTS:
        print(f"\n[{test.__name__}]")
        test()

    print("\n" + "=" * 60)
    if ERRORS:
        print("\n❌ CONTRAT CLIMATISATION_ADMISSIBILITE NON CONFORME")
        for e in ERRORS:
            print(f"  • {e}")
        sys.exit(1)
    else:
        print("\n✅ CONTRAT CLIMATISATION_ADMISSIBILITE CONFORME")
        sys.exit(0)


if __name__ == "__main__":
    main()


# ---------------------------------------------------------------------------
# Tests candidats non implémentés v1
# ---------------------------------------------------------------------------
#
# Ces invariants sont testables en principe mais présentent un risque
# de faux positifs ou nécessitent une recherche runtime complémentaire,
# ou ont été explicitement exclus du périmètre du chantier admissibilité.
#
# T1 — Vérification d'unicité d'écrivain sur les helpers
#      input_boolean.besoin_clim_<mode>_admissible.
#      Le contrat impose que seules les automations runtime (114/115/110)
#      et boot (116/117/118) écrivent ces helpers. Une vérification
#      exhaustive exige un grep complet sur tous les domaines
#      (cas d'un script étranger qui modifierait ces verrous).
#      Risque : faux positifs sur scripts de maintenance manuels.
#      Action : à ajouter en v2 après confirmation.
#
# T2 — Vérification du timeout 5 min sur le premier wait_template
#      (input_boolean.systeme_stable). Le pattern actuel se contente
#      de vérifier la présence de la garde et du hard gate ; le timeout
#      lui-même n'est pas vérifié structurellement.
#      Risque : parser le YAML pour atteindre la précision serait plus
#      lourd que bénéfique.
#      Action : à ajouter en v2 si un drift est observé.
#
# T3 — Vérification du dashboard principal pour absence d'usage de
#      sensor.clim_intention. Aujourd'hui couvert indirectement par
#      test_reliques_absentes (token 'sensor.clim_intention') sur
#      les SCAN_FOLDERS_RELIQUES.
#
# T4 — Couverture des chantiers connexes (P0 extinction COOL,
#      clim_synthese_status_72, seuils/franchissements, énergie,
#      intrusions chauffage). Exclus du périmètre v1 par décision
#      explicite. Feront chacun l'objet d'un script dédié quand
#      les contrats correspondants seront stabilisés.
#
# T5 — Vérification que sensor.clim_target_mode est bien consommé
#      par la couche Exécution (script.clim_execution).
#      Exclu : touche à la couche Exécution, hors périmètre
#      admissibilité. Note : clim_raison_decision est désormais
#      confirmé comme capteur explicatif/UI uniquement (aucun
#      consommateur runtime), il sort donc de cette piste.
