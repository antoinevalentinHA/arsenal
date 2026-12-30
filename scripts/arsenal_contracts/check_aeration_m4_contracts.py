#!/usr/bin/env python3
# ==========================================================
# 🧠 ARSENAL — CONTRACT CHECK
#     Aération — M4 — Fin blocage horaire
#     Contrat (source normative) : 00_documentation_arsenal/contrats/aeration_blocage_chauffage/m4_fin_blocage/
#     Exception au démarrage     : 00_documentation_arsenal/contrats/aeration_blocage_chauffage/socle_transversal/06_securite_demarrage.md
#
#     Levée du blocage : M4 et la sécurité démarrage sont seuls à couper
#     chauffage_blocage_aeration dans 10_scripts/ et 11_automations/, sans
#     condition interne, et M4 n'est appelé que par le pipeline et par M0.
#     Limite : une cible calculée par gabarit, une zone, un label ou une scène
#     définie ailleurs n'est pas vue.
#
#     --selftest : chaque altération connue de cette règle doit être refusée.
# ==========================================================

import copy
from datetime import datetime, timezone
from pathlib import Path
import re
import sys

import yaml
from jinja2 import Environment, StrictUndefined


ROOT = Path.cwd()
ERRORS: list[str] = []

SCRIPT_FILENAME = "m4_fin_blocage_horaire.yaml"
SCRIPT_ID = "aeration_m4_fin_blocage_horaire"

SCRIPT_M4 = f"script.{SCRIPT_ID}"

PIPELINE_ID = "10010000000023"
SCRIPT_M0_ID = "aeration_m0_recover"
SECURITE_ID = "10010000000022"
BLOCAGE = "input_boolean.chauffage_blocage_aeration"
FIN_BLOCAGE = "input_datetime.chauffage_fin_blocage_aeration"

ANALYSE = "input_datetime.analyse_deltat_disponible"

LEVEES_AUTORISEES = {SCRIPT_ID, SECURITE_ID}
APPELANTS_DE_M4 = {PIPELINE_ID, SCRIPT_M0_ID}
SERVICES_DE_LEVEE = {
    "input_boolean.turn_off",
    "input_boolean.toggle",
    "homeassistant.turn_off",
    "homeassistant.toggle",
    "scene.apply",
}
SERVICES_DE_LANCEMENT = {
    "script.turn_on",
    "script.toggle",
    "homeassistant.turn_on",
    "homeassistant.toggle",
}
# Une étape qui n'a que ces clés s'exécute à coup sûr.
CLES_APPEL = {"action", "service", "alias", "target", "data", "continue_on_error"}

ETATS_REQUIS = {
    (BLOCAGE, "on"),
    ("input_boolean.aeration_episode_en_cours", "off"),
    ("binary_sensor.fenetre_ouverte_maison", "off"),
}
EFFETS_SECURITE = {
    ("input_boolean.turn_off", BLOCAGE),
    ("timer.cancel", "timer.aeration_analyse_delta_t"),
    ("timer.cancel", "timer.aeration_blocage"),
    ("input_boolean.turn_off", "input_boolean.aeration_pipeline_arme"),
    ("input_datetime.set_datetime", FIN_BLOCAGE),
    ("input_datetime.set_datetime", ANALYSE),
}

FORBIDDEN_THERMAL_PATTERNS = [
    "climate.",
    "water_heater.",
    "switch.",
]

FORBIDDEN_SCRIPT_CALLS = [
    "script.aeration_m1",
    "script.aeration_m2",
    "script.aeration_m3",
]


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def find_file(filename: str) -> Path | None:
    candidates = [
        path
        for path in ROOT.rglob(filename)
        if path.is_file()
        and ".git" not in path.parts
    ]

    if not candidates:
        return None

    preferred = [
        path
        for path in candidates
        if "10_scripts" in path.parts and "aeration" in path.parts
    ]

    return preferred[0] if preferred else candidates[0]


def require_contains(text: str, needle: str, label: str) -> None:
    if needle not in text:
        ERRORS.append(f"{label} : contenu attendu absent : {needle}")


