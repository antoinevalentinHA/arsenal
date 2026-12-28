#!/usr/bin/env python3
"""
Arsenal — Validation contractuelle : ECS Sécurité & Gardiens
Source normative : 00_documentation_arsenal/contrats/ecs/ (chapitres listés ci-dessous)
Contrats : 06_temps_timers_watchdogs (§4.3),
           07_gardiens_et_securite_active, 10_resilience_et_defaillances,
           11_ajustement_des_offsets, application_consigne,
           ecs_appliquer_consigne_confirmee
"""

import re
import sys
from datetime import datetime, timedelta
from functools import lru_cache
from itertools import product
from pathlib import Path
from types import SimpleNamespace

import yaml
from jinja2 import Environment

ROOT = Path(__file__).resolve().parents[2]

ERRORS = []


def read(path: Path) -> str:
    if not path.is_file():
        return ""
    texte = path.read_text(encoding="utf-8", errors="ignore")
    if path.suffix == ".yaml":
        # Une ligne commentée n'est pas du runtime : elle ne prouve rien.
        texte = "\n".join(
            "" if ligne.lstrip().startswith("#") else ligne
            for ligne in texte.split("\n")
        )
    return texte


def strip_comments(content: str) -> str:
    return "\n".join(
        line for line in content.splitlines()
        if not line.lstrip().startswith("#")
    )


def yaml_files(folder: Path) -> list[Path]:
    if not folder.exists():
        return []
    return [p for p in folder.rglob("*.yaml") if p.is_file()]


def check(condition: bool, message: str) -> None:
    if not condition:
        ERRORS.append(message)


def ok(label: str) -> None:
    print(f"  ✔ {label}")


# ---------------------------------------------------------------------------
# Chemins canoniques
# ---------------------------------------------------------------------------

GARDIEN_HORS_CYCLE  = ROOT / "11_automations/ecs/consigne_10/gardien_consigne_reduite.yaml"
WATCHDOG_FILE       = ROOT / "11_automations/ecs/consigne_10/watchdog.yaml"
RESET_VERROU        = ROOT / "11_automations/ecs/reset_verrou_cycle.yaml"
BRIDGE_SCRIPT       = ROOT / "10_scripts/ecs/appliquer_consigne_bridge.yaml"
CONFIRMEE_SCRIPT    = ROOT / "10_scripts/ecs/appliquer_consigne_confirmee.yaml"
AUTOCORRECT_SCRIPT  = ROOT / "10_scripts/ecs/auto_correction_offsets.yaml"
PANNE_BOOL_FILE     = ROOT / "05_input_booleans/system/panne_secteur_active.yaml"
PANNE_SCRIPT        = ROOT / "10_scripts/system/coupure_secteur.yaml"
LOG_DEBUT           = ROOT / "11_automations/ecs/log/debut.yaml"

# ---------------------------------------------------------------------------
# T01 — Gardien hors cycle présent (§07 §3)
# ---------------------------------------------------------------------------

def test_gardien_hors_cycle_present():
    """
    Vérifie que l'automation du gardien permanent hors cycle existe.
    Rôle : garantir la consigne ECS nominale hors cycle (§07 §3).
    """
    check(
        GARDIEN_HORS_CYCLE.is_file(),
        f"T01 — gardien_consigne_reduite.yaml absent de {GARDIEN_HORS_CYCLE.relative_to(ROOT)}",
    )
    ok("T01 — gardien hors cycle présent (§07 §3)")


# ---------------------------------------------------------------------------
# T02 — Gardien hors cycle inhibé si panne_secteur_active (§07 §3.2)
# ---------------------------------------------------------------------------

def test_gardien_inhibe_panne_secteur():
    """
    Vérifie que le gardien hors cycle consomme input_boolean.panne_secteur_active
    comme condition d'inhibition.
    Invariant §07 §3.2 : aucune correction si panne_secteur_active == on.
    """
    content = read(GARDIEN_HORS_CYCLE)
    check(
        "panne_secteur_active" in strip_comments(content),
        "T02 — gardien hors cycle ne consomme pas panne_secteur_active (§07 §3.2)",
    )
    ok("T02 — gardien inhibé si panne_secteur_active (§07 §3.2)")


# ---------------------------------------------------------------------------
# T16 — cycle de secours lancé sans être attendu
#       (contrats/pannes/secteur/20_chauffage_et_ecs.md, entrée toujours disponible)
# ---------------------------------------------------------------------------

CYCLE_ECS = "script.chauffage_ecs_cycle"
CYCLE_ACTIF = "{{ is_state('script.chauffage_ecs_cycle', 'on') }}"


def _etapes(noeud, gardes=""):
    """(étape, conditions traversées) pour chaque étape, branches comprises."""
    if isinstance(noeud, list):
        for n in noeud:
            yield from _etapes(n, gardes)
    elif isinstance(noeud, dict):
        yield noeud, gardes
        traversees = gardes + str(noeud.get("conditions", "")) + str(noeud.get("if", ""))
        for cle in ("choose", "sequence", "default", "then", "else", "parallel", "repeat"):
            yield from _etapes(noeud.get(cle), traversees)


def _attente_courte(etape: dict) -> bool:
    """`wait_*` borné à 30 s au plus et suivi de la suite."""
    m = re.fullmatch(r"00:00:(\d{2})", str(etape.get("timeout", "")))
    return bool(m) and int(m[1]) <= 30 and etape.get("continue_on_timeout") is True


