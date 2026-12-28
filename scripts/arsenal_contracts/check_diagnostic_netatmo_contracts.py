#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Arsenal — Validation contractuelle
Domaine : Diagnostic station meteo Netatmo
Contrat (source normative) : 00_documentation_arsenal/contrats/homekit_diagnostic.md
(« Diagnostic station météo Netatmo », couche observation ; document en v1.5,
invariants vérifiés ici = socle v1.1 du diagnostic — écart de version noté en
résiduel C14 Lot 1A — plus, depuis la v1.5, deux invariants de la politique de
remédiation externe §9.1 portés par les automatisations de station : T10 rattrapage
sur état borné à 24 h, T11 garde « prise allumée » — et, depuis la v1.6, le script
de power-cycle partagé et ses appelants : T12 file d'attente, T13 message selon le
cycle constaté ; depuis la v1.7, T15 rallumage réaffirmé, coupure unique ; depuis la v1.8, T16 une
coupure par silence.)

Le script est partagé avec le pont de volets : T14 vérifie le différé de tir de
son escalade, contrats/pont_idiamant.md §5.2 (R-PONT-11), R-PONT-4 et R-PONT-6.

Le script verifie les invariants testables sans ambiguite du contrat
v1.1, en se restreignant au fichier canonique pour les invariants
structurels, et au repo entier (hors documentation) pour l'invariant
de non-regression du renommage v1.0 -> v1.1.