def require_regex(text: str, pattern: str, label: str) -> None:
    if not re.search(pattern, text, flags=re.MULTILINE | re.DOTALL):
        ERRORS.append(f"{label} : pattern attendu absent : {pattern}")


def forbid_contains(text: str, needle: str, label: str) -> None:
    if needle in text:
        ERRORS.append(f"{label} : contenu interdit présent : {needle}")


def assert_test_registry_matches_functions() -> None:
    defined = {
        name
        for name, obj in globals().items()
        if callable(obj) and name.startswith("test_")
    }
    registered = set(TESTS)

    missing = registered - defined
    extra = defined - registered

    if missing:
        ERRORS.append(f"TESTS référence des fonctions absentes : {sorted(missing)}")
    if extra:
        ERRORS.append(f"fonctions test_* non référencées dans TESTS : {sorted(extra)}")


SCRIPT_PATH = find_file(SCRIPT_FILENAME)
SCRIPT_TEXT = read(SCRIPT_PATH) if SCRIPT_PATH else ""


def test_m4_script_present() -> None:
    if SCRIPT_PATH is None:
        ERRORS.append(f"script M4 introuvable : {SCRIPT_FILENAME}")
        return

    print("✔ script M4 canonique présent")


def test_m4_script_declared() -> None:
    if SCRIPT_PATH is None:
        return

    require_regex(
        SCRIPT_TEXT,
        rf"^\s*{re.escape(SCRIPT_ID)}\s*:",
        f"{SCRIPT_PATH} : déclaration script",
    )

    print("✔ script M4 déclaré sous clé YAML canonique")


def test_m4_lifts_heating_block() -> None:
    if SCRIPT_PATH is None:
        return

    require_contains(SCRIPT_TEXT, "input_boolean.turn_off", f"{SCRIPT_PATH} : service levée blocage")
    require_contains(
        SCRIPT_TEXT,
        "input_boolean.chauffage_blocage_aeration",
        f"{SCRIPT_PATH} : cible levée blocage",
    )

    print("✔ M4 : levée blocage chauffage présente")


def test_m4_cancels_domain_timers() -> None:
    if SCRIPT_PATH is None:
        return

    require_contains(SCRIPT_TEXT, "timer.cancel", f"{SCRIPT_PATH} : annulation timers")
    require_contains(
        SCRIPT_TEXT,
        "timer.aeration_blocage",
        f"{SCRIPT_PATH} : annulation timer blocage",
    )
    require_contains(
        SCRIPT_TEXT,
        "timer.aeration_analyse_delta_t",
        f"{SCRIPT_PATH} : annulation timer analyse DeltaT",
    )

    print("✔ M4 : annulation explicite des timers présente")


def test_m4_neutralizes_datetime_traces() -> None:
    if SCRIPT_PATH is None:
        return

    require_contains(
        SCRIPT_TEXT,
        "input_datetime.set_datetime",
        f"{SCRIPT_PATH} : service neutralisation datetime",
    )
    require_contains(
        SCRIPT_TEXT,
        "input_datetime.chauffage_fin_blocage_aeration",
        f"{SCRIPT_PATH} : neutralisation fin blocage",
    )
    require_contains(
        SCRIPT_TEXT,
        "input_datetime.analyse_deltat_disponible",
        f"{SCRIPT_PATH} : neutralisation analyse DeltaT",
    )
    require_contains(SCRIPT_TEXT, "00:00:00", f"{SCRIPT_PATH} : sentinelle minuit")
    require_contains(
        SCRIPT_TEXT,
        "now().date().isoformat()",
        f"{SCRIPT_PATH} : date du jour",
    )

    print("✔ M4 : neutralisation des traces datetime conforme")


def test_m4_resets_cycle_artifacts() -> None:
    if SCRIPT_PATH is None:
        return

    require_contains(
        SCRIPT_TEXT,
        "input_number.set_value",
        f"{SCRIPT_PATH} : service neutralisation input_number",
    )
    require_contains(
        SCRIPT_TEXT,
        "input_number.aeration_delta_t_utilise",
        f"{SCRIPT_PATH} : reset DeltaT utilisé",
    )
    require_regex(
        SCRIPT_TEXT,
        r"input_number\.aeration_delta_t_utilise.*?value\s*:\s*0",
        f"{SCRIPT_PATH} : aeration_delta_t_utilise remis à 0",
    )

    print("✔ M4 : neutralisation des artefacts de cycle conforme")