def ecarts_cycle_secours(sequence: list) -> list[str]:
    ecarts, lancements, definitions = [], [], {}
    for etape, gardes in _etapes(sequence):
        definitions.update(etape.get("variables") or {})
        service = etape.get("action") or etape.get("service")
        cible = (etape.get("target") or {}).get("entity_id")
        if service == CYCLE_ECS:
            ecarts.append("cycle attendu par le script : une nouvelle coupure serait ignorée")
        elif service == "script.turn_on" and cible == CYCLE_ECS:
            lancements.append(gardes)
            if (etape.get("data") or {}).get("variables") != {"mode": "desinfection"}:
                ecarts.append("cycle lancé dans un autre mode que `desinfection`")
        elif "delay" in etape or (
            any(str(c).startswith("wait_") for c in etape) and not _attente_courte(etape)
        ):
            ecarts.append("attente de plus de 30 s, ou non bornée")
    if len(lancements) != 1:
        ecarts.append(f"{len(lancements)} lancement(s) du cycle, un seul attendu")
    elif ("not cycle_en_cours" not in lancements[0]
          or definitions.get("cycle_en_cours") != CYCLE_ACTIF):
        ecarts.append("cycle lancé sans vérifier qu'il ne tourne pas déjà : `script.turn_on` attendrait")
    return ecarts


def ecarts_journal_debut(automatisation: dict) -> list[str]:
    """Un cycle lancé par `script.turn_on` doit être enregistré comme les autres.

    Sinon le gel compare sa température à la consigne du cycle précédent et
    dérègle l'offset de chauffe.
    """
    ecoutes = {(d.get("event_data") or {}).get("service")
               for d in automatisation["trigger"] if d.get("event_type") == "call_service"}
    condition = str(automatisation.get("condition", ""))
    mode = next((e["variables"].get("mode_cycle", "") for e in automatisation["action"]
                 if "variables" in e), "")
    ecarts = []
    if not {"chauffage_ecs_cycle", "turn_on"} <= ecoutes:
        ecarts.append("début de cycle : appel direct ou `script.turn_on` non écouté")
    if CYCLE_ECS not in condition:
        ecarts.append("début de cycle : `script.turn_on` d'un autre script enregistré comme un cycle")
    if ".variables" not in mode or ".mode" not in mode:
        ecarts.append("début de cycle : mode d'un cycle détaché non lu dans `variables`")
    return ecarts


def _sequence_panne() -> list:
    doc = yaml.safe_load(PANNE_SCRIPT.read_text(encoding="utf-8"))
    return doc["mode_panne_coupure_secteur"]["sequence"]


def test_cycle_secours_non_attendu():
    for e in ecarts_cycle_secours(_sequence_panne()):
        check(False, f"T16 — {PANNE_SCRIPT.relative_to(ROOT)} : {e}")
    for e in ecarts_journal_debut(yaml.safe_load(LOG_DEBUT.read_text(encoding="utf-8"))[0]):
        check(False, f"T16 — {LOG_DEBUT.relative_to(ROOT)} : {e}")
    ok("T16 — cycle de secours lancé sans être attendu (panne secteur §20)")


def selftest() -> int:
    """T16 : la séquence réelle est acceptée, chaque mutation est refusée."""
    reference = yaml.safe_dump(_sequence_panne(), allow_unicode=True, width=10**6)
    detache = "action: script.turn_on\n      data:\n        variables:\n          mode: desinfection\n" \
              "      target:\n        entity_id: script.chauffage_ecs_cycle"
    mutations = {
        "cycle attendu": (detache, "action: script.chauffage_ecs_cycle"),
        "autre mode": ("mode: desinfection", "mode: ponctuel"),
        "garde retirée": (" and not cycle_en_cours", ""),
        "garde vidée": ("is_state(''script.chauffage_ecs_cycle'', ''on'')", "false"),
        "attente longue": ("00:00:30", "00:45:00"),
        "attente bloquante": ("continue_on_timeout: true", "continue_on_timeout: false"),
        "lancement retiré": ("entity_id: script.chauffage_ecs_cycle", "entity_id: script.autre"),
    }
    defauts = [f"référence refusée : {e}" for e in ecarts_cycle_secours(yaml.safe_load(reference))]
    for nom, (avant, apres) in mutations.items():
        mutee = reference.replace(avant, apres)
        if mutee == reference:
            defauts.append(f"mutation sans effet : {nom}")
        elif not ecarts_cycle_secours(yaml.safe_load(mutee)):
            defauts.append(f"mutation non détectée : {nom}")
    journal = LOG_DEBUT.read_text(encoding="utf-8")
    mutations_journal = {
        "écoute détachée retirée": ("service: turn_on", "service: turn_off"),
        "écoute directe retirée": ("        service: chauffage_ecs_cycle\n", "        service: autre\n"),
        "script non vérifié": ("'script.chauffage_ecs_cycle' in", "'script.' in"),
        "mode non lu": ("(d.variables | default({})).mode", "'ponctuel'"),
    }
    defauts += [f"référence refusée : {e}" for e in ecarts_journal_debut(yaml.safe_load(journal)[0])]
    for nom, (avant, apres) in mutations_journal.items():
        mutee = journal.replace(avant, apres)
        if mutee == journal:
            defauts.append(f"mutation sans effet : {nom}")
        elif not ecarts_journal_debut(yaml.safe_load(mutee)[0]):
            defauts.append(f"mutation non détectée : {nom}")
    for d in defauts:
        print(f"  • selftest T16 : {d}")
    print("❌ selftest KO" if defauts else
          f"✅ selftest T16 : {len(mutations) + len(mutations_journal)} mutations refusées")
    return 1 if defauts else 0


# ---------------------------------------------------------------------------
# T03 — Gardien hors cycle n'agit pas pendant un cycle (§07 §3.2)
# ---------------------------------------------------------------------------