Dépendance externe : PyYAML (T15, T16).
"""

from __future__ import annotations

import re
import sys
from pathlib import Path

import yaml

# ---------------------------------------------------------------------------
# Racine du repo Arsenal
# ---------------------------------------------------------------------------
# Convention Arsenal : scripts/arsenal_contracts/check_<domaine>_contracts.py
# donc ROOT = parents[2]
ROOT = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# Chemins canoniques (confirmes par recherche runtime)
# ---------------------------------------------------------------------------
CANONICAL_FILE = (
    ROOT
    / "12_template_sensors"
    / "system"
    / "connectivite"
    / "netatmo"
    / "homekit.yaml"
)

TEMPLATE_SENSORS_DIR = ROOT / "12_template_sensors"

# Automatisations de remédiation §9.1 : fichier -> (diagnostic, prise).
REBOOT_DIR = ROOT / "11_automations" / "meteo" / "reboot_station"
REBOOT_AUTOMATIONS = {
    "enfants.yaml": (
        "sensor.diagnostic_netatmo_enfants",
        "switch.prise_chambre_enfants",
    ),
    "salle_de_jeux.yaml": (
        "sensor.diagnostic_netatmo_salle_de_jeux",
        "switch.prise_salle_de_jeux",
    ),
}
DOCUMENTATION_DIR = ROOT / "00_documentation_arsenal"

# Script de power-cycle partagé (R-PONT-5) et escalade du pont de volets.
REBOOT_SCRIPT = ROOT / "10_scripts" / "meteo" / "reboot_station.yaml"
AUTOMATIONS_DIR = ROOT / "11_automations"
ESCALADE_PONT = (
    AUTOMATIONS_DIR
    / "system"
    / "reload_integrations"
    / "homekit_prise_control_escalade.yaml"
)
PRISE_PONT = "switch.prise_palier"

# ---------------------------------------------------------------------------
# Constantes contractuelles
# ---------------------------------------------------------------------------
UNIQUE_IDS = (
    "diagnostic_netatmo_enfants",
    "diagnostic_netatmo_salle_de_jeux",
)

CONTRACT_STATES = ("ok", "muet_ping_ok", "muet_ping_ko")

# Anciens noms v1.0 - interdits dans tout le runtime fonctionnel.
LEGACY_STATES = ("ko_homekit", "ko_reseau")

# Extensions scannees pour la non-regression des anciens noms.
SCANNED_EXTENSIONS = (".yaml", ".yml")

# ---------------------------------------------------------------------------
# Accumulateur d'erreurs
# ---------------------------------------------------------------------------
ERRORS: list[str] = []


def _read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


# ---------------------------------------------------------------------------
# Tests
# ---------------------------------------------------------------------------

def test_canonical_file_exists() -> None:
    """T1 - Le fichier canonique existe."""
    if not CANONICAL_FILE.is_file():
        ERRORS.append(
            f"T1 - Fichier canonique introuvable : "
            f"{CANONICAL_FILE.relative_to(ROOT)}"
        )
        return
    print(f"✔ T1 - Fichier canonique present : "
          f"{CANONICAL_FILE.relative_to(ROOT)}")


def test_unique_ids_present_in_canonical_file() -> None:
    """T2 - Les deux unique_id sont presents dans le fichier canonique."""
    if not CANONICAL_FILE.is_file():
        ERRORS.append("T2 - Saute (T1 a echoue)")
        return
    content = _read(CANONICAL_FILE)
    missing = []
    for uid in UNIQUE_IDS:
        pattern = rf"unique_id\s*:\s*{re.escape(uid)}\b"
        if not re.search(pattern, content):
            missing.append(uid)
    if missing:
        ERRORS.append(
            "T2 - unique_id absent du fichier canonique : "
            + ", ".join(missing)
        )
        return
    print("✔ T2 - Les deux unique_id sont presents dans le fichier canonique")


def test_unique_ids_uniqueness_in_template_sensors() -> None:
    """T3 - Chaque unique_id n'apparait qu'une fois dans 12_template_sensors/."""
    if not TEMPLATE_SENSORS_DIR.is_dir():
        ERRORS.append(
            f"T3 - Dossier introuvable : "
            f"{TEMPLATE_SENSORS_DIR.relative_to(ROOT)}"
        )
        return
    duplicates: dict[str, list[str]] = {uid: [] for uid in UNIQUE_IDS}
    for path in TEMPLATE_SENSORS_DIR.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in SCANNED_EXTENSIONS:
            continue
        content = _read(path)
        for uid in UNIQUE_IDS:
            pattern = rf"unique_id\s*:\s*{re.escape(uid)}\b"
            if re.search(pattern, content):
                duplicates[uid].append(str(path.relative_to(ROOT)))
    failed = False
    for uid, files in duplicates.items():
        if len(files) != 1:
            ERRORS.append(
                f"T3 - unique_id '{uid}' attendu exactement 1 fois dans "
                f"12_template_sensors/, trouve {len(files)} fois : "
                f"{files if files else '[aucun]'}"
            )
            failed = True
    if not failed:
        print("✔ T3 - Unicite du point de definition des deux unique_id")


def test_contract_states_present_in_canonical_file() -> None:
    """T4 - Les trois etats contractuels sont presents dans le fichier canonique."""
    if not CANONICAL_FILE.is_file():
        ERRORS.append("T4 - Saute (T1 a echoue)")
        return
    content = _read(CANONICAL_FILE)
    # On cherche le token isole, pas un sous-token : muet_ping_ok ne doit pas
    # matcher muet_ping_ko et vice-versa. \b suffit car les caracteres alentour
    # sont des espaces ou des sauts de ligne dans le YAML.
    missing = []
    for state in CONTRACT_STATES:
        pattern = rf"(?<![A-Za-z0-9_]){re.escape(state)}(?![A-Za-z0-9_])"
        if not re.search(pattern, content):
            missing.append(state)
    if missing:
        ERRORS.append(
            "T4 - Etat contractuel absent du fichier canonique : "
            + ", ".join(missing)
        )
        return
    print("✔ T4 - Les trois etats contractuels sont presents "
          "(ok, muet_ping_ok, muet_ping_ko)")


def test_no_legacy_state_in_repo() -> None:
    """T5 - Aucune trace des anciens noms d'etats v1.0 dans le repo fonctionnel.

    Scope : tout le repo, en excluant :
      - 00_documentation_arsenal/ (le contrat lui-meme mentionne les anciens
        noms dans son historique §13),
      - le script de tests lui-meme (qui contient les chaines comme donnees).
    """
    if not ROOT.is_dir():
        ERRORS.append(f"T5 - Racine introuvable : {ROOT}")
        return
    this_script = Path(__file__).resolve()
    legacy_hits: list[str] = []
    for path in ROOT.rglob("*"):
        if not path.is_file():
            continue
        if path.suffix.lower() not in SCANNED_EXTENSIONS:
            continue
        try:
            if path.resolve().is_relative_to(DOCUMENTATION_DIR):
                continue
        except AttributeError:
            # Python < 3.9 fallback (rare en CI moderne, mais robuste).
            if str(path.resolve()).startswith(str(DOCUMENTATION_DIR)):
                continue
        if path.resolve() == this_script:
            continue
        content = _read(path)
        for legacy in LEGACY_STATES:
            pattern = rf"(?<![A-Za-z0-9_]){re.escape(legacy)}(?![A-Za-z0-9_])"
            for m in re.finditer(pattern, content):
                line_no = content.count("\n", 0, m.start()) + 1
                legacy_hits.append(
                    f"{path.relative_to(ROOT)}:{line_no} -> '{legacy}'"
                )
    if legacy_hits:
        ERRORS.append(
            "T5 - Anciens noms d'etats v1.0 detectes hors documentation "
            f"({len(legacy_hits)} occurrence(s)) :\n  "
            + "\n  ".join(legacy_hits)
        )
        return
    print("✔ T5 - Aucune trace des anciens noms d'etats (ko_homekit, ko_reseau) "
          "hors documentation")


def test_positive_selection_pattern() -> None:
    """T6 - Le pattern de selection positive §6 est present dans le fichier canonique.

    On verifie la coprésence des trois marqueurs structurels :
      - map('float', default=none)
      - reject('eq', none)
      - count > 0
    Deux occurrences attendues (une par capteur).
    """
    if not CANONICAL_FILE.is_file():
        ERRORS.append("T6 - Saute (T1 a echoue)")
        return
    content = _read(CANONICAL_FILE)
    # Patterns tolerants aux espaces.
    pat_map = re.compile(r"map\(\s*['\"]float['\"]\s*,\s*default\s*=\s*none\s*\)")
    pat_reject = re.compile(r"reject\(\s*['\"]eq['\"]\s*,\s*none\s*\)")
    pat_count = re.compile(r"valides\s*\|\s*count\s*>\s*0")
    n_map = len(pat_map.findall(content))
    n_reject = len(pat_reject.findall(content))
    n_count = len(pat_count.findall(content))
    if n_map < 2 or n_reject < 2 or n_count < 2:
        ERRORS.append(
            "T6 - Selection positive §6 incomplete dans le fichier canonique : "
            f"map('float', default=none)={n_map}, "
            f"reject('eq', none)={n_reject}, "
            f"valides | count > 0={n_count} "
            f"(2 occurrences attendues pour chaque, une par capteur)"
        )
        return
    print("✔ T6 - Selection positive §6 conforme "
          "(float+default=none, reject eq none, count > 0)")


def test_no_negative_selection_antipatterns() -> None:
    """T7 - Aucun anti-pattern §6 dans le fichier canonique.

    Anti-patterns interdits :
      - reject('equalto', 'unavailable')   (exclusion partielle)
      - 'unavailable' not in preuves
      - 'unknown' not in preuves
    """
    if not CANONICAL_FILE.is_file():
        ERRORS.append("T7 - Saute (T1 a echoue)")
        return
    content = _read(CANONICAL_FILE)
    bad_patterns = {
        "reject('equalto', 'unavailable')": re.compile(
            r"reject\(\s*['\"]equalto['\"]\s*,\s*['\"]unavailable['\"]\s*\)"
        ),
        "'unavailable' not in preuves": re.compile(
            r"['\"]unavailable['\"]\s+not\s+in\s+preuves"
        ),
        "'unknown' not in preuves": re.compile(
            r"['\"]unknown['\"]\s+not\s+in\s+preuves"
        ),
    }
    hits = []
    for label, pat in bad_patterns.items():
        if pat.search(content):
            hits.append(label)
    if hits:
        ERRORS.append(
            "T7 - Anti-pattern §6 detecte dans le fichier canonique : "
            + "; ".join(hits)
        )
        return
    print("✔ T7 - Aucun anti-pattern de selection negative (§6)")


def _extract_preuves_blocks(content: str) -> list[str]:
    """Extrait le contenu (entre crochets) de chaque `set preuves = [ ... ]`.

    Retourne la liste des blocs internes, sans les crochets.
    """
    blocks: list[str] = []
    pattern = re.compile(r"set\s+preuves\s*=\s*\[", re.IGNORECASE)
    for m in pattern.finditer(content):
        start = m.end()  # juste apres le [
        depth = 1
        i = start
        while i < len(content) and depth > 0:
            c = content[i]
            if c == "[":
                depth += 1
            elif c == "]":
                depth -= 1
                if depth == 0:
                    blocks.append(content[start:i])
                    break
            i += 1
    return blocks


def test_preuves_only_sensors() -> None:
    """T8 - Les listes 'preuves' ne contiennent que des entites 'sensor.'.

    Contrainte §7 : interdiction de binary_sensor, input_boolean, et plus
    largement de tout actionneur (switch, light, cover) dans les preuves
    de vie. Le ping (binary_sensor.station_meteo_netatmo_*) est legitime
    en branche `elif`, hors bloc preuves : ce test ne le touche pas.
    """
    if not CANONICAL_FILE.is_file():
        ERRORS.append("T8 - Saute (T1 a echoue)")
        return
    content = _read(CANONICAL_FILE)
    blocks = _extract_preuves_blocks(content)
    if len(blocks) < 2:
        ERRORS.append(
            f"T8 - Bloc(s) 'set preuves = [...]' introuvable(s) : "
            f"trouve {len(blocks)}, 2 attendus"
        )
        return
    # Pattern : on capture toute reference du type states('<domaine>.xxx')
    # et on verifie que le domaine est 'sensor'.
    forbidden_domains = (
        "binary_sensor",
        "input_boolean",
        "switch",
        "light",
        "cover",
        "input_select",
        "input_text",
    )
    violations: list[str] = []
    entity_ref = re.compile(
        r"states\(\s*['\"]([a-z_]+)\.([a-zA-Z0-9_]+)['\"]\s*\)"
    )
    for idx, block in enumerate(blocks, start=1):
        for m in entity_ref.finditer(block):
            domain, name = m.group(1), m.group(2)
            if domain != "sensor":
                violations.append(
                    f"bloc preuves #{idx} : {domain}.{name} "
                    f"(domaine interdit, §7)"
                )
            if domain in forbidden_domains:
                # Garde-fou explicite pour la lisibilite des messages.
                pass
    if violations:
        ERRORS.append(
            "T8 - Entites non-sensor detectees dans les listes preuves "
            f"(§7) : {'; '.join(violations)}"
        )
        return
    print(f"✔ T8 - Les {len(blocks)} listes 'preuves' ne contiennent "
          "que des entites 'sensor.'")


def test_ping_in_elif_branch() -> None:
    """T9 - Le ping intervient en branche elif, apres le test sur les preuves.

    Test structurel minimal §8 : on verifie que dans chaque bloc state,
    on observe la sequence :
        if valides | count > 0
        ...
        elif is_state('binary_sensor.station_meteo_netatmo_<N>', 'on')
    sans `and` qui combinerait preuves et ping dans une meme condition.

    Ce test n'est pas un parseur Jinja. Il verifie une forme observable
    minimale, conformement au §8 du contrat.
    """
    if not CANONICAL_FILE.is_file():
        ERRORS.append("T9 - Saute (T1 a echoue)")
        return
    content = _read(CANONICAL_FILE)

    # Sequence attendue (DOTALL pour traverser les sauts de ligne).
    seq_pattern = re.compile(
        r"if\s+valides\s*\|\s*count\s*>\s*0"
        r".*?"
        r"elif\s+is_state\(\s*['\"]binary_sensor\.station_meteo_netatmo_\d+['\"]\s*,\s*['\"]on['\"]\s*\)",
        re.DOTALL,
    )
    matches = seq_pattern.findall(content)
    if len(matches) < 2:
        ERRORS.append(
            f"T9 - Sequence §8 (if valides... elif is_state(ping...)) "
            f"trouvee {len(matches)} fois, 2 attendues "
            f"(une par capteur)"
        )
        return

    # Garde-fou anti-combinaison : aucune occurrence de
    # `is_state('binary_sensor.station_meteo_netatmo_...` ne doit etre
    # combinee a `valides | count` via un `and` dans la meme expression
    # ouverte par `{% if ... %}`.
    combined_pattern = re.compile(
        r"\{%\s*if\s+[^%]*valides[^%]*\band\b[^%]*is_state\(\s*['\"]binary_sensor\.station_meteo_netatmo",
        re.DOTALL,
    )
    if combined_pattern.search(content):
        ERRORS.append(
            "T9 - Combinaison interdite §8 detectee : `valides ... and "
            "is_state(binary_sensor.station_meteo_netatmo...)` dans un "
            "meme `if`"
        )
        return
    print("✔ T9 - Ordre logique §8 : ping en branche elif, "
          "non combine avec les preuves")


def _section(content: str, start: str, end: str) -> str:
    """Bloc YAML entre deux cles de premier niveau d'automatisation."""
    m = re.search(
        rf"^\s*{start}:\s*$(.*?)^\s*{end}:\s*$",
        content,
        re.DOTALL | re.MULTILINE,
    )
    return m.group(1) if m else ""