def test_m4_disarms_pipeline_and_suspension() -> None:
    if SCRIPT_PATH is None:
        return

    require_contains(
        SCRIPT_TEXT,
        "input_boolean.aeration_pipeline_arme",
        f"{SCRIPT_PATH} : désarmement pipeline",
    )
    require_contains(
        SCRIPT_TEXT,
        "input_boolean.aeration_suspension_active",
        f"{SCRIPT_PATH} : remise off suspension",
    )

    require_regex(
        SCRIPT_TEXT,
        r"input_boolean\.turn_off.*?input_boolean\.aeration_pipeline_arme",
        f"{SCRIPT_PATH} : pipeline remis off",
    )
    require_regex(
        SCRIPT_TEXT,
        r"input_boolean\.turn_off.*?input_boolean\.aeration_suspension_active",
        f"{SCRIPT_PATH} : suspension remise off",
    )

    print("✔ M4 : désarmement pipeline et suspension conformes")


def test_m4_logbook_absent() -> None:
    if SCRIPT_PATH is None:
        return

    forbid_contains(
        SCRIPT_TEXT,
        "logbook.log",
        f"{SCRIPT_PATH} : logbook volontairement absent",
    )

    print("✔ M4 : absence volontaire de logbook respectée")


def test_m4_forbidden_actions_absent() -> None:
    if SCRIPT_PATH is None:
        return

    forbid_contains(SCRIPT_TEXT, "timer.start", f"{SCRIPT_PATH} : relance timer interdite")

    for call in FORBIDDEN_SCRIPT_CALLS:
        forbid_contains(SCRIPT_TEXT, call, f"{SCRIPT_PATH} : appel script amont interdit")

    for pattern in FORBIDDEN_THERMAL_PATTERNS:
        forbid_contains(SCRIPT_TEXT, pattern, f"{SCRIPT_PATH} : action thermique interdite")

    print("✔ M4 : interdits structurels respectés")


def test_m4_does_not_modify_snapshots() -> None:
    if SCRIPT_PATH is None:
        return

    forbidden_snapshot_patterns = [
        "ref_temp_",
        "t_ref",
        "T_REF",
    ]

    for pattern in forbidden_snapshot_patterns:
        forbid_contains(SCRIPT_TEXT, pattern, f"{SCRIPT_PATH} : modification snapshot T_REF interdite")

    print("✔ M4 : snapshots T_REF non modifiés")


def test_m4_transactional_closure_complete() -> None:
    if SCRIPT_PATH is None:
        return

    required_closure_markers = [
        "input_boolean.chauffage_blocage_aeration",
        "timer.aeration_blocage",
        "timer.aeration_analyse_delta_t",
        "input_datetime.chauffage_fin_blocage_aeration",
        "input_datetime.analyse_deltat_disponible",
        "input_number.aeration_delta_t_utilise",
        "input_boolean.aeration_pipeline_arme",
        "input_boolean.aeration_suspension_active",
    ]

    for marker in required_closure_markers:
        require_contains(SCRIPT_TEXT, marker, f"{SCRIPT_PATH} : clôture transactionnelle")

    print("✔ M4 : clôture transactionnelle complète")


# ==========================================================
# Levée du blocage — M4, et la seule sécurité démarrage
# ==========================================================


class _Chargeur(yaml.SafeLoader):
    """Lit les fichiers Home Assistant sans résoudre !include ni !secret."""


_Chargeur.add_multi_constructor("!", lambda chargeur, suffixe, noeud: None)


def charger_objets() -> list[tuple[str, dict]]:
    """(identifiant, contenu) de chaque script et automation : clé YAML ou `id`."""
    objets = []
    for dossier in ("10_scripts", "11_automations"):
        for path in sorted((ROOT / dossier).rglob("*.yaml")):
            contenu = yaml.load(read(path), _Chargeur)  # noqa: S506 — SafeLoader
            if isinstance(contenu, dict):
                objets += [(str(cle), objet) for cle, objet in contenu.items()]
            elif isinstance(contenu, list):
                objets += [(str(o.get("id") or path.name), o) for o in contenu if isinstance(o, dict)]
    return objets


