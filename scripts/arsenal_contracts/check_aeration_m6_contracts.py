#!/usr/bin/env python3
# ==========================================================
# 🧠 ARSENAL — VALIDATION CONTRACTUELLE
#     Aération M6 — Réfermeture après réouverture
#     Contrat (source normative) : 00_documentation_arsenal/contrats/aeration_blocage_chauffage/m6_refermeture/
#     Garde-fou de M3            : 00_documentation_arsenal/contrats/aeration_blocage_chauffage/m5_reouverture/2_interaction_avec_m3.md
#
#     Durées de reprise : les gabarits réels de M6 et du garde-fou de M3 sont
#     rendus contre des états simulés, sans recopier leur logique ici.
#     Conditions du pipeline : seules celles que les contrats donnent à M3 et M6.
#     Le déroulé complet d'un épisode relève du banc d'essai
#     (tools/banc_ha/tests/test_aeration_reprise_m6.py).
#
#     --selftest : chaque altération connue de ces règles doit être refusée.
# ==========================================================

import ast
import copy
from datetime import datetime, timedelta, timezone
from pathlib import Path
import re
import sys

import yaml
from jinja2 import Environment, StrictUndefined

ROOT = Path(__file__).resolve().parents[2]

DOMAIN = "AERATION_M6"

SCRIPT_PATH = ROOT / "10_scripts" / "aeration" / "m6_fermeture_post_reouverture.yaml"

PIPELINE_PATH = ROOT / "11_automations" / "aeration" / "blocage_chauffage" / "pipeline.yaml"

SCRIPT_KEY = "aeration_m6_fermeture_post_reouverture"
SCRIPT_M3 = "script.aeration_m3_analyse_deltat"
SCRIPT_M6 = f"script.{SCRIPT_KEY}"

DELAI = "input_number.delai_stabilisation_capteurs"
REOUVERTURE_LAST = "input_datetime.aeration_reouverture_last"

INPUT_DATETIME_FIN_BLOCAGE = "input_datetime.chauffage_fin_blocage_aeration"
INPUT_DATETIME_ANALYSE_DELTAT = "input_datetime.analyse_deltat_disponible"

TIMER_BLOCAGE = "timer.aeration_blocage"
TIMER_ANALYSE_DELTAT = "timer.aeration_analyse_delta_t"

SUSPENSION_ACTIVE = "input_boolean.aeration_suspension_active"
BLOCAGE_AERATION = "input_boolean.chauffage_blocage_aeration"
PIPELINE_ARME = "input_boolean.aeration_pipeline_arme"
CONTACT_FENETRES = "binary_sensor.contact_fenetres_maison"

FORBIDDEN_SCRIPT_TARGETS = [
    "script.aeration_m3",
    "script.aeration_m4",
]

ERRORS = []


def read_file(path: Path) -> str:
    if not path.is_file():
        return ""
    return path.read_text(encoding="utf-8", errors="ignore")


def uncommented(text: str) -> str:
    lines = []
    for line in text.splitlines():
        if line.lstrip().startswith("#"):
            continue
        lines.append(line)
    return "\n".join(lines)


def fail(message: str) -> None:
    ERRORS.append(message)


def ok(message: str) -> None:
    print(f"✔ {message}")


def require_file(path: Path, label: str) -> str:
    if not path.is_file():
        fail(f"{label} absent : {path}")
        return ""
    ok(f"{label} présent")
    return read_file(path)


def has_mapping_key(text: str, key: str) -> bool:
    return re.search(rf"^\s*{re.escape(key)}\s*:", text, re.MULTILINE) is not None


def has_service_with_target(
    text: str,
    service: str,
    target: str,
    radius: int = 350,
) -> bool:
    service_pattern = re.compile(
        rf"(?:service|action)\s*:\s*{re.escape(service)}\b",
        re.MULTILINE,
    )

    for match in service_pattern.finditer(text):
        window = text[match.start(): match.start() + radius]
        if target in window:
            return True

    return False