def test_reboot_rattrapage_sur_etat() -> None:
    """T10 - §9.1 v1.5 : rattrapage sur etat, gardes dans le gabarit, borne 24 h.

    Chaque automatisation de station porte un declencheur `template`
    d'id `rattrapage`, temporise a 30 min, dont le gabarit exige la
    station muette ET toutes les gardes (dont la prise allumee) ; une
    condition borne ce declencheur a une impulsion par 24 h via
    `last_triggered`. Forme observable minimale, pas un parseur Jinja.
    """
    for name, (diag, prise) in REBOOT_AUTOMATIONS.items():
        path = REBOOT_DIR / name
        if not path.is_file():
            ERRORS.append(f"T10 - Automatisation introuvable : {path}")
            continue
        content = _read(path)
        triggers = _section(content, "trigger", "condition")
        m = re.search(
            r"-\s*platform:\s*template\s*\n(.*?)\bid:\s*rattrapage\b",
            triggers,
            re.DOTALL,
        )
        if not m:
            ERRORS.append(f"T10 - {name} : declencheur template 'rattrapage' absent")
            continue
        bloc = m.group(1)
        requis = (
            diag,
            "muet_ping_ko",
            "muet_ping_ok",
            "is_state('input_boolean.systeme_stable', 'on')",
            "is_state('input_boolean.reboot_box_en_cours', 'off')",
            "is_state('binary_sensor.acces_externe', 'on')",
            "is_state('binary_sensor.panne_secteur_en_cours', 'off')",
            f"is_state('{prise}', 'on')",
            'for: "00:30:00"',
        )
        manquants = [r for r in requis if r not in bloc]
        if manquants:
            ERRORS.append(
                f"T10 - {name} : gabarit 'rattrapage' incomplet, manque {manquants}"
            )
            continue
        conditions = _section(content, "condition", "action")
        if not (
            "trigger.id != 'rattrapage'" in conditions
            and "last_triggered" in conditions
            and "86400" in conditions
        ):
            ERRORS.append(
                f"T10 - {name} : borne 24 h du rattrapage absente des conditions"
            )
            continue
    if not any(e.startswith("T10") for e in ERRORS):
        print("✔ T10 - Rattrapage sur etat present et borne (2 stations)")