def _liste(valeur) -> list:
    """Une valeur seule, une liste, ou des entités séparées par des virgules."""
    if isinstance(valeur, str):
        return [v.strip() for v in valeur.split(",")]
    return list(valeur) if isinstance(valeur, (list, tuple, dict)) else []


def appels(noeud) -> list[tuple[str, str]]:
    """Tous les couples (action, entité) ; entité vide si l'action n'en vise aucune."""
    trouves = []
    if isinstance(noeud, list):
        for element in noeud:
            trouves += appels(element)
    elif isinstance(noeud, dict):
        action = noeud.get("action") or noeud.get("service")
        if isinstance(action, str):
            blocs = [b for b in (noeud, noeud.get("target"), noeud.get("data")) if isinstance(b, dict)]
            entites = [e for b in blocs for cle in ("entity_id", "entities") for e in _liste(b.get(cle))]
            trouves += [(action, entite) for entite in entites or [""]]
        for valeur in noeud.values():
            trouves += appels(valeur)
    return trouves


def leve_le_blocage(objet: dict) -> bool:
    return any(a in SERVICES_DE_LEVEE and e in (BLOCAGE, "all") for a, e in appels(objet))


def lance_m4(objet: dict) -> bool:
    return any(a == SCRIPT_M4 or (a in SERVICES_DE_LANCEMENT and e == SCRIPT_M4)
               for a, e in appels(objet))


def ecarts_de_levee(objets: list[tuple[str, dict]]) -> list[str]:
    ecarts = []
    leveurs = {identifiant for identifiant, objet in objets if leve_le_blocage(objet)}
    for identifiant in sorted(leveurs - LEVEES_AUTORISEES):
        ecarts.append(f"{identifiant} coupe {BLOCAGE} : réservé à M4 et à la sécurité démarrage")
    for identifiant in sorted(LEVEES_AUTORISEES - leveurs):
        ecarts.append(f"{identifiant} ne coupe plus {BLOCAGE}")
    for identifiant in sorted({i for i, o in objets if lance_m4(o)} - APPELANTS_DE_M4):
        ecarts.append(f"{identifiant} appelle {SCRIPT_M4} : réservé au pipeline et à M0")
    for identifiant, bloc, juger in ((SCRIPT_ID, "sequence", lambda script: []),
                                     (SECURITE_ID, "action", ecarts_securite)):
        trouves = [objet for i, objet in objets if i == identifiant]
        if len(trouves) != 1:
            ecarts.append(f"{len(trouves)} définitions de {identifiant}, une seule attendue")
            continue
        ecarts += [f"{identifiant} : {e}" for e in ecarts_d_execution(_bloc(trouves[0], bloc))]
        ecarts += juger(trouves[0])
    return ecarts


def _cle(objet: dict, nom: str) -> str:
    """Home Assistant accepte `trigger` et `triggers`, `condition` et `conditions`…"""
    return f"{nom}s" if f"{nom}s" in objet else nom


def _bloc(objet: dict, nom: str) -> list:
    contenu = objet.get(_cle(objet, nom)) or []
    return contenu if isinstance(contenu, list) else [contenu]


def ecarts_d_execution(etapes: list) -> list[str]:
    """Chaque étape s'exécute à coup sûr, et les échéances repassent à minuit (socle 04)."""
    ecarts = []
    for etape in etapes:
        if not (isinstance(etape, dict) and (etape.get("action") or etape.get("service"))
                and etape.get("enabled", True) is True and set(etape) - {"enabled"} <= CLES_APPEL):
            cles = sorted(etape) if isinstance(etape, dict) else etape
            ecarts.append(f"étape conditionnelle, différée, désactivée ou inconnue : {cles}")
            continue
        for action, entite in appels(etape):
            if action != "input_datetime.set_datetime" or entite not in (FIN_BLOCAGE, ANALYSE):
                continue
            gabarit = str((etape.get("data") or {}).get("datetime"))
            try:
                rendu = Environment(undefined=StrictUndefined).from_string(gabarit).render(
                    now=lambda: MAINTENANT).strip()
            except Exception as erreur:  # noqa: BLE001
                rendu = f"non évalué ({erreur})"
            if rendu != MAINTENANT.strftime("%Y-%m-%d 00:00:00"):
                ecarts.append(f"{entite} : {rendu}, attendu minuit du jour (neutralisation)")
    return ecarts