def has_any_service_domain(text: str, domains: list[str]) -> bool:
    for domain in domains:
        pattern = re.compile(
            rf"(?:service|action)\s*:\s*{re.escape(domain)}\.",
            re.MULTILINE,
        )
        if pattern.search(text):
            return True
    return False


def test_script_canonique_present():
    require_file(SCRIPT_PATH, "script M6 canonique")


def test_script_declare_sous_cle_canonique():
    text = require_file(SCRIPT_PATH, "script M6 canonique")
    if not text:
        return

    if not has_mapping_key(text, SCRIPT_KEY):
        fail(f"{SCRIPT_PATH} : clé script attendue absente : {SCRIPT_KEY}")

    ok("script M6 déclaré sous clé YAML canonique")


def test_m6_relit_la_fin_de_blocage():
    text = uncommented(require_file(SCRIPT_PATH, "script M6 canonique"))
    if not text:
        return

    if INPUT_DATETIME_FIN_BLOCAGE not in text:
        fail(f"{SCRIPT_PATH} : échéance normative non relue : {INPUT_DATETIME_FIN_BLOCAGE}")

    ok("M6 : relecture de la fin de blocage présente")


def test_m6_redemarre_les_timers_normatifs():
    text = uncommented(require_file(SCRIPT_PATH, "script M6 canonique"))
    if not text:
        return

    required_targets = [
        TIMER_BLOCAGE,
        TIMER_ANALYSE_DELTAT,
    ]

    for timer in required_targets:
        if not has_service_with_target(text, "timer.start", timer, radius=500):
            fail(f"{SCRIPT_PATH} : timer.start attendu absent pour {timer}")

    ok("M6 : redémarrage des timers normatifs présent")


def test_m6_desactive_la_suspension_active():
    text = uncommented(require_file(SCRIPT_PATH, "script M6 canonique"))
    if not text:
        return

    if not has_service_with_target(text, "input_boolean.turn_off", SUSPENSION_ACTIVE):
        fail(
            f"{SCRIPT_PATH} : extinction attendue absente pour {SUSPENSION_ACTIVE}"
        )

    ok("M6 : désactivation de la suspension active présente")


def test_m6_ne_modifie_pas_les_echeances_datetime():
    text = uncommented(require_file(SCRIPT_PATH, "script M6 canonique"))
    if not text:
        return

    forbidden_targets = [
        INPUT_DATETIME_FIN_BLOCAGE,
        INPUT_DATETIME_ANALYSE_DELTAT,
    ]

    for entity_id in forbidden_targets:
        if has_service_with_target(text, "input_datetime.set_datetime", entity_id):
            fail(f"{SCRIPT_PATH} : modification interdite de {entity_id}")

    ok("M6 : échéances datetime non modifiées")


def test_m6_ne_leve_pas_le_blocage_chauffage():
    text = uncommented(require_file(SCRIPT_PATH, "script M6 canonique"))
    if not text:
        return

    if has_service_with_target(text, "input_boolean.turn_off", BLOCAGE_AERATION):
        fail(f"{SCRIPT_PATH} : levée interdite de {BLOCAGE_AERATION}")

    ok("M6 : levée du blocage chauffage absente")


def test_m6_ne_desarme_pas_le_pipeline():
    text = uncommented(require_file(SCRIPT_PATH, "script M6 canonique"))
    if not text:
        return

    if has_service_with_target(text, "input_boolean.turn_off", PIPELINE_ARME):
        fail(f"{SCRIPT_PATH} : désarmement interdit de {PIPELINE_ARME}")

    ok("M6 : désarmement du pipeline absent")


def test_m6_n_appelle_pas_m3_ou_m4_directement():
    text = uncommented(require_file(SCRIPT_PATH, "script M6 canonique"))
    if not text:
        return

    for target in FORBIDDEN_SCRIPT_TARGETS:
        if target in text:
            fail(f"{SCRIPT_PATH} : appel direct interdit vers {target}")

    ok("M6 : aucun appel direct vers M3/M4")


