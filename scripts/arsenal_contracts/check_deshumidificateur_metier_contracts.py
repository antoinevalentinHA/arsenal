#!/usr/bin/env python3
"""
Arsenal — Validation contractuelle : Déshumidificateur — Métier
Contrat (source normative) : 00_documentation_arsenal/contrats/deshumidificateur/deshumidificateur.md
Convergence : 00_documentation_arsenal/contrats/deshumidificateur/autorite_de_domaine.md (§4)
"""
from pathlib import Path
import re
import sys

import yaml

DOMAIN = "DESHUMIDIFICATEUR METIER"
ROOT = Path(__file__).resolve().parents[2]
ERRORS = []


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def yaml_files(base: Path):
    if not base.exists():
        return []
    return [p for p in base.rglob("*.yaml") if p.is_file()]


def without_full_line_comments(text: str) -> str:
    return "\n".join(
        line for line in text.splitlines()
        if not line.lstrip().startswith("#")
    )


def require_file(relative: str) -> Path:
    path = ROOT / relative
    if not path.is_file():
        ERRORS.append(f"Fichier manquant : {relative}")
    return path


def contains_unique_id(entity_id: str, scope: Path) -> bool:
    pattern = re.compile(rf"unique_id\s*:\s*{re.escape(entity_id)}\b")
    return any(pattern.search(read(path)) for path in yaml_files(scope))


def contains_mapping_key(entity_id: str) -> bool:
    pattern = re.compile(rf"^\s*{re.escape(entity_id)}\s*:", re.MULTILINE)
    return any(pattern.search(read(path)) for path in yaml_files(ROOT))


def assert_ok(condition: bool, message: str):
    if not condition:
        ERRORS.append(message)


def test_contract_entities_declared():
    template_scopes = [
        ROOT / "12_template_sensors/deshumidificateur",
        ROOT / "12_template_sensors/system/integrite_reglages",
    ]

    expected_template_entities = [
        "deshumidificateur_actif",
        "critere_deshumidification_cave",
        "critere_deshumidification_ha_cave",
        "deshumidificateur_cave_demarrage_recommande",
        "deshumidificateur_conformite_execution",
        "parametres_invalides_deshumidificateur",
    ]

    expected_mapping_entities = [
        "deshumidificateur_delai_min_redemarrage",
        "deshumidificateur_duree_mini_cycle",
        "deshumidificateur_cycle",
        "deshumidificateur_blocage_redemarrage",
    ]

    for entity_id in expected_template_entities:
        assert_ok(
            any(
                contains_unique_id(entity_id, scope)
                for scope in template_scopes
            ),
            f"Template sensor/binary_sensor non declare par unique_id : {entity_id}",
        )

    for entity_id in expected_mapping_entities:
        assert_ok(
            contains_mapping_key(entity_id),
            f"Helper/timer non declare par cle de mapping : {entity_id}",
        )

    print("✔ entites metier canoniques declarees")


def test_canonical_domain_files_present():
    expected_files = [
        "12_template_sensors/deshumidificateur/etat.yaml",
        "12_template_sensors/deshumidificateur/demarrage_recommande.yaml",
        "12_template_sensors/deshumidificateur/criteres/humidite_relative.yaml",
        "12_template_sensors/deshumidificateur/criteres/humidite_absolue.yaml",
        "11_automations/deshumidificateur/activation.yaml",
        "11_automations/deshumidificateur/blocage_redemarrage.yaml",
        "11_automations/deshumidificateur/fermeture_cycle.yaml",
    ]

    for relative in expected_files:
        require_file(relative)

    print("✔ fichiers canoniques du domaine presents")


def test_recommendation_is_pure_aggregator():
    path = require_file("12_template_sensors/deshumidificateur/demarrage_recommande.yaml")
    if not path.is_file():
        print("✔ recommandation non testee : fichier absent")
        return

    text = without_full_line_comments(read(path))

    required = [
        "binary_sensor.critere_deshumidification_cave",
        "binary_sensor.critere_deshumidification_ha_cave",
    ]

    forbidden = [
        "sensor.humidite_relative_cave",
        "sensor.humidite_absolue_cave",
        "input_number.cave_rh_cible_on",
        "input_number.cave_rh_cible_off",
        "last_changed",
    ]

    for entity_id in required:
        assert_ok(
            entity_id in text,
            f"Recommandation : critere requis absent : {entity_id}",
        )

    for token in forbidden:
        assert_ok(
            token not in text,
            f"Recommandation : recalcul ou historique interdit detecte : {token}",
        )

    print("✔ recommandation metier limitee aux criteres locaux")


