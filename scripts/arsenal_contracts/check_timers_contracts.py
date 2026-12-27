#!/usr/bin/env python3
"""
Arsenal — Validation contractuelle : Structure — 08_timers
Contrat (source normative) : 00_documentation_arsenal/architecture/00_structure_includes/08_timers.md

Contrôle aussi les consommateurs de `timer.finished` (§ « Échéance tombée
pendant un arrêt ») : l'événement d'un timer arrivé à échéance pendant un arrêt
de Home Assistant n'est vu par aucune automatisation. Une reprise au démarrage
doit exister, ou une exemption motivée.

Usage : check_timers_contracts.py [--selftest]
"""
from pathlib import Path
import json
import re
import sys

import yaml

DOMAIN = "TIMERS"
ROOT = Path(__file__).resolve().parents[2]
TIMERS_DIR = ROOT / "08_timers"
AUTOMATIONS_DIR = ROOT / "11_automations"

# (timer, automatisation consommatrice) -> motif de l'absence de reprise au démarrage.
# Une exemption devenue inutile est signalée sans faire échouer le contrôle.
EXEMPTIONS_REPRISE = {
    ("timer.babysitting", "10090000000008"):
        "sortie de sécurité quotidienne à 05:00 (10090000000001), mêmes conditions",
    ("timer.high_accuracy_securite", "10210000000008"):
        "actif seulement sous alarme armée ; le désarmement coupe la haute précision",
    ("timer.ecs_gardien_post_prelevement", "10250000000005"):
        "consigne haute hors cycle reprise à systeme_stable par 10250000000006",
    ("timer.vacances_longues_ecs", "10250000000032"):
        "limite assumée par contrats/ecs/10_resilience_et_defaillances.md",
    ("timer.fenetre_inertie_chauffe_ecs", "10250000000026"):
        "limite connue : données du cycle non figées et signal de fin non émis pour ce "
        "cycle ; 10250000000021 ne lit ce timer que comme garde",
    ("timer.delai_entree", "10020000000032"):
        "une reprise déclencherait la sirène en différé : décision de sécurité non prise",
    ("timer.chauffage_geoloc_antirebond", "10240000000001"):
        "timer échu : la décision n'est plus retenue ; pas de réévaluation dédiée, "
        "reprise au prochain déclencheur",
    ("timer.ecs_retry", "10250000000030"):
        "retry transactionnel ECS en cours de refonte (chantier C59)",
    ("timer.ecs_cycle_watchdog", "10250000000008"):
        "défaut connu : verrou de cycle conservé après l'arrêt ; correction séparée "
        "dans 10250000000022",
    ("timer.clim_retry", "10030000000108"):
        "défaut connu : aucune reprise propre au retry, seul le watchdog 10030000000106 "
        "peut relancer l'exécution",
    ("timer.zigbee2mqtt_reload_backoff", "10120000000010"):
        "défaut connu : relance non reprise si le pont est encore hors ligne au démarrage",
    ("timer.fenetre_sejour_ouverte_grace", "10170000000011"):
        "défaut connu : grâce non relancée si la fenêtre est restée ouverte ; "
        "correctif proposé, en attente d'arbitrage (contrat ouvertures clos et figé)",
    ("timer.fenetre_chambre_parents_grace", "10170000000013"):
        "défaut connu : grâce non relancée si la fenêtre est restée ouverte ; "
        "correctif proposé, en attente d'arbitrage (contrat ouvertures clos et figé)",
}

ERRORS = []


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def yaml_files(base: Path):
    if not base.exists():
        return []

    return sorted(
        path for path in base.rglob("*.yaml")
        if path.is_file()
    )


def strip_yaml_comments(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines()
        if not line.lstrip().startswith("#")
    )


def add_error(message: str):
    ERRORS.append(message)


def test_timers_directory_exists():
    if not TIMERS_DIR.exists():
        add_error("Dossier 08_timers/ absent.")
    elif not TIMERS_DIR.is_dir():
        add_error("08_timers existe mais n'est pas un dossier.")
    else:
        print("✔ test_timers_directory_exists")


def test_timer_files_are_not_empty():
    files = yaml_files(TIMERS_DIR)

    if not files:
        add_error("Aucun fichier YAML trouvé dans 08_timers/.")
        return

    for path in files:
        if not read_text(path).strip():
            add_error(f"Fichier vide interdit : {path.relative_to(ROOT)}")

    print("✔ test_timer_files_are_not_empty")


def test_timers_use_mapping_declarations():
    for path in yaml_files(TIMERS_DIR):
        text = strip_yaml_comments(read_text(path))

        if re.search(r"^\s*-\s+", text, re.MULTILINE):
            add_error(
                f"Déclaration en liste détectée dans {path.relative_to(ROOT)} ; "
                "les timer doivent être déclarés par clé de mapping."
            )

        if re.search(r"^\s*unique_id\s*:", text, re.MULTILINE):
            add_error(
                f"unique_id détecté dans {path.relative_to(ROOT)} ; "
                "les timer doivent utiliser une clé de mapping, pas unique_id."
            )

    print("✔ test_timers_use_mapping_declarations")