def test_m6_n_initie_aucune_action_thermique():
    text = uncommented(require_file(SCRIPT_PATH, "script M6 canonique"))
    if not text:
        return

    forbidden_service_domains = [
        "climate",
        "water_heater",
    ]

    if has_any_service_domain(text, forbidden_service_domains):
        fail(f"{SCRIPT_PATH} : action thermique interdite détectée")

    ok("M6 : aucune action thermique directe détectée")


# ==========================================================
# Durées de reprise — rendu des gabarits réels
# ==========================================================

NOW = datetime(2026, 3, 10, 14, 0, 0, tzinfo=timezone.utc)
MINUIT = "2026-03-10 00:00:00"

# Effets que le contrat attribue à M6. Un journal est toléré.
EFFETS_M6 = {
    ("timer.start", TIMER_ANALYSE_DELTAT),
    ("timer.start", TIMER_BLOCAGE),
    ("input_boolean.turn_off", SUSPENSION_ACTIVE),
}
CLES_ACTION = {"action", "service", "alias", "target", "data"}


class NonEvaluable(Exception):
    """Forme que ce checker ne sait pas évaluer : il refuse plutôt que d'ignorer."""


def instant(decalage_s: int) -> str:
    return (NOW + timedelta(seconds=decalage_s)).strftime("%Y-%m-%d %H:%M:%S")


def _as_datetime(valeur):
    if isinstance(valeur, datetime):
        return valeur
    try:
        return datetime.fromisoformat(str(valeur))
    except ValueError:
        return None


def _as_timestamp(valeur, *defaut):
    """Comme Home Assistant : une date illisible sans valeur de repli est une erreur."""
    lue = _as_datetime(valeur)
    if lue is None:
        if defaut:
            return defaut[0]
        raise ValueError(f"as_timestamp : date illisible {valeur!r}")
    return (lue if lue.tzinfo else lue.replace(tzinfo=timezone.utc)).timestamp()


def _nombre(convertir):
    def filtre(valeur, *defaut):
        try:
            return convertir(float(valeur))
        except (TypeError, ValueError):
            if defaut:
                return defaut[0]
            raise
    return filtre


def rendre(gabarit, etats: dict, variables: dict):
    """Rend un gabarit ; un nombre ou un booléen rendu redevient une valeur typée."""
    if not isinstance(gabarit, str):
        return gabarit
    env = Environment(undefined=StrictUndefined)
    entier, flottant = _nombre(int), _nombre(float)
    env.filters |= {"int": entier, "float": flottant,
                    "as_datetime": _as_datetime, "as_timestamp": _as_timestamp}
    lire = lambda e: etats.get(e, "unknown")  # noqa: E731
    try:
        rendu = env.from_string(gabarit).render(
            {"states": lire, "is_state": lambda e, s: lire(e) == s, "now": lambda: NOW,
             "state_attr": lambda e, a: _as_timestamp(lire(e)) if a == "timestamp" else None,
             "as_datetime": _as_datetime, "as_timestamp": _as_timestamp,
             "timedelta": timedelta, "int": entier, "float": flottant,
             "max": max, "min": min} | variables).strip()
    except Exception as erreur:  # noqa: BLE001
        raise NonEvaluable(f"gabarit non évalué ({erreur}) : {' '.join(gabarit.split())}") from erreur
    if rendu in ("True", "False", "None"):
        return ast.literal_eval(rendu)
    if re.fullmatch(r"-?(?:0|[1-9]\d*)(?:\.\d+)?", rendu):
        return ast.literal_eval(rendu)
    return rendu