def test_gardien_inhibe_pendant_cycle():
    """
    Vérifie que le gardien hors cycle est neutre pendant un cycle.

    Architecture constatée : la neutralité pendant cycle est portée par
    binary_sensor.ecs_consigne_hors_cycle_incoherente (sensor déclaratif
    qui encapsule la condition ecs_cycle_en_cours = off).
    Le gardien déclenche et conditionne sur ce sensor — pas sur
    ecs_cycle_en_cours directement.

    Test : présence de ecs_consigne_hors_cycle_incoherente dans le gardien.
    """
    content = read(GARDIEN_HORS_CYCLE)
    check(
        "ecs_consigne_hors_cycle_incoherente" in strip_comments(content),
        "T03 — gardien hors cycle ne consomme pas ecs_consigne_hors_cycle_incoherente (§07 §3.2)",
    )
    ok("T03 — gardien neutre pendant cycle via sensor consigne_incoherente (§07 §3.2)")


# ---------------------------------------------------------------------------
# T17 — le gardien réessaie quand l'empêchement cesse, en silence (§07 §3.2, §3.3)
# ---------------------------------------------------------------------------

INCOHERENTE = ("binary_sensor.ecs_consigne_hors_cycle_incoherente", "on")
SANS_PANNE = ("input_boolean.panne_secteur_active", "off")
REPRISES = [SANS_PANNE, ("binary_sensor.boiler_commandable_dhw_setpoint", "on")]


def _etats_exiges(conditions) -> set:
    """Couples (entité, état) exigés ensemble par une liste de conditions."""
    return {
        (c.get("entity_id"), c.get("state")) for c in conditions or []
        if isinstance(c, dict) and c.get("condition") == "state"
    }


def ecarts_reprise_gardien(gardien: dict) -> list[str]:
    ecarts = []
    for entite, etat in REPRISES:
        fronts = [d for d in gardien.get("trigger", [])
                  if d.get("entity_id") == entite and d.get("to") == etat]
        if not fronts:
            ecarts.append(f"aucune reprise quand {entite} passe à {etat}")
        for front in fronts:
            # 40 s = durée maximale d'une exécution (15 s + 10 s + 15 s).
            m = re.fullmatch(r"00:(\d{2}):(\d{2})", str(front.get("for", "")))
            if not m or int(m[1]) * 60 + int(m[2]) <= 40:
                ecarts.append(f"reprise sur {entite} sans délai de plus de 40 s")
            if "from" in front or "not_from" in front:
                ecarts.append(f"reprise sur {entite} limitée à certains états d'origine")
    if gardien.get("mode") != "single":
        ecarts.append("deux corrections pourraient se chevaucher")

    commandes = []

    def parcourir(etapes, exiges):
        for etape in etapes or []:
            service = etape.get("action") or etape.get("service")
            if service:
                commandes.append((service, etape.get("data"), exiges))
            for branche in etape.get("choose", []):
                parcourir(branche.get("sequence"),
                          _etats_exiges(branche.get("conditions")))
            parcourir(etape.get("default"), set())

    parcourir(gardien.get("action"), _etats_exiges(gardien.get("condition")))
    basses = [e["variables"].get("retour_temp") for e in gardien.get("action", []) if "variables" in e]
    if basses != [10]:
        ecarts.append(f"consigne basse {basses}, 10 °C attendus")
    if len(commandes) != 2:
        ecarts.append(f"{len(commandes)} appel(s) de service, deux tentatives attendues")
    for service, donnees, exiges in commandes:
        if service != "script.ecs_appliquer_consigne_bridge":
            ecarts.append(f"{service} appelé : le gardien corrige en silence, sans autre action")
        elif donnees != {"target_temp": "{{ retour_temp }}"}:
            ecarts.append("commande autre que le retour à la consigne basse")
        if not {INCOHERENTE, SANS_PANNE} <= exiges:
            ecarts.append("tentative sans vérifier l'incohérence et l'absence de panne secteur")
    return ecarts


def test_gardien_reprend_apres_empechement():
    """
    Le gardien écoute la fin de la panne secteur et le retour du pont, avec un
    délai supérieur à la durée d'une exécution, et n'appelle que le bridge.

    Le cas négatif est joué à chaque exécution : chaque mutation du gardien
    réel doit être refusée, sinon le contrôle échoue.
    """
    source = read(GARDIEN_HORS_CYCLE)
    for e in ecarts_reprise_gardien((yaml.safe_load(source) or [{}])[0]):
        check(False, f"T17 — gardien hors cycle : {e} (§07 §3.3)")
    panne = "input_boolean.panne_secteur_active"
    pont = "binary_sensor.boiler_commandable_dhw_setpoint"
    garde = f'condition: state\n{{0}}entity_id: {panne}\n{{0}}state: "off"'
    mutations = {
        "fin de panne non écoutée": (f'{panne}\n      to: "off"', f'{panne}\n      to: "on"'),
        "retour du pont non écouté": (f'{pont}\n      to: "on"', f'{pont}\n      to: "off"'),
        "délai retiré": ('      for: "00:01:00"\n', ""),
        "délai trop court": ("00:01:00", "00:00:40"),
        "origine imposée": (f"{pont}\n", f'{pont}\n      from: "off"\n'),
        "tentative 1 pendant une panne": (garde.format(" " * 6), "condition: state"),
        "tentative 2 pendant une panne": (garde.format(" " * 14), "condition: state"),
        "alerte ajoutée": ("    - delay:", "    - service: script.notification_envoyer\n    - delay:"),
        "consigne haute": ("retour_temp: 10", "retour_temp: 55"),
        "exécutions parallèles": ("mode: single", "mode: parallel"),
    }
    for nom, (avant, apres) in mutations.items():
        mutee = source.replace(avant, apres)
        check(
            mutee != source and bool(ecarts_reprise_gardien(yaml.safe_load(mutee)[0])),
            f"T17 — cas négatif accepté ou sans effet : {nom}",
        )
    ok(f"T17 — gardien : reprise après empêchement, sans alerte ; {len(mutations)} cas négatifs (§07 §3.3)")