def test_reboot_garde_prise_allumee() -> None:
    """T11 - §9.1 v1.5 : la remediation n'agit que sur une prise allumee.

    Une prise eteinte est une coupure volontaire ; script.reboot_netatmo
    la rallumerait. La garde vit dans les conditions de l'automatisation
    (donc aucune notification sur abstention), pas dans le script partage.
    """
    for name, (_diag, prise) in REBOOT_AUTOMATIONS.items():
        path = REBOOT_DIR / name
        if not path.is_file():
            ERRORS.append(f"T11 - Automatisation introuvable : {path}")
            continue
        conditions = _section(_read(path), "condition", "action")
        garde = re.compile(
            rf"-\s*condition:\s*state\s*\n\s*entity_id:\s*{re.escape(prise)}\s*\n"
            r"\s*state:\s*['\"]on['\"]"
        )
        if not garde.search(conditions):
            ERRORS.append(f"T11 - {name} : garde '{prise} = on' absente des conditions")
    if not any(e.startswith("T11") for e in ERRORS):
        print("✔ T11 - Garde prise allumee presente (2 stations)")


def _code(path: Path) -> str:
    """Texte YAML sans les lignes de commentaire."""
    return re.sub(r"(?m)^\s*#.*\n?", "", _read(path)) if path.is_file() else ""