def en_secondes(duree):
    if isinstance(duree, (int, float)) and not isinstance(duree, bool):
        return duree
    if isinstance(duree, dict) and duree and set(duree) <= {"hours", "minutes", "seconds"}:
        try:
            return timedelta(**{k: float(v) for k, v in duree.items()}).total_seconds()
        except (TypeError, ValueError):
            pass
    if isinstance(duree, str) and re.fullmatch(r"\d+:\d+(:\d+)?", duree):
        h, m, s = (duree.split(":") + ["0"])[:3]
        return int(h) * 3600 + int(m) * 60 + int(s)
    raise NonEvaluable(f"durée non reconnue : {duree!r}")


def executer_m6(script: dict, etats: dict) -> list[tuple[str, str, float | None]]:
    """Effets de M6 dans l'ordre : (action, cible, durée en secondes ou None)."""
    variables, effets = {}, []
    for etape in script.get("sequence") or []:
        if set(etape) - {"alias"} == {"variables"}:
            for nom, gabarit in etape["variables"].items():
                variables[nom] = rendre(gabarit, etats, variables)
            continue
        action = etape.get("action") or etape.get("service")
        if not action or not set(etape) <= CLES_ACTION:
            raise NonEvaluable(f"étape conditionnelle, différée ou inconnue : {sorted(etape)}")
        if action == "logbook.log":
            continue
        donnees = etape.get("data") or {}
        cibles = (etape.get("target") or {}).get("entity_id") or donnees.get("entity_id") or ""
        duree = donnees.get("duration")
        if isinstance(duree, dict):
            duree = {k: rendre(v, etats, variables) for k, v in duree.items()}
        elif duree is not None:
            duree = rendre(duree, etats, variables)
        for cible in [cibles] if isinstance(cibles, str) else cibles:
            effets.append((action, cible,
                           en_secondes(duree) if action == "timer.start" else None))
    return effets


def cas_de_reprise() -> list[tuple[str, int, str, str]]:
    """(libellé, délai C en minutes, fin de blocage, date d'analyse)."""
    cas = []
    for c in (1, 5, 16, 30):
        plancher = (c + 1) * 60
        for libelle, fin in (
            ("dépassée de 2 h", instant(-7200)),
            ("neutralisée à minuit", MINUIT),
            ("atteinte à l'instant", instant(0)),
            ("dans 30 s", instant(30)),
            ("dans C + 1 min - 1 s", instant(plancher - 1)),
            ("dans C + 1 min", instant(plancher)),
            ("dans C + 1 min + 1 s", instant(plancher + 1)),
            ("dans 1 h 40 min 07 s", instant(6007)),
            ("dans 4 h 00 min 07 s", instant(14407)),  # au-delà d'une prolongation maximale (3 h)
        ):
            for analyse in (MINUIT, instant(-600), instant(45), instant(5400)):
                cas.append((f"C = {c} min, fin de blocage {libelle}, analyse {analyse[11:]}",
                            c, fin, analyse))
    return cas


def ecarts_de_reprise(script: dict) -> list[str]:
    """Écarts entre les effets de M6 et la règle de durée du contrat m6/1."""
    ecarts = []
    for libelle, c, fin, analyse in cas_de_reprise():
        etats = {DELAI: f"{c}.0", INPUT_DATETIME_FIN_BLOCAGE: fin,
                 INPUT_DATETIME_ANALYSE_DELTAT: analyse}
        try:
            effets = executer_m6(script, etats)
        except NonEvaluable as erreur:
            return [f"M6 non évaluable par ce checker, à compléter avec le contrat : {erreur}"]

        obtenus = sorted((action, cible) for action, cible, _ in effets)
        if obtenus != sorted(EFFETS_M6):
            return [f"effets de M6 : {obtenus}, attendus exactement une fois chacun : "
                    f"{sorted(EFFETS_M6)}"]

        durees = {cible: duree for action, cible, duree in effets if action == "timer.start"}
        restant = max(0, int((_as_datetime(fin).replace(tzinfo=timezone.utc) - NOW).total_seconds()))
        for timer, attendu in ((TIMER_ANALYSE_DELTAT, c * 60),
                               (TIMER_BLOCAGE, max((c + 1) * 60, restant))):
            if durees[timer] != attendu:
                ecarts.append(f"{timer} : {durees[timer]} s, attendu {attendu} s ({libelle})")
    return ecarts