# ---------------------------------------------------------------------------
# T18 — deux alertes de dernier recours, une par panne (§07 §8)
# ---------------------------------------------------------------------------

ALERTE_SANS_EFFET = ROOT / "11_automations/ecs/alerte_chauffe_sans_effet.yaml"
ALERTE_CONSIGNE_HAUTE = ROOT / "11_automations/ecs/consigne_10/alerte_consigne_haute.yaml"
CONSIGNE = "sensor.boiler_dhw_setpoint"
VERROU = "input_boolean.ecs_cycle_en_cours"
SCRIPT_CYCLE = "script.chauffage_ecs_cycle"
PANNE = "input_boolean.panne_secteur_active"
STABLE = "input_boolean.systeme_stable"
PONT = "binary_sensor.boiler_commandable_dhw_setpoint"
BALLON = "sensor.ecs_temperature_ballon_securisee"
CONFORT = "input_number.ecs_consigne_temperature"
MAINTENANT = datetime(2026, 1, 1)
ENVOI = "script.notification_envoyer"


def _nombre(valeur) -> bool:
    try:
        float(valeur)
    except (TypeError, ValueError):
        return False
    return True


@lru_cache(maxsize=None)
def _compiler(gabarit: str):
    env = Environment()
    env.filters["float"] = lambda v, defaut=0: float(v) if _nombre(v) else defaut
    return env.from_string(gabarit)


class _Etats:
    """`states('x.y')` et `states.x.y`, avec l'ancienneté de l'état."""

    def __init__(self, etats: dict):
        self.etats = etats

    def __call__(self, entite):
        return self.etats.get(entite, ("unknown", 0))[0]

    def __getattr__(self, domaine):
        def objet(nom):
            etat, age = self.etats[f"{domaine}.{nom}"]
            return SimpleNamespace(state=etat, last_changed=MAINTENANT - timedelta(seconds=age))
        return type("Domaine", (), {"__getattr__": lambda _, nom: objet(nom)})()


def _vrai(gabarit: str, etats: dict) -> bool:
    lus = _Etats(etats)
    return _compiler(str(gabarit)).render(
        is_state=lambda e, v: lus(e) == v, states=lus, is_number=_nombre,
        now=lambda: MAINTENANT).strip() == "True"


@lru_cache(maxsize=None)
def _situations(axes: tuple) -> list[dict]:
    """Toutes les combinaisons des états utiles, `(valeur, ancienneté en secondes)`."""
    fixes = {CONSIGNE: ("10", 0), VERROU: ("off", 0), SCRIPT_CYCLE: ("off", 0),
             PANNE: ("off", 0), STABLE: ("on", 0), PONT: ("on", 0),
             BALLON: ("35", 0), CONFORT: ("50", 0)}
    noms = [nom for nom, _ in axes]
    return [{**fixes, **dict(zip(noms, valeurs))}
            for valeurs in product(*(valeurs for _, valeurs in axes))]


def _bascules(*valeurs):
    return tuple((v, 0) for v in valeurs)


OUI_NON = _bascules("off", "on")
# Anciennetés de part et d'autre de chaque seuil : 120 s, 300 s et 1740 s.
AGES_CONSIGNE = tuple((v, a) for v in ("10", "55", "unavailable") for a in (119, 120, 299, 300))
AGES_PONT = tuple((v, a) for v in ("on", "off", "unavailable") for a in (299, 300, 1739, 1740))


def _tenue(e):
    """Consigne haute gardée 2 minutes : la chauffe a eu lieu."""
    return e[CONSIGNE][0] == "55" and e[CONSIGNE][1] >= 120


def _perdu(e):
    """L'alerte du pont prévient à 30 minutes ; marge d'une minute."""
    return e[PONT][0] != "on" and e[PONT][1] >= 1740


def _basse(e):
    return e[CONSIGNE][0] == "10"


def _hors_chauffe(e):
    return e[VERROU][0] == e[SCRIPT_CYCLE][0] == "off"


def _commun(alerte: dict, source: str, ident: str) -> list[str]:
    """Une exécution suit une panne : persistante, mobile détaché, attente, retrait."""
    ecarts = []
    if alerte.get("id") != ident:
        ecarts.append(f"identifiant {alerte.get('id')}, attendu {ident}")
    if (alerte.get("mode"), alerte.get("max_exceeded")) != ("single", "silent"):
        ecarts.append("`single` et `silent` requis : sinon un message par essai")
    if alerte.get("condition") or re.search(r"^\s*(- )?enabled\s*:", source, re.MULTILINE):
        ecarts.append("une condition globale ou un `enabled` peut rendre l'alerte muette")
    fin = alerte["action"][-4:]
    creer, envoyer, attendre, retirer = fin
    if (creer.get("service"), envoyer.get("service"), retirer.get("service")) != (
            "persistent_notification.create", "script.turn_on",
            "persistent_notification.dismiss") or "wait_template" not in attendre:
        ecarts.append("ordre attendu : persistante, mobile détaché, attente, retrait")
        return ecarts
    if envoyer.get("target", {}).get("entity_id") != ENVOI:
        ecarts.append(f"le mobile ne passe pas par {ENVOI}")
    if creer["data"]["notification_id"] != retirer["data"]["notification_id"]:
        ecarts.append("la persistante posée n'est pas celle qui est retirée")
    if "timeout" in attendre:
        ecarts.append("le suivi s'arrête avant le rétablissement")
    if any("service" in etape for etape in alerte["action"][:-4]):
        ecarts.append("l'alerte observe : aucun autre service")
    return ecarts


class _Lecture(dict):
    """Retient les entités dont dépend le résultat attendu."""

    def __init__(self, etats):
        super().__init__(etats)
        self.lues = set()

    def __getitem__(self, entite):
        self.lues.add(entite)
        return super().__getitem__(entite)