def test_no_last_changed_in_temporal_decision_scope():
    scopes = [
        ROOT / "11_automations/deshumidificateur",
        ROOT / "12_template_sensors/deshumidificateur",
        ROOT / "10_scripts/deshumidificateur",
    ]

    for scope in scopes:
        for path in yaml_files(scope):
            text = without_full_line_comments(read(path))
            if "last_changed" in text:
                ERRORS.append(f"Usage interdit de last_changed : {path.relative_to(ROOT)}")

    print("✔ aucune decision temporelle ne repose sur last_changed")


def test_timers_are_explicitly_used_by_discipline():
    automation_scope = ROOT / "11_automations/deshumidificateur"
    content = "\n".join(without_full_line_comments(read(p)) for p in yaml_files(automation_scope))

    required_tokens = [
        "timer.deshumidificateur_cycle",
        "timer.deshumidificateur_blocage_redemarrage",
        "input_number.deshumidificateur_duree_mini_cycle",
        "input_number.deshumidificateur_delai_min_redemarrage",
    ]

    for token in required_tokens:
        assert_ok(
            token in content,
            f"Discipline temporelle : artefact requis non consomme : {token}",
        )

    print("✔ discipline temporelle portee par helpers et timers explicites")


def test_automations_do_not_write_physical_switch_directly():
    scope = ROOT / "11_automations/deshumidificateur"
    writer_pattern = re.compile(
        r"(?:action|service)\s*:\s*switch\.(?:turn_on|turn_off|toggle)"
        r"[\s\S]{0,300}?"
        r"entity_id\s*:\s*switch\.deshumidificateur",
        re.MULTILINE,
    )

    for path in yaml_files(scope):
        text = without_full_line_comments(read(path))
        if writer_pattern.search(text):
            ERRORS.append(
                f"Pilotage materiel direct interdit depuis automation : {path.relative_to(ROOT)}"
            )

    print("✔ automations metier sans pilotage direct du switch physique")