def charger_m6() -> dict:
    return (yaml.safe_load(read_file(SCRIPT_PATH)) or {}).get(SCRIPT_KEY) or {}


def test_m6_durees_de_reprise():
    ecarts = ecarts_de_reprise(charger_m6())
    for ecart in ecarts[:6]:
        fail(f"{SCRIPT_PATH} : {ecart}")
    if len(ecarts) > 6:
        fail(f"{SCRIPT_PATH} : {len(ecarts) - 6} autres écarts de durée")

    ok("M6 : analyse relancée pour C, blocage pour max(C + 1 min, temps restant)")


# ==========================================================
# Pipeline — conditions de M3 et de M6, garde-fou de M3
# ==========================================================

FERME_ET_BLOQUE = {(BLOCAGE_AERATION, "on"), (PIPELINE_ARME, "on"), (CONTACT_FENETRES, "off")}

# script appelé : (déclencheur, états exigés par son contrat)
BRANCHES = {
    SCRIPT_M3: ("analyse_deltat", FERME_ET_BLOQUE),
    SCRIPT_M6: ("fermeture_stable", FERME_ET_BLOQUE | {(SUSPENSION_ACTIVE, "on")}),
}


def branches(pipeline: list, script: str) -> list[dict]:
    """Branches du pipeline maître qui appellent ce script."""
    return [branche
            for automation in pipeline
            for etape in automation.get("action") or automation.get("actions") or []
            for branche in etape.get("choose") or []
            if script in str(branche.get("sequence"))]


def lire_conditions(conditions: list) -> tuple[set, list[str]]:
    """(états exigés, gabarits) d'une branche ; toute autre forme est refusée."""
    etats, gabarits = set(), []
    for condition in conditions:
        if isinstance(condition, str):  # écriture courte d'un gabarit
            condition = {"condition": "template", "value_template": condition}
        utiles = {k: v for k, v in condition.items()
                  if k != "alias" and not (k == "enabled" and v is True)}
        genre, cles = utiles.get("condition"), set(utiles) - {"condition"}
        if genre == "state" and cles == {"entity_id", "state"} and isinstance(utiles["state"], str):
            entites = utiles["entity_id"]
            etats |= {(e, utiles["state"]) for e in ([entites] if isinstance(entites, str) else entites)}
        elif genre == "template" and cles == {"value_template"}:
            gabarits.append(utiles["value_template"])
        elif genre == "trigger" and cles == {"id"}:
            attendus = [utiles["id"]] if isinstance(utiles["id"], str) else list(utiles["id"])
            gabarits.append(f"{{{{ trigger.id in {attendus} }}}}")
        else:
            raise NonEvaluable(f"condition désactivée ou non reconnue : {utiles}")
    return etats, gabarits


def ecarts_pipeline(pipeline: list) -> list[str]:
    """M3 et M6 n'ont que les conditions de leur contrat ; M3 attend C après la réouverture."""
    ecarts = []
    for script, (declencheur, exiges) in BRANCHES.items():
        trouvees = branches(pipeline, script)
        if len(trouvees) != 1:
            ecarts.append(f"{len(trouvees)} branches appellent {script}, une seule attendue")
            continue
        try:
            etats, gabarits = lire_conditions(trouvees[0]["conditions"])
            if etats != exiges:
                ecarts.append(f"{script} : états exigés {sorted(etats)}, attendus {sorted(exiges)}")
            ecarts += ecarts_d_acceptation(script, declencheur, gabarits)
        except NonEvaluable as erreur:
            ecarts.append(f"{script} : {erreur}")
    return ecarts