def test_each_declared_timer_has_required_keys():
    timer_pattern = re.compile(
        r"^(?P<id>[a-zA-Z0-9_]+):\n(?P<body>(?:^[ ]{2,}.+\n?)*)",
        re.MULTILINE,
    )

    required_keys = [
        "name",
    ]

    for path in yaml_files(TIMERS_DIR):
        text = strip_yaml_comments(read_text(path))
        declarations = list(timer_pattern.finditer(text))

        if not declarations:
            add_error(
                f"Aucune déclaration timer détectée dans {path.relative_to(ROOT)}."
            )
            continue

        for match in declarations:
            timer_id = match.group("id")
            body = match.group("body")

            for key in required_keys:
                if not re.search(rf"^\s{{2}}{re.escape(key)}\s*:", body, re.MULTILINE):
                    add_error(
                        f"{path.relative_to(ROOT)} : timer.{timer_id} sans clé {key}."
                    )

    print("✔ test_each_declared_timer_has_required_keys")


def test_timer_duration_format_is_valid_when_declared():
    timer_pattern = re.compile(
        r"^(?P<id>[a-zA-Z0-9_]+):\n(?P<body>(?:^[ ]{2,}.+\n?)*)",
        re.MULTILINE,
    )

    duration_line_pattern = re.compile(
        r'^\s{2}duration\s*:\s*(?P<duration>.+?)\s*$',
        re.MULTILINE,
    )

    fixed_duration_pattern = re.compile(
        r'^"?\d+:\d{2}:\d{2}"?$'
    )

    for path in yaml_files(TIMERS_DIR):
        text = strip_yaml_comments(read_text(path))

        for match in timer_pattern.finditer(text):
            timer_id = match.group("id")
            body = match.group("body")

            duration_match = duration_line_pattern.search(body)

            if not duration_match:
                continue

            duration = duration_match.group("duration").split("#", 1)[0].strip()

            if "{{" in duration or "{%" in duration:
                continue

            if not fixed_duration_pattern.match(duration):
                add_error(
                    f"{path.relative_to(ROOT)} : timer.{timer_id} "
                    f"a une durée déclarée non conforme au format HH:MM:SS : {duration}."
                )

    print("✔ test_timer_duration_format_is_valid_when_declared")


def test_no_local_business_logic_or_templates():
    forbidden_patterns = {
        r"\{\{": "template Jinja",
        r"\{%-": "template Jinja",
        r"{%": "template Jinja",
        r"\bstates\s*\(": "lecture d'état Home Assistant",
        r"\bis_state\s*\(": "lecture d'état Home Assistant",
        r"\bstate_attr\s*\(": "lecture d'attribut Home Assistant",
        r"\bnow\s*\(": "calcul temporel",
        r"\btoday_at\s*\(": "calcul temporel",
        r"\bas_datetime\s*\(": "calcul temporel",
        r"\bas_timestamp\s*\(": "calcul temporel",
        r"\btimedelta\s*\(": "calcul temporel",
    }

    for path in yaml_files(TIMERS_DIR):
        text = strip_yaml_comments(read_text(path))

        for pattern, label in forbidden_patterns.items():
            if re.search(pattern, text):
                add_error(
                    f"{label} détecté dans {path.relative_to(ROOT)} ; "
                    "un timer ne doit contenir aucune logique ou calcul local."
                )

    print("✔ test_no_local_business_logic_or_templates")


def test_no_services_or_actions_in_timer_files():
    forbidden_keys = [
        "service",
        "action",
        "condition",
        "trigger",
        "sequence",
        "choose",
        "repeat",
        "delay",
        "wait_template",
        "wait_for_trigger",
    ]

    for path in yaml_files(TIMERS_DIR):
        text = strip_yaml_comments(read_text(path))

        for key in forbidden_keys:
            if re.search(rf"^\s*{re.escape(key)}\s*:", text, re.MULTILINE):
                add_error(
                    f"Clé comportementale '{key}:' détectée dans {path.relative_to(ROOT)} ; "
                    "un timer ne doit pas porter de comportement autonome."
                )

    print("✔ test_no_services_or_actions_in_timer_files")