def test_convergence_part_sur_des_fronts():
    """Démarrage : passage de `systeme_stable` à `on` tenu 5 min, jamais une attente
    lancée au démarrage (l'entité est restaurée à `on`). Retour de disponibilité, tenu
    2 min : commande présente, aucune transaction en cours, écart constaté, aucun échec
    déjà qualifié, politique complète. Mesure lisible exigée dans les deux cas. Le gel
    survit au redémarrage. L'écrivain conclut toujours par le guard."""
    path = require_file("11_automations/deshumidificateur/convergence_boot.yaml")
    if not path.is_file():
        return
    auto = yaml.safe_load(read(path))[0]

    def liste(valeur):
        return valeur if isinstance(valeur, list) else [] if valeur is None else [valeur]

    def actif(noeud):
        return noeud.get("enabled", True) is True

    def sous(noeud):
        return [c for c in liste((noeud or {}).get("conditions")) if actif(c)]

    def choisir(conditions, genre):
        return [c for c in conditions if c.get("condition") == genre]

    def gabarits(conditions):
        return " ".join(str(c.get("value_template", "")) for c in choisir(conditions, "template"))

    def etat(conditions, entite, valeur, duree=None):
        return any(
            c.get("entity_id") == entite and c.get("state") == valeur and c.get("for") == duree
            for c in choisir(conditions, "state"))

    def sans_echec(cible):
        return (r"and not \(is_state\('input_text\.deshum_guard_last_verdict', 'not_confirmed'\)"
                r"\s+and is_state\('input_text\.deshum_guard_last_expected_state', " + cible + r"\)\)")

    declencheurs = [t for t in liste(auto.get("trigger", auto.get("triggers"))) if actif(t)]
    communes = [c for c in liste(auto.get("condition", auto.get("conditions"))) if actif(c)]
    actions = str(auto.get("action", auto.get("actions")))

    assert_ok(
        any(liste(t.get("entity_id")) == ["input_boolean.systeme_stable"]
            and t.get("to") == "on" and t.get("for") == "00:05:00" for t in declencheurs)
        and not any(t.get("event") == "start" for t in declencheurs)
        and "input_boolean.systeme_stable" not in actions,
        "Convergence : le démarrage doit partir du passage de systeme_stable à on, tenu 5 min",
    )

    retours = [
        t for t in declencheurs
        if {"unavailable", "unknown"} <= set(liste(t.get("from")))
        and {"unavailable", "unknown"} <= set(liste(t.get("not_to")))
    ]
    assert_ok(
        {e for t in retours for e in liste(t.get("entity_id"))}
        == {"switch.deshumidificateur", "sensor.prise_deshumidificateur_power"},
        "Convergence : le retour de la commande ET de la mesure doit la déclencher",
    )
    assert_ok(
        all(t.get("for") == "00:02:00" for t in retours),
        "Convergence : le retour doit tenir 2 min (la prise republie sa dernière valeur)",
    )

    # Gardes communes aux deux déclencheurs.
    assert_ok(
        etat(communes, "input_boolean.systeme_stable", "on"),
        "Convergence : garde systeme_stable absente",
    )
    assert_ok(
        any(str(c.get("value_template", "")).strip()
            == "{{ is_number(states('sensor.prise_deshumidificateur_power')) }}"
            for c in choisir(communes, "template")),
        "Convergence : aucune action sans mesure lisible, y compris au démarrage",
    )

    # Démarrage, OU retour de disponibilité avec toutes ses gardes.
    voies = [v for c in choisir(communes, "or") for v in sous(c)]
    retour = [v for v in voies if v.get("condition") == "and"]
    assert_ok(
        len(voies) == 2 and len(retour) == 1
        and [v.get("id") for v in choisir(voies, "trigger")] == ["demarrage"],
        "Convergence : seules voies admises, le démarrage et le retour de disponibilité gardé",
    )
    gardes = sous(retour[0]) if retour else []
    assert_ok(
        etat(gardes, "input_boolean.systeme_stable", "on", "00:05:00"),
        "Convergence : un retour pendant les 5 min du démarrage ne doit pas agir",
    )
    for motif, sens in (
        (r"\{\{ states\('switch\.deshumidificateur'\) not in \['unavailable', 'unknown'\]",
         "commande disponible"),
        (r"and is_state\('script\.set_deshumidificateur_state', 'off'\)",
         "aucune transaction en cours"),
    ):
        assert_ok(
            re.search(motif, gabarits(gardes)) is not None,
            f"Convergence : garde absente au retour de disponibilité : {sens}",
        )

    assert_ok(
        etat(gardes, "input_select.deshumidificateur_titulaire_autorite", "automatique"),
        "Convergence : en manuel, un retour ne doit rien commander (geste au bouton respecté)",
    )

    motifs = [m for c in choisir(gardes, "or") for m in sous(c)]
    besoin = [m for m in motifs if m.get("condition") == "and"]
    assert_ok(
        len(motifs) == 2 and len(besoin) == 1
        and re.search(
            r"cible in \['on', 'off'\]\s+and cible != states\('binary_sensor\.deshumidificateur_actif'\)"
            r"\s+" + sans_echec("cible"), gabarits(motifs)) is not None,
        "Convergence : au retour, agir sur un écart constaté et sans échec déjà qualifié",
    )
    besoin = sous(besoin[0]) if besoin else []
    assert_ok(
        etat(besoin, "binary_sensor.deshumidificateur_cave_demarrage_recommande", "on", "00:05:00")
        and etat(besoin, "timer.deshumidificateur_blocage_redemarrage", "idle")
        and re.search(
            r"is_state\('binary_sensor\.deshumidificateur_actif', 'off'\)\s+" + sans_echec("'on'"),
            gabarits(besoin)) is not None,
        "Convergence : un besoin sans décision suit les exigences de l'activation ordinaire",
    )
    # Démarrage et retour : même politique, l'état réel n'est jamais recopié.
    producteur = yaml.safe_load(read(require_file(
        "10_scripts/deshumidificateur/converger_auto.yaml")))["deshumidificateur_converger_auto"]
    assert_ok(
        "fields" not in producteur and "contexte" not in actions
        and producteur["sequence"][0]["variables"].get("decision") == (
            "{% if R not in ['on', 'off'] or A not in ['on', 'off'] %}none"
            "{% elif R == 'on' %}{% if A == 'on' or blocage_idle %}on{% else %}off{% endif %}"
            "{% else %}{% if A == 'off' or cycle_idle %}off{% else %}on{% endif %}{% endif %}"),
        "Convergence : politique complète unique, durées minimales comprises, au démarrage comme au retour",
    )

    gel = yaml.safe_load(read(require_file("08_timers/deshumidificateur/blocage.yaml")))
    assert_ok(
        gel["deshumidificateur_blocage_redemarrage"].get("restore") is True,
        "Timer de blocage : restore: true requis (le gel doit survivre au redémarrage)",
    )

    ecrivain = without_full_line_comments(
        read(require_file("10_scripts/deshumidificateur/forcer_etat.yaml")))
    assert_ok(
        len(re.findall(r"action: switch\.turn_(?:on|off)\n\s+continue_on_error: true", ecrivain)) == 2,
        "Ecrivain : une erreur de commande doit atteindre le guard (continue_on_error)",
    )
    refus = [c for etape in yaml.safe_load(ecrivain)["set_deshumidificateur_state"]["sequence"]
             for c in etape.get("choose", []) if "stop" in c["sequence"][0]]
    assert_ok(
        any("or not is_number(states('sensor.prise_deshumidificateur_power'))" in gabarits(c["conditions"])
            for c in refus),
        "Ecrivain : aucune commande sans mesure lisible",
    )

    print("✔ convergence declenchee par des fronts, retour de disponibilite garde")