def test_script_partage_en_file() -> None:
    """T12 - §9.1 v1.6 : script partagé en file, une place par appelant.

    En `mode: single`, le second de deux appels simultanés est perdu sans
    erreur pour l'appelant, qui annonce un redémarrage jamais fait.
    """
    code = _code(REBOOT_SCRIPT)
    appelants = [
        p for p in sorted(AUTOMATIONS_DIR.rglob("*.yaml"))
        if "script.reboot_netatmo" in _code(p)
    ]
    maximum = re.search(r"(?m)^  max:\s*(\d+)\s*$", code)
    if not re.search(r"(?m)^  mode:\s*queued\s*$", code):
        ERRORS.append("T12 - script.reboot_netatmo : `mode: queued` attendu")
    elif not maximum or int(maximum.group(1)) < len(appelants):
        ERRORS.append(
            f"T12 - script.reboot_netatmo : `max` absent ou inférieur au "
            f"nombre d'appelants ({len(appelants)})"
        )
    else:
        print(f"✔ T12 - Script partagé en file ({len(appelants)} appelants)")


def test_message_selon_cycle_constate() -> None:
    """T13 - §9.1 v1.6 : aucun redémarrage annoncé sans cycle constaté.

    Le script seul peut voir la prise à `off` : il lit ce constat entre la
    coupure et le rallumage, et le rend à l'appelant.
    """
    ko = False
    script = _code(REBOOT_SCRIPT)
    if not re.search(
        r"switch\.turn_off.*_coupee: \"\{\{ is_state\(_switch, 'off'\) \}\}\".*switch\.turn_on"
        r".*cycle_constate: \"\{\{ _coupee and is_state\(_switch, 'on'\) \}\}\""
        r".*- stop:.*response_variable: compte_rendu",
        script,
        re.DOTALL,
    ):
        ko = True
        ERRORS.append(
            "T13 - script.reboot_netatmo : `cycle_constate` (prise vue à off avant "
            "le rallumage, puis à on) doit être rendu à l'appelant"
        )
    for path in (*(REBOOT_DIR / n for n in REBOOT_AUTOMATIONS), ESCALADE_PONT):
        _, _, suite = _code(path).partition("script.reboot_netatmo")
        textes = re.search(r"titre:(.*?)message:(.*)", suite, re.DOTALL)
        if (
            "response_variable: reboot\n" not in suite
            or 'cycle_constate: "{{ reboot.cycle_constate | default(false) }}"' not in suite
            or not textes
            or not all("if cycle_constate" in bloc for bloc in textes.groups())
        ):
            ko = True
            ERRORS.append(
                f"T13 - {path.name} : titre et message doivent dépendre du cycle "
                "constaté par le script"
            )
    if not ko:
        print("✔ T13 - Messages selon le cycle constaté (3 appelants)")