def ecarts_d_acceptation(script: str, declencheur: str, gabarits: list[str]) -> list[str]:
    """Rend les gabarits d'une branche selon le déclencheur et l'âge de la réouverture."""
    ecarts = []
    for c in (1, 5, 16, 30):
        for ecoule in (0, c * 60 - 1, c * 60, c * 60 + 90):
            etats = {DELAI: f"{c}.0", REOUVERTURE_LAST: instant(-ecoule)}
            for recu in ("analyse_deltat", "fermeture_stable", "reouverture_pendant_blocage"):
                attendu = recu == declencheur and (script != SCRIPT_M3 or ecoule >= c * 60)
                accepte = all(rendre(g, etats, {"trigger": {"id": recu}}) in (True, "true")
                              for g in gabarits)
                if accepte != attendu:
                    ecarts.append(f"{script} {'accepté' if accepte else 'refusé'} sur {recu}, "
                                  f"{ecoule} s après la réouverture (C = {c} min)")
    return ecarts


def charger_pipeline() -> list:
    return yaml.safe_load(read_file(PIPELINE_PATH)) or []


def test_conditions_du_pipeline_pour_m3_et_m6():
    ecarts = ecarts_pipeline(charger_pipeline())
    for ecart in ecarts[:6]:
        fail(f"{PIPELINE_PATH} : {ecart}")
    if len(ecarts) > 6:
        fail(f"{PIPELINE_PATH} : {len(ecarts) - 6} autres écarts de condition")

    ok("Pipeline : conditions de M3 et M6 conformes, M3 refusé avant C puis accepté à C")


def test_test_registry_matches_functions():
    defined = {
        name
        for name, value in globals().items()
        if name.startswith("test_") and callable(value)
    }

    listed = set(TESTS)

    missing = listed - defined
    extra = defined - listed

    if missing:
        fail(f"TESTS référence des fonctions absentes : {sorted(missing)}")

    if extra:
        fail(f"fonctions de test non référencées dans TESTS : {sorted(extra)}")

    ok("registre TESTS cohérent")


TESTS = [
    "test_script_canonique_present",
    "test_script_declare_sous_cle_canonique",
    "test_m6_relit_la_fin_de_blocage",
    "test_m6_redemarre_les_timers_normatifs",
    "test_m6_desactive_la_suspension_active",
    "test_m6_ne_modifie_pas_les_echeances_datetime",
    "test_m6_ne_leve_pas_le_blocage_chauffage",
    "test_m6_ne_desarme_pas_le_pipeline",
    "test_m6_n_appelle_pas_m3_ou_m4_directement",
    "test_m6_n_initie_aucune_action_thermique",
    "test_m6_durees_de_reprise",
    "test_conditions_du_pipeline_pour_m3_et_m6",
    "test_test_registry_matches_functions",
]


# ==========================================================
# Auto-test — aucune altération connue ne doit passer
# ==========================================================


def _demarrage(script: dict, timer: str) -> dict:
    return next(e for e in script["sequence"]
                if e.get("action") == "timer.start" and e["target"]["entity_id"] == timer)


def _durees(**par_timer):
    """Remplace la durée donnée à `analyse` et/ou à `blocage`."""
    timers = {"analyse": TIMER_ANALYSE_DELTAT, "blocage": TIMER_BLOCAGE}

    def alterer(script):
        for nom, duree in par_timer.items():
            _demarrage(script, timers[nom])["data"]["duration"] = duree
    return alterer


def _variable(nom, gabarit):
    def alterer(script):
        variables = script["sequence"][0]["variables"]
        assert nom in variables, f"variable {nom} disparue : altération sans objet"
        variables[nom] = gabarit
    return alterer


def _ajout(action, cible, **donnees):
    return lambda script: script["sequence"].append(
        {"action": action, "target": {"entity_id": cible}, "data": donnees})