def test_ordre_unique_et_retry_sans_boucle():
    """Application : changement d'état seulement, un attribut ne relance rien. Retry :
    prise ou SwitchBot absent, l'écrivain refuse sans verdict et sa fin relancerait le
    retry sans arrêt. Le retry attend donc le retour tenu 2 min, en automatique
    seulement, puis fait réévaluer la décision."""
    def charger(nom):
        return yaml.safe_load(read(require_file(f"11_automations/deshumidificateur/{nom}.yaml")))[0]

    def normaliser(noeud):
        """Même structure, blancs des gabarits réduits à un seul."""
        if isinstance(noeud, dict):
            return {cle: normaliser(valeur) for cle, valeur in noeud.items()}
        if isinstance(noeud, list):
            return [normaliser(valeur) for valeur in noeud]
        return " ".join(noeud.split()) if isinstance(noeud, str) else noeud

    etats = [t for t in charger("application")["trigger"] if t["platform"] == "state"]
    assert_ok(
        len(etats) == 1 and "to" in etats[0] and etats[0]["to"] is None,
        "Application : `to: null` requis, sinon un attribut défait un geste au bouton en manuel",
    )

    mesure = "is_number(states('sensor.prise_deshumidificateur_power'))"
    commande = "states('switch.deshumidificateur')"
    titulaire = "input_select.deshumidificateur_titulaire_autorite"
    for cible, reel in (("on", "off"), ("off", "on")):
        auto = charger(f"retry_{cible}")
        decision = "states('sensor.deshumidificateur_etat_commande')"
        attendu = [
            {"if": [{"condition": "template", "value_template":
                     f"{{{{ not {mesure} or {commande} in ['unknown', 'unavailable'] }}}}"}],
             "then": [
                {"condition": "state", "entity_id": titulaire, "state": "automatique"},
                {"wait_for_trigger": [
                    {"platform": "template", "for": "00:02:00", "value_template":
                     f"{{{{ {mesure} and {commande} not in ['unknown', 'unavailable'] }}}}"},
                    {"platform": "template", "value_template":
                     f"{{{{ {decision} != '{cible}' or not is_state('{titulaire}', 'automatique') }}}}"}]},
                {"condition": "template", "value_template":
                 f"{{{{ {decision} == '{cible}' and is_state('{titulaire}', 'automatique') }}}}"},
                {"action": "script.deshumidificateur_converger_auto", "response_variable": "conv"},
                {"condition": "template", "value_template":
                 f"{{{{ conv.decision == '{cible}' and is_state('binary_sensor.deshumidificateur_actif', '{reel}') }}}}"}]},
        ]
        assert_ok(
            normaliser(auto["action"][:-1]) == attendu,
            f"Retry {cible} : attendre la prise et le SwitchBot (2 min, en automatique), puis réévaluer",
        )
        assert_ok(
            auto["action"][-1].get("action") == "script.set_deshumidificateur_state"
            and auto.get("max_exceeded") == "silent",
            f"Retry {cible} : l'écrivain vient en dernier, une attente en cours reste silencieuse",
        )

    print("✔ un ordre par decision, retry sans boucle quand la prise ou le SwitchBot manque")


def test_test_registry_matches_functions():
    defined = {
        name for name, value in globals().items()
        if name.startswith("test_") and callable(value)
    }
    registered = set(TESTS)

    missing = registered - defined
    extra = defined - registered - {"test_test_registry_matches_functions"}

    if missing:
        ERRORS.append(f"TESTS reference des fonctions inexistantes : {sorted(missing)}")
    if extra:
        ERRORS.append(f"Fonctions de test non referencees dans TESTS : {sorted(extra)}")

    print("✔ registre TESTS coherent")


TESTS = [
    "test_contract_entities_declared",
    "test_canonical_domain_files_present",
    "test_recommendation_is_pure_aggregator",
    "test_no_last_changed_in_temporal_decision_scope",
    "test_timers_are_explicitly_used_by_discipline",
    "test_automations_do_not_write_physical_switch_directly",
    "test_convergence_part_sur_des_fronts",
    "test_ordre_unique_et_retry_sans_boucle",
    "test_test_registry_matches_functions",
]


def main():
    for test_name in TESTS:
        globals()[test_name]()

    if ERRORS:
        print(f"\n❌ CONTRAT {DOMAIN} NON CONFORME")
        for error in ERRORS:
            print(f"- {error}")
        sys.exit(1)

    print(f"\n✅ CONTRAT {DOMAIN} CONFORME.")


if __name__ == "__main__":
    main()