def _comparer(nom: str, gabarit: str, attendu) -> list[str]:
    """Le gabarit et l'attendu sont comparés sur tout ce que l'un ou l'autre lit."""
    valeurs = {CONSIGNE: AGES_CONSIGNE, PONT: AGES_PONT, VERROU: OUI_NON, SCRIPT_CYCLE: OUI_NON,
               PANNE: OUI_NON, STABLE: OUI_NON, BALLON: _bascules("35", "50", "unavailable")}
    # `and` et `or` s'arrêtent tôt : on part de situations opposées pour tout voir lire.
    lues = set()
    for consigne, bascule, pont in product(("10", "55"), ("off", "on"), ("on", "off")):
        essai = _Lecture({CONSIGNE: (consigne, 0), PONT: (pont, 0), BALLON: ("35", 0),
                          **{b: (bascule, 0) for b in (VERROU, SCRIPT_CYCLE, PANNE, STABLE)}})
        attendu(essai)
        lues |= essai.lues
    axes = tuple((e, v) for e, v in valeurs.items() if e in lues or e in str(gabarit))
    faux = [e for e in _situations(axes) if _vrai(gabarit, e) != attendu(e)]
    return [f"{nom} : résultat faux pour {faux[0]}"] if faux else []


def ecarts_chauffe_sans_effet(source: str) -> list[str]:
    alerte = yaml.safe_load(source)[0]
    ecarts = _commun(alerte, source, "10250000000034")
    if alerte["trigger"] != [{"platform": "state", "entity_id": VERROU,
                              "from": "off", "to": "on"}]:
        ecarts.append("le suivi doit commencer avec la chauffe")
    _, suivi, garde = alerte["action"][:-4]
    chauffe, panne, pont = suivi["repeat"]["sequence"]
    ecarts += _comparer("fin de chauffe", chauffe["wait_template"],
                        lambda e: _tenue(e) or _perdu(e) or _hors_chauffe(e))
    if {"timeout"} & (set(chauffe) | set(pont)):
        ecarts.append("conclusion possible avant la fin de la chauffe ou le retour du pont")
    if _etats_exiges(panne["if"]) != {(PANNE, "on")} or "stop" not in panne["then"][0]:
        ecarts.append("chauffe coupée par une panne secteur : silence attendu")
    ecarts += _comparer("retour du pont", pont["wait_template"],
                        lambda e: _tenue(e) or _perdu(e) or e[PONT][0] == "on")
    ecarts += _comparer("fin du suivi", suivi["repeat"]["until"],
                        lambda e: _tenue(e) or _perdu(e)
                        or (_hors_chauffe(e) and e[PONT][0] == "on"))
    ecarts += _comparer("garde avant l'envoi", garde["value_template"],
                        lambda e: not _tenue(e) and e[CONSIGNE][0] != "unavailable"
                        and e[BALLON][0] != "50" and e[PONT][0] == "on" and e[PANNE][0] == "off")
    return ecarts + _comparer("rétablissement", alerte["action"][-2]["wait_template"], _tenue)


def ecarts_consigne_haute(source: str) -> list[str]:
    def _anormale(e):
        return not _basse(e) and _hors_chauffe(e) and e[PANNE][0] == "off"

    def _lisible(e):
        return e[PONT][0] == "on" and e[CONSIGNE][0] != "unavailable"

    def _etablie(e):
        """Lisible depuis 5 minutes : le gardien a eu le temps de réessayer."""
        return _lisible(e) and min(e[PONT][1], e[CONSIGNE][1]) >= 300

    alerte = yaml.safe_load(source)[0]
    ecarts = _commun(alerte, source, "10250000000035")
    (declencheur,) = alerte["trigger"]
    if declencheur.get("for") != "00:30:00":
        ecarts.append(f"délai de {declencheur.get('for')}, 30 min attendues")
    ecarts += _comparer("déclencheur", declencheur["value_template"],
                        lambda e: _anormale(e) and e[STABLE][0] == "on")
    pont, garde = alerte["action"][:-4]
    retour, reprise = pont["then"]
    ecarts += _comparer("pont absent ou à peine revenu", pont["if"][0]["value_template"],
                        lambda e: not _etablie(e))
    ecarts += _comparer("retour du pont", retour["wait_template"], _lisible)
    if "timeout" in retour:
        ecarts.append("conclusion possible sans avoir relu la consigne")
    ecarts += _comparer("reprise du gardien", reprise["wait_template"], _basse)
    if (reprise.get("timeout"), reprise.get("continue_on_timeout")) != ("00:05:00", True):
        ecarts.append("le gardien doit avoir 5 min pour réessayer")
    ecarts += _comparer("garde avant l'envoi", garde["value_template"], _anormale)
    return ecarts + _comparer("rétablissement", alerte["action"][-2]["wait_template"], _basse)