def _etapes(noeud, dans_boucle: bool = False):
    """Étapes d'une séquence, à toute profondeur, avec leur appartenance à une boucle."""
    if isinstance(noeud, list):
        for x in noeud:
            yield from _etapes(x, dans_boucle)
    elif isinstance(noeud, dict):
        yield noeud, dans_boucle
        for cle, valeur in noeud.items():
            yield from _etapes(valeur, dans_boucle or cle == "repeat")


def test_rallumage_reaffirme() -> None:
    """T15 - §9.1 v1.7 : rallumage répété jusqu'au constat, coupure unique.

    Un ordre de rallumage perdu laisserait éteint un équipement qu'Arsenal a
    lui-même coupé. Seul le rallumage se répète, cinq fois au plus. Une prise
    éteinte par quelqu'un pendant l'attente dans la file n'est pas touchée.
    """
    script = (yaml.safe_load(_read(REBOOT_SCRIPT)) or {}).get("reboot_netatmo") or {}
    etapes = list(_etapes(script.get("sequence") or []))

    def ordres(service: str) -> list:
        return [(e, b) for e, b in etapes if service in (e.get("service"), e.get("action"))]

    ecarts = []
    coupures, rallumages = ordres("switch.turn_off"), ordres("switch.turn_on")
    if [b for _, b in coupures] != [False]:
        ecarts.append("une coupure et une seule, hors de toute boucle")
    if [b for _, b in rallumages] != [True]:
        ecarts.append("un seul ordre de rallumage, dans la boucle")
    elif rallumages[0][0].get("continue_on_error") is not True:
        ecarts.append("un rallumage en erreur doit être répété (`continue_on_error: true`)")
    boucles = [e["repeat"] for e, _ in etapes if isinstance(e.get("repeat"), dict)]
    fin = "{{ is_state(_switch, 'on') or repeat.index >= 5 }}"
    if len(boucles) != 1 or boucles[0].get("until") != fin:
        ecarts.append(f"boucle unique, terminée par `{fin}`")
    elif not any("wait_template" in e and e.get("timeout") == "00:00:10"
                 for e in boucles[0].get("sequence") or []):
        ecarts.append("attente du constat (10 s) absente de la boucle")
    refus = {"condition": "template",
             "value_template": "{{ not (_allumee_a_l_appel and is_state(_switch, 'off')) }}"}
    avant_coupure = [e for e, _ in etapes[:[e for e, _ in etapes].index(coupures[0][0])]] if coupures else []
    if (script.get("variables") or {}).get("_allumee_a_l_appel") != "{{ is_state(_switch, 'on') }}" \
            or refus not in avant_coupure:
        ecarts.append("une prise éteinte pendant l'attente dans la file ne doit pas être touchée")
    if ecarts:
        ERRORS.append(f"T15 - {REBOOT_SCRIPT.name} : {ecarts}")
    else:
        print("✔ T15 - Rallumage réaffirmé, 5 ordres au plus, coupure unique")