def test_allowed_top_level_timer_keys_only():
    allowed_child_keys = {
        "name",
        "duration",
        "restore",
        "icon",
    }

    timer_pattern = re.compile(
        r"^(?P<id>[a-zA-Z0-9_]+):\n(?P<body>(?:^[ ]{2,}.+\n?)*)",
        re.MULTILINE,
    )

    child_key_pattern = re.compile(
        r"^\s{2}([a-zA-Z0-9_]+)\s*:",
        re.MULTILINE,
    )

    for path in yaml_files(TIMERS_DIR):
        text = strip_yaml_comments(read_text(path))

        for match in timer_pattern.finditer(text):
            timer_id = match.group("id")
            body = match.group("body")

            for child_match in child_key_pattern.finditer(body):
                key = child_match.group(1)

                if key not in allowed_child_keys:
                    add_error(
                        f"{path.relative_to(ROOT)} : timer.{timer_id} contient "
                        f"une clé non canonique '{key}'."
                    )

    print("✔ test_allowed_top_level_timer_keys_only")


class _Chargeur(yaml.SafeLoader):
    """YAML Home Assistant : les étiquettes (!secret, !include…) sont ignorées."""


_Chargeur.add_multi_constructor("!", lambda chargeur, suffixe, noeud: None)


def _liste(valeur):
    if valeur is None:
        return []
    return valeur if isinstance(valeur, list) else [valeur]


def _declencheurs(automatisation):
    return [d for d in _liste(automatisation.get("triggers") or automatisation.get("trigger"))
            if isinstance(d, dict) and d.get("enabled") is not False]


def _type(declencheur):
    return declencheur.get("trigger") or declencheur.get("platform")


def _s_eveille_au_demarrage(automatisation):
    """Déclenchée après un redémarrage, ou périodiquement."""
    for d in _declencheurs(automatisation):
        if _type(d) == "time_pattern":
            return True
        if _type(d) == "homeassistant" and d.get("event") == "start":
            return True
        if (_type(d) == "state"
                and "input_boolean.systeme_stable" in _liste(d.get("entity_id"))
                and ("to" not in d or {"on", True} & set(_liste(d.get("to"))))):
            return True
    return False


def _relit(automatisation, timer):
    """Le timer est lu ou commandé hors des déclencheurs."""
    corps = json.dumps([automatisation.get(c) for c in (
        "variables", "condition", "conditions", "action", "actions")],
        default=str, ensure_ascii=False)
    return re.search(re.escape(timer) + r"(?![a-z0-9_])", corps) is not None


def _entites_commandees(noeud):
    """Entités visées par les actions (cible ou données), à toute profondeur."""
    trouvees = set()
    if isinstance(noeud, list):
        for element in noeud:
            trouvees |= _entites_commandees(element)
    elif isinstance(noeud, dict):
        if noeud.get("action") or noeud.get("service"):
            for source in (noeud, noeud.get("target"), noeud.get("data")):
                if isinstance(source, dict):
                    trouvees |= {e for e in _liste(source.get("entity_id")) if isinstance(e, str)}
        for valeur in noeud.values():
            trouvees |= _entites_commandees(valeur)
    return trouvees


def _reprend(reprise, consommateur, timer):
    """Relit le timer ET agit sur lui ou sur une entité du consommateur.

    Un timer lu comme simple garde d'une autre fonction n'est pas une reprise.
    """
    def commandees(automatisation):
        return _entites_commandees(
            _liste(automatisation.get("actions") or automatisation.get("action")))

    return _relit(reprise, timer) and bool(
        commandees(reprise) & (commandees(consommateur) | {timer}))


def expirations_sans_reprise(automatisations):
    """Couples (timer, consommateur) dont l'échéance manquée n'est jamais reprise.

    Reprise admise : le consommateur s'éveille lui-même au démarrage, ou une
    autre automatisation s'éveille au démarrage, relit ce timer et agit sur le
    même objet (`_reprend`). C'est un contrôle de présence : l'efficacité de la
    reprise relève des essais.
    """
    reveils = [a for a in automatisations if _s_eveille_au_demarrage(a)]
    couples = []
    for a in automatisations:
        for d in _declencheurs(a):
            if _type(d) != "event" or "timer.finished" not in _liste(d.get("event_type")):
                continue
            for timer in _liste((d.get("event_data") or {}).get("entity_id")) or ["timer.*"]:
                if not any(r is a or _reprend(r, a, timer) for r in reveils):
                    couples.append((timer, str(a.get("id"))))
    return couples


def _automatisations():
    trouvees = []
    for path in yaml_files(AUTOMATIONS_DIR):
        for bloc in _liste(yaml.load(read_text(path), Loader=_Chargeur)):
            if isinstance(bloc, dict):
                trouvees.append(bloc)
    return trouvees