def test_alertes_de_dernier_recours():
    """
    Les gabarits réels sont évalués sur toutes les combinaisons d'états, puis
    chaque mutation du YAML réel doit être refusée.
    """
    def _ecarts(regle, source):
        try:
            return regle(source)
        except Exception as exc:  # structure ou gabarit illisible : non conforme
            return [f"automatisation absente ou illisible ({exc!r})"]

    communes = {
        "un message par essai": ("mode: single", "mode: parallel"),
        "condition globale": ("condition: []", "condition: [{condition: sun, after: sunset}]"),
        "alerte désactivée": ("  action:\n", "  action:\n    - enabled: false\n"),
        "mobile bloquant": ("service: script.turn_on", "service: script.notification_envoyer"),
        "persistante jamais retirée": ("persistent_notification.dismiss", "logbook.log"),
        "panne secteur ignorée": (PANNE, STABLE),
    }
    cas = [
        (ALERTE_SANS_EFFET, ecarts_chauffe_sans_effet, {
            **communes,
            "conclusion au watchdog": (f"and is_state('{SCRIPT_CYCLE}', 'off')", ""),
            "doublon avec l'alerte du pont": (">= 1740", ">= 1860"),
            "absence du pont ignorée": ("p.state != 'on'", "false"),
            "consigne à peine lue prise pour une chauffe": (">= 120", ">= 0"),
            "consigne haute jamais reconnue": ("| float(10) > 10", "| float(10) > 99"),
            "jugement au retour du pont, chauffe en cours": ("(finie and p is not none", "(p is not none"),
            "ballon chaud signalé": ("not tenue and not chaud", "not tenue"),
            "consigne illisible prise pour une panne": (f"and is_number(states('{CONSIGNE}'))\n", "\n"),
        }),
        (ALERTE_CONSIGNE_HAUTE, ecarts_consigne_haute, {
            **communes,
            "délai changé": ('for: "00:30:00"', 'for: "00:05:00"'),
            "chauffe prise pour une anomalie": (f"and is_state('{VERROU}', 'off')", "and true"),
            "retour du pont à la dernière seconde": ("< 300 }}", "< 0 }}"),
            "gardien non attendu": ('timeout: "00:05:00"', 'timeout: "00:00:05"'),
            "consigne illisible non vue": ("| float(0) != 10 }}\n      for", "| float(10) != 10 }}\n      for"),
        }),
    ]
    for fichier, regle, mutations in cas:
        source = read(fichier)
        for e in _ecarts(regle, source):
            check(False, f"T18 — {fichier.name} : {e} (§07 §8)")
        for nom, (avant, apres) in mutations.items():
            mutee = source.replace(avant, apres)
            check(mutee != source and bool(_ecarts(regle, mutee)),
                  f"T18 — {fichier.name} : cas négatif accepté ou sans effet : {nom}")
    ok(f"T18 — alertes de dernier recours ; {sum(len(m) for *_, m in cas)} cas négatifs (§07 §8)")


# ---------------------------------------------------------------------------
# T04 — Watchdog présent et référence ecs_cycle_en_cours (§06 §4 / §07 §6)
# ---------------------------------------------------------------------------

def test_watchdog_present():
    """
    Vérifie que l'automation watchdog existe et consomme ecs_cycle_en_cours.
    Le watchdog est le dernier rempart de sûreté (§07 §6).
    """
    check(
        WATCHDOG_FILE.is_file(),
        f"T04 — watchdog.yaml absent de {WATCHDOG_FILE.relative_to(ROOT)}",
    )
    content = read(WATCHDOG_FILE)
    check(
        "ecs_cycle_en_cours" in content,
        "T04 — watchdog.yaml ne consomme pas ecs_cycle_en_cours",
    )
    ok("T04 — watchdog présent et consomme ecs_cycle_en_cours (§07 §6)")


# ---------------------------------------------------------------------------
# T05 — Watchdog libère le verrou (§07 §6.1)
# ---------------------------------------------------------------------------

def test_watchdog_libere_verrou():
    """
    Vérifie que le watchdog écrit input_boolean.ecs_cycle_en_cours → off.
    Invariant §07 §6.1 : libération unilatérale du verrou en cas d'expiration.
    """
    lines = [
        line for line in read(WATCHDOG_FILE).splitlines()
        if not line.lstrip().startswith("#")
    ]
    write_service = re.compile(r"input_boolean\.turn_off")
    target_entity = re.compile(r"ecs_cycle_en_cours")

    found = False
    for i, line in enumerate(lines):
        if not write_service.search(line):
            continue
        for k in range(i + 1, min(i + 5, len(lines))):
            if target_entity.search(lines[k]):
                found = True
                break
    check(found, "T05 — watchdog ne libère pas ecs_cycle_en_cours (§07 §6.1)")
    ok("T05 — watchdog libère le verrou ECS (§07 §6.1)")


# ---------------------------------------------------------------------------
# T06 — reset_verrou_cycle.yaml présent (§10 §4 résilience post-reboot)
# ---------------------------------------------------------------------------

def test_reset_verrou_present():
    """
    Vérifie que l'automation de réinitialisation du verrou post-reboot existe.
    Contrat §10 §4 : restauration des verrous critiques après redémarrage.
    """
    check(
        RESET_VERROU.is_file(),
        f"T06 — reset_verrou_cycle.yaml absent de {RESET_VERROU.relative_to(ROOT)}",
    )
    content = read(RESET_VERROU)
    check(
        "ecs_cycle_en_cours" in content,
        "T06 — reset_verrou_cycle.yaml ne traite pas ecs_cycle_en_cours",
    )
    ok("T06 — reset_verrou_cycle présent (§10 §4)")


# ---------------------------------------------------------------------------
# T07 — appliquer_consigne_bridge écrit request_id avant MQTT (§application_consigne)
# ---------------------------------------------------------------------------