def test_une_coupure_par_silence() -> None:
    """T16 - §9.1 v1.8 : une seule coupure par silence.

    Après l'impulsion, l'exécution attend, sans limite de durée, 2 min de
    mesures revenues ; une transition est refusée tant qu'elle attend. Le mode
    `restart` laisse au seul rattrapage le droit de remplacer cette attente.
    """
    for name, (diag, _prise) in REBOOT_AUTOMATIONS.items():
        ecarts = []
        automatisation = (yaml.safe_load(_read(REBOOT_DIR / name)) or [{}])[0]
        if automatisation.get("mode") != "restart":
            ecarts.append("`mode: restart` attendu")
        gabarits = [" ".join(str(c.get("value_template", "")).split())
                    for c in automatisation.get("condition") or [] if "enabled" not in c]
        if not any(g.startswith(
                "{% if trigger.id != 'rattrapage' %} "
                "{{ state_attr(this.entity_id, 'current') | int(0) == 0 }} {% else %}")
                for g in gabarits):
            ecarts.append("transition non refusée pendant l'attente du retour")
        etapes = automatisation.get("action") or [{}]
        fin = (f"{{{{ is_state('{diag}', 'ok') and now() - states.{diag}.last_changed "
               ">= timedelta(minutes=2) }}")
        if set(etapes[-1]) != {"wait_template"} or (
                " ".join(etapes[-1]["wait_template"].split()) != fin):
            ecarts.append(f"dernière étape : attente sans limite de `{fin}`")
        messages = [e for e in etapes if e.get("action") == "script.notification_envoyer"]
        if not messages or any(e.get("continue_on_error") is not True for e in messages):
            ecarts.append("une notification en erreur ferait sauter l'attente")
        if ecarts:
            ERRORS.append(f"T16 - {name} : {ecarts}")
    if not any(e.startswith("T16") for e in ERRORS):
        print("✔ T16 - Une coupure par silence (2 stations)")