def _sous_condition(script):
    etape = _demarrage(script, TIMER_ANALYSE_DELTAT)
    script["sequence"][script["sequence"].index(etape)] = {
        "if": [{"condition": "state", "entity_id": BLOCAGE_AERATION, "state": "on"}], "then": [etape]}


def _attente(script):
    script["sequence"].insert(1, {"delay": "00:01:00"})


def _mauvais_timer(script):
    _demarrage(script, TIMER_ANALYSE_DELTAT)["target"]["entity_id"] = TIMER_BLOCAGE


def _sans_demarrage(timer):
    return lambda script: script["sequence"].remove(_demarrage(script, timer))


def _desactive(script):
    _demarrage(script, TIMER_ANALYSE_DELTAT)["enabled"] = False


UNE_SECONDE = "00:00:01"
RESTE_ANALYSE = (f"[0, (as_timestamp(states('{INPUT_DATETIME_ANALYSE_DELTAT}'))"
                 " - as_timestamp(now())) | int(0)] | max")

ALTERATIONS_M6 = {
    "deux timers à une seconde": _durees(analyse=UNE_SECONDE, blocage=UNE_SECONDE),
    "analyse à une seconde": _durees(analyse=UNE_SECONDE),
    "blocage à une seconde": _durees(blocage=UNE_SECONDE),
    "analyse sur le temps restant": _variable("analyse_final_s", f"{{{{ {RESTE_ANALYSE} }}}}"),
    "analyse : plus long du délai et du temps restant":
        _variable("analyse_final_s", f"{{{{ [analyse_min_s, {RESTE_ANALYSE}] | max }}}}"),
    "blocage sans minimum": _variable("blocage_final_s", "{{ blocage_restant_s }}"),
    "blocage sans temps restant": _variable("blocage_final_s", "{{ blocage_min_s }}"),
    "blocage : somme au lieu du plus long":
        _variable("blocage_final_s", "{{ blocage_min_s + blocage_restant_s }}"),
    "blocage plafonné à trois heures":
        _variable("blocage_final_s", "{{ [[blocage_min_s, blocage_restant_s] | max, 10800] | min }}"),
    "minimum du blocage sans la minute": _variable("blocage_min_s", "{{ delai_analyse_min * 60 }}"),
    "délai codé en dur": _variable("delai_analyse_min", "16"),
    "durées échangées": _durees(analyse="{{ blocage_duration }}", blocage="{{ analyse_duration }}"),
    "analyse démarrée sur le mauvais timer": _mauvais_timer,
    "analyse non relancée": _sans_demarrage(TIMER_ANALYSE_DELTAT),
    "blocage non relancé": _sans_demarrage(TIMER_BLOCAGE),
    "second démarrage à une seconde": _ajout("timer.start", TIMER_ANALYSE_DELTAT, duration=UNE_SECONDE),
    "timer annulé en fin de script": _ajout("timer.cancel", TIMER_ANALYSE_DELTAT),
    "timer terminé en fin de script": _ajout("timer.finish", TIMER_BLOCAGE),
    "échéance déplacée": _ajout("input_datetime.set_datetime", INPUT_DATETIME_FIN_BLOCAGE,
                                datetime="{{ now() }}"),
    "analyse sous condition": _sous_condition,
    "analyse désactivée": _desactive,
    "attente avant les timers": _attente,
}


def _garde_fou(ancien: str, nouveau: str):
    def alterer(pipeline):
        for condition in branches(pipeline, SCRIPT_M3)[0]["conditions"]:
            if REOUVERTURE_LAST in condition.get("value_template", ""):
                condition["value_template"] = condition["value_template"].replace(ancien, nouveau)
    return alterer


def _sans_condition(script: str, fragment: str):
    def alterer(pipeline):
        branche = branches(pipeline, script)[0]
        branche["conditions"] = [c for c in branche["conditions"] if fragment not in str(c)]
    return alterer