MAINTENANT = datetime(2026, 3, 10, 14, 0, tzinfo=timezone.utc)


def _echeance_depassee(gabarit: str, decalage_s: int) -> bool:
    """Rend la condition d'échéance ; `decalage_s` : écart entre l'échéance et maintenant."""
    echeance = MAINTENANT.timestamp() + decalage_s
    rendu = Environment(undefined=StrictUndefined).from_string(gabarit).render(
        now=lambda: MAINTENANT,
        state_attr=lambda e, a: echeance if (e, a) == (FIN_BLOCAGE, "timestamp") else None)
    return rendu.strip().lower() == "true"


def ecarts_securite(automation: dict) -> list[str]:
    """L'exception reste bornée à ce que son contrat autorise."""
    ecarts = []
    declencheurs = _bloc(automation, "trigger")
    seul = declencheurs[0] if len(declencheurs) == 1 and isinstance(declencheurs[0], dict) else {}
    if not ("state" in (seul.get("platform"), seul.get("trigger"))
            and _liste(seul.get("entity_id")) == ["input_boolean.systeme_stable"]
            and seul.get("to") == "on"
            and set(seul) <= {"platform", "trigger", "id", "alias", "entity_id", "to"}):
        ecarts.append(f"{SECURITE_ID} : déclencheur attendu, seul : systeme_stable → on")

    etats, gabarits = [], []
    for condition in _bloc(automation, "condition"):
        if isinstance(condition, str):  # écriture courte d'un gabarit
            condition = {"condition": "template", "value_template": condition}
        utiles = {k: v for k, v in condition.items() if k != "alias"} if isinstance(condition, dict) else {}
        if (set(utiles) == {"condition", "entity_id", "state"} and utiles["condition"] == "state"
                and isinstance(utiles["state"], str)):
            etats += [(entite, utiles["state"]) for entite in _liste(utiles["entity_id"])]
        elif set(utiles) == {"condition", "value_template"} and utiles["condition"] == "template":
            gabarits.append(utiles["value_template"])
        else:
            ecarts.append(f"{SECURITE_ID} : condition non reconnue : {condition}")
    if sorted(etats) != sorted(ETATS_REQUIS):
        ecarts.append(f"{SECURITE_ID} : états requis {sorted(ETATS_REQUIS)}, obtenus {sorted(etats)}")
    if len(gabarits) != 1:
        ecarts.append(f"{SECURITE_ID} : une seule condition d'échéance attendue, {len(gabarits)} trouvée(s)")
    for gabarit in gabarits:
        for decalage, voulu in ((-7200, True), (-1, True), (60, False), (7200, False)):
            try:
                obtenu = _echeance_depassee(gabarit, decalage)
            except Exception as erreur:  # noqa: BLE001
                ecarts.append(f"{SECURITE_ID} : condition d'échéance non évaluée : {erreur}")
                break
            if obtenu != voulu:
                ecarts.append(f"{SECURITE_ID} : levée {'permise' if obtenu else 'refusée'} "
                              f"avec une échéance à {decalage:+d} s")

    effets = sorted(a for a in appels(_bloc(automation, "action")) if a[0] != "logbook.log")
    if effets != sorted(EFFETS_SECURITE):
        ecarts.append(f"{SECURITE_ID} : effets {effets}, attendus {sorted(EFFETS_SECURITE)}")
    return ecarts


def test_levee_reservee_a_m4_et_a_la_securite_demarrage() -> None:
    ERRORS.extend(ecarts_de_levee(charger_objets()))

    print("✔ Levée du blocage : M4, appelé par le pipeline ou M0, et la seule sécurité démarrage")