def test_bridge_ecrit_request_id_avant_mqtt():
    """
    Vérifie que appliquer_consigne_bridge référence boiler_req_dhw_set_setpoint
    (helper de corrélation) et publie la commande ECS.
    Garantie contractuelle : le request_id est écrit avant publication.

    ORACLE AMENDÉ. L'ancien contrôle exigeait le littéral
    `boiler/command/dhw/set_setpoint`. Ce topic n'existe plus : la surface cible
    expose UN SEUL topic de commande pour toute l'installation, et c'est le
    champ `role` du payload qui identifie la consigne ECS.

    Deux exigences remplacent donc le littéral :
      - le script publie sur un topic se terminant par `/command` ;
      - le payload porte `"role": "dhw_setpoint"`.

    La racine n'est délibérément PAS épinglée ici : elle est une valeur de
    CONFIGURATION côté écrivain souverain, et la CI n'a pas à en faire autorité.
    Le contrôle porte sur ce qui est contractuel — le suffixe et le rôle.

    Réf : contrats/boiler/script_executif.md §7.3 (v1.4),
          contrats/ecs/application_consigne.md (V1.1)
    """
    content = read(BRIDGE_SCRIPT)
    corps = strip_comments(content)
    check(
        "boiler_req_dhw_set_setpoint" in corps,
        "T07 — appliquer_consigne_bridge ne référence pas boiler_req_dhw_set_setpoint",
    )
    check(
        re.search(r'topic:\s*"[^"]*/command"', corps) is not None,
        "T07 — appliquer_consigne_bridge ne publie pas sur un topic de commande "
        "se terminant par /command",
    )
    check(
        re.search(r'"role"\s*:\s*"dhw_setpoint"', corps) is not None,
        "T07 — appliquer_consigne_bridge ne porte pas le rôle dhw_setpoint "
        "dans le payload de commande",
    )
    ok("T07 — bridge référence request_id, topic de commande et rôle (§application_consigne)")


# ---------------------------------------------------------------------------
# T08 — appliquer_consigne_bridge attend un ACK (§application_consigne)
# ---------------------------------------------------------------------------

def test_bridge_attend_ack():
    """
    Vérifie que appliquer_consigne_bridge attend une conclusion ACK
    en lisant sensor.boiler_ack_dhw_set_setpoint_result ou équivalent.
    Garantie contractuelle : attente d'une conclusion applied/rejected/timeout.
    """
    content = read(BRIDGE_SCRIPT)
    check(
        "boiler_ack_dhw_set_setpoint" in strip_comments(content),
        "T08 — appliquer_consigne_bridge ne lit pas le capteur ACK",
    )
    ok("T08 — bridge attend une conclusion ACK (§application_consigne)")


# ---------------------------------------------------------------------------
# T09 — appliquer_consigne_confirmee écrit ecs_cycle_last_action_status (§confirmee)
# ---------------------------------------------------------------------------

def test_confirmee_ecrit_status():
    """
    Vérifie que ecs_appliquer_consigne_confirmee écrit
    input_text.ecs_cycle_last_action_status.
    Contrat §confirmee : sortie contractuelle déterministe.
    """
    content = read(CONFIRMEE_SCRIPT)
    check(
        "ecs_cycle_last_action_status" in strip_comments(content),
        "T09 — appliquer_consigne_confirmee n'écrit pas ecs_cycle_last_action_status",
    )
    ok("T09 — confirmee écrit ecs_cycle_last_action_status (§confirmee)")


# ---------------------------------------------------------------------------
# T10 — appliquer_consigne_confirmee n'appelle pas session_close (§confirmee §interdictions)
# ---------------------------------------------------------------------------

def test_confirmee_no_session_close():
    """
    Vérifie que ecs_appliquer_consigne_confirmee ne referme pas la session ECS.
    Interdiction contractuelle §confirmee : le couplage exécuteur/session
    appartient exclusivement à l'orchestrateur.
    """
    cleaned = strip_comments(read(CONFIRMEE_SCRIPT))
    check(
        "ecs_cycle_session_close" not in cleaned,
        "T10 — confirmee appelle ecs_cycle_session_close (interdit §confirmee)",
    )
    ok("T10 — confirmee sans appel session_close (§confirmee)")


# ---------------------------------------------------------------------------
# T11 — appliquer_consigne_confirmee ne fait pas wait_template (§confirmee §interdictions)
# ---------------------------------------------------------------------------

def test_confirmee_no_wait_template():
    """
    Vérifie que ecs_appliquer_consigne_confirmee n'utilise pas wait_template.
    Interdiction contractuelle §confirmee.
    """
    cleaned = strip_comments(read(CONFIRMEE_SCRIPT))
    check(
        "wait_template" not in cleaned,
        "T11 — confirmee utilise wait_template (interdit §confirmee)",
    )
    ok("T11 — confirmee sans wait_template (§confirmee)")


# ---------------------------------------------------------------------------
# T12 — autocorrect_offsets conditionné à ecs_autocorrect_active (§11 invariant 1)
# ---------------------------------------------------------------------------

def test_autocorrect_gate_active():
    """
    Vérifie que ecs_autocorrect_offsets consomme input_boolean.ecs_autocorrect_active.
    Invariant §11 §8.1 : le service ne s'exécute pas si ecs_autocorrect_active = off.
    """
    content = read(AUTOCORRECT_SCRIPT)
    check(
        "ecs_autocorrect_active" in strip_comments(content),
        "T12 — autocorrect_offsets ne consomme pas ecs_autocorrect_active (§11 invariant 1)",
    )
    ok("T12 — autocorrect conditionné à ecs_autocorrect_active (§11)")


# ---------------------------------------------------------------------------
# T13 — autocorrect_offsets lit ecs_resume_dernier_cycle_fige (§11 §3.2)
# ---------------------------------------------------------------------------

def test_autocorrect_lit_resume_fige():
    """
    Vérifie que ecs_autocorrect_offsets lit le résumé figé canonique.
    Contrat §11 §3.2 : source pivot — données figées post-cycle uniquement.
    """
    content = read(AUTOCORRECT_SCRIPT)
    check(
        "ecs_resume_dernier_cycle_fige" in content,
        "T13 — autocorrect_offsets ne lit pas ecs_resume_dernier_cycle_fige (§11 §3.2)",
    )
    ok("T13 — autocorrect lit le résumé figé canonique (§11 §3.2)")


# ---------------------------------------------------------------------------
# T14 — panne_secteur_active déclaré dans son fichier canonique
# ---------------------------------------------------------------------------