def test_expired_timers_are_recovered_after_restart():
    automatisations = _automatisations()

    if not automatisations:
        add_error("Aucune automatisation lue dans 11_automations/.")
        return

    couples = expirations_sans_reprise(automatisations)

    for timer, consommateur in couples:
        if (timer, consommateur) not in EXEMPTIONS_REPRISE:
            add_error(
                f"{timer} : si l'échéance tombe pendant un arrêt de Home Assistant, "
                f"l'automatisation {consommateur} ne la voit jamais et rien ne la reprend. "
                "Ajouter une reprise sur input_boolean.systeme_stable → on qui relit le "
                "timer, ou une exemption motivée (EXEMPTIONS_REPRISE)."
            )

    for couple in EXEMPTIONS_REPRISE:
        if couple not in couples:
            print(f"ℹ Exemption devenue inutile, à retirer : {couple[0]} ({couple[1]})")

    print("✔ test_expired_timers_are_recovered_after_restart "
          f"({len(set(couples) & set(EXEMPTIONS_REPRISE))} exemptions motivées)")


def selftest():
    """Mutations de la règle de reprise : on ne juge pas avec un juge défectueux."""
    fin = {"platform": "event", "event_type": "timer.finished",
           "event_data": {"entity_id": "timer.a"}}
    stable = {"platform": "state", "entity_id": "input_boolean.systeme_stable", "to": "on"}
    lecture = [{"condition": "state", "entity_id": "timer.a", "state": "idle"}]

    def lever(entite, service="input_boolean.turn_off"):
        return [{"service": service, "target": {"entity_id": entite}}]

    seul = {"id": "1", "trigger": [fin], "action": lever("input_boolean.a")}

    def reprise(declencheur, condition=lecture, action=None):
        return {"id": "2", "trigger": [declencheur], "condition": condition,
                "action": action or lever("input_boolean.a")}

    refuses = {
        "aucune reprise": [seul],
        "réveil sans relecture du timer": [seul, reprise(stable, [])],
        "relecture d'un timer au nom voisin": [seul, reprise(stable, [
            {"condition": "state", "entity_id": "timer.a_bis", "state": "idle"}])],
        "relecture sans réveil": [seul, reprise({**stable, "entity_id": "sensor.x"})],
        "réveil sur systeme_stable → off": [seul, reprise({**stable, "to": "off"})],
        "réveil désactivé": [seul, reprise({**stable, "enabled": False})],
        "timer lu comme simple garde": [seul, reprise(stable, action=lever("switch.b"))],
        "timer cité seulement en déclencheur": [seul, {
            "id": "2", "action": lever("input_boolean.a"), "trigger": [
                stable, {"platform": "state", "entity_id": "timer.a", "to": "active"}]}],
    }
    acceptes = {
        "consommateur éveillé par systeme_stable": [{**seul, "trigger": [fin, stable]}],
        "reprise séparée": [seul, reprise(stable)],
        "reprise qui relance le timer": [
            seul, reprise(stable, action=lever("timer.a", "timer.start"))],
        "reprise au démarrage": [seul, reprise({"trigger": "homeassistant", "event": "start"})],
        "reprise périodique": [seul, reprise({"platform": "time_pattern", "minutes": "/5"})],
        "syntaxe courante": [{"id": "1", "actions": [], "triggers": [
            {**fin, "event_type": ["timer.finished"]}, {**stable, "to": True}]}],
    }
    for nom, cas in refuses.items():
        assert expirations_sans_reprise(cas) == [("timer.a", "1")], f"accepté à tort : {nom}"
    for nom, cas in acceptes.items():
        assert not expirations_sans_reprise(cas), f"refusé à tort : {nom}"
    print(f"✔ selftest : {len(refuses)} mutations refusées, {len(acceptes)} formes acceptées")


def test_test_registry_matches_functions():
    current_module = sys.modules[__name__]

    for test_name in TESTS:
        candidate = getattr(current_module, test_name, None)

        if not callable(candidate):
            add_error(f"TESTS référence une fonction absente : {test_name}")

    print("✔ test_test_registry_matches_functions")


TESTS = [
    "test_timers_directory_exists",
    "test_timer_files_are_not_empty",
    "test_timers_use_mapping_declarations",
    "test_each_declared_timer_has_required_keys",
    "test_timer_duration_format_is_valid_when_declared",
    "test_no_local_business_logic_or_templates",
    "test_no_services_or_actions_in_timer_files",
    "test_allowed_top_level_timer_keys_only",
    "test_expired_timers_are_recovered_after_restart",
    "test_test_registry_matches_functions",
]


def main():
    for test_name in TESTS:
        test_func = globals().get(test_name)

        if not callable(test_func):
            add_error(f"TESTS référence une fonction absente : {test_name}")
            continue

        test_func()

    if ERRORS:
        print(f"\n❌ CONTRAT {DOMAIN} NON CONFORME")
        for error in ERRORS:
            print(f"- {error}")
        sys.exit(1)

    print(f"\n✅ CONTRAT {DOMAIN} CONFORME.")


if __name__ == "__main__":
    if "--selftest" in sys.argv:
        selftest()
    else:
        main()