TESTS = [
    "test_m4_script_present",
    "test_m4_script_declared",
    "test_m4_lifts_heating_block",
    "test_m4_cancels_domain_timers",
    "test_m4_neutralizes_datetime_traces",
    "test_m4_resets_cycle_artifacts",
    "test_m4_disarms_pipeline_and_suspension",
    "test_m4_logbook_absent",
    "test_m4_forbidden_actions_absent",
    "test_m4_does_not_modify_snapshots",
    "test_m4_transactional_closure_complete",
    "test_levee_reservee_a_m4_et_a_la_securite_demarrage",
    "test_test_registry_matches_functions",
]


def test_test_registry_matches_functions() -> None:
    assert_test_registry_matches_functions()
    print("✔ registre TESTS cohérent")


# ==========================================================
# Auto-test — aucune altération connue ne doit passer
# ==========================================================


def _tiers(action: str, sous: str = "sequence", **cible):
    """Un script étranger à la règle, qui appelle `action`."""
    appel = {"action": action, **cible}
    corps = [appel] if sous == "sequence" else [{"choose": [{"conditions": [], "sequence": [appel]}]}]
    return lambda objets: objets.append(("autre_script", {"sequence": corps}))


def _troisieme_leveur(service: str, sous: str = "sequence", entite: str = BLOCAGE):
    return _tiers(service, sous, target={"entity_id": entite})


def _dans(identifiant: str, alterer):
    return lambda objets: alterer(next(o for i, o in objets if i == identifiant))


def _securite(nom: str, transformer):
    """Remplace un bloc de la sécurité démarrage, quelle que soit son écriture."""
    def alterer(automation):
        automation[_cle(automation, nom)] = transformer(_bloc(automation, nom))
    return _dans(SECURITE_ID, alterer)


def _sans(nom: str, fragment: str):
    return _securite(nom, lambda bloc: [e for e in bloc if fragment not in str(e)])


def _ajoute(nom: str, element: dict):
    return _securite(nom, lambda bloc: [*bloc, element])


def _echeance(ancien: str, nouveau: str):
    def remplacer(condition):
        if isinstance(condition, str):
            return condition.replace(ancien, nouveau)
        return {k: v.replace(ancien, nouveau) if k == "value_template" else v
                for k, v in condition.items()}
    return _securite("condition", lambda bloc: [remplacer(c) for c in bloc])


def _levee(identifiant: str, transformer):
    """Remplace l'étape qui coupe le blocage, dans M4 ou dans la sécurité."""
    def alterer(objet):
        nom = _cle(objet, "sequence" if identifiant == SCRIPT_ID else "action")
        objet[nom] = [transformer(e) if leve_le_blocage(e) else e for e in objet[nom]]
    return _dans(identifiant, alterer)


def _desactiver(etape: dict) -> dict:
    return {**etape, "enabled": False}


def _jamais(etape: dict) -> dict:
    return {"if": "{{ false }}", "then": [etape]}


def _echeance_a(heure: str):
    def alterer(objets):
        for _, objet in objets:
            for etape in objet.get("sequence") or _bloc(objet, "action"):
                if (etape.get("target") or {}).get("entity_id") == FIN_BLOCAGE:
                    etape["data"] = {"datetime": f"{{{{ now().date().isoformat() ~ ' {heure}' }}}}"}
    return alterer