def test_panne_secteur_declared():
    """
    Vérifie que input_boolean.panne_secteur_active est déclaré
    dans son fichier canonique.
    """
    content = read(PANNE_BOOL_FILE)
    check(
        bool(re.search(r"^\s*panne_secteur_active\s*:", content, re.MULTILINE)),
        f"T14 — input_boolean.panne_secteur_active absent de {PANNE_BOOL_FILE.relative_to(ROOT)}",
    )
    ok("T14 — input_boolean.panne_secteur_active déclaré")


# ---------------------------------------------------------------------------
# T15 — verrou ayant survécu à son watchdog, soldé au démarrage (§06 §4.3)
# ---------------------------------------------------------------------------

def _conditions(branche: dict) -> dict:
    """Conditions d'état d'une branche : entité → (état, durée)."""
    return {
        c.get("entity_id"): (c.get("state"), c.get("for"))
        for c in branche.get("conditions", [])
        if isinstance(c, dict) and c.get("condition") == "state"
    }


def _panne_naissante_exclue(conditions: list) -> bool:
    """`coupure_secteur` pas à on, OU panne ouverte depuis un délai."""
    for c in conditions:
        if not isinstance(c, dict) or c.get("condition") != "or":
            continue
        voies = c.get("conditions", [])
        sans_coupure = any(
            v.get("condition") == "not"
            and _conditions(v).get("binary_sensor.coupure_secteur", ("",))[0] == "on"
            for v in voies
        )
        etat, duree = _conditions(c).get("input_boolean.panne_secteur_active", (None, None))
        if len(voies) == 2 and sans_coupure and etat == "on" and duree:
            return True
    return False


def test_reset_verrou_watchdog_perdu():
    """
    Une seule branche de 10250000000022 solde le cycle, sous quatre conditions
    (verrou on, watchdog idle depuis un délai, script de cycle off, pas de panne
    secteur qui s'ouvre). AVANT de fermer la session, elle demande le retour à
    10 °C et marque le cycle non valide.
    """
    autos = yaml.safe_load(read(RESET_VERROU)) or []
    auto = next((a for a in autos if str(a.get("id")) == "10250000000022"), {})
    fermeture = "script.ecs_cycle_session_close"
    branches = [
        b for etape in auto.get("action", []) for b in etape.get("choose", [])
        if any(e.get("action") == fermeture for e in b.get("sequence", []))
    ]
    check(
        len(branches) == 1,
        "T15 — aucune branche unique ne solde un verrou ayant survécu à son "
        "watchdog (§06 §4.3)",
    )
    for branche in branches:
        etats = _conditions(branche)
        communes = _conditions({"conditions": auto.get("condition", [])})
        check(
            communes.get("input_boolean.ecs_cycle_en_cours", ("",))[0] == "on",
            "T15 — le solde n'exige pas le verrou on (§06 §4.3)",
        )
        etat, duree = etats.get("timer.ecs_cycle_watchdog", (None, None))
        check(
            etat == "idle" and bool(duree),
            "T15 — le solde n'exige pas un watchdog idle depuis un délai : il "
            "doublerait un watchdog actif ou qui vient d'expirer (§06 §4.3)",
        )
        check(
            etats.get("script.chauffage_ecs_cycle", ("",))[0] == "off",
            "T15 — le solde peut fermer un cycle en exécution (§06 §4.3)",
        )
        check(
            _panne_naissante_exclue(branche.get("conditions", [])),
            "T15 — le solde peut couper le cycle de secours d'une panne secteur "
            "qui s'ouvre au démarrage (§06 §4.3)",
        )
        etapes = branche["sequence"]
        rang = [e.get("action") for e in etapes].index(fermeture)
        check(
            any(
                e.get("action") == "script.ecs_appliquer_consigne_bridge"
                and e.get("data", {}).get("target_temp") == 10
                and e.get("continue_on_error") is True
                for e in etapes[:rang]
            ),
            "T15 — la session est fermée sans demande préalable de retour à "
            "10 °C tolérante à l'échec (§06 §4.3, §09 §3)",
        )
        check(
            any(
                e.get("action") == "input_text.set_value"
                and e.get("target", {}).get("entity_id")
                == "input_text.ecs_dernier_cycle_resume"
                and "~ '|non'" in str(e.get("data", {}).get("value"))
                for e in etapes[:rang]
            ),
            "T15 — la session est fermée sans marquer le cycle non valide : le gel "
            "exploiterait un cycle interrompu (§06 §4.3, §10 §8)",
        )
    ok("T15 — verrou ayant survécu à son watchdog soldé au démarrage (§06 §4.3)")


# ---------------------------------------------------------------------------
# Registre
# ---------------------------------------------------------------------------

TESTS = [
    test_gardien_hors_cycle_present,
    test_gardien_inhibe_panne_secteur,
    test_cycle_secours_non_attendu,
    test_gardien_inhibe_pendant_cycle,
    test_gardien_reprend_apres_empechement,
    test_alertes_de_dernier_recours,
    test_watchdog_present,
    test_watchdog_libere_verrou,
    test_reset_verrou_present,
    test_bridge_ecrit_request_id_avant_mqtt,
    test_bridge_attend_ack,
    test_confirmee_ecrit_status,
    test_confirmee_no_session_close,
    test_confirmee_no_wait_template,
    test_autocorrect_gate_active,
    test_autocorrect_lit_resume_fige,
    test_panne_secteur_declared,
    test_reset_verrou_watchdog_perdu,
]

if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(selftest())

    print("Arsenal — Contrat ECS Sécurité & Gardiens\n")
    for test_fn in TESTS:
        test_fn()

    if ERRORS:
        print("\n❌ CONTRAT ECS_SECURITE NON CONFORME\n")
        for err in ERRORS:
            print(f"  • {err}")
        sys.exit(1)
    else:
        print("\n✅ CONTRAT ECS_SECURITE CONFORME")