def _condition_de_plus(script: str, condition):
    return lambda pipeline: branches(pipeline, script)[0]["conditions"].append(condition)


ALTERATIONS_PIPELINE = {
    "garde-fou retiré": _sans_condition(SCRIPT_M3, REOUVERTURE_LAST),
    "comparaison stricte": _garde_fou(">=", ">"),
    "comparaison inversée": _garde_fou(">=", "<="),
    "délai doublé": _garde_fou("cap * 60", "cap * 120"),
    "minutes lues comme des secondes": _garde_fou("cap * 60", "cap"),
    "autre instant de référence": _garde_fou(REOUVERTURE_LAST, "input_datetime.aeration_fin"),
    "M3 fenêtre ouverte": _sans_condition(SCRIPT_M3, CONTACT_FENETRES),
    "M3 jamais lancé": _condition_de_plus(SCRIPT_M3, "{{ false }}"),
    "M3 sous une condition de plus": _condition_de_plus(
        SCRIPT_M3, {"condition": "state", "entity_id": SUSPENSION_ACTIVE, "state": "on"}),
    "M6 sans suspension": _sans_condition(SCRIPT_M6, SUSPENSION_ACTIVE),
    "M6 fenêtre ouverte": _sans_condition(SCRIPT_M6, CONTACT_FENETRES),
    "M6 sur tout déclencheur": _sans_condition(SCRIPT_M6, "trigger.id"),
}


def _m6_autrement(script):
    """Étape nommée, échéance lue par son attribut `timestamp`."""
    etape = script["sequence"][0]
    etape["alias"] = "Durées"
    etape["variables"]["blocage_restant_s"] = (
        f"{{{{ [0, (state_attr('{INPUT_DATETIME_FIN_BLOCAGE}', 'timestamp')"
        " - now().timestamp()) | int(0)] | max }}")


def _pipeline_autrement(pipeline):
    """Gabarits en écriture courte, déclencheur par `condition: trigger`."""
    for script, (declencheur, _) in BRANCHES.items():
        branche = branches(pipeline, script)[0]
        branche["conditions"] = [
            {"condition": "trigger", "id": declencheur} if "trigger.id" in str(c)
            else c.get("value_template", c) for c in branche["conditions"]]


def selftest() -> int:
    defauts = []
    for reference, juger, alterations, reecrire in (
        (charger_m6(), ecarts_de_reprise, ALTERATIONS_M6, _m6_autrement),
        (charger_pipeline(), ecarts_pipeline, ALTERATIONS_PIPELINE, _pipeline_autrement),
    ):
        ecarts = juger(reference)
        if ecarts:
            print(f"❌ selftest : version du dépôt refusée : {ecarts[0]}")
            return 1
        autre = copy.deepcopy(reference)
        reecrire(autre)
        if autre == reference or juger(autre):
            defauts.append(f"« {reecrire.__doc__} » : même comportement, écriture refusée")
        for nom, alterer in alterations.items():
            altere = copy.deepcopy(reference)
            alterer(altere)
            if altere == reference:
                defauts.append(f"« {nom} » n'a rien changé : altération sans objet")
            elif not juger(altere):
                defauts.append(f"« {nom} » n'est pas détectée")
    for defaut in defauts:
        print(f"❌ selftest : {defaut}")
    if not defauts:
        print(f"✅ selftest : {len(ALTERATIONS_M6) + len(ALTERATIONS_PIPELINE)} altérations refusées")
    return 1 if defauts else 0


def main() -> None:
    if "--selftest" in sys.argv[1:]:
        sys.exit(selftest())

    for test_name in TESTS:
        globals()[test_name]()

    if ERRORS:
        print()
        print(f"❌ CONTRAT {DOMAIN} NON CONFORME")
        for error in ERRORS:
            print(f"- {error}")
        sys.exit(1)

    print()
    print(f"✅ CONTRAT {DOMAIN} CONFORME.")


if __name__ == "__main__":
    main()