ALTERATIONS = {
    "troisième levée": _troisieme_leveur("input_boolean.turn_off"),
    "troisième levée imbriquée": _troisieme_leveur("input_boolean.turn_off", "choose"),
    "troisième levée par bascule": _troisieme_leveur("input_boolean.toggle"),
    "troisième levée générique": _troisieme_leveur("homeassistant.turn_off"),
    "troisième levée sur toutes les entités": _troisieme_leveur("input_boolean.turn_off", entite="all"),
    "troisième levée par scène": _tiers("scene.apply", data={"entities": {BLOCAGE: "off"}}),
    "M4 appelé par un tiers": _tiers(SCRIPT_M4),
    "M4 lancé par un tiers": _tiers("script.turn_on", target={"entity_id": SCRIPT_M4}),
    "M4 ne lève plus": _dans(SCRIPT_ID, lambda script: script.update(sequence=[])),
    "M4 : levée désactivée": _levee(SCRIPT_ID, _desactiver),
    "M4 : levée sous condition": _levee(SCRIPT_ID, _jamais),
    "échéance neutralisée à une autre heure": _echeance_a("23:59:00"),
    "sécurité absente": lambda objets: objets.remove(next(o for o in objets if o[0] == SECURITE_ID)),
    "sécurité : levée désactivée": _levee(SECURITE_ID, _desactiver),
    "sécurité : levée sous condition": _levee(SECURITE_ID, _jamais),
    "sécurité : arrêt avant la levée":
        _securite("action", lambda bloc: [{"stop": "arrêt"}, *bloc]),
    "sécurité sans blocage actif": _sans("condition", BLOCAGE),
    "sécurité pendant un épisode": _sans("condition", "aeration_episode_en_cours"),
    "sécurité fenêtre ouverte": _sans("condition", "fenetre_ouverte_maison"),
    "sécurité sans échéance": _sans("condition", FIN_BLOCAGE),
    "sécurité avant l'échéance": _echeance(">", "<"),
    "sécurité toujours vraie": _echeance("now().timestamp()", "9999999999"),
    "sécurité à tout instant": _ajoute("trigger", {"platform": "time_pattern", "minutes": "/5"}),
    "sécurité relançant un timer": _ajoute("action", {
        "action": "timer.start", "target": {"entity_id": "timer.aeration_blocage"}}),
    "sécurité sans annulation des timers": _sans("action", "timer.aeration_blocage"),
    "sécurité sans désarmement": _sans("action", "aeration_pipeline_arme"),
    "sécurité sans neutralisation": _sans("action", FIN_BLOCAGE),
}


def _au_pluriel(automation: dict) -> None:
    for nom in ("trigger", "condition", "action"):
        automation[f"{nom}s"] = _bloc(automation, nom)
        automation.pop(nom, None)


def _ecriture_courte(automation: dict) -> None:
    automation[_cle(automation, "condition")] = [
        c["value_template"] if isinstance(c, dict) and "value_template" in c
        else {**c, "entity_id": _liste(c["entity_id"])} if isinstance(c, dict) else c
        for c in _bloc(automation, "condition")]


# Autres écritures du même comportement : elles doivent rester acceptées, et les
# altérations y rester détectées.
ECRITURES = {
    "celle du dépôt": lambda objets: None,
    "clés au pluriel": _dans(SECURITE_ID, _au_pluriel),
    "conditions courtes": _dans(SECURITE_ID, _ecriture_courte),
}


def selftest() -> int:
    tout = charger_objets()
    ecarts = ecarts_de_levee(tout)
    if ecarts:
        print(f"❌ selftest : version du dépôt refusée : {ecarts[0]}")
        return 1
    # Seuls les objets de la règle sont altérés : le reste du dépôt n'y change rien.
    concernes = [o for o in tout if o[0] in LEVEES_AUTORISEES]
    defauts = []
    for ecriture, reecrire in ECRITURES.items():
        reference = copy.deepcopy(concernes)
        reecrire(reference)
        ecarts = ecarts_de_levee(reference)
        if ecarts:
            defauts.append(f"écriture « {ecriture} » refusée : {ecarts[0]}")
            continue
        for nom, alterer in ALTERATIONS.items():
            altere = copy.deepcopy(reference)
            alterer(altere)
            if altere == reference:
                defauts.append(f"« {nom} » n'a rien changé ({ecriture}) : altération sans objet")
            elif not ecarts_de_levee(altere):
                defauts.append(f"« {nom} » n'est pas détectée ({ecriture})")
    for defaut in defauts:
        print(f"❌ selftest : {defaut}")
    if not defauts:
        print(f"✅ selftest : {len(ALTERATIONS)} altérations refusées, {len(ECRITURES)} écritures acceptées")
    return 1 if defauts else 0


def main() -> None:
    if "--selftest" in sys.argv[1:]:
        sys.exit(selftest())

    for test_name in TESTS:
        globals()[test_name]()

    if ERRORS:
        print("\n❌ CONTRAT AERATION_M4 NON CONFORME")
        for error in ERRORS:
            print(f"- {error}")
        sys.exit(1)

    print("\n✅ CONTRAT AERATION_M4 CONFORME.")


if __name__ == "__main__":
    main()