def test_escalade_pont_differee() -> None:
    """T14 - pont_idiamant.md §5.2 : une garde fausse diffère le tir unique.

    Les gardes vivent dans une attente bornée, jamais dans un bloc
    `condition:` d'automatisation : le palier n'est franchi qu'une fois
    par épisode, un tir écarté y serait perdu.
    """
    code = _code(ESCALADE_PONT)
    ecarts = []
    if re.search(r"(?m)^  conditions?:", code):
        ecarts.append("bloc `condition:` de tête interdit (tir perdu)")
    avant, _, _ = code.partition("script.reboot_netatmo")
    attente = re.search(
        r"wait_template:(.*?)timeout:\s*\"(\d+):.*?continue_on_timeout:\s*false(.*)",
        avant,
        re.DOTALL,
    )
    if not attente:
        ecarts.append("attente bornée, sans suite à l'expiration, absente avant le tir")
    else:
        requis = (
            "tentatives <= 1",
            "tentatives >= 5",
            "is_state('input_boolean.systeme_stable', 'on')",
            "is_state('binary_sensor.panne_secteur_en_cours', 'off')",
            f"states('{PRISE_PONT}') not in ['unknown', 'unavailable']",
            f"now() - states['{PRISE_PONT}'].last_changed >= timedelta(minutes=10)",
            "is_state('binary_sensor.indisponibilite_franche_homekit_prise_control', 'on')",
            "is_state('binary_sensor.echec_configuration_homekit_prise_control', 'on')",
        )
        ecarts += [f"attente sans « {r} »" for r in requis if r not in attente.group(1)]
        if not re.search(r"above:\s*1\s*\n\s*below:\s*5\b", attente.group(3)):
            ecarts.append("épisode non revérifié entre l'attente et le tir")
    if code.count("script.reboot_netatmo") != 1:
        ecarts.append("un tir et un seul (R-PONT-4)")
    if re.search(r"input_number\.(set_value|increment|decrement)", code):
        ecarts.append("compteur modifié par l'escalade (R-PONT-4)")
    if "acces_externe" in code:
        ecarts.append("garde WAN interdite (R-PONT-6)")
    if ecarts:
        ERRORS.append(f"T14 - {ESCALADE_PONT.name} : {ecarts}")
    else:
        print("✔ T14 - Escalade du pont : tir unique, différé et borné")


# ---------------------------------------------------------------------------
# Orchestration
# ---------------------------------------------------------------------------
TESTS = (
    test_canonical_file_exists,
    test_unique_ids_present_in_canonical_file,
    test_unique_ids_uniqueness_in_template_sensors,
    test_contract_states_present_in_canonical_file,
    test_no_legacy_state_in_repo,
    test_positive_selection_pattern,
    test_no_negative_selection_antipatterns,
    test_preuves_only_sensors,
    test_ping_in_elif_branch,
    test_reboot_rattrapage_sur_etat,
    test_reboot_garde_prise_allumee,
    test_script_partage_en_file,
    test_message_selon_cycle_constate,
    test_escalade_pont_differee,
    test_rallumage_reaffirme,
    test_une_coupure_par_silence,
)


def main() -> int:
    print("Arsenal — Validation contractuelle : Diagnostic Netatmo (v1.8)")
    print(f"ROOT = {ROOT}")
    print()
    for test in TESTS:
        test()
    print()
    if ERRORS:
        print("❌ CONTRAT DIAGNOSTIC_NETATMO NON CONFORME")
        for err in ERRORS:
            print(f"  - {err}")
        return 1
    print("✅ CONTRAT DIAGNOSTIC_NETATMO CONFORME")
    return 0


if __name__ == "__main__":
    sys.exit(main())