#!/usr/bin/env python3
"""
Arsenal — Vérification contractuelle : Résilience des intégrations
Contrat (source normative) : 00_documentation_arsenal/contrats/resilience_integrations.md (v1.1)

Mode report-only par défaut. Lit le registre comme source d'autorité et
le compare au dépôt réel. Ne modifie aucun runtime.

Variables d'environnement :
  RESILIENCE_CHECK_MODE = report (défaut) | strict
  STRICT_ON_NEW         = 0 (défaut) | 1     (en report : FAIL => exit 1)

Codes de sortie :
  0  conforme (selon le mode)
  1  échec de conformité (FAIL, ou DETTE en strict)
  2  erreur interne du checker (registre/fichier illisible)
"""

import os
import sys
import re
from pathlib import Path

try:
    import yaml
except Exception as exc:  # pragma: no cover
    print(f"❌ ERREUR INTERNE : PyYAML indisponible ({exc})")
    sys.exit(2)


ROOT = Path(__file__).resolve().parents[2]
REGISTRE = ROOT / "scripts" / "arsenal_contracts" / "resilience_integrations_registre.yaml"

DIR_GROUPS = ROOT / "02_groups" / "integrations"
FILE_AGE = ROOT / "12_template_sensors" / "system" / "integrations" / "age_des_donnees.yaml"
# Fichiers de fraîcheur/liveness arrosage soumis à la MÊME doctrine last_reported
# (R14). Périmètre strictement limité à ces calculs de fraîcheur — pas de
# bannissement global de last_updated (usages légitimes ailleurs).
FILES_ARROSAGE_FRAICHEUR = [
    ROOT / "12_template_sensors" / "arrosage" / "pont_donnees_fraiches.yaml",
    ROOT / "12_template_sensors" / "arrosage" / "reservoir_sol.yaml",
]
# R6 (contrat 03 §6 / 17 §1) : la coexistence rain_delay ne doit neutraliser le
# secours que si le pont est FRAIS. Verrou anti-régression sur le script écrivain.
FILE_RAIN_DELAY = ROOT / "10_scripts" / "arrosage" / "rain_delay_appliquer.yaml"
GATE_NEUTRALISATION = "maitre_on and dispo_ok and frais_ok"
# C18 (contrat 03 §6.1/§6.2) : la SANTÉ du pont (sensor.rain_bird_pont_sante)
# ne dépend d'AUCUNE valeur RSSI — elle repose sur disponibilité + fraîcheur.
# Verrou anti-régression ciblé sur le bloc `state:` seul (les RSSI restent
# légitimes en attributs diagnostiques, non contrôlés ici).
FILE_PONT_SANTE = ROOT / "12_template_sensors" / "arrosage" / "pont_sante.yaml"
DIR_TEMPLATES = ROOT / "12_template_sensors"
FILE_ETAT = ROOT / "12_template_sensors" / "system" / "integrations" / "etat.yaml"
# Axe 3 — capteurs d'etat des entrees de configuration (templates a triggers).
FILE_ETAT_ENTREES = ROOT / "12_template_sensors" / "system" / "integrations" / "etat_entrees.yaml"
FILE_WAN = ROOT / "12_template_sensors" / "system" / "connectivite" / "internet" / "contexte_wan_indisponible.yaml"
FILE_SCRIPT_CANON = ROOT / "10_scripts" / "system" / "resilience_integration_recover.yaml"
DIR_TIMERS = ROOT / "08_timers" / "reload_integrations"
DIR_COMPTEURS = ROOT / "03_input_numbers" / "system" / "reload_integrations"

# R-OBS-1 (contrat §9.1) — couche OBSERVATION de la résilience : tout bloc à
# déclencheurs doit inclure `event_template_reloaded`, faute de quoi le capteur
# reste `unknown` après un rechargement des modèles. Sur ces capteurs-là, les
# sources ne bougent pas en fonctionnement normal : la fenêtre aveugle dure
# jusqu'au prochain incident, et la carte affiche un gris indiscernable d'une
# panne.
#
# ⚠️ PÉRIMÈTRE VOLONTAIREMENT ÉNUMÉRÉ, ET NON « tout 12_template_sensors »
# Le dépôt compte ~700 blocs à déclencheurs. La très grande majorité dérive
# des mesures dont les sources tiquent en permanence : elles se réévaluent
# seules en quelques secondes. Étendre la règle à tout le dépôt imposerait une
# réécriture de masse sans défaut constaté derrière. Ajouter un fichier ici est
# une décision, pas une formalité.
FILES_OBSERVATION_RESILIENCE = [
    ROOT / "12_template_sensors" / "system" / "integrations" / "ancrage.yaml",
    ROOT / "12_template_sensors" / "system" / "integrations" / "couverture.yaml",
    ROOT / "12_template_sensors" / "system" / "integrations" / "etat_entrees.yaml",
    ROOT / "12_template_sensors" / "couleurs" / "integrations.yaml",
    # Axe N2 Zigbee2MQTT (contrat §7.1, C60 lot 3a) : l'état N2 doit être
    # forcé à `indeterminee` au rechargement des modèles (R-Z2M-3).
    ROOT / "12_template_sensors" / "system" / "integrations" / "zigbee2mqtt_communication.yaml",
]
EVENT_RELOAD = "event_template_reloaded"

# R-COUVERTURE-4 (contrat §10.2) — une dérogation se déclare par ENTITÉ TÉMOIN.
# Le registre porte le motif et le critère de levée ; le fichier runtime porte
# le filtre effectif. Les deux doivent désigner exactement les mêmes témoins :
# une dérogation motivée au registre mais absente du runtime ne dérobe rien, et
# une dérogation câblée au runtime mais absente du registre est un silence sans
# motif — très exactement ce que R-COUVERTURE-1 interdit.
FILE_COUVERTURE = ROOT / "12_template_sensors" / "system" / "integrations" / "couverture.yaml"
RE_TEMOINS = re.compile(
    r"set\s+derogations_temoins\s*=\s*\[(.*?)\]", re.S)


# ──────────────────────────────────────────────────────────────
# Loader YAML tolérant aux tags HA (!secret, !include, etc.)
# ──────────────────────────────────────────────────────────────

class HALoader(yaml.SafeLoader):
    pass


def _opaque(loader, node):
    return "OPAQUE_TAG"


for _tag in ("!secret", "!include", "!include_dir_merge_list",
             "!include_dir_merge_named", "!include_dir_list",
             "!include_dir_named", "!env_var", "!input"):
    HALoader.add_constructor(_tag, _opaque)
HALoader.add_multi_constructor("!", lambda l, s, n: "OPAQUE_TAG")


def load_yaml(path: Path):
    if not path.is_file():
        return None
    return yaml.load(path.read_text(encoding="utf-8", errors="ignore"), Loader=HALoader)


# ──────────────────────────────────────────────────────────────
# Catégories de verdict
# ──────────────────────────────────────────────────────────────

PASS, DETTE, EXCEPTION, WARN, FAIL = "PASS", "DETTE", "EXCEPTION", "WARN", "FAIL"
RESULTS = []  # (integration, regle, categorie, message)


def record(integ, regle, categorie, message):
    RESULTS.append((integ, regle, categorie, message))


# ──────────────────────────────────────────────────────────────
# Helpers de résolution dans le dépôt réel
# ──────────────────────────────────────────────────────────────

def group_keys():
    keys = set()
    for f in sorted(DIR_GROUPS.glob("*.yaml")):
        data = load_yaml(f)
        if isinstance(data, dict):
            keys.update(data.keys())
    return keys


def template_unique_ids(path: Path):
    uids = set()
    data = load_yaml(path)
    if not isinstance(data, list):
        return uids
    for block in data:
        if not isinstance(block, dict):
            continue
        for _domain, entries in block.items():
            if isinstance(entries, list):
                for e in entries:
                    if isinstance(e, dict) and "unique_id" in e:
                        uids.add(str(e["unique_id"]))
    return uids


def entites_derivees():
    """Toutes les entites PRODUITES par les templates du depot.

    Sert a R15 : une entite definie ici est, par construction, DERIVEE
    (template, consolidation, facade, valeur stabilisee). Elle ne peut pas
    appartenir a un perimetre de detection (R-ANCRAGE-2), car elle porte sa
    propre cadence de rafraichissement et sa propre logique de disponibilite,
    toutes deux decouplees de l'integration observee.
    """
    derivees = set()
    for f in sorted(DIR_TEMPLATES.rglob("*.yaml")):
        data = load_yaml(f)
        if not isinstance(data, list):
            continue
        for block in data:
            if not isinstance(block, dict):
                continue
            for domaine, entries in block.items():
                if domaine not in ("sensor", "binary_sensor"):
                    continue
                if not isinstance(entries, list):
                    continue
                for e in entries:
                    if isinstance(e, dict) and "unique_id" in e:
                        derivees.add(f"{domaine}.{e['unique_id']}")
    return derivees


def membres_groupe(nom_groupe):
    """Membres declares d'un group.* du depot (liste d'entity_id)."""
    for f in sorted(DIR_GROUPS.glob("*.yaml")):
        data = load_yaml(f)
        if isinstance(data, dict) and nom_groupe in data:
            bloc = data[nom_groupe] or {}
            ents = bloc.get("entities") or []
            return [str(e) for e in ents if isinstance(e, str)]
    return []


def gel_thresholds():
    """Map unique_id gel_avere_* -> seuil numérique (depuis etat.yaml)."""
    thresholds = {}
    data = load_yaml(FILE_ETAT)
    if not isinstance(data, list):
        return thresholds
    for block in data:
        if not isinstance(block, dict):
            continue
        for _domain, entries in block.items():
            if not isinstance(entries, list):
                continue
            for e in entries:
                if isinstance(e, dict) and str(e.get("unique_id", "")).startswith("gel_avere_"):
                    state = str(e.get("state", ""))
                    m = re.search(r">=\s*(\d+)", state)
                    if m:
                        thresholds[e["unique_id"]] = int(m.group(1))
    return thresholds


def etats_templates_par_uid(path: Path):
    """Map unique_id -> gabarit `state` d'un fichier de template sensors."""
    etats = {}
    data = load_yaml(path)
    for block in data if isinstance(data, list) else []:
        for entries in block.values() if isinstance(block, dict) else []:
            for e in entries if isinstance(entries, list) else []:
                if isinstance(e, dict) and e.get("unique_id"):
                    etats[e["unique_id"]] = str(e.get("state", ""))
    return etats


def mapping_keys(folder: Path):
    keys = set()
    for f in sorted(folder.glob("*.yaml")):
        data = load_yaml(f)
        if isinstance(data, dict):
            keys.update(data.keys())
    return keys


def load_automation(path: Path):
    data = load_yaml(path)
    if isinstance(data, list):
        for item in data:
            if isinstance(item, dict) and "trigger" in item:
                return item
    return None


def automation_entities(autom: dict):
    """entity_id cités dans les triggers (parsés)."""
    ents = set()
    triggers = autom.get("trigger", []) or []
    if isinstance(triggers, dict):
        triggers = [triggers]
    for t in triggers:
        if not isinstance(t, dict):
            continue
        eid = t.get("entity_id")
        if isinstance(eid, str):
            ents.add(eid)
        elif isinstance(eid, list):
            ents.update(eid)
        ed = t.get("event_data", {})
        if isinstance(ed, dict) and isinstance(ed.get("entity_id"), str):
            ents.add(ed["entity_id"])
        vt = t.get("value_template")
        if isinstance(vt, str):
            for m in re.finditer(r"(binary_sensor|sensor)\.[a-z0-9_]+", vt):
                ents.add(m.group(0))
    return ents


def trigger_platforms(autom: dict):
    plats = set()
    triggers = autom.get("trigger", []) or []
    if isinstance(triggers, dict):
        triggers = [triggers]
    for t in triggers:
        if isinstance(t, dict) and "platform" in t:
            plats.add(t["platform"])
    return plats


def automation_service_calls(autom: dict):
    calls = set()

    def visit(node):
        if isinstance(node, dict):
            for key in ("service", "action"):
                if isinstance(node.get(key), str):
                    calls.add(node[key])
            for v in node.values():
                visit(v)
        elif isinstance(node, list):
            for v in node:
                visit(v)

    visit(autom.get("action", []))
    return calls


def automation_condition_entities(autom: dict):
    ents = set()

    def visit(node):
        if isinstance(node, dict):
            eid = node.get("entity_id")
            if isinstance(eid, str):
                ents.add(eid)
            elif isinstance(eid, list):
                ents.update(eid)
            for v in node.values():
                visit(v)
        elif isinstance(node, list):
            for v in node:
                visit(v)

    visit(autom.get("condition", []))
    return ents


def recover_calls(autom: dict):
    """
    Tous les appels à script.resilience_integration_recover dans le bloc action,
    avec leur payload 'data'. Retourne une liste de dicts (le data de chaque appel).
    Parsing structurel : on suit service/action + data, sans heuristique texte.
    """
    calls = []

    def visit(node):
        if isinstance(node, dict):
            svc = node.get("service") or node.get("action")
            if svc == "script.resilience_integration_recover":
                data = node.get("data", {})
                if isinstance(data, dict):
                    calls.append(data)
            for v in node.values():
                visit(v)
        elif isinstance(node, list):
            for v in node:
                visit(v)

    visit(autom.get("action", []))
    return calls


def attempt_call(autom: dict):
    """Le payload data de l'appel canon op=attempt, ou None."""
    for data in recover_calls(autom):
        if data.get("op") == "attempt":
            return data
    return None


def wan_binary_exists():
    """Le binaire de contexte WAN est défini dans son fichier canonique ?"""
    uids = template_unique_ids(FILE_WAN)
    return "contexte_wan_indisponible" in uids


def script_has_parameterized_wan_guard():
    """
    Le script canon porte une garde WAN PARAMÉTRÉE (lit wan_entity), inhibant
    op==attempt, et NON codée en dur sur contexte_wan_indisponible.
    Retourne (present: bool, en_dur: bool).
    """
    if not FILE_SCRIPT_CANON.is_file():
        return (False, False)
    raw = FILE_SCRIPT_CANON.read_text(encoding="utf-8", errors="ignore")
    data = load_yaml(FILE_SCRIPT_CANON)
    # Collecte des value_template du script (parsing structurel)
    templates = []

    def visit(node):
        if isinstance(node, dict):
            vt = node.get("value_template")
            if isinstance(vt, str):
                templates.append(vt)
            for v in node.values():
                visit(v)
        elif isinstance(node, list):
            for v in node:
                visit(v)

    visit(data)
    # Garde paramétrée : un value_template référence wan_entity + op attempt
    parameterized = any(
        "wan_entity" in t and "attempt" in t for t in templates
    )
    # En dur : un value_template inhibe en codant le binaire en dur (sans passer par wan_entity)
    en_dur = any(
        "contexte_wan_indisponible" in t and "wan_entity" not in t for t in templates
    )
    return (parameterized, en_dur)


def short_id(entity_id):
    return entity_id.split(".", 1)[1] if entity_id and "." in entity_id else entity_id


def _temporal_reference_scan(path):
    """
    Scanne un fichier de fraîcheur : la fraîcheur doit dériver de
    `last_reported` (liveness : la source rapporte-t-elle encore ?) et NON de
    `last_updated` / `last_changed` (stabilité de valeur), qui font passer une
    source saine mais calme pour gelée -> faux stale. Analyse hors commentaires.
    Retourne (has_last_reported: bool, forbidden: list[str]).
    """
    if not path.is_file():
        return (False, [f"{path.name} introuvable"])
    has_last_reported = False
    forbidden = []
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="ignore").splitlines(), 1):
        if line.strip().startswith("#"):
            continue
        if "last_reported" in line:
            has_last_reported = True
        for tok in ("last_updated", "last_changed"):
            if tok in line:
                forbidden.append(f"L.{i}: {tok}")
    return (has_last_reported, forbidden)


def age_temporal_reference():
    """
    Verrou strictement ciblé sur age_des_donnees.yaml (FILE_AGE).
    Cf. _temporal_reference_scan. Retourne (has_last_reported, forbidden).
    """
    return _temporal_reference_scan(FILE_AGE)


def coexistence_freshness_gate():
    """
    R6 : la coexistence rain_delay (rain_delay_appliquer.yaml) ne doit
    neutraliser le secours Rain Bird que si le pont est FRAIS — sinon un pont
    périmé mais « présent » resterait neutralisé (viole 03 §6 / 17 §1 :
    pont dégradé ⇒ bascule secours). Verrou anti-régression : la branche de
    neutralisation doit garder sur la fraîcheur. Analyse hors commentaires.
    Retourne (ok: bool, problems: list[str]).
    """
    if not FILE_RAIN_DELAY.is_file():
        return (False, [f"{FILE_RAIN_DELAY.name} introuvable"])
    code = [l for l in FILE_RAIN_DELAY.read_text(encoding="utf-8", errors="ignore").splitlines()
            if not l.strip().startswith("#")]
    body = "\n".join(code)
    problems = []
    if "binary_sensor.rain_bird_pont_donnees_fraiches" not in body:
        problems.append("garde fraîcheur absente (pont_donnees_fraiches non référencé)")
    if GATE_NEUTRALISATION not in body:
        problems.append(f"branche de neutralisation non gardée par la fraîcheur "
                        f"(attendu : « {GATE_NEUTRALISATION} »)")
    return (not problems, problems)


def _pont_sante_state_violations(state_text):
    """
    Invariant sémantique C18 (03 §6.1/§6.2) évalué sur le TEXTE du bloc `state`
    de sensor.rain_bird_pont_sante. Ciblage sémantique (pas de dépendance à la
    forme exacte du YAML) :
      - INTERDIT : toute lecture de RSSI en état (santé ≠ qualité radio) ;
      - INTERDIT : le seuil de qualité radio -75 réintroduit en état ;
      - REQUIS  : les deux sources de santé (disponibilité + fraîcheur).
    Retourne la liste des violations (vide = conforme).
    """
    problems = []
    txt = str(state_text)
    if "rssi" in txt.lower():
        problems.append("le bloc state référence un RSSI "
                        "(santé ≠ qualité radio, 03 §6.1)")
    if "-75" in txt:
        problems.append("le bloc state référence le seuil qualité -75 (03 §6.2)")
    if "rain_bird_pont_donnees_disponibles" not in txt:
        problems.append("dépendance disponibilité absente "
                        "(binary_sensor.rain_bird_pont_donnees_disponibles)")
    if "rain_bird_pont_donnees_fraiches" not in txt:
        problems.append("dépendance fraîcheur absente "
                        "(binary_sensor.rain_bird_pont_donnees_fraiches)")
    return problems


def pont_sante_no_rssi_gate():
    """
    C18 : sensor.rain_bird_pont_sante — la SANTÉ opérationnelle repose UNIQUEMENT
    sur disponibilité + fraîcheur, JAMAIS sur une valeur RSSI (03 §6.1/§6.2).
    Extrait le bloc `state` de l'entrée unique_id=rain_bird_pont_sante (parsing
    YAML structuré : les RSSI restent exposés en `attributes`, hors périmètre).
    Retourne (ok: bool, problems: list[str]).
    """
    data = load_yaml(FILE_PONT_SANTE)
    if not isinstance(data, list):
        return (False, [f"{FILE_PONT_SANTE.name} illisible ou structure inattendue"])
    state_text = None
    for block in data:
        if not isinstance(block, dict):
            continue
        for _domain, entries in block.items():
            if not isinstance(entries, list):
                continue
            for e in entries:
                if isinstance(e, dict) and str(e.get("unique_id")) == "rain_bird_pont_sante":
                    state_text = e.get("state")
    if state_text is None:
        return (False, ["entrée unique_id=rain_bird_pont_sante ou son bloc `state` introuvable"])
    problems = _pont_sante_state_violations(state_text)
    return (not problems, problems)


# ──────────────────────────────────────────────────────────────
# R20 — action canon : rechargement par entry_id, exclusivité, couches
# (contrat §12.5.3, R-ANCRAGE-10..12, R-RECOV-4..8 ; chantiers C55, C56)
# ──────────────────────────────────────────────────────────────

RELOAD_SVC = "homeassistant.reload_config_entry"
CANON_SVC = "script.resilience_integration_recover"
# Clés de ciblage HA : leur présence sur un rechargement d'entrée désigne
# l'entrée « par cible », mécanisme déprécié (retiré en Home Assistant 2027.4).
CIBLE_KEYS = ("target", "entity_id", "device_id", "area_id", "floor_id", "label_id")
# Variables des couches plan (A), résultat technique (B) et observation (C) du
# script canon. Aucune ne doit entrer dans une condition de décision (D).
VARIABLES_HORS_DECISION = ("resolues", "a_recharger", "ecartees", "hors_domaine",
                           "etats_apres", "actions_prevues", "appels_emis")
APPELANT_ATTENDU = "{{ this.entity_id }}"
FILE_ANCRAGE = ROOT / "12_template_sensors" / "system" / "integrations" / "ancrage.yaml"
RE_DOMAINES_ATTENDUS = re.compile(r"set\s+domaines_attendus\s*=\s*\{(.*?)\}", re.S)
DIRS_RUNTIME_YAML = [p for p in ROOT.iterdir()
                     if p.is_dir() and re.match(r"^\d\d_", p.name)]


def fichiers_runtime_yaml():
    """Fichiers YAML runtime (dossiers NN_*) ; certains dossiers portent un nom en .yaml."""
    for d in sorted(DIRS_RUNTIME_YAML):
        for f in sorted(d.rglob("*.yaml")):
            if f.is_file():
                yield f


def _noeuds(node, ancetres=()):
    """Parcours en profondeur : (noeud, ancêtres) pour chaque dict."""
    if isinstance(node, dict):
        yield node, ancetres
        for v in node.values():
            yield from _noeuds(v, ancetres + (node,))
    elif isinstance(node, list):
        for v in node:
            yield from _noeuds(v, ancetres + (node,))


def _service(node):
    svc = node.get("service") or node.get("action")
    return svc if isinstance(svc, str) else None


def violations_rechargement(doc):
    """R20-a : tout rechargement d'entrée désigne l'entrée par `entry_id`, jamais par cible."""
    problemes = []
    for node, _anc in _noeuds(doc):
        if _service(node) != RELOAD_SVC:
            continue
        data = node.get("data") if isinstance(node.get("data"), dict) else {}
        cibles = [k for k in CIBLE_KEYS if k in node or k in data]
        if cibles:
            problemes.append("rechargement par cible (" + ", ".join(cibles) + ")")
        if "entry_id" not in data:
            problemes.append("rechargement sans entry_id")
    return problemes


# Gardes d'inhibition du script canon : nom → fragment de leur condition.
GARDES_INHIBITION = {"panne secteur": "binary_sensor.panne_secteur_en_cours",
                     "contexte WAN": "wan_entity"}


def _conditions(node):
    """Texte des conditions portées par un nœud de séquence (`conditions`, `if`, nu)."""
    if not isinstance(node, dict):
        return ""
    if "conditions" in node:
        return str(node["conditions"])
    if "if" in node:
        return str(node["if"])
    if "condition" in node:
        return str(node.get("value_template", ""))
    return ""


def _arrete(node):
    """Le nœud contient un `stop`."""
    return any("stop" in n for n, _anc in _noeuds(node))


def violations_report(seq):
    """R20-k (R-RECOV-8, C56) : une tentative inhibée par une garde est reportée
    sous bail — timer armé avant l'arrêt, sans action, compteur ni notification —
    et seulement si elle aurait eu lieu : après le plafond, après la confirmation
    de l'incident, avant tout effet de la tentative.
    """
    problemes = []
    seq = seq if isinstance(seq, list) else []
    rangs = {"plafond": None, "incident": None}
    for i, etape in enumerate(seq):
        if not isinstance(etape, dict):
            continue
        cond = _conditions(etape)
        if "if" in etape and re.search(r"\bplafond\b", cond) and _arrete(etape):
            rangs["plafond"] = i if rangs["plafond"] is None else rangs["plafond"]
        if etape.get("condition") == "template" and "unavail" in cond and "fail" in cond:
            rangs["incident"] = i if rangs["incident"] is None else rangs["incident"]

    for nom, motif in GARDES_INHIBITION.items():
        # Branche = le plus petit nœud portant la condition de garde ET un arrêt.
        branches = [(i, n) for i, etape in enumerate(seq) for n, _anc in _noeuds(etape)
                    if motif in _conditions(n) and _arrete(n)]
        if not branches:
            problemes.append(f"garde {nom} absente du script canon")
            continue
        for rang, branche in branches:
            suite = branche.get("sequence", branche.get("then")) or []
            avant_stop = []
            for e in suite if isinstance(suite, list) else []:
                if isinstance(e, dict) and "stop" in e:
                    break
                avant_stop.append(e)
            services = [(n, anc) for n, anc in _noeuds(avant_stop) if _service(n)]
            armements = [(n, anc) for n, anc in services
                         if _service(n) == "timer.start" and "backoff_timer" in str(n)]
            if not armements:
                problemes.append(f"garde {nom} : arrêt sans report sous bail "
                                 "(timer de backoff non armé, R-RECOV-8)")
            for _n, anc in armements:
                if not any(re.search(r"not\s+is_state\(\s*backoff_timer\s*,\s*'active'\s*\)",
                                     _conditions(a)) for a in anc):
                    problemes.append(f"garde {nom} : report qui prolonge un timer déjà actif")
            autres = sorted({_service(n) for n, _anc in services
                             if _service(n) != "timer.start"})
            if autres:
                problemes.append(f"garde {nom} : effet autre que le report ({', '.join(autres)})")
            for repere, r in rangs.items():
                if r is None or r > rang:
                    problemes.append(f"garde {nom} évaluée avant le contrôle « {repere} » : "
                                     "report possible d'une tentative qui n'aurait pas eu lieu")
            for j, etape in enumerate(seq[:rang]):
                effets = {_service(n) for n, _anc in _noeuds(etape) if _service(n)}
                if RELOAD_SVC in effets or "input_number.increment" in effets:
                    problemes.append(f"garde {nom} évaluée après un effet de la tentative")
    return problemes


def violations_canon(doc):
    """R20-b/c/g/h/i/j/k : structure du script canon. Retourne (problèmes, max)."""
    problemes = []
    if not isinstance(doc, dict) or "resilience_integration_recover" not in doc:
        return (["script canon introuvable ou illisible"], None)
    script = doc["resilience_integration_recover"] or {}

    # c — mode et auto-appel
    if script.get("mode", "single") == "single":
        problemes.append("mode single : une chaîne bloque les tentatives des autres (D2)")
    for node, _anc in _noeuds(script):
        if _service(node) == CANON_SVC:
            problemes.append("auto-appel du script canon (refusé par HA en cours d'exécution, D1)")
            break
    if "'block'" in str(script.get("sequence")):
        problemes.append("opération block résiduelle (auto-appel D1)")

    # b — rechargement dans une boucle for_each, erreurs isolées
    nb_reload = 0
    for node, anc in _noeuds(script):
        if _service(node) != RELOAD_SVC:
            continue
        nb_reload += 1
        dans_boucle = any(isinstance(a, dict) and isinstance(a.get("repeat"), dict)
                          and "for_each" in a["repeat"] for a in anc)
        if not dans_boucle:
            problemes.append("rechargement hors boucle repeat/for_each")
        if node.get("continue_on_error") is not True:
            problemes.append("rechargement sans continue_on_error: true")
    if nb_reload == 0:
        problemes.append("aucun rechargement d'entrée dans le script canon")

    # g — les conditions de décision ne lisent ni le plan, ni le résultat
    #     technique, ni l'observation
    decisions = []
    for node, _anc in _noeuds(script):
        if isinstance(node.get("wait_template"), str):
            decisions.append(("wait_template", node["wait_template"]))
        vars_ = node.get("variables")
        if isinstance(vars_, dict) and isinstance(vars_.get("verdict_axes"), str):
            decisions.append(("verdict_axes", vars_["verdict_axes"]))
    if not any(nom == "verdict_axes" for nom, _t in decisions):
        problemes.append("variable de décision verdict_axes absente")
    for nom, tpl in decisions:
        lues = [v for v in VARIABLES_HORS_DECISION if re.search(rf"\b{v}\b", tpl)]
        if lues:
            problemes.append(f"{nom} lit des variables hors décision : " + ", ".join(lues))

    # h — journal sans entity_id (sinon filtré par la liste blanche du recorder)
    for node, _anc in _noeuds(script):
        if _service(node) == "logbook.log":
            data = node.get("data") if isinstance(node.get("data"), dict) else {}
            if "entity_id" in data or "entity_id" in node:
                problemes.append("logbook.log avec entity_id (non enregistré par le recorder)")

    # i — garde d'appelant authentifié en première étape
    seq = script.get("sequence") or []
    premiere = seq[0] if isinstance(seq, list) and seq else {}
    garde = str(premiere.get("if", "")) if isinstance(premiere, dict) else ""
    alors = str(premiere.get("then", "")) if isinstance(premiere, dict) else ""
    if not ("appelant" in garde and "context.id" in garde and "stop" in alors):
        problemes.append("garde d'appelant authentifié absente de la première étape")

    # j — opération reprise traitée
    if "'reprise'" not in str(seq):
        problemes.append("opération reprise non traitée")

    # k — tentative inhibée reportée sous bail (R-RECOV-8)
    problemes.extend(violations_report(seq))

    return (problemes, script.get("max"))


# R20-champs — un champ du canon qu'au moins un appel ne transmet pas est
# indéfini dans le script : HA lève alors `UndefinedError` dès qu'un filtre
# autre que `default` lui est appliqué (`float(default=…)` compris). Constaté
# le 2026-10-11 sur `seuil_minutes` (chaînes à `axe_fraicheur: false`, C55).
RE_JINJA = re.compile(r"\{\{.*?\}\}|\{%.*?%\}", re.S)
RE_LITTERAL = re.compile(r"'[^']*'|\"[^\"]*\"")


def _gabarits(node):
    """Chaînes de la séquence qui contiennent du Jinja (valeurs seulement)."""
    if isinstance(node, dict):
        for v in node.values():
            yield from _gabarits(v)
    elif isinstance(node, list):
        for v in node:
            yield from _gabarits(v)
    elif isinstance(node, str) and ("{{" in node or "{%" in node):
        yield node


def _ligne_source(texte_source, ligne_gabarit):
    """Numéro de ligne (1-based) du fichier source portant cette ligne de gabarit."""
    cible = ligne_gabarit.strip()
    for n, ligne in enumerate(texte_source.splitlines(), 1):
        if cible and cible in ligne:
            return n
    return None


def violations_champs(doc, appels, texte_source=""):
    """R20-champs : tout champ non transmis par au moins un appel est lu sous `| default(`."""
    script = (doc or {}).get("resilience_integration_recover") if isinstance(doc, dict) else None
    if not isinstance(script, dict):
        return ["script canon introuvable ou illisible"]
    champs = list((script.get("fields") or {}).keys())
    problemes = []
    for champ in champs:
        manquants = sum(1 for data in appels if champ not in data)
        if not manquants:
            continue
        motif = re.compile(r"(?<![\w.])" + re.escape(champ) + r"\b(?!\s*\|\s*default\()")
        for gabarit in _gabarits(script.get("sequence", [])):
            for bloc in RE_JINJA.finditer(gabarit):
                expr = RE_LITTERAL.sub(lambda m: " " * len(m.group(0)), bloc.group(0))
                for m in motif.finditer(expr):
                    pos = bloc.start() + m.start()
                    ligne_g = gabarit[:pos].count("\n")
                    ligne = _ligne_source(texte_source, gabarit.splitlines()[ligne_g])
                    problemes.append(
                        f"champ « {champ} » non transmis par {manquants} appel(s), "
                        f"lu sans | default( (ligne {ligne if ligne else '?'})")
    return sorted(set(problemes))


# R20-reset — un retour constaté referme toujours l'épisode (R-RECOV-2). Le
# script de production est REJOUÉ avec les données réelles de chaque appel
# `op: reset` : un contrôle textuel ne verrait pas qu'une garde destinée aux
# tentatives arrête aussi le reset des chaînes qui ne transmettent pas ses champs.
MONDES_RESET = ("on", "off", "unavailable")


class _EtatsHA:
    """`states` d'un template HA : toute entité vaut `valeur`, contexte de l'appelant."""

    def __init__(self, valeur, contexte):
        self.valeur = valeur
        self.objet = type("Etat", (), {"state": valeur, "context": contexte})()

    def __call__(self, _entite, *_a):
        return self.valeur

    def __getitem__(self, _entite):
        return self.objet


def _rejouer_canon(sequence, donnees, valeur):
    """Exécute la séquence jusqu'au premier arrêt. Retourne (services appelés, motif d'arrêt)."""
    contexte = type("Contexte", (), {"id": "ctx"})()
    env = _environnement_jinja()
    ctx = dict(donnees, context=contexte, states=_EtatsHA(valeur, contexte),
               is_state=lambda _e, v: v == valeur)
    effets = []

    def rendre(g):
        return _natif(env.from_string(g).render(**ctx)) if isinstance(g, str) else g

    def vrai(cond):
        if isinstance(cond, list):
            return all(vrai(c) for c in cond)
        if isinstance(cond, dict):
            if cond.get("condition") != "template":
                raise ValueError(f"condition non rejouable : {cond.get('condition')}")
            cond = cond.get("value_template")
        return rendre(cond) is True

    def jouer(etapes):
        for e in etapes or []:
            if "stop" in e:
                return str(e["stop"])
            motif = None
            if "variables" in e:
                for nom, g in e["variables"].items():
                    ctx[nom] = rendre(g)
            elif "if" in e:
                motif = jouer(e.get("then") if vrai(e["if"]) else e.get("else"))
            elif "choose" in e:
                branche = next((b.get("sequence") for b in e["choose"] if vrai(b["conditions"])),
                               e.get("default"))
                motif = jouer(branche)
            elif "condition" in e:
                motif = None if vrai(e) else "condition non remplie"
            elif _service(e):
                cible = dict(e.get("target") or {}, **(e.get("data") or {}))
                effets.append((_service(e), rendre(cible.get("entity_id")), rendre(cible.get("value"))))
            else:
                motif = "étape hors reset atteinte"
            if motif is not None:
                return motif
        return None

    return effets, jouer(sequence)


def violations_reset(doc, appels):
    """R20-reset : chaque appel `op: reset` remet le compteur à zéro et arrête le timer."""
    script = (doc or {}).get("resilience_integration_recover") if isinstance(doc, dict) else None
    if not isinstance(script, dict):
        return ["script canon introuvable ou illisible"]
    resets = [a for a in appels if a.get("op") == "reset"]
    if not resets:
        return ["aucun appel op: reset"]
    problemes = set()
    for donnees in resets:
        attendus = {("input_number.set_value", donnees.get("attempts_entity"), 0),
                    ("timer.cancel", donnees.get("backoff_timer"), None)}
        for valeur in MONDES_RESET:
            try:
                effets, motif = _rejouer_canon(script.get("sequence", []), donnees, valeur)
            except ValueError as err:
                effets, motif = [], str(err)
            if not attendus <= set(effets):
                problemes.add(f"{donnees.get('notify_title_prefix')} : op reset sans remise à zéro "
                              f"du compteur ni arrêt du timer (« {motif} »)")
    return sorted(problemes)


# R22-retour — sur une chaîne sans axe fraîcheur, le retour OK lit les membres du
# groupe (R-RECOV-2). Le binaire d'indisponibilité ne repasse à `on` qu'après sa
# propre temporisation : seul, il laisse un retour d'une seconde refermer
# l'épisode. Le gabarit réel est rendu, un contrôle textuel ne suffirait pas.
def violations_retour(doc, retour_ok, recovery, groupe, membres):
    """R22-retour : sans membre qui répond, jamais de retour ; un seul membre suffit."""
    entite, _bloc = _entite_par_id(doc, "binary_sensor", retour_ok)
    if entite is None:
        return [f"{retour_ok} introuvable"]
    if len(membres) < 2:
        return [f"{groupe} : groupe source illisible ou trop court"]
    problemes = []
    if not entite.get("delay_on"):
        problemes.append("aucune temporisation (`delay_on`)")

    def retour(etats):
        def lire(e):
            return "on" if e == recovery else etats.get(e, "off")
        env = _environnement_jinja()
        env.globals.update(
            states=lire, is_state=lambda e, v: lire(e) == v,
            expand=lambda g: [type("Etat", (), {"state": v})() for v in etats.values()] if g == groupe else [])
        return _natif(env.from_string(str(entite.get("state", ""))).render()) is True

    for absent in ("unavailable", "unknown"):
        if retour(dict.fromkeys(membres, absent)):
            problemes.append(f"prononcé alors que tous les membres sont `{absent}`")
    if not retour({**dict.fromkeys(membres, "unavailable"), membres[-1]: "1"}):
        problemes.append("refusé alors qu'un membre répond et que les axes sont au vert")
    return problemes


def domaines_attendus_ancrage():
    """Les dictionnaires `domaines_attendus` de ancrage.yaml (bloc state et attribut detail)."""
    if not FILE_ANCRAGE.exists():
        return None
    txt = FILE_ANCRAGE.read_text(encoding="utf-8")
    dicts = []
    for bloc in RE_DOMAINES_ATTENDUS.findall(txt):
        dicts.append(dict(re.findall(r"'([^']+)'\s*:\s*'([^']+)'", bloc)))
    return dicts


def references_canon_hors_chaines(fichiers_autorises):
    """R20-f : fichiers runtime citant le script canon hors des chaînes déclarées."""
    hors = []
    for f in fichiers_runtime_yaml():
        rel = f.relative_to(ROOT).as_posix()
        if rel in fichiers_autorises:
            continue
        for ligne in f.read_text(encoding="utf-8", errors="ignore").splitlines():
            if ligne.strip().startswith("#"):
                continue
            if "resilience_integration_recover" in ligne:
                hors.append(rel)
                break
    return hors


def references_textuelles_canon(path):
    """Nombre de références non commentées au script canon dans un fichier."""
    n = 0
    for ligne in path.read_text(encoding="utf-8", errors="ignore").splitlines():
        if not ligne.strip().startswith("#") and CANON_SVC in ligne:
            n += 1
    return n


# ──────────────────────────────────────────────────────────────
# Cœur : évaluation d'une intégration contre le dépôt
# ──────────────────────────────────────────────────────────────

def temoins_derogation_runtime():
    """Les listes `derogations_temoins` du fichier de couverture.

    Il y en a DEUX (bloc `state` et attribut `detail`). Elles sont extraites
    séparément et comparées : si elles divergent, le décompte d'écarts et le
    message qui l'explique ne parlent pas du même périmètre — un contrôle qui
    se contredit lui-même est pire qu'un contrôle absent.
    """
    if not FILE_COUVERTURE.exists():
        return None
    txt = FILE_COUVERTURE.read_text(encoding="utf-8")
    listes = []
    for bloc in RE_TEMOINS.findall(txt):
        listes.append(sorted(re.findall(r"'([^']+)'", bloc)))
    return listes


def temoins_derogation_registre(registre):
    """Les témoins déclarés au registre, avec leur complétude R-COUVERTURE-2."""
    temoins, incomplets = [], []
    for integ in registre.get("integrations", []) or []:
        for d in integ.get("derogations_couverture", []) or []:
            w = d.get("temoin")
            if w:
                temoins.append(w)
            else:
                incomplets.append(f"{integ['nom']}/{d.get('entree', '?')} : temoin absent")
            if not d.get("motif") or not d.get("critere_levee"):
                incomplets.append(
                    f"{integ['nom']}/{d.get('entree', '?')} : motif ou critere_levee absent")
    return sorted(temoins), incomplets


def reveil_au_deploiement(path: Path):
    """R17 / R-OBS-1 — chaque bloc `- trigger:` inclut-il event_template_reloaded ?

    Lecture STRUCTURELLE (YAML), pas textuelle : un fichier peut contenir le nom
    de l'événement dans un commentaire ou dans un seul bloc sur trois et laisser
    les autres aveugles. C'est très exactement le cas rencontré le 2026-08-24.

    Retourne (nb_blocs, [index des blocs sans l'événement]).
    """
    doc = load_yaml(path)
    if not isinstance(doc, list):
        return (0, [])
    manquants = []
    blocs = 0
    for idx, entry in enumerate(doc):
        if not isinstance(entry, dict):
            continue
        triggers = entry.get("trigger") or entry.get("triggers")
        if triggers is None:
            continue
        blocs += 1
        if isinstance(triggers, dict):
            triggers = [triggers]
        couvert = any(
            isinstance(tr, dict)
            and (tr.get("platform") == "event" or tr.get("trigger") == "event")
            and tr.get("event_type") == EVENT_RELOAD
            for tr in triggers
        )
        if not couvert:
            manquants.append(idx + 1)
    return (blocs, manquants)


def evaluate(integ, ctx):
    nom = integ["nom"]
    mode = integ.get("mode", "")
    exceptions = set(integ.get("exceptions_temporaires", []) or [])
    has_exception_doc = isinstance(integ.get("exception_documentee"), dict)

    def maillon(field):
        return integ.get(field, {}) or {}

    def is_native(field):
        return maillon(field).get("statut") == "non_applicable"

    autom_decl = maillon("automation")
    autom_obj = None
    if autom_decl.get("statut") == "present" and autom_decl.get("fichier"):
        autom_obj = load_automation(ROOT / autom_decl["fichier"])

    # ---------- R1 : axe disponibilité ----------
    ind = maillon("binaire_indisponibilite")
    if ind.get("statut") == "present":
        eid = ind.get("entity_id")
        if ind.get("fourni_par") == "integration_native":
            if autom_obj and eid in automation_entities(autom_obj):
                record(nom, "R1", PASS, f"disponibilité native ({short_id(eid)})")
            else:
                record(nom, "R1", FAIL, f"binaire indisponibilité natif non référencé ({eid})")
        else:
            if eid in ctx["etat_uids_full"]:
                record(nom, "R1", PASS, f"axe disponibilité présent ({short_id(eid)})")
            else:
                record(nom, "R1", FAIL, f"binaire indisponibilité introuvable ({eid})")
    elif ind.get("statut") == "absent_non_conforme_temporaire":
        if "axe_disponibilite_absent" in exceptions:
            record(nom, "R1", DETTE, "axe_disponibilite_absent")
        else:
            record(nom, "R1", FAIL, "axe disponibilité absent (non documenté)")

    # ---------- R2 : chaîne orpheline ----------
    if mode != "disponibilite_native":
        # `non_applicable` = hors perimetre pour ce mode, JAMAIS une dette
        # (vocabulaire declare en tete du registre). Exiger `present` ici
        # contredisait cette semantique et forcait a etiqueter en dette une
        # inapplicabilite legitime (ex. axe fraicheur sur des entites push,
        # sans ecriture periodique du coordinateur).
        diag_ok = all(
            maillon(f).get("statut") in ("present", "non_applicable")
            for f in ("groupe_source", "capteur_age", "binaire_gel",
                      "binaire_retour_ok", "binaire_recovery")
        )
        autom_present = autom_decl.get("statut") == "present"
        if diag_ok and autom_present:
            record(nom, "R2", PASS, "chaîne complète (diagnostic + décision)")
        else:
            if "chaine_orpheline" in exceptions:
                record(nom, "R2", DETTE, "chaine_orpheline")
            else:
                record(nom, "R2", FAIL, "chaîne orpheline (non documentée)")

    # ---------- R3 : automation de décision ----------
    if mode != "disponibilite_native" or autom_decl.get("statut") == "present":
        st = autom_decl.get("statut")
        if st == "present":
            if autom_obj is None:
                record(nom, "R3", FAIL, f"automation déclarée mais introuvable ({autom_decl.get('fichier')})")
            else:
                decl_id = str(autom_decl.get("id", ""))
                real_id = str(autom_obj.get("id", ""))
                if decl_id and decl_id != real_id:
                    record(nom, "R3", FAIL, f"id automation incohérent (registre {decl_id} / dépôt {real_id})")
                else:
                    record(nom, "R3", PASS, f"automation présente ({real_id})")
        elif st == "absent_non_conforme_temporaire":
            if "automation_decision_absente" in exceptions:
                record(nom, "R3", DETTE, "automation_decision_absente")
            else:
                record(nom, "R3", FAIL, "automation de décision absente (non documentée)")

    # ---------- R4 : compteur tentatives ----------
    cpt = maillon("compteur_tentatives")
    if autom_decl.get("statut") == "present":
        if cpt.get("statut") == "present":
            if short_id(cpt.get("entity_id")) in ctx["compteur_keys"]:
                record(nom, "R4", PASS, "compteur tentatives présent")
            else:
                record(nom, "R4", FAIL, f"compteur introuvable ({cpt.get('entity_id')})")
    else:
        if cpt.get("statut") == "absent_non_conforme_temporaire":
            if "compteur_tentatives_absent" in exceptions:
                record(nom, "R4", DETTE, "compteur_tentatives_absent")
            else:
                record(nom, "R4", FAIL, "compteur tentatives absent (non documenté)")

    # ---------- R5 : timer backoff ----------
    tmr = maillon("timer_backoff")
    if tmr.get("statut") == "present":
        if short_id(tmr.get("entity_id")) in ctx["timer_keys"]:
            record(nom, "R5", PASS, "timer backoff présent")
        else:
            record(nom, "R5", FAIL, f"timer backoff introuvable ({tmr.get('entity_id')})")

    # ---------- R6 : alignement des seuils ----------
    # Compare trois sources : seuil_gel_attendu (registre), seuil réel lu dans
    # gel_avere_* (etat.yaml), et seuil_minutes réel lu dans l'appel attempt de
    # l'automation déclarée. Le registre 'seuil_automation_constate' reste
    # documentaire et n'est PAS la source de vérité ici.
    if not is_native("binaire_gel") and integ.get("seuil_gel_attendu") is not None:
        attendu = integ["seuil_gel_attendu"]
        gel_uid = short_id(maillon("binaire_gel").get("entity_id"))
        runtime_seuil = ctx["gel_thresholds"].get(gel_uid)

        autom_seuil = None
        if autom_obj is not None:
            data = attempt_call(autom_obj)
            if data is not None and "seuil_minutes" in data:
                try:
                    autom_seuil = int(data["seuil_minutes"])
                except (TypeError, ValueError):
                    autom_seuil = data["seuil_minutes"]

        coherent = (runtime_seuil == attendu) and (autom_seuil is None or autom_seuil == attendu)
        if coherent:
            record(nom, "R6", PASS, f"seuils alignés ({attendu})")
        else:
            if "seuil_desaligne" in exceptions:
                record(nom, "R6", DETTE,
                       f"seuil_desaligne (attendu {attendu} / gel {runtime_seuil} / automation {autom_seuil})")
            else:
                record(nom, "R6", FAIL,
                       f"seuil désaligné non documenté (attendu {attendu} / gel {runtime_seuil} / automation {autom_seuil})")

    # ---------- R7 : câblage multi-axes (triggers + transmission au canon) ----------
    # Généralisé : chaque axe DÉCLARÉ PRÉSENT au registre doit être câblé en
    # trigger, et son entité doit être transmise au script canon quand le canon
    # l'attend. Un axe `non_applicable` n'est pas exigé — il est hors périmètre.
    # Modélise désormais l'axe 3 (échec de configuration) : résorption partielle
    # de la dette §10.1 du contrat.
    if mode in ("fraicheur+disponibilite",
                "disponibilite+echec_configuration",
                "disponibilite_seule") and autom_obj is not None:
        ents = automation_entities(autom_obj)
        data = attempt_call(autom_obj)

        axes = (
            # (libellé, champ registre, clé transmise au canon)
            ("gel",                 "binaire_gel",                  None),
            ("indisponibilité",     "binaire_indisponibilite",      "unavail_entity"),
            ("échec de configuration", "binaire_echec_configuration", "fail_entity"),
        )

        manques = []
        cables = []
        for libelle, champ, cle_canon in axes:
            m = maillon(champ)
            if m.get("statut") != "present":
                continue  # non_applicable ou absent : hors exigence ici
            eid = m.get("entity_id")
            if not eid or eid not in ents:
                manques.append(f"trigger {libelle} absent")
                continue
            if cle_canon is not None:
                if data is None or data.get(cle_canon) != eid:
                    manques.append(f"{cle_canon} non transmis au script canon")
                    continue
            cables.append(libelle)

        if not manques:
            record(nom, "R7", PASS, "câblage multi-axes complet (" + ", ".join(cables) + ")")
        else:
            if "axe_disponibilite_absent" in exceptions:
                record(nom, "R7", DETTE, "mono-axe (fraîcheur seule)")
            else:
                record(nom, "R7", FAIL, "câblage multi-axes incomplet : " + ", ".join(manques))

    # ---------- R8 : garde systeme_stable ----------
    if autom_obj is not None:
        if ctx["garde"] in automation_condition_entities(autom_obj):
            record(nom, "R8", PASS, "garde systeme_stable présente")
        else:
            record(nom, "R8", FAIL, "garde systeme_stable absente")

    # ---------- R9 : reload hors canon ----------
    if autom_decl.get("statut") == "present" and autom_obj is not None:
        calls = automation_service_calls(autom_obj)
        reload_direct = any(
            c in ("homeassistant.reload_config_entry", "hassio.addon_restart")
            for c in calls
        )
        if reload_direct:
            allowed = has_exception_doc and integ["exception_documentee"].get("reload_direct_autorise") is True
            if allowed:
                record(nom, "R9", EXCEPTION, "reload direct autorisé (documenté)")
            else:
                record(nom, "R9", FAIL, "reload direct hors script canon (non autorisé)")
        else:
            record(nom, "R9", PASS, "action déléguée au script canon")

    # ---------- R10 : références mortes ----------
    morts = []
    for f in ("groupe_source", "capteur_age", "binaire_gel", "binaire_indisponibilite",
              "binaire_echec_configuration", "capteur_etat_entree",
              "binaire_retour_ok", "binaire_recovery", "timer_backoff", "compteur_tentatives"):
        m = maillon(f)
        if m.get("statut") == "present":
            eid = m.get("entity_id")
            if not eid:
                continue
            if m.get("fourni_par") == "integration_native":
                continue
            dom = eid.split(".", 1)[0]
            key = short_id(eid)
            resolved = (
                (dom == "group" and key in ctx["group_keys"]) or
                (dom == "sensor" and key in ctx["age_uids"]) or
                (dom == "sensor" and key in ctx["entree_uids"]) or
                (dom == "binary_sensor" and key in ctx["etat_uids"]) or
                (dom == "timer" and key in ctx["timer_keys"]) or
                (dom == "input_number" and key in ctx["compteur_keys"])
            )
            if not resolved:
                morts.append(eid)
    if morts:
        record(nom, "R10", FAIL, "référence(s) morte(s) : " + ", ".join(morts))
    else:
        record(nom, "R10", PASS, "aucune référence morte")

    # ---------- R22-presence : le retour OK lit les membres (invariant 5) ----------
    # Chaînes à axe fraîcheur seulement : c'est l'âge figé bas qui y fait croire au
    # retour. Les chaînes à `axe_fraicheur: false` ne lisent pas l'âge (R-AXE1-3).
    if autom_obj is not None and all(
            maillon(f).get("statut") == "present" for f in ("binaire_retour_ok", "binaire_indisponibilite")
    ) and not any(a.get("axe_fraicheur") is False for a in recover_calls(autom_obj)):
        groupe = str(maillon("groupe_source").get("entity_id"))
        viol = violations_presence(
            load_yaml(FILE_ETAT), maillon("binaire_retour_ok").get("entity_id"),
            maillon("binaire_recovery").get("entity_id"), maillon("capteur_age").get("entity_id"),
            groupe, membres_groupe(short_id(groupe)))
        if viol:
            record(nom, "R22-presence", FAIL,
                   f"{maillon('binaire_retour_ok').get('entity_id')} : " + " ; ".join(viol))
        else:
            record(nom, "R22-presence", PASS, "retour OK exigeant un membre qui répond")

    # ---------- R22 : retour_ok lit l'axe disponibilité (§3, invariant 3) ----------
    # L'âge ne prouve pas la disponibilité : quand la chaîne câble les deux
    # maillons, un retour constaté sur le seul âge peut clore un épisode alors
    # que toutes les entités sont encore indisponibles.
    m_ok, m_indispo = maillon("binaire_retour_ok"), maillon("binaire_indisponibilite")
    if m_ok.get("statut") == "present" and m_indispo.get("statut") == "present":
        etat_ok = ctx["etats_templates"].get(short_id(str(m_ok.get("entity_id"))), "")
        if re.search(rf"is_state\(\s*'{re.escape(str(m_indispo.get('entity_id')))}'\s*,\s*'off'\s*\)", etat_ok):
            record(nom, "R22", PASS, "retour OK conditionné à la disponibilité")
        else:
            record(nom, "R22", FAIL,
                   f"{m_ok.get('entity_id')} ne vérifie pas {m_indispo.get('entity_id')} == off (§3)")

    # ---------- R22-retour : retour constaté à l'instant, chaînes sans fraîcheur ----------
    if autom_obj is not None and any(a.get("axe_fraicheur") is False for a in recover_calls(autom_obj)):
        groupe = str(maillon("groupe_source").get("entity_id"))
        viol = violations_retour(load_yaml(FILE_ETAT), m_ok.get("entity_id"),
                                 maillon("binaire_recovery").get("entity_id"),
                                 groupe, membres_groupe(short_id(groupe)))
        if viol:
            record(nom, "R22-retour", FAIL, f"{m_ok.get('entity_id')} : " + " ; ".join(viol))
        else:
            record(nom, "R22-retour", PASS,
                   "retour OK exigeant un membre qui répond pendant toute la temporisation")

    # ---------- R15 : aucune entite derivee dans le perimetre ----------
    # R-ANCRAGE-2 (contrat §12.3). Volet STATIQUEMENT decidable : une entite
    # produite par les templates du depot est derivee par construction.
    # C'est ce controle qui aurait detecte les deux facades petite maison,
    # lesquelles neutralisaient les DEUX axes de la chaine HomeKit sans
    # qu'aucun maillon soit manquant.
    grp = maillon("groupe_source")
    if grp.get("statut") == "present" and grp.get("entity_id"):
        membres = membres_groupe(short_id(grp["entity_id"]))
        fautifs = [m for m in membres if m in ctx["derivees"]]
        if not membres:
            record(nom, "R15", WARN, f"groupe source vide ou illisible ({grp['entity_id']})")
        elif fautifs:
            record(nom, "R15", FAIL,
                   "entité(s) dérivée(s) dans le périmètre (R-ANCRAGE-2) : " + ", ".join(fautifs))
        else:
            record(nom, "R15", PASS, f"périmètre sans entité dérivée ({len(membres)} membres)")

    # ---------- R16 : maille declaree et perimetres non mutualises ----------
    manques = [c for c in ("maille", "domaine_integration", "entree_libelle", "entry_ref")
               if not integ.get(c)]
    if manques:
        record(nom, "R16", FAIL, "champs de maille absents : " + ", ".join(manques))
    elif integ.get("maille") != "entree_de_configuration":
        record(nom, "R16", FAIL, f"maille inattendue : {integ.get('maille')}")
    else:
        doublons = []
        for champ in ("groupe_source", "timer_backoff", "compteur_tentatives"):
            eid = maillon(champ).get("entity_id")
            if not eid:
                continue
            partages = [a["nom"] for a in ctx["integrations"]
                        if a["nom"] != nom
                        and (a.get(champ) or {}).get("entity_id") == eid]
            if partages:
                doublons.append(f"{champ} partagé avec {', '.join(partages)}")
        if doublons:
            record(nom, "R16", FAIL,
                   "mutualisation interdite à la maille entrée : " + " ; ".join(doublons))
        else:
            record(nom, "R16", PASS,
                   f"maille entrée déclarée ({integ['domaine_integration']}), périmètres non mutualisés")

    # ---------- R11 : anti-boucle ----------
    if autom_obj is not None:
        mode_single = autom_obj.get("mode") == "single"
        has_time_pattern = "time_pattern" in trigger_platforms(autom_obj)
        if mode_single and not has_time_pattern:
            record(nom, "R11", PASS, "mode single, pas de time_pattern")
        else:
            detail = []
            if not mode_single:
                detail.append("mode != single")
            if has_time_pattern:
                detail.append("time_pattern présent")
            record(nom, "R11", FAIL, "anti-boucle : " + ", ".join(detail))

    # ---------- R12 : câblage action disponibilité ----------
    # Pour les chaînes fraicheur+disponibilite : l'automation doit (a) déclencher
    # sur le binaire d'indisponibilité, (b) transmettre ce MÊME entity_id au
    # script canon via unavail_entity, (c) déléguer à resilience_integration_recover.
    if mode == "fraicheur+disponibilite" and autom_obj is not None:
        ind_eid = maillon("binaire_indisponibilite").get("entity_id")
        triggers = automation_entities(autom_obj)
        data = attempt_call(autom_obj)
        calls = automation_service_calls(autom_obj)

        a_trigger = bool(ind_eid) and ind_eid in triggers
        b_transmis = bool(ind_eid) and data is not None and data.get("unavail_entity") == ind_eid
        c_delegue = "script.resilience_integration_recover" in calls

        if a_trigger and b_transmis and c_delegue:
            record(nom, "R12", PASS, "câblage action disponibilité complet")
        else:
            if "axe_disponibilite_absent" in exceptions:
                record(nom, "R12", DETTE, "câblage action disponibilité absent")
            else:
                manques = []
                if not a_trigger:
                    manques.append("pas de trigger indisponibilité")
                if not b_transmis:
                    manques.append("unavail_entity non transmis ou incohérent")
                if not c_delegue:
                    manques.append("pas de délégation au script canon")
                record(nom, "R12", FAIL, "câblage action disponibilité incomplet : " + ", ".join(manques))

    # ---------- R18 : cohérence du ciblage (R-ANCRAGE-4/5/6) ----------
    # Deux façons de désigner ce que l'action répare, et une seule à la fois :
    #   - `entry_id`      : l'entrée est NOMMÉE, via un secret. Le couplage
    #                       détection ↔ action est déclaratif — et INVÉRIFIABLE,
    #                       aucun contrôle ne pouvant lire un secret.
    #   - `reload_target` : l'action DÉRIVE du périmètre observé. Le couplage
    #                       devient structurel (R-ANCRAGE-5). Depuis C55, ses
    #                       entrées sont résolues à l'exécution puis rechargées
    #                       par entry_id (R-ANCRAGE-10) : le ciblage HA par
    #                       `target` est retiré en Home Assistant 2027.4 (R20).
    #
    # Ce que cette règle interdit :
    #  a) les deux ensemble — le script canon les refuse déjà au runtime, mais
    #     l'écart doit être vu AVANT le déploiement ;
    #  b) un `reload_target` pointant AILLEURS que le périmètre observé : ce
    #     serait très exactement la chaîne mal ancrée que R-ANCRAGE-1 proscrit,
    #     avec en prime une action sur un périmètre que personne n'observe ;
    #  c) ni l'un ni l'autre sur une chaîne dont l'action est censée exister.
    if mode not in ("disponibilite_native", "orpheline_a_arbitrer") and autom_obj is not None:
        data18 = attempt_call(autom_obj) or {}
        cible = data18.get("reload_target")
        nomme = data18.get("entry_id")
        groupe_decl = (integ.get("groupe_source") or {}).get("entity_id")
        entry_ref = integ.get("entry_ref")

        if cible is not None and nomme is not None:
            record(nom, "R18", FAIL,
                   "entry_id ET reload_target transmis ensemble — désignation ambiguë")
        elif cible is not None:
            if cible != groupe_decl:
                record(nom, "R18", FAIL,
                       f"reload_target ({cible}) != périmètre observé ({groupe_decl}) "
                       f"— l'action réparerait un périmètre que rien n'observe")
            elif entry_ref != "non_applicable":
                record(nom, "R18", FAIL,
                       f"action ciblée mais entry_ref encore déclaré ({entry_ref}) "
                       f"— le registre décrit un secret que plus personne n'utilise")
            else:
                record(nom, "R18", PASS,
                       f"action ciblée sur le périmètre observé ({short_id(cible)})")
        elif nomme is not None:
            if entry_ref == "non_applicable":
                record(nom, "R18", FAIL,
                       "entry_id transmis mais entry_ref = non_applicable au registre")
            else:
                record(nom, "R18", PASS, f"action sur entrée nommée ({entry_ref})")
        else:
            record(nom, "R18", FAIL,
                   "ni entry_id ni reload_target : l'action ne désigne aucune entrée")

    # ---------- R20 : câblage de la chaîne vers l'action canon (C55) ----------
    # d — périmètre ciblé plat : la résolution à l'exécution lit la liste
    #     déclarée du groupe sans la développer (équivalence R-ANCRAGE-10).
    # e — domaine attendu transmis = domaine déclaré au registre (R-ANCRAGE-11).
    # f — appelant authentifié, compteur et timer propres à la chaîne, aucune
    #     référence au canon autre que les appels directs (exclusivité R-RECOV-7).
    # j — reprise après stabilisation câblée, payload identique à la tentative.
    if mode not in ("disponibilite_native", "orpheline_a_arbitrer") and autom_obj is not None:
        appels = recover_calls(autom_obj)
        data20 = attempt_call(autom_obj) or {}
        problemes = []

        cible = data20.get("reload_target")
        if cible:
            imbriques = [m for m in membres_groupe(short_id(cible)) if m.startswith("group.")]
            if imbriques:
                problemes.append("périmètre ciblé non plat : " + ", ".join(imbriques))

        if data20.get("domaine_attendu") != integ.get("domaine_integration"):
            problemes.append(f"domaine_attendu ({data20.get('domaine_attendu')}) "
                             f"!= domaine_integration ({integ.get('domaine_integration')})")

        cpt_eid = maillon("compteur_tentatives").get("entity_id")
        tmr_eid = maillon("timer_backoff").get("entity_id")
        for d in appels:
            op = d.get("op")
            if d.get("appelant") != APPELANT_ATTENDU:
                problemes.append(f"op {op} : appelant non transmis ({APPELANT_ATTENDU} attendu)")
            if cpt_eid and d.get("attempts_entity") != cpt_eid:
                problemes.append(f"op {op} : compteur étranger à la chaîne")
            if tmr_eid and d.get("backoff_timer") != tmr_eid:
                problemes.append(f"op {op} : timer étranger à la chaîne")
        fichier = ROOT / autom_decl["fichier"]
        if references_textuelles_canon(fichier) != len(appels):
            problemes.append("référence au script canon hors appel direct (script.turn_on ?)")

        reprise = [d for d in appels if d.get("op") == "reprise"]
        if len(reprise) != 1:
            problemes.append("appel op: reprise absent ou multiple")
        elif {k: v for k, v in reprise[0].items() if k != "op"} != \
                {k: v for k, v in data20.items() if k != "op"}:
            problemes.append("appel op: reprise différent de l'appel op: attempt")
        triggers = autom_obj.get("trigger") or []
        if not any(isinstance(t, dict) and t.get("entity_id") == ctx["garde"]
                   and str(t.get("to")) == "on" and t.get("id") == "reprise"
                   for t in triggers):
            problemes.append(f"déclencheur reprise ({ctx['garde']} -> on) absent")

        attendus = ctx["domaines_attendus"]
        grp_eid = maillon("groupe_source").get("entity_id")
        if grp_eid and attendus and attendus[0].get(grp_eid) != integ.get("domaine_integration"):
            problemes.append(f"ancrage.yaml : domaine attendu de {grp_eid} "
                             f"({attendus[0].get(grp_eid)}) != registre")

        if problemes:
            record(nom, "R20", FAIL, " ; ".join(problemes))
        else:
            record(nom, "R20", PASS,
                   f"action canon câblée ({len(appels)} appels, appelant authentifié, "
                   f"domaine {integ.get('domaine_integration')})")

    # ---------- R13 : garde réseau WAN (intégrations cloud) ----------
    # Exclut le mode disponibilite_native (Zigbee).
    if mode != "disponibilite_native":
        classe = integ.get("classe_reseau")
        wan_canon = ctx["inhibition_wan"]
        data = attempt_call(autom_obj) if autom_obj is not None else None
        wan_passe = data.get("wan_entity") if data else None

        if classe == "cloud_wan":
            if autom_obj is None:
                # orpheline (Audi/Withings) : pas d'appel à vérifier, pas de FAIL
                pass
            elif wan_passe == wan_canon:
                record(nom, "R13", PASS, f"garde WAN câblée ({short_id(wan_canon)})")
            elif wan_passe is None:
                if "garde_wan_absente" in exceptions:
                    record(nom, "R13", DETTE, "garde_wan_absente")
                else:
                    record(nom, "R13", FAIL, "cloud_wan sans wan_entity (garde WAN non câblée)")
            else:
                record(nom, "R13", FAIL,
                       f"wan_entity incohérent (attendu {wan_canon}, trouvé {wan_passe})")

        elif classe == "local_lan":
            # Protection inverse : une locale ne doit JAMAIS transmettre wan_entity.
            if autom_obj is not None and wan_passe is not None:
                record(nom, "R13", FAIL,
                       "intégration local_lan ne doit pas recevoir la garde WAN "
                       f"(wan_entity={wan_passe})")
            else:
                record(nom, "R13", PASS, "local_lan sans garde WAN (correct)")

    # ---------- R23 : chaîne Zigbee2MQTT, axe N1 (R-Z2M-12) ----------
    if nom == "Zigbee2MQTT":
        probs = violations_n1(autom_obj, integ)
        record(nom, "R23", FAIL if probs else PASS,
               " ; ".join(probs) if probs else
               f"axe N1 rejoué ({len(CAS_N1)} cas) : détection à l'état, bail avant relance, "
               f"reprise, blocage et retour annoncés")

    # ---------- WARN : a_confirmer_runtime ----------
    if integ.get("a_confirmer_runtime"):
        record(nom, "WARN", WARN, integ["a_confirmer_runtime"])


# ──────────────────────────────────────────────────────────────
# Exécution
# ──────────────────────────────────────────────────────────────

# ──────────────────────────────────────────────────────────────
# R21 — axe N2 Zigbee2MQTT : couche observation (contrat §7.1, v3.8)
# ──────────────────────────────────────────────────────────────
# Le registre (`axe_communication_effective`) désigne les entités et les
# fichiers ; les contrôles rejouent les GABARITS DE PRODUCTION avec jinja2,
# comme N8 (check_alarme_contracts.py) : un contrôle textuel ne verrait ni
# un état qui quitte `verifiee` sur un échec isolé, ni un forçage perdu.
FILE_RECORDER = ROOT / "recorder.yaml"
DIR_INPUT_BOOLEANS = ROOT / "05_input_booleans"
N2_ETATS = ("verifiee", "perdue", "indeterminee")
N2_ATTRIBUTS_ADMIS = {"echecs_consecutifs", "essai"}   # R-Z2M-3 bis


class _Etat:
    """Équivalent minimal de `this` dans un template HA."""

    def __init__(self, state, attributes):
        self.state = state
        self.attributes = attributes


def _natif(texte):
    """Typage natif du rendu, comme Home Assistant pour variables et attributs."""
    import ast
    t = str(texte).strip()
    try:
        v = ast.literal_eval(t)
    except (ValueError, SyntaxError):
        return t
    return v if isinstance(v, (bool, int, float, type(None), list, dict)) else t


def _filtre_bool(v, defaut=None):
    if isinstance(v, bool):
        return v
    t = str(v).strip().lower()
    if t in ("true", "on", "yes", "1"):
        return True
    if t in ("false", "off", "no", "0"):
        return False
    return defaut


def _environnement_jinja():
    from jinja2 import Environment
    from datetime import datetime, timedelta, timezone
    env = Environment()
    env.filters["bool"] = _filtre_bool
    env.globals["now"] = lambda: datetime.now(timezone.utc)
    env.globals["timedelta"] = timedelta
    return env


def _entites_template(doc, domaine):
    """[(entité, bloc)] du domaine (`sensor`, `binary_sensor`) d'un fichier template."""
    out = []
    for bloc in doc or []:
        if isinstance(bloc, dict):
            for e in bloc.get(domaine, []) or []:
                if isinstance(e, dict):
                    out.append((e, bloc))
    return out


def _entite_par_id(doc, domaine, entity_id):
    for e, bloc in _entites_template(doc, domaine):
        cible = e.get("default_entity_id") or f"{domaine}.{e.get('unique_id')}"
        if cible == entity_id:
            return e, bloc
    return None, None


# R22-presence — le retour OK lit les membres du groupe (invariant 5). Le binaire
# d'indisponibilité ne repasse à `on` qu'après sa propre temporisation, et l'âge se
# fige bas quand tout a disparu : à eux deux, ils laissent un retour d'une seconde
# refermer l'épisode. Le gabarit réel est rendu, âge bas et axes au vert.
def violations_presence(doc, retour_ok, recovery, age, groupe, membres):
    """R22-presence : aucun membre qui répond, aucun retour ; un seul membre suffit."""
    entite, _bloc = _entite_par_id(doc, "binary_sensor", retour_ok)
    if entite is None:
        return [f"{retour_ok} introuvable"]
    if len(membres) < 2:
        return [f"{groupe} illisible ou trop court"]
    problemes = [] if entite.get("delay_on") else ["aucune temporisation (`delay_on`)"]

    def retour(*etats):
        def lire(e):
            return {recovery: "on", age: "0"}.get(e, "off")
        env = _environnement_jinja()
        env.globals.update(
            states=lire, is_state=lambda e, v: lire(e) == v,
            expand=lambda g: [{"state": v} for v in etats] if g == groupe else [])
        return _natif(env.from_string(str(entite.get("state", ""))).render()) is True

    n = len(membres) - 1
    for absent in ("unavailable", "unknown"):
        if retour(absent, *[absent] * n):
            problemes.append(f"prononcé alors que tous les membres sont `{absent}`")
        if not retour("1", *[absent] * n):
            problemes.append(f"refusé alors qu'un membre répond, les autres étant `{absent}`")
    return problemes


def _declencheurs(bloc):
    return [t for t in (bloc or {}).get("trigger", []) or [] if isinstance(t, dict)]


def _rendre_entite(entite, this, trigger):
    """Rend variables, état et attributs d'une entité à déclencheurs."""
    env = _environnement_jinja()
    ctx = {"this": this, "trigger": trigger}
    for nom, gabarit in (entite.get("variables") or {}).items():
        ctx[nom] = _natif(env.from_string(str(gabarit)).render(**ctx))
    etat = env.from_string(str(entite.get("state", ""))).render(**ctx).strip()
    attributs = {nom: _natif(env.from_string(str(g)).render(**ctx))
                 for nom, g in (entite.get("attributes") or {}).items()}
    return etat, attributs


def _evenement(tid, **data):
    return {"id": tid, "event": {"data": data}}


# Séquence opposable de l'état N2 (R-Z2M-3, v3.8) :
# (déclencheur, état attendu, echecs_consecutifs attendu, essai attendu)
SEQUENCE_N2 = [
    (_evenement("sonde", resultat="echec", essai=False), "indeterminee", 1, False),
    (_evenement("rechargement"), "indeterminee", 0, False),
    (_evenement("sonde", resultat="echec", essai=False), "indeterminee", 1, False),
    (_evenement("sonde", resultat="ok", essai=False), "verifiee", 0, False),
    (_evenement("sonde", resultat="echec", essai=False), "verifiee", 1, False),
    (_evenement("sonde", resultat="ok", essai=False), "verifiee", 0, False),
    (_evenement("sonde", resultat="echec", essai=False), "verifiee", 1, False),
    (_evenement("sonde", resultat="echec", essai=False), "perdue", 2, False),
    (_evenement("sonde", resultat="echec", essai=False), "perdue", 2, False),
    (_evenement("sonde", resultat="ok", essai=False), "verifiee", 0, False),
    (_evenement("demarrage"), "indeterminee", 0, False),
    (_evenement("sonde", resultat="ok", essai=False), "verifiee", 0, False),
    (_evenement("sonde", resultat="echec", essai=True), "verifiee", 1, True),
    (_evenement("sonde", resultat="echec", essai=True), "perdue", 2, True),
    # Panne réelle pendant ou après l'essai : la perte continue, requalifiée.
    (_evenement("sonde", resultat="echec", essai=False), "perdue", 2, False),
    (_evenement("rechargement"), "indeterminee", 0, False),
    (_evenement("sonde", resultat="ok", essai=False), "verifiee", 0, False),
    (_evenement("sonde", resultat="echec", essai=True), "verifiee", 1, True),
    # Échec réel au 2e échec consécutif pendant un essai : perte RÉELLE.
    (_evenement("sonde", resultat="echec", essai=False), "perdue", 2, False),
    (_evenement("sonde", resultat="ok", essai=False), "verifiee", 0, False),
]


def violations_etat_n2(entite, bloc):
    """R21-b/c : machine d'état N2 rejouée, attributs admis, déclencheurs de forçage."""
    probs = []
    if entite is None:
        return ["entité d'état N2 introuvable dans le fichier d'observation"]
    plats = {(t.get("platform"), t.get("event"), t.get("event_type")) for t in _declencheurs(bloc)}
    if ("homeassistant", "start", None) not in plats:
        probs.append("forçage au démarrage absent (déclencheur homeassistant start)")
    hors = set((entite.get("attributes") or {}).keys()) - N2_ATTRIBUTS_ADMIS
    if hors:
        probs.append("attribut(s) hors liste admise (R-Z2M-3 bis, information volatile "
                     "dans l'entité enregistrée) : " + ", ".join(sorted(hors)))
    this = _Etat("unknown", {})
    for i, (trig, etat_att, n_att, essai_att) in enumerate(SEQUENCE_N2, 1):
        try:
            etat, attrs = _rendre_entite(entite, this, trig)
        except Exception as exc:  # gabarit non rendable = non conforme
            probs.append(f"pas {i} : rendu impossible ({exc})")
            break
        obtenu = (etat, attrs.get("echecs_consecutifs"), attrs.get("essai"))
        if obtenu != (etat_att, n_att, essai_att):
            probs.append(f"pas {i} ({trig['id']} {trig['event']['data'].get('resultat', '')}) : "
                         f"attendu {(etat_att, n_att, essai_att)}, obtenu {obtenu}")
            break
        this = _Etat(etat, attrs)
    return probs


def violations_essai(entite, bloc, duree_min):
    """R21-d : moyen d'essai non persistant, borné, sans réarmement par forçage."""
    probs = []
    if entite is None:
        return ["binaire d'essai introuvable dans le fichier d'observation"]
    if str(entite.get("auto_off", "")) != f"00:{int(duree_min):02d}:00":
        probs.append(f"auto_off {entite.get('auto_off')!r} != 00:{int(duree_min):02d}:00 (R-Z2M-11.3)")
    if f"minutes={int(duree_min)}" not in str((entite.get("attributes") or {}).get("jusqua", "")):
        probs.append(f"attribut jusqua non borné à {duree_min} min (contrôle intrinsèque de la sonde)")
    plats = {(t.get("platform"), t.get("event"), t.get("event_type")) for t in _declencheurs(bloc)}
    if ("homeassistant", "start", None) not in plats:
        probs.append("forçage à off au démarrage absent (R-Z2M-11.2)")
    cas = [
        (_evenement("commande", action="demarrer", cause="operateur"), "True"),
        (_evenement("commande", action="arreter", cause="operateur"), "False"),
        (_evenement("demarrage"), "False"),
        (_evenement("rechargement"), "False"),
        (_evenement("commande", action="inconnue"), "False"),
    ]
    for trig, attendu in cas:
        for prec in ("on", "off"):
            try:
                etat, _a = _rendre_entite(entite, _Etat(prec, {}), trig)
            except Exception as exc:
                probs.append(f"rendu impossible ({exc})")
                return probs
            if etat != attendu:
                probs.append(f"{trig['id']} {trig['event']['data'].get('action', '')} depuis {prec} : "
                             f"attendu {attendu}, obtenu {etat}")
    return probs


def violations_variables_entite(doc):
    """R21-h : aucune `variables:` d'entité ne lit `trigger` ni `this`.

    Constat du déploiement du lot 3a (2026-12-03) : l'état N2, dont une
    variable d'entité lisait `this`, restait `unknown`, alors que les
    gabarits rejoués ici avec `this` disponible étaient conformes ; le
    binaire d'essai, dont la variable ne lisait que `trigger`, était rendu.
    Cause prouvée par le journal HA : les variables d'entité sont rendues avec
    les seules variables du coordinateur (`trigger`, pas `this`). `trigger`
    reste interdit par prudence : ces variables sont réservées aux constantes. Les variables d'entité
    sont réservées aux constantes ; les expressions dépendant du déclencheur
    ou de l'état précédent s'écrivent dans chaque gabarit."""
    probs = []
    for domaine in ("sensor", "binary_sensor"):
        for e, _bloc in _entites_template(doc, domaine):
            for nom, g in (e.get("variables") or {}).items():
                if re.search(r"\b(trigger|this)\b", yaml.safe_dump(g, allow_unicode=True)):
                    probs.append(f"{e.get('unique_id')} : variable d'entité « {nom} » lit trigger/this")
    return probs


def violations_scripts_essai(doc, axe):
    """R21-e : le démarrage de l'essai est refusé hors (inactif, N2 verifiee, système stable)."""
    probs = []
    if not isinstance(doc, dict):
        return ["fichier des scripts d'essai illisible"]
    noms = [s.split(".", 1)[1] for s in axe.get("scripts_essai", [])]
    manquants = [n for n in noms if n not in doc]
    if manquants:
        return ["script(s) d'essai absent(s) : " + ", ".join(manquants)]
    demarrer = doc[noms[0]]
    texte = yaml.safe_dump(demarrer, allow_unicode=True)
    for entite in (axe["moyen_essai"], axe["etat_n2"], "input_boolean.systeme_stable"):
        if entite not in texte:
            probs.append(f"garde de démarrage sans lecture de {entite}")
    seq = demarrer.get("sequence", []) or []
    variables = next((st["variables"] for st in seq if isinstance(st, dict) and "variables" in st), {})
    pas_if = next((st for st in seq if isinstance(st, dict) and "if" in st), None)
    if pas_if is None:
        return probs + ["démarrage non gardé (aucun `if`)"]
    emissions = [st for st in pas_if.get("then", []) or []
                 if isinstance(st, dict) and st.get("event") == axe["evenement_essai"]]
    if not any((st.get("event_data") or {}).get("action") == "demarrer" for st in emissions):
        probs.append("le démarrage n'émet pas l'événement d'essai sous la garde")
    hors_garde = [st for st in seq if isinstance(st, dict) and st.get("event") == axe["evenement_essai"]]
    if hors_garde:
        probs.append("événement d'essai émis hors de la garde")
    gabarit = " and ".join(str(c.get("value_template", "")) for c in pas_if.get("if", [])
                           if isinstance(c, dict))
    env = _environnement_jinja()
    noms_var = list(variables.keys())
    for essai_actif in (True, False):
        for n2 in N2_ETATS:
            for stable in (True, False):
                valeurs = dict(zip(noms_var, (essai_actif, n2, stable)))
                try:
                    rendu = _natif(env.from_string(gabarit).render(**valeurs))
                except Exception as exc:
                    return probs + [f"garde non rendable ({exc})"]
                attendu = (not essai_actif) and n2 == "verifiee" and stable
                if bool(rendu) != attendu:
                    probs.append(f"garde (essai_actif={essai_actif}, n2={n2}, stable={stable}) : "
                                 f"attendu {attendu}, obtenu {rendu}")
    return probs


def entites_recorder():
    texte = FILE_RECORDER.read_text(encoding="utf-8", errors="ignore") if FILE_RECORDER.is_file() else ""
    return set(re.findall(r"^\s{4}-\s+([\w.]+)\s*$", texte, re.MULTILINE))


def violations_recorder_n2(axe, enregistrees):
    """R21-c : état N2 enregistré ; informations volatiles non enregistrées."""
    probs = []
    if axe["etat_n2"] not in enregistrees:
        probs.append(f"{axe['etat_n2']} absent de recorder.yaml (R-Z2M-3 bis)")
    for cle in ("derniere_reponse", "horodatage_reponse_correlee", "moyen_essai"):
        if axe.get(cle) in enregistrees:
            probs.append(f"{axe[cle]} enregistré : information volatile (R-Z2M-3 bis)")
    return probs


def input_boolean_essai_present():
    """Le moyen d'essai ne doit pas être un input_boolean (HINIT-002, R-Z2M-11.2)."""
    for f in DIR_INPUT_BOOLEANS.rglob("*.yaml") if DIR_INPUT_BOOLEANS.exists() else []:
        doc = load_yaml(f)
        if isinstance(doc, dict) and any("zigbee2mqtt_essai" in str(k) for k in doc):
            return f.relative_to(ROOT).as_posix()
    return None


# R21-f/g — automatisations de la couche observation N2 : observer, jamais agir.
SERVICES_SONDE_ADMIS = {"mqtt.publish", "logbook.log"}
SERVICES_JOURNAL_ADMIS = {"logbook.log"}


def _automatisation(doc, aid):
    for a in doc or []:
        if isinstance(a, dict) and str(a.get("id")) == aid:
            return a
    return None


def _services_et_evenements(autom):
    services, evenements = set(), set()
    for node, anc in _noeuds(autom.get("action", [])):
        # `action:` d'un event_data est une donnée, pas un appel de service.
        donnee = any(isinstance(a, dict) and (a.get("event_data") is node or a.get("data") is node)
                     for a in anc)
        svc = None if donnee else _service(node)
        if svc:
            services.add(svc)
        if isinstance(node.get("event"), str):
            evenements.add(node["event"])
    return services, evenements


def _rendre_sonde(autom, essai_etat, jusqua_dans_s, echo):
    """Rejoue les variables de la sonde : (essai, publiee, resultat, simule, arret_echeance)."""
    from datetime import datetime, timedelta, timezone
    env = _environnement_jinja()
    maintenant = datetime.now(timezone.utc)
    jusqua = (maintenant + timedelta(seconds=jusqua_dans_s)).isoformat() if jusqua_dans_s is not None else None
    etats = {"binary_sensor.zigbee2mqtt_essai_sonde": essai_etat}
    attrs = {("binary_sensor.zigbee2mqtt_essai_sonde", "jusqua"): jusqua}

    def as_timestamp(v, defaut=None):
        if isinstance(v, datetime):
            return v.timestamp()
        try:
            return datetime.fromisoformat(str(v)).timestamp()
        except ValueError:
            return defaut
    ctx = {"is_state": lambda e, v: etats.get(e) == v,
           "state_attr": lambda e, a: attrs.get((e, a)),
           "as_timestamp": as_timestamp, "wait": {"completed": echo}}
    env.globals["now"] = lambda: maintenant
    arret = None
    for st in autom.get("action", []) or []:
        if not isinstance(st, dict):
            continue
        if "variables" in st:
            for nom, g in st["variables"].items():
                ctx[nom] = _natif(env.from_string(str(g)).render(**ctx))
        elif "if" in st and arret is None:
            g = " and ".join(str(c.get("value_template", "")) for c in st["if"] if isinstance(c, dict))
            if any(isinstance(x, dict) and x.get("event") == "zigbee2mqtt_essai_commande"
                   for x in st.get("then", []) or []):
                arret = bool(_natif(env.from_string(g).render(**ctx)))
    return ctx.get("essai"), ctx.get("publiee"), ctx.get("transaction"), \
        ctx.get("resultat"), ctx.get("simule"), arret


def violations_sonde(autom, axe):
    """R21-f : sonde d'observation pure, gardée, corrélée, essai borné et qualifié par l'écho."""
    if autom is None:
        return [f"automatisation sonde {axe['sonde']['id']} introuvable"]
    probs = []
    if autom.get("alias") != axe["sonde"]["alias"]:
        probs.append(f"alias {autom.get('alias')!r} != registre")
    trig = [t for t in autom.get("trigger", []) or [] if isinstance(t, dict)]
    if len(trig) != 1 or trig[0].get("platform") != "time_pattern" or str(trig[0].get("minutes")) != "/1":
        probs.append("déclencheur attendu : time_pattern minutes \"/1\" seul (R-Z2M-2)")
    texte_cond = yaml.safe_dump(autom.get("condition", []), allow_unicode=True)
    if "input_boolean.systeme_stable" not in texte_cond:
        probs.append("sonde non gardée par systeme_stable")
    services, evenements = _services_et_evenements(autom)
    if services - SERVICES_SONDE_ADMIS:
        probs.append("service(s) hors observation : " + ", ".join(sorted(services - SERVICES_SONDE_ADMIS)))
    if evenements - {axe["evenement_sonde"], axe["evenement_essai"]}:
        probs.append("événement(s) non déclaré(s) : " + ", ".join(sorted(evenements)))
    if axe["evenement_sonde"] not in evenements:
        probs.append("résultat de sonde non émis")
    texte = yaml.safe_dump(autom.get("action", []), allow_unicode=True)
    if axe["topic_requete"] not in texte:
        probs.append(f"requête non publiée sur {axe['topic_requete']}")
    attentes = [n for n, _a in _noeuds(autom.get("action", [])) if "wait_template" in n]
    if len(attentes) != 1 or axe["derniere_reponse"] not in str(attentes[0].get("wait_template")) \
            or str(attentes[0].get("timeout")) != "00:00:10":
        probs.append("attente unique de 10 s sur la dernière réponse attendue (R-Z2M-2)")
    if probs:
        return probs
    # Comportement : (état essai, échéance en s, écho) -> (essai, résultat, simulé, arrêt)
    cas = [
        ("off", None, True, False, "ok", False, False),
        ("off", None, False, False, "echec", False, False),
        ("on", 300, True, True, "echec", True, False),    # simulé : communication réelle établie
        ("on", 300, False, True, "echec", False, False),  # panne réelle pendant l'essai
        ("on", -5, True, False, "ok", False, True),       # échu : simulation arrêtée
        ("on", -5, False, False, "echec", False, True),   # échu, panne réelle : échec réel
    ]
    for etat, dans, echo, essai_att, res_att, sim_att, arret_att in cas:
        try:
            essai, publiee, tx, res, sim, arret = _rendre_sonde(autom, etat, dans, echo)
        except Exception as exc:
            return [f"variables de la sonde non rendables ({exc})"]
        if (essai, res, sim, bool(arret)) != (essai_att, res_att, sim_att, arret_att):
            probs.append(f"essai={etat} échéance={dans} écho={echo} : attendu "
                         f"{(essai_att, res_att, sim_att, arret_att)}, obtenu {(essai, res, sim, arret)}")
        if (publiee == tx) == essai_att:
            probs.append(f"essai={etat} échéance={dans} : transaction publiée "
                         f"{'corrélée pendant un essai' if essai_att else 'non corrélée hors essai'}")
    return probs


# ──────────────────────────────────────────────────────────────
# R23 — chaîne Zigbee2MQTT, axe N1 (contrat §7, R-Z2M-12, v3.12)
# ──────────────────────────────────────────────────────────────
# L'automatisation de production est REJOUÉE, un déclencheur à la fois : un
# contrôle textuel ne verrait ni un bail armé trop tard, ni un arrêt qui ne
# quitte que sa branche, ni un 5e échec sans message.
N1_CONFIRMATION_S = 5 * 60
# déclencheur, pont, timer actif, compteur, pont après la relance, superviseur en erreur
#   → relances, compteur, timer actif, mot attendu dans l'unique message (None : aucun)
CAS_N1 = [
    ("1re relance sans effet", ("offline", "off", False, 0, "off", False), (1, 1, True, "hors-ligne")),
    # Un pont revu en ligne ne clôt rien : seul un retour tenu 2 min le fait.
    ("retour bref après la relance", ("offline", "off", False, 0, "on", False), (1, 1, True, None)),
    ("pont retombé, attente finie", ("backoff", "off", False, 1, "on", False), (1, 2, True, None)),
    ("retour bref après la 5e relance", ("backoff", "off", False, 4, "on", False), (1, 5, True, None)),
    ("pont retombé après la 5e relance", ("backoff", "off", False, 5, "off", False), (0, 5, False, "blocage")),
    ("superviseur en erreur", ("backoff", "off", False, 1, "off", True), (1, 2, True, "hors-ligne")),
    ("5e échec", ("backoff", "off", False, 4, "off", False), (1, 5, False, "blocage")),
    ("chaîne bloquée", ("offline", "off", False, 5, "off", False), (0, 5, False, "blocage")),
    ("hors ligne pendant l'attente", ("offline", "off", True, 1, "off", False), (0, 1, True, None)),
    ("reprise", ("reprise", "off", False, 0, "off", False), (1, 1, True, "hors-ligne")),
    ("reprise pendant l'attente", ("reprise", "off", True, 2, "off", False), (0, 2, True, None)),
    ("reprise, pont en ligne", ("reprise", "on", False, 0, "on", False), (0, 0, False, None)),
    ("attente finie, pont en ligne", ("backoff", "on", False, 2, "on", False), (0, 2, False, None)),
    ("retour après relance", ("retour_ok", "on", True, 2, "on", False), (0, 0, False, "clos")),
    ("retour après la 5e relance", ("retour_ok", "on", True, 5, "on", False), (0, 0, False, "clos")),
    ("retour après blocage", ("retour_ok", "on", False, 5, "on", False), (0, 0, False, "débloquée")),
    ("retour sans épisode", ("retour_ok", "on", False, 0, "on", False), (0, 0, False, None)),
]


def _secondes(duree):
    h, m, s = str(duree).split(":")
    return int(h) * 3600 + int(m) * 60 + int(s)


class _ArretN1(Exception):
    """`stop`, condition fausse ou erreur non rattrapée : fin de l'exécution."""


class _RejeuN1:
    """Rejoue l'automatisation N1. Toute étape inconnue est refusée (ValueError)."""

    def __init__(self, integ, declencheur, pont, timer_actif, compteur, pont_apres, erreur):
        self.pont_id = integ["binaire_indisponibilite"]["entity_id"]
        self.timer_id = integ["timer_backoff"]["entity_id"]
        self.compteur_id = integ["compteur_tentatives"]["entity_id"]
        self.cible = integ["action_recovery"]["cible"]
        self.pont, self.pont_apres, self.erreur = pont, pont_apres, erreur
        self.compteur, self.bail = compteur, 1 if timer_actif else 0
        self.relances, self.messages, self.attendu = 0, [], 0
        self.bail_a_la_relance = self.confirmation = 0
        self.env = _environnement_jinja()
        self.env.globals.update(states=self.lire, is_state=lambda e, v: self.lire(e) == v)
        self.ctx = {"trigger": {"id": declencheur}}

    def lire(self, entite):
        connus = {self.pont_id: self.pont, self.compteur_id: str(float(self.compteur)),
                  self.timer_id: "active" if self.bail else "idle",
                  "input_boolean.systeme_stable": "on"}
        if entite not in connus:
            raise ValueError(f"entité inattendue : {entite}")
        return connus[entite]

    def rendre(self, gabarit):
        return _natif(self.env.from_string(str(gabarit)).render(**self.ctx))

    def vrai(self, cond):
        if isinstance(cond, list):
            return all(self.vrai(c) for c in cond)
        if isinstance(cond, dict):
            if cond.get("condition") == "trigger":
                ids = cond.get("id")
                return self.ctx["trigger"]["id"] in (ids if isinstance(ids, list) else [ids])
            if cond.get("condition") != "template":
                raise ValueError(f"condition non rejouable : {cond.get('condition')}")
            cond = cond.get("value_template")
        return self.rendre(cond) is True

    def appeler(self, etape):
        service, data = _service(etape), dict(etape.get("data") or {})
        cible = (etape.get("target") or {}).get("entity_id", data.get("entity_id"))
        if service == "timer.start" and cible == self.timer_id:
            self.bail = _secondes(self.rendre(data.get("duration")))
        elif service == "timer.cancel" and cible == self.timer_id:
            self.bail = 0
        elif service == "input_number.set_value" and cible == self.compteur_id:
            self.compteur = int(self.rendre(data.get("value")))
        elif service == "script.notification_envoyer":
            self.messages.append(str(self.rendre(data.get("titre"))))
        elif service == "hassio.addon_restart" and data.get("addon") == self.cible:
            self.relances += 1
            self.bail_a_la_relance, self.confirmation = self.bail, self.attendu
            self.attendu = 0
            if self.erreur and etape.get("continue_on_error") is not True:
                raise _ArretN1
            self.pont = self.pont_apres
        else:
            raise ValueError(f"appel inattendu : {service} {cible or data}")

    def jouer(self, etapes):
        for e in etapes or []:
            if "stop" in e:
                raise _ArretN1
            if "variables" in e:
                for nom, g in e["variables"].items():
                    self.ctx[nom] = self.rendre(g)
            elif "if" in e:
                self.jouer(e.get("then") if self.vrai(e["if"]) else e.get("else"))
            elif "choose" in e:
                self.jouer(next((b.get("sequence") for b in e["choose"] if self.vrai(b["conditions"])),
                                e.get("default")))
            elif "wait_template" in e:
                fini = self.vrai(e["wait_template"])
                self.ctx["wait"] = {"completed": fini}
                if not fini:
                    self.attendu += _secondes(e["timeout"])
                    if e.get("continue_on_timeout") is False:
                        raise _ArretN1
            elif "condition" in e:
                if not self.vrai(e):
                    raise _ArretN1
            elif _service(e):
                self.appeler(e)
            else:
                raise ValueError(f"étape non rejouable : {sorted(e)}")

    def executer(self, etapes):
        try:
            self.jouer(etapes)
        except _ArretN1:
            pass
        return self


def violations_n1(autom, integ):
    """R23 : détection à l'état, bail, reprise, blocage et retour notifiés (R-Z2M-12)."""
    from jinja2 import TemplateError
    if not isinstance(autom, dict):
        return ["automatisation N1 introuvable"]
    problemes = []
    pont, timer = integ["binaire_indisponibilite"]["entity_id"], integ["timer_backoff"]["entity_id"]
    par_id = {t.get("id"): t for t in _declencheurs(autom) if t.get("enabled", True) is True}

    # Déclencheurs : l'état confirmé ET la stabilité, dans le même gabarit.
    hors_ligne = par_id.get("offline", {})
    for etat, stable, attendu in (("off", "on", True), ("unavailable", "on", True),
                                  ("on", "on", False), ("off", "off", False)):
        monde = {pont: etat, "input_boolean.systeme_stable": stable}
        env = _environnement_jinja()
        env.globals.update(states=lambda e, m=monde: m.get(e, "unknown"),
                           is_state=lambda e, v, m=monde: m.get(e) == v)
        rendu = _natif(env.from_string(str(hors_ligne.get("value_template", ""))).render())
        if rendu is not attendu:
            problemes.append(f"détection : pont `{etat}`, système stable `{stable}` → {rendu!r}")
    if hors_ligne.get("platform") != "template" or hors_ligne.get("for") != "00:05:00":
        problemes.append("détection : confirmation de 5 min sur l'état absente")
    for tid, forme, sens in (
        ("reprise", {"platform": "event", "event_type": "automation_reloaded"}, "reprise après rechargement"),
        ("backoff", {"platform": "event", "event_type": "timer.finished",
                     "event_data": {"entity_id": timer}}, "fin de l'attente"),
        ("retour_ok", {"platform": "state", "entity_id": pont, "to": "on", "for": "00:02:00"},
         "retour tenu 2 min"),
    ):
        if {k: v for k, v in par_id.get(tid, {}).items() if k not in ("id", "enabled")} != forme:
            problemes.append(f"déclencheur absent ou modifié : {sens}")
    if autom.get("mode") != "single":
        problemes.append("mode: single requis")

    for nom, monde, (relances, compteur, actif, mot) in CAS_N1:
        try:
            r = _RejeuN1(integ, *monde).executer(autom.get("action"))
        except (ValueError, TypeError, KeyError, TemplateError) as err:
            problemes.append(f"{nom} : non rejouable ({err})")
            continue
        obtenu = (r.relances, r.compteur, bool(r.bail))
        if obtenu != (relances, compteur, actif):
            problemes.append(f"{nom} : relances, compteur, timer actif = {obtenu}, "
                             f"attendu {(relances, compteur, actif)}")
        if (len(r.messages) != (mot is not None)) or (mot and mot not in "".join(r.messages)):
            problemes.append(f"{nom} : message attendu « {mot} », obtenu {r.messages}")
        if r.relances and r.bail_a_la_relance <= r.attendu:
            problemes.append(f"{nom} : bail non armé avant la relance, ou plus court que l'attente")
        if r.relances and monde[0] == "reprise" and r.confirmation < N1_CONFIRMATION_S:
            problemes.append(f"{nom} : incident non confirmé pendant 5 min")
    return problemes


def violations_journal(autom, axe):
    """R21-g : journal pur (logbook.log), sur transitions d'état, essai et démarrage."""
    if autom is None:
        return [f"automatisation journal {axe['journal']['id']} introuvable"]
    probs = []
    services, evenements = _services_et_evenements(autom)
    if services - SERVICES_JOURNAL_ADMIS or evenements:
        probs.append("le journal n'écrit que logbook.log : "
                     + ", ".join(sorted((services - SERVICES_JOURNAL_ADMIS) | evenements)))
    for node, _a in _noeuds(autom.get("action", [])):
        if _service(node) == "logbook.log" and "entity_id" in (node.get("data") or {}):
            probs.append("ligne de journal avec entity_id (§13.3)")
            break
    trig = [t for t in autom.get("trigger", []) or [] if isinstance(t, dict)]

    def suivi(entite, attribut=None):
        for t in trig:
            if t.get("platform") == "state" and t.get("entity_id") == entite:
                if attribut is None and "to" in t and t["to"] is None and "attribute" not in t:
                    return True
                if attribut is not None and t.get("attribute") == attribut:
                    return True
        return False
    for entite in (axe["etat_n2"], "binary_sensor.zigbee2mqtt_bridge_connection_state", axe["moyen_essai"]):
        if not suivi(entite):
            probs.append(f"transitions de {entite} non suivies (état seul, `to: ~`)")
    if not suivi(axe["etat_n2"], "essai"):
        probs.append("requalification simulée → réelle non suivie (attribut essai de l'état N2)")
    if not any(t.get("platform") == "homeassistant" and t.get("event") == "start" for t in trig):
        probs.append("état au démarrage non journalisé")
    if "perte_reelle" not in yaml.safe_dump(autom.get("action", []), allow_unicode=True):
        probs.append("ligne de requalification en perte réelle absente (R-Z2M-11.5)")
    return probs


# ──────────────────────────────────────────────────────────────
# Synthèse NAS Imprimerie — une entrée de chaîne manquante ne la rend pas muette
# (outils_externes/nas_imprimerie/synthese_sante.md §5.1 et §7.2)
#
# Les gabarits réels sont rendus sur une table de cas. L'ordre entre `unknown`
# et `critical` (§7.1 et §9) n'est volontairement testé par aucun cas.
# ──────────────────────────────────────────────────────────────

FILE_SYNTHESE_NAS = (ROOT / "12_template_sensors" / "imprimerie" / "nas"
                     / "nas_sante_synthese.yaml")
_NAS = "sensor.nas_imprimerie_"
_NAS_CONNECTIVITE = "binary_sensor.nas_imprimerie_connectivite"
_NAS_NOMINAL = {
    _NAS + "sonde_age": "30", _NAS + "transport_age": "10",
    _NAS + "republisher_age": "30", _NAS_CONNECTIVITE: "on",
    _NAS + "vpn": "CONNECTED", _NAS + "ups_status": "ONLINE",
    _NAS + "stockage_etat": "ok",
}
_NAS_AGES = [_NAS + "sonde_age", _NAS + "transport_age", _NAS + "republisher_age"]
# (libellé, entrées indisponibles, entrées modifiées, (state, axe_connectivite, raison))
# Résultat attendu None : synthèse indisponible. `_DEPUIS` : secondes écoulées
# depuis le dernier changement de la connectivité (1 h par défaut).
_DEPUIS = "depuis"
_NAS_PRIORITE = {"nominal": "0", "chaine_rompue": "1", "donnees_incompletes": "2"}
CAS_SYNTHESE_NAS = [
    ("nominal", [], {}, ("ok", "ok", "nominal")),
    ("âge critique", [], {_NAS + "transport_age": "301"},
     ("offline", "critical", "chaine_rompue")),
    ("fichier source absent, connectivité encore on", [_NAS + "transport_age"], {},
     ("unknown", "unknown", "donnees_incompletes")),
    ("fichier source absent, connectivité off", [_NAS + "transport_age"],
     {_NAS_CONNECTIVITE: "off", _NAS + "sonde_age": "180", _DEPUIS: 0},
     ("offline", "critical", "chaine_rompue")),
    ("fichier source figé, connectivité tout juste off", [],
     {_NAS_CONNECTIVITE: "off", _NAS + "sonde_age": "180", _DEPUIS: 0},
     ("offline", "critical", "chaine_rompue")),
    ("heartbeat muet", [_NAS + "transport_age", _NAS + "republisher_age"], {},
     ("unknown", "unknown", "donnees_incompletes")),
    ("aucune mesure lisible depuis 9 min 59 s",
     [k for k in _NAS_NOMINAL if k != _NAS_CONNECTIVITE],
     {_NAS_CONNECTIVITE: "off", _DEPUIS: 599}, ("unknown", "unknown", "donnees_incompletes")),
    ("aucune mesure lisible depuis 10 min",
     [k for k in _NAS_NOMINAL if k != _NAS_CONNECTIVITE],
     {_NAS_CONNECTIVITE: "off", _DEPUIS: 600}, ("offline", "critical", "chaine_rompue")),
    ("connectivité indéterminée", [_NAS_CONNECTIVITE], {},
     ("unknown", "unknown", "donnees_incompletes")),
    ("aucune entrée exploitable", list(_NAS_NOMINAL), {}, None),
]


class _EtatsNas:
    """`states(...)` et `states.binary_sensor.….last_changed`, comme dans Home Assistant."""

    def __init__(self, etats, change):
        self._etats = etats
        self.binary_sensor = {
            _NAS_CONNECTIVITE.split(".")[1]: {"last_changed": change}}

    def __call__(self, eid):
        return self._etats.get(eid, "unknown")


def violations_synthese_nas(entite):
    from datetime import datetime, timedelta, timezone
    env = _environnement_jinja()
    maintenant = datetime(2026, 1, 1, 12, tzinfo=timezone.utc)
    probs = []
    for libelle, absentes, modifs, attendu in CAS_SYNTHESE_NAS:
        etats = {**_NAS_NOMINAL, **modifs, **{e: "unavailable" for e in absentes}}
        lire = _EtatsNas(etats, maintenant - timedelta(seconds=etats.pop(_DEPUIS, 3600)))
        env.filters["states"] = lire
        env.globals.update(states=lire, is_number=_est_nombre, now=lambda: maintenant,
                           is_state=lambda e, v, _lire=lire: _lire(e) == v)

        def rendre(gabarit):
            return env.from_string(str(gabarit)).render().strip()

        attributs = entite.get("attributes") or {}
        try:
            obtenu = None
            if rendre(entite.get("availability", "True")) == "True":
                obtenu = (rendre(entite.get("state", "")),
                          rendre(attributs.get("axe_connectivite", "")),
                          rendre(attributs.get("raison", "")))
                priorite = rendre(attributs.get("priorite_active", ""))
                defauts = _natif(rendre(attributs.get("defauts_actifs", "")))
                # Les cinq calculs dupliqués du fichier doivent dire la même chose.
                if (priorite != _NAS_PRIORITE.get(obtenu[2])
                        or (defauts or ["nominal"])[0] != obtenu[2]):
                    probs.append(f"{libelle} : raison {obtenu[2]}, mais priorité {priorite} "
                                 f"et défauts {defauts}")
        except Exception as exc:  # gabarit illisible : non conforme, jamais ignoré
            obtenu = f"rendu impossible ({exc})"
        if obtenu != attendu:
            probs.append(f"{libelle} : {obtenu or 'indisponible'}, attendu "
                         f"{attendu or 'indisponible'}")
    return probs


def _est_nombre(valeur):
    try:
        return float(valeur) == float(valeur)
    except (TypeError, ValueError):
        return False


def synthese_nas_entree_manquante():
    entite, _ = _entite_par_id(load_yaml(FILE_SYNTHESE_NAS) or [], "sensor",
                               "sensor.nas_imprimerie_sante_synthese")
    if entite is None:
        return [f"{FILE_SYNTHESE_NAS.name} : entité introuvable"]
    return violations_synthese_nas(entite)


def main():
    mode = os.environ.get("RESILIENCE_CHECK_MODE", "report").strip().lower()
    strict_on_new = os.environ.get("STRICT_ON_NEW", "0").strip() == "1"

    if mode not in ("report", "strict"):
        print(f"❌ ERREUR INTERNE : RESILIENCE_CHECK_MODE invalide ('{mode}')")
        return 2

    registre = load_yaml(REGISTRE)
    if not isinstance(registre, dict) or "integrations" not in registre:
        print(f"❌ ERREUR INTERNE : registre illisible ou invalide ({REGISTRE})")
        return 2

    meta = registre.get("meta", {}) or {}
    garde = meta.get("garde_decision", "input_boolean.systeme_stable")
    inhibition_wan = meta.get("inhibition_wan", "binary_sensor.contexte_wan_indisponible")

    try:
        ctx = {
            "group_keys": group_keys(),
            "age_uids": template_unique_ids(FILE_AGE),
            "entree_uids": template_unique_ids(FILE_ETAT_ENTREES),
            "derivees": entites_derivees(),
            "integrations": registre.get("integrations", []) or [],
            "etat_uids": template_unique_ids(FILE_ETAT),
            "etats_templates": etats_templates_par_uid(FILE_ETAT),
            "etat_uids_full": {f"binary_sensor.{u}" for u in template_unique_ids(FILE_ETAT)},
            "gel_thresholds": gel_thresholds(),
            "timer_keys": mapping_keys(DIR_TIMERS),
            "compteur_keys": mapping_keys(DIR_COMPTEURS),
            "garde": garde,
            "inhibition_wan": inhibition_wan,
            "domaines_attendus": domaines_attendus_ancrage() or [],
        }
    except Exception as exc:
        print(f"❌ ERREUR INTERNE : lecture du dépôt impossible ({exc})")
        return 2

    print("Arsenal — Contrat Résilience intégrations (report-only)\n")
    print(f"Mode : {mode}   |   STRICT_ON_NEW : {int(strict_on_new)}\n")

    # ---------- R13 global : binaire WAN + garde script ----------
    print("[Contexte WAN]  global")
    WAN_CANON = "binary_sensor.contexte_wan_indisponible"
    inhibition_wan_decl = ctx["inhibition_wan"]
    binaire_existe = wan_binary_exists()
    meta_canon = (inhibition_wan_decl == WAN_CANON)
    if meta_canon and binaire_existe:
        record("Contexte WAN", "R13-a", PASS,
               f"meta.inhibition_wan canon ({WAN_CANON}) et binaire présent")
    elif not meta_canon:
        # meta pointe vers une autre entité : FAIL même si le fichier canon existe
        record("Contexte WAN", "R13-a", FAIL,
               f"meta.inhibition_wan doit valoir {WAN_CANON}, trouvé {inhibition_wan_decl}")
    else:
        record("Contexte WAN", "R13-a", FAIL,
               f"binaire {WAN_CANON} introuvable (unique_id: contexte_wan_indisponible)")
    wan_param, wan_en_dur = script_has_parameterized_wan_guard()
    if wan_en_dur:
        record("Contexte WAN", "R13-b", FAIL,
               "garde WAN codée en dur dans le script (risque d'inhiber les locales)")
    elif wan_param:
        record("Contexte WAN", "R13-b", PASS, "garde WAN paramétrée (wan_entity) présente")
    else:
        record("Contexte WAN", "R13-b", FAIL, "garde WAN absente du script canon")
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Contexte WAN":
            sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
            tag = "" if cat == PASS else f" {cat}"
            print(f"  {sym} {regle}{tag} {msg}")
    print()

    # ---------- R14 global : référence temporelle du capteur d'âge ----------
    print("[Référence temporelle]  global")
    has_lr, forbidden = age_temporal_reference()
    if forbidden:
        record("Référence temporelle", "R14", FAIL,
               "fraîcheur dérivée de last_updated/last_changed (faux gels) : "
               + ", ".join(forbidden))
    elif has_lr:
        record("Référence temporelle", "R14", PASS,
               "fraîcheur dérivée de last_reported (liveness) dans age_des_donnees.yaml")
    else:
        record("Référence temporelle", "R14", FAIL,
               "age_des_donnees.yaml ne dérive pas la fraîcheur de last_reported")
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Référence temporelle":
            sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
            tag = "" if cat == PASS else f" {cat}"
            print(f"  {sym} {regle}{tag} {msg}")
    print()

    # ---------- R14-arrosage : fraîcheur arrosage = last_reported ----------
    # Même doctrine que R14, étendue aux calculs de fraîcheur/liveness arrosage
    # (heartbeat pont + fraîcheur sol). Périmètre strictement limité à ces
    # fichiers : pas de bannissement global de last_updated.
    print("[Référence temporelle arrosage]  global")
    for path in FILES_ARROSAGE_FRAICHEUR:
        has_lr, forbidden = _temporal_reference_scan(path)
        if forbidden:
            record("Référence temporelle arrosage", "R14-arrosage", FAIL,
                   f"{path.name} : fraîcheur dérivée de last_updated/last_changed "
                   f"(faux stale) : " + ", ".join(forbidden))
        elif has_lr:
            record("Référence temporelle arrosage", "R14-arrosage", PASS,
                   f"{path.name} : fraîcheur dérivée de last_reported (liveness)")
        else:
            record("Référence temporelle arrosage", "R14-arrosage", FAIL,
                   f"{path.name} : ne dérive pas la fraîcheur de last_reported")
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Référence temporelle arrosage":
            sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
            tag = "" if cat == PASS else f" {cat}"
            print(f"  {sym} {regle}{tag} {msg}")
    print()

    # ---------- R6 : coexistence rain_delay gardée par la fraîcheur ----------
    # Aligne le runtime sur 03 §6 / 17 §1 : pont dégradé/périmé ⇒ Arsenal cesse
    # de neutraliser ⇒ rain_delay expire ⇒ secours Rain Bird reprend.
    print("[Coexistence rain_delay — garde fraîcheur]  global")
    gate_ok, gate_problems = coexistence_freshness_gate()
    if gate_ok:
        record("Coexistence fraîcheur", "R6-coexistence", PASS,
               f"{FILE_RAIN_DELAY.name} : neutralisation gardée par "
               f"pont_donnees_fraiches (03 §6)")
    else:
        record("Coexistence fraîcheur", "R6-coexistence", FAIL,
               f"{FILE_RAIN_DELAY.name} : " + " ; ".join(gate_problems))
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Coexistence fraîcheur":
            sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
            tag = "" if cat == PASS else f" {cat}"
            print(f"  {sym} {regle}{tag} {msg}")
    print()

    # ---------- C18 : santé pont sans RSSI (santé = disponibilité + fraîcheur) ----------
    # Aligne le runtime sur 03 §6.1/§6.2 : la SANTÉ ne dépend d'aucune valeur RSSI
    # (couche qualité/exploitabilité distinctes). Verrou anti-régression ciblé sur
    # le bloc `state` seul (RSSI en attributs diagnostiques préservés).
    print("[Santé pont Rain Bird — sans RSSI en état (C18)]  global")
    ps_ok, ps_problems = pont_sante_no_rssi_gate()
    if ps_ok:
        record("Santé pont C18", "C18-pont-sante", PASS,
               f"{FILE_PONT_SANTE.name} : state fondé sur disponibilité + fraîcheur, "
               f"aucun RSSI (03 §6.1/§6.2)")
    else:
        record("Santé pont C18", "C18-pont-sante", FAIL,
               f"{FILE_PONT_SANTE.name} : " + " ; ".join(ps_problems))
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Santé pont C18":
            sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
            tag = "" if cat == PASS else f" {cat}"
            print(f"  {sym} {regle}{tag} {msg}")
    print()

    # ---------- Synthèse NAS Imprimerie : entrée de chaîne manquante ----------
    print("[Synthèse NAS Imprimerie — entrée de chaîne manquante]  global")
    nas_problems = synthese_nas_entree_manquante()
    record("Synthèse NAS", "NAS-entree-manquante", FAIL if nas_problems else PASS,
           f"{FILE_SYNTHESE_NAS.name} : " + (
               " ; ".join(nas_problems) if nas_problems else
               f"{len(CAS_SYNTHESE_NAS)} cas conformes (synthese_sante §5.1, §7.2)"))
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Synthèse NAS":
            print(f"  {'✔' if cat == PASS else '✗'} {regle} {'' if cat == PASS else cat + ' '}{msg}")
    print()

    # ---------- R17 : réveil au déploiement de la couche observation ----------
    # Contrat §9.1 / R-OBS-1. Un capteur à déclencheurs ne rend RIEN tant
    # qu'aucun n'a tiré, et un rechargement des modèles ne déclenche ni
    # `homeassistant: start` ni un tick. Sur ces capteurs, dont les sources ne
    # bougent qu'en incident, la fenêtre aveugle dure jusqu'au prochain incident.
    print("[Réveil au déploiement — couche observation (R17)]  global")
    for path in FILES_OBSERVATION_RESILIENCE:
        if not path.exists():
            record("Réveil observation", "R17", FAIL,
                   f"{path.name} : fichier introuvable (périmètre R-OBS-1)")
            continue
        blocs, manquants = reveil_au_deploiement(path)
        if blocs == 0:
            record("Réveil observation", "R17", FAIL,
                   f"{path.name} : aucun bloc à déclencheurs — capteur non "
                   f"réévalué (R-AXE3-4)")
        elif manquants:
            record("Réveil observation", "R17", FAIL,
                   f"{path.name} : {len(manquants)}/{blocs} bloc(s) sans "
                   f"{EVENT_RELOAD} (bloc(s) n°{', '.join(map(str, manquants))}) "
                   f"— reste unknown après rechargement des modèles")
        else:
            record("Réveil observation", "R17", PASS,
                   f"{path.name} : {blocs} bloc(s), tous réveillés au "
                   f"rechargement des modèles")
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Réveil observation":
            sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
            tag = "" if cat == PASS else f" {cat}"
            print(f"  {sym} {regle}{tag} {msg}")
    print()

    # ---------- R19 : témoins de dérogation, registre <-> runtime ----------
    # R-COUVERTURE-4. Le registre motive, le runtime filtre. Si les deux
    # listes divergent, soit une dérogation motivée ne dérobe rien, soit une
    # entrée est écartée du contrôle sans qu'aucun motif ne soit écrit.
    print("[Témoins de dérogation — registre <-> runtime (R19)]  global")
    listes = temoins_derogation_runtime()
    reg_temoins, incomplets = temoins_derogation_registre(registre)
    if listes is None:
        record("Témoins dérogation", "R19", FAIL,
               f"{FILE_COUVERTURE.name} introuvable")
    elif not listes:
        record("Témoins dérogation", "R19", FAIL,
               f"{FILE_COUVERTURE.name} : aucune liste derogations_temoins trouvée")
    elif len(set(map(tuple, listes))) > 1:
        record("Témoins dérogation", "R19", FAIL,
               f"{FILE_COUVERTURE.name} : les {len(listes)} listes de témoins "
               f"divergent — le décompte et son explication porteraient sur des "
               f"périmètres différents")
    elif listes[0] != reg_temoins:
        manque_runtime = sorted(set(reg_temoins) - set(listes[0]))
        manque_registre = sorted(set(listes[0]) - set(reg_temoins))
        details = []
        if manque_runtime:
            details.append("motivé(s) au registre mais non câblé(s) : "
                           + ", ".join(manque_runtime))
        if manque_registre:
            details.append("câblé(s) sans motif au registre : "
                           + ", ".join(manque_registre))
        record("Témoins dérogation", "R19", FAIL, " ; ".join(details))
    elif incomplets:
        record("Témoins dérogation", "R19", FAIL,
               "dérogation incomplète (R-COUVERTURE-2) : " + " ; ".join(incomplets))
    else:
        record("Témoins dérogation", "R19", PASS,
               f"{len(reg_temoins)} témoin(s) alignés registre/runtime, "
               f"motif et critère de levée présents")
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Témoins dérogation":
            sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
            tag = "" if cat == PASS else f" {cat}"
            print(f"  {sym} {regle}{tag} {msg}")
    print()

    # ---------- R20 global : action canon (C55) ----------
    # a — aucun rechargement d'entrée par cible dans le runtime (déprécié,
    #     retiré en Home Assistant 2027.4) ; entry_id obligatoire.
    # b/c/g/h/i/j — structure du script canon (boucle entry_id, pas de mode
    #     single ni d'auto-appel, décision sur les seuls axes, journal
    #     enregistrable, garde d'appelant, reprise).
    # f — le canon n'est cité que par les automatisations des chaînes.
    # e — ancrage.yaml déclare le domaine attendu de chaque périmètre, à
    #     l'identique dans ses deux blocs et conformément au registre.
    print("[Action canon — rechargement par entry_id (R20)]  global")
    viol_a = []
    for f in fichiers_runtime_yaml():
        for prob in violations_rechargement(load_yaml(f)):
            viol_a.append(f"{f.relative_to(ROOT).as_posix()} : {prob}")
    if viol_a:
        record("Action canon", "R20-a", FAIL, " ; ".join(viol_a))
    else:
        record("Action canon", "R20-a", PASS,
               "aucun rechargement d'entrée par cible ; entry_id partout")

    chaines = [i for i in registre["integrations"]
               if (i.get("automation") or {}).get("statut") == "present"
               and i.get("mode") != "disponibilite_native"]
    viol_canon, max_runs = violations_canon(load_yaml(FILE_SCRIPT_CANON))
    if not isinstance(max_runs, int) or max_runs < len(chaines):
        viol_canon.append(f"max ({max_runs}) < nombre de chaînes appelantes ({len(chaines)})")
    if viol_canon:
        record("Action canon", "R20-canon", FAIL, " ; ".join(viol_canon))
    else:
        record("Action canon", "R20-canon", PASS,
               f"boucle entry_id, mode parallel (max {max_runs} >= {len(chaines)} chaînes), "
               f"garde d'appelant, décision sur les axes seuls, reprise, "
               f"tentative inhibée reportée sous bail")

    appels_chaines = []
    for i in chaines:
        autom = load_automation(ROOT / i["automation"]["fichier"])
        if autom is not None:
            appels_chaines.extend(recover_calls(autom))
    texte_canon = FILE_SCRIPT_CANON.read_text(encoding="utf-8", errors="ignore") \
        if FILE_SCRIPT_CANON.is_file() else ""
    viol_champs = violations_champs(load_yaml(FILE_SCRIPT_CANON), appels_chaines, texte_canon)
    if viol_champs:
        record("Action canon", "R20-champs", FAIL, " ; ".join(viol_champs))
    else:
        record("Action canon", "R20-champs", PASS,
               f"champs non transmis par tous les {len(appels_chaines)} appels "
               f"toujours lus sous | default(")

    viol_reset = violations_reset(load_yaml(FILE_SCRIPT_CANON), appels_chaines)
    if viol_reset:
        record("Action canon", "R20-reset", FAIL, " ; ".join(viol_reset))
    else:
        record("Action canon", "R20-reset", PASS,
               f"{sum(1 for a in appels_chaines if a.get('op') == 'reset')} appels op: reset rejoués : "
               f"compteur remis à zéro et timer arrêté, quel que soit l'état des gardes (R-RECOV-2)")

    autorises = {FILE_SCRIPT_CANON.relative_to(ROOT).as_posix()}
    autorises |= {i["automation"]["fichier"] for i in chaines}
    hors = references_canon_hors_chaines(autorises)
    if hors:
        record("Action canon", "R20-f", FAIL,
               "script canon cité hors des chaînes déclarées : " + ", ".join(hors))
    else:
        record("Action canon", "R20-f", PASS,
               f"script canon cité par les {len(chaines)} chaînes déclarées seulement")

    dicts = ctx["domaines_attendus"]
    attendu_reg = {(i.get("groupe_source") or {}).get("entity_id"): i.get("domaine_integration")
                   for i in registre["integrations"]
                   if (i.get("groupe_source") or {}).get("statut") == "present"}
    if len(dicts) != 2:
        record("Action canon", "R20-e", FAIL,
               f"{FILE_ANCRAGE.name} : 2 dictionnaires domaines_attendus attendus, {len(dicts)} trouvé(s)")
    elif dicts[0] != dicts[1]:
        record("Action canon", "R20-e", FAIL,
               f"{FILE_ANCRAGE.name} : les deux dictionnaires domaines_attendus divergent")
    elif dicts[0] != attendu_reg:
        ecarts = sorted(set(dicts[0].items()) ^ set(attendu_reg.items()))
        record("Action canon", "R20-e", FAIL,
               f"{FILE_ANCRAGE.name} : domaines attendus != registre : {ecarts}")
    else:
        record("Action canon", "R20-e", PASS,
               f"{len(attendu_reg)} périmètres, domaine attendu aligné registre/ancrage")
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Action canon":
            sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
            tag = "" if cat == PASS else f" {cat}"
            print(f"  {sym} {regle}{tag} {msg}")
    print()

    # ---------- R21 : axe N2 Zigbee2MQTT — couche observation (§7.1) ----------
    # Lot 3a de C60 : sonde, état N2, moyen d'essai. Le registre désigne les
    # objets ; les gabarits de production sont rejoués.
    print("[Axe N2 Zigbee2MQTT — observation (R21)]  global")
    zigbee = next((i for i in registre["integrations"] if i.get("nom") == "Zigbee2MQTT"), {})
    axe = zigbee.get("axe_communication_effective")
    if not isinstance(axe, dict):
        record("Axe N2", "R21-a", FAIL,
               "Zigbee2MQTT : bloc axe_communication_effective absent du registre (§7.1)")
    else:
        f_obs = ROOT / axe.get("fichier_observation", "")
        doc_obs = load_yaml(f_obs) if f_obs.is_file() else None
        if doc_obs is None:
            record("Axe N2", "R21-a", FAIL, f"{axe.get('fichier_observation')} introuvable")
        else:
            manquantes = [e for e in (axe["etat_n2"], axe["derniere_reponse"],
                                      axe["horodatage_reponse_correlee"])
                          if _entite_par_id(doc_obs, "sensor", e)[0] is None]
            if _entite_par_id(doc_obs, "binary_sensor", axe["moyen_essai"])[0] is None:
                manquantes.append(axe["moyen_essai"])
            if manquantes:
                record("Axe N2", "R21-a", FAIL,
                       "entité(s) du registre absente(s) du fichier d'observation : "
                       + ", ".join(manquantes))
            else:
                record("Axe N2", "R21-a", PASS,
                       f"{f_obs.name} : les 4 entités déclarées au registre sont présentes")
            ent, bloc = _entite_par_id(doc_obs, "sensor", axe["etat_n2"])
            probs = violations_etat_n2(ent, bloc)
            record("Axe N2", "R21-b", FAIL if probs else PASS,
                   " ; ".join(probs) if probs else
                   f"état N2 rejoué sur {len(SEQUENCE_N2)} pas : forçage au démarrage et au "
                   f"rechargement, échec isolé non concluant, perte au 2e échec, essai qualifié")
            probs = violations_recorder_n2(axe, entites_recorder())
            record("Axe N2", "R21-c", FAIL if probs else PASS,
                   " ; ".join(probs) if probs else
                   "état N2 enregistré, attributs admis seulement ; dernière réponse, "
                   "horodatage et essai non enregistrés")
            ent, bloc = _entite_par_id(doc_obs, "binary_sensor", axe["moyen_essai"])
            probs = violations_essai(ent, bloc, axe.get("duree_essai_min", 0))
            ib = input_boolean_essai_present()
            if ib:
                probs.append(f"moyen d'essai porté par un input_boolean ({ib}) — HINIT-002")
            probs_h = violations_variables_entite(doc_obs)
            record("Axe N2", "R21-h", FAIL if probs_h else PASS,
                   " ; ".join(probs_h) if probs_h else
                   "aucune variable d'entité ne lit trigger ni this")
            record("Axe N2", "R21-d", FAIL if probs else PASS,
                   " ; ".join(probs) if probs else
                   f"essai non persistant (off au démarrage et au rechargement), "
                   f"borné à {axe.get('duree_essai_min')} min, armé seulement par commande")
        f_scr = ROOT / axe.get("fichier_scripts_essai", "")
        probs = violations_scripts_essai(load_yaml(f_scr) if f_scr.is_file() else None, axe)
        record("Axe N2", "R21-e", FAIL if probs else PASS,
               " ; ".join(probs) if probs else
               "démarrage d'essai gardé : inactif, N2 verifiee, système stable (12 cas rejoués)")
        f_aut = ROOT / (axe.get("sonde") or {}).get("fichier", "")
        doc_aut = load_yaml(f_aut) if f_aut.is_file() else None
        probs = violations_sonde(_automatisation(doc_aut, (axe.get("sonde") or {}).get("id", "")), axe)
        record("Axe N2", "R21-f", FAIL if probs else PASS,
               " ; ".join(probs) if probs else
               f"sonde {axe['sonde']['id']} : observation seule, gardée, attente 10 s ; "
               f"essai borné et qualifié par l'écho (6 cas rejoués, panne réelle pendant l'essai comprise)")
        probs = violations_journal(_automatisation(doc_aut, (axe.get("journal") or {}).get("id", "")), axe)
        record("Axe N2", "R21-g", FAIL if probs else PASS,
               " ; ".join(probs) if probs else
               f"journal {axe['journal']['id']} : logbook.log seul, transitions N1/N2, essai, "
               f"requalification en perte réelle, démarrage")
    for (_i, regle, cat, msg) in RESULTS:
        if _i == "Axe N2":
            sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
            tag = "" if cat == PASS else f" {cat}"
            print(f"  {sym} {regle}{tag} {msg}")
    print()

    try:
        for integ in registre["integrations"]:
            print(f"[{integ['nom']}]  {integ.get('statut_attendu', '')}")
            before = len(RESULTS)
            evaluate(integ, ctx)
            for (_i, regle, cat, msg) in RESULTS[before:]:
                sym = {PASS: "✔", DETTE: "⚠", EXCEPTION: "✔", WARN: "⚠", FAIL: "✗"}[cat]
                tag = "" if cat == PASS or regle == "WARN" else f" {cat}"
                label = "WARN" if regle == "WARN" else regle
                print(f"  {sym} {label}{tag} {msg}")
            print()
    except Exception as exc:
        print(f"❌ ERREUR INTERNE durant l'évaluation : {exc}")
        return 2

    counts = {PASS: 0, DETTE: 0, EXCEPTION: 0, WARN: 0, FAIL: 0}
    for (_i, _r, cat, _m) in RESULTS:
        counts[cat] += 1

    print("──────────────────────────────")
    print("RÉCAPITULATIF")
    print(f"  PASS       : {counts[PASS]}")
    print(f"  DETTE      : {counts[DETTE]}   (tolérées report-only — voir registre)")
    print(f"  EXCEPTION  : {counts[EXCEPTION]}   (documentées)")
    print(f"  WARN       : {counts[WARN]}   (à confirmer runtime)")
    print(f"  FAIL       : {counts[FAIL]}   (écarts nouveaux / non documentés)")
    print("──────────────────────────────")

    has_fail = counts[FAIL] > 0
    has_dette = counts[DETTE] > 0

    if mode == "strict":
        if has_fail or has_dette:
            print("MODE strict → exit 1 (FAIL et/ou DETTE bloquants)")
            return 1
        print("MODE strict → exit 0")
        return 0

    if strict_on_new and has_fail:
        print("MODE report + STRICT_ON_NEW=1 → exit 1 (FAIL nouveau détecté)")
        return 1
    print("MODE report → exit 0 (dettes/exceptions/warn non bloquantes)")
    return 0


def selftest_n1():
    """R23 : l'automatisation de production passe, chaque régression est refusée."""
    import copy
    integ = next(i for i in load_yaml(REGISTRE)["integrations"] if i.get("nom") == "Zigbee2MQTT")
    prod = load_automation(ROOT / integ["automation"]["fichier"])
    assert violations_n1(prod, integ) == [], f"selftest R23: faux positif ({violations_n1(prod, integ)})"

    def refuse(nom, muter):
        m = copy.deepcopy(prod)
        muter(m)
        assert m != prod, f"selftest R23: mutation « {nom} » sans effet"
        assert violations_n1(m, integ), f"selftest R23: {nom} non détecté"

    def etape(m, service, rang=0):
        """Position, dans la séquence principale, du n-ième appel à `service`."""
        return [k for k, e in enumerate(m["action"]) if _service(e) == service][rang]

    def branche(m, texte):
        """Séquence de la branche qui contient `texte`."""
        return next(b["sequence"] for e in m["action"] for b in e.get("choose", [])
                    if texte in str(b["conditions"]))

    refuse("démarrage pont mort", lambda m: m["trigger"][0].update(
        value_template="{{ states('binary_sensor.zigbee2mqtt_bridge_connection_state') in ['off','unavailable'] }}"))
    refuse("confirmation raccourcie", lambda m: m["trigger"][0].update({"for": "00:01:00"}))
    refuse("reprise retirée", lambda m: m.update(
        trigger=[t for t in m["trigger"] if t.get("id") != "reprise"]))
    refuse("déclencheur désactivé", lambda m: m["trigger"][0].update(enabled=False))
    refuse("bail armé après la relance", lambda m: m["action"].insert(
        etape(m, "hassio.addon_restart"), m["action"].pop(etape(m, "timer.start"))))
    refuse("bail trop court", lambda m: m["action"][etape(m, "timer.start")]["data"].update(
        duration="00:02:00"))
    refuse("erreur du superviseur fatale", lambda m: m["action"][
        etape(m, "hassio.addon_restart")].pop("continue_on_error"))
    refuse("attente en cours écourtée", lambda m: branche(m, "'active'").clear())
    refuse("arrêt limité à sa branche", lambda m: branche(m, "'active'").__setitem__(
        0, {"if": [{"condition": "template", "value_template": "{{ false }}"}], "then": [{"stop": ""}]}))
    refuse("reprise non confirmée", lambda m: branche(m, "'reprise'}").pop(1))
    def clore_au_premier_retour(m):
        """Ancien comportement : le pont revu en ligne remet aussitôt le compteur à zéro."""
        next(b for e in m["action"] for b in e.get("choose", [])
             if "En ligne" in str(b["sequence"]))["sequence"] = [
            {"service": "timer.cancel", "target": {"entity_id": integ["timer_backoff"]["entity_id"]}},
            {"service": "input_number.set_value", "data": {"value": 0},
             "target": {"entity_id": integ["compteur_tentatives"]["entity_id"]}}]
    refuse("retour bref valant clôture", clore_au_premier_retour)
    refuse("retour tenu raccourci", lambda m: next(
        t for t in m["trigger"] if t.get("id") == "retour_ok").update({"for": "00:00:10"}))
    refuse("faux déblocage annoncé", lambda m: m["action"][0]["variables"].update(
        bloquee="{{ plafond }}"))
    refuse("5e échec muet", lambda m: branche(m, "tentative + 1").pop())
    refuse("retour muet", lambda m: branche(m, "retour_ok").pop(-2))
    refuse("retour annoncé sans épisode", lambda m: branche(m, "retour_ok").pop(2))


def selftest():
    """
    Auto-test du verrou C18 (pont_sante sans RSSI en état) — mutation-style :
    prouve que la garde ACCEPTE un état conforme et REJETTE les régressions.
    """
    # État conforme (post-C18) : disponibilité + fraîcheur, aucun RSSI.
    good = (
        "{% set indispo = ['unknown', 'unavailable', 'none', 'None', ''] %}"
        "{% set dispo = states('binary_sensor.rain_bird_pont_donnees_disponibles') %}"
        "{% set frais = states('binary_sensor.rain_bird_pont_donnees_fraiches') %}"
        "{% if dispo in indispo %} inconnu"
        "{% elif dispo != 'on' %} indisponible"
        "{% elif frais != 'on' %} degrade"
        "{% else %} ok {% endif %}"
    )
    assert _pont_sante_state_violations(good) == [], \
        f"selftest: faux positif sur état conforme ({_pont_sante_state_violations(good)})"

    # Régression 1 : réintroduction d'une lecture RSSI en état.
    bad_rssi = good + "{% set w = states('sensor.rain_bird_bat_bt_2_e9a3_bridge_wifi_rssi') %}"
    assert any("rssi" in p.lower() for p in _pont_sante_state_violations(bad_rssi)), \
        "selftest: RSSI en état non détecté"

    # Régression 2 : réintroduction du seuil qualité -75 en état.
    bad_seuil = good + "{% if w <= -75 %} degrade {% endif %}"
    assert any("-75" in p for p in _pont_sante_state_violations(bad_seuil)), \
        "selftest: seuil -75 non détecté"

    # Régression 3 : perte de la dépendance disponibilité.
    no_dispo = (
        "{% set frais = states('binary_sensor.rain_bird_pont_donnees_fraiches') %}"
        "{% if frais != 'on' %} degrade {% else %} ok {% endif %}"
    )
    assert any("disponibilité" in p for p in _pont_sante_state_violations(no_dispo)), \
        "selftest: dépendance disponibilité manquante non détectée"

    # Synthèse NAS Imprimerie : mutations du fichier réel.
    nas, _ = _entite_par_id(load_yaml(FILE_SYNTHESE_NAS), "sensor",
                            "sensor.nas_imprimerie_sante_synthese")
    assert violations_synthese_nas(nas) == [], \
        f"selftest NAS: faux positif ({violations_synthese_nas(nas)})"
    for cible, ancien, nouveau in (
            ("availability", "count > 0", "count == 7"),
            ("state", "elif chaine_unknown or vpn_unknown", "elif vpn_unknown"),
            ("state", "if chaine_critical", "if chaine_critical and not chaine_unknown"),
            ("axe_connectivite", "or connectivite_rompue", ""),
            # Attente retirée, raccourcie, ou étendue à une mesure lisible.
            ("state", ">= 600", ">= 0"),
            ("raison", ">= 600", ">= 300"),
            ("priorite_active", ">= 600", ">= 0"),
            ("defauts_actifs", ">= 600", ">= 0"),
            ("state", "sonde_age >= 0\n", "false\n"),
            ("raison", "elif sonde_age < 0 or transport_age < 0", "elif sonde_age < 0")):
        mute = {**nas, "attributes": dict(nas["attributes"])}
        porteur = mute if cible in mute else mute["attributes"]
        assert ancien in porteur[cible], f"selftest NAS: motif de mutation absent ({ancien})"
        porteur[cible] = porteur[cible].replace(ancien, nouveau)
        assert violations_synthese_nas(mute), \
            f"selftest NAS: mutation non détectée ({cible} : {ancien})"

    # Régression 4 : perte de la dépendance fraîcheur.
    no_frais = (
        "{% set dispo = states('binary_sensor.rain_bird_pont_donnees_disponibles') %}"
        "{% if dispo != 'on' %} indisponible {% else %} ok {% endif %}"
    )
    assert any("fraîcheur" in p for p in _pont_sante_state_violations(no_frais)), \
        "selftest: dépendance fraîcheur manquante non détectée"

    # ── R20 (C55) — mutation-style sur les contrôles de l'action canon ──
    ok_reload = {"service": RELOAD_SVC, "data": {"entry_id": "{{ repeat.item }}"}}
    assert violations_rechargement([ok_reload]) == [], "selftest R20-a: faux positif"
    assert violations_rechargement([{"service": RELOAD_SVC, "target": {"entity_id": "group.x"}}]), \
        "selftest R20-a: rechargement par cible non détecté"
    assert violations_rechargement([{"action": RELOAD_SVC, "data": {"entity_id": "sensor.x"}}]), \
        "selftest R20-a: cible dans data non détectée"

    bail = {"service": "timer.start", "target": {"entity_id": "{{ backoff_timer }}"},
            "data": {"duration": "00:10:00"}}
    report = {"if": [{"condition": "template",
                      "value_template": "{{ not is_state(backoff_timer, 'active') }}"}],
              "then": [bail]}

    def canon(**mut):
        boucle = {"repeat": {"for_each": "{{ a_recharger }}", "sequence": [
            dict({"service": RELOAD_SVC, "continue_on_error": True,
                  "data": {"entry_id": "{{ repeat.item }}"}}, **mut.get("appel", {}))]}}
        seq = [
            {"if": [{"condition": "template",
                     "value_template": "{{ states[appelant].context.id != context.id }}"}],
             "then": [{"stop": "refus"}]},
            {"if": [{"condition": "template", "value_template": "{{ op == 'reprise' }}"}],
             "then": [{"stop": "x"}]},
            {"if": [{"condition": "template", "value_template": "{{ plafond }}"}],
             "then": [{"stop": "bloquée"}]},
            {"condition": "template", "value_template": "{{ gel or unavail or fail }}"},
            {"choose": [
                {"conditions": [{"condition": "template", "value_template": c}],
                 "sequence": mut.get("report", [report]) + [{"stop": "reporté"}]}
                for c in ("{{ is_state('binary_sensor.panne_secteur_en_cours', 'on') }}",
                          "{{ is_state(wan_entity | default(''), 'on') }}")]},
            boucle,
            {"wait_template": mut.get("wait", "{{ is_state('binary_sensor.u', 'off') }}")},
            {"variables": {"verdict_axes": "{{ is_state('binary_sensor.u', 'off') }}"}},
            {"service": "logbook.log", "data": dict({"name": "n", "message": "m"},
                                                     **mut.get("journal", {}))},
        ] + mut.get("extra", [])
        if mut.get("sans_garde"):
            seq = seq[1:]
        return {"resilience_integration_recover": {"mode": mut.get("mode", "parallel"),
                                                   "max": 10, "sequence": seq}}

    probs, _m = violations_canon(canon())
    assert probs == [], f"selftest R20-canon: faux positif ({probs})"
    mutations = {
        "mode single": canon(mode="single"),
        "auto-appel": canon(extra=[{"service": CANON_SVC, "data": {"op": "block"}}]),
        "continue_on_error": canon(appel={"continue_on_error": False}),
        "décision lisant l'observation": canon(wait="{{ etats_apres | count > 0 }}"),
        "journal avec entity_id": canon(journal={"entity_id": "sensor.x"}),
        "garde d'appelant absente": canon(sans_garde=True),
        "inhibition sans report (C56)": canon(report=[]),
        "report prolongeant un timer actif": canon(report=[bail]),
        "report comptant une tentative": canon(report=[report, {
            "service": "input_number.increment",
            "target": {"entity_id": "{{ attempts_entity }}"}}]),
    }
    # Place des gardes : jamais avant le plafond ni la confirmation d'incident,
    # jamais après un effet, jamais absentes.
    reference = canon()["resilience_integration_recover"]["sequence"]
    gardes = next(i for i, e in enumerate(reference) if "choose" in e)
    for nom, position in (("gardes en tête de script (C56)", 1),
                          ("gardes avant la confirmation d'incident", gardes - 1),
                          ("gardes après le rechargement", gardes + 1),
                          ("gardes supprimées", None)):
        doc = canon()
        etapes = doc["resilience_integration_recover"]["sequence"]
        bloc_gardes = etapes.pop(gardes)
        if position is not None:
            etapes.insert(position, bloc_gardes)
        mutations[nom] = doc
    for nom, doc in mutations.items():
        assert violations_canon(doc)[0], f"selftest R20-canon: mutation « {nom} » non détectée"
    hors_boucle = canon()
    hors_boucle["resilience_integration_recover"]["sequence"].append(
        {"service": RELOAD_SVC, "continue_on_error": True, "data": {"entry_id": "x"}})
    assert any("hors boucle" in p for p in violations_canon(hors_boucle)[0]), \
        "selftest R20-canon: rechargement hors boucle non détecté"

    # ── R20-champs — champ non transmis lu sans `| default(` ──
    def script_x(gabarit):
        return {"resilience_integration_recover": {
            "fields": {"op": {}, "x": {}},
            "sequence": [{"variables": {"v": gabarit}}]}}
    appels_x = [{"op": "attempt", "x": 1}, {"op": "reset"}]
    assert violations_champs(script_x("{{ x | float(1) }}"), appels_x), \
        "selftest R20-champs: champ non transmis lu par float non détecté"
    assert violations_champs(script_x("{{ (x | default(1)) | float(1) }}"), appels_x) == [], \
        "selftest R20-champs: faux positif sur lecture sous default"
    assert violations_champs(script_x("{{ op == 'x' }} x={{ 'x' }}"), appels_x) == [], \
        "selftest R20-champs: faux positif hors expression ou dans un littéral"
    assert violations_champs(script_x("{{ x | float(1) }}"), [{"op": "a", "x": 1}]) == [], \
        "selftest R20-champs: faux positif sur champ transmis par tous les appels"

    # ── R20-reset — une garde de tentative ne doit jamais arrêter un reset ──
    def script_reset(garde, compteur="{{ attempts_entity }}"):
        return {"resilience_integration_recover": {"sequence": [
            {"variables": {"fraicheur": "{{ (axe_fraicheur | default(true)) | bool }}"}},
            {"choose": [{"conditions": [{"condition": "template", "value_template": garde}],
                         "sequence": [{"stop": "garde"}]}]},
            {"choose": [{"conditions": "{{ op == 'reset' }}", "sequence": [
                {"service": "timer.cancel", "target": {"entity_id": "{{ backoff_timer }}"}},
                {"service": "input_number.set_value", "target": {"entity_id": compteur},
                 "data": {"value": 0}},
                {"stop": "reset"}]}]}]}}
    appel_reset = [{"op": "reset", "axe_fraicheur": False, "notify_title_prefix": "X",
                    "attempts_entity": "input_number.x", "backoff_timer": "timer.x"}]
    assert violations_reset(script_reset("{{ op in ['attempt', 'reprise'] and not fraicheur }}"),
                            appel_reset) == [], "selftest R20-reset: faux positif"
    for nom, doc in {
        "garde d'axes arrêtant le reset": script_reset("{{ not fraicheur }}"),
        "garde secteur arrêtant le reset": script_reset("{{ is_state('binary_sensor.p', 'on') }}"),
        "autre compteur remis à zéro": script_reset("{{ false }}", compteur="input_number.autre"),
    }.items():
        assert violations_reset(doc, appel_reset), f"selftest R20-reset: « {nom} » non détecté"

    # ── R22-retour — un binaire temporisé ne prouve pas la présence à l'instant ──
    def retour_x(lecture, delai="00:02:00"):
        return [{"binary_sensor": [{"unique_id": "ok_x", "delay_on": delai, "state":
                 "{{ is_state('binary_sensor.rec_x', 'on')" + lecture
                 + " and is_state('binary_sensor.indispo_x', 'off') }}"}]}]
    presents = " and expand('group.x') | rejectattr('state', 'in', {}) | list | count {}"
    cible_x = ("binary_sensor.ok_x", "binary_sensor.rec_x", "group.x", ["sensor.a", "sensor.b"])
    absents = "['unknown', 'unavailable']"
    assert violations_retour(retour_x(presents.format(absents, "> 0")), *cible_x) == [], \
        "selftest R22-retour: faux positif"
    for nom, doc in {
        "binaire temporisé seul": retour_x(""),
        "état `unknown` compté présent": retour_x(presents.format("['unavailable']", "> 0")),
        "tous les membres exigés": retour_x(presents.format(absents, "== 2")),
        "autre groupe lu": retour_x(presents.format(absents, "> 0").replace("group.x", "group.y")),
        "temporisation absente": retour_x(presents.format(absents, "> 0"), delai=None),
    }.items():
        assert violations_retour(doc, *cible_x), f"selftest R22-retour: « {nom} » non détecté"

    # ── R21 — axe N2 : mutations sur les gabarits de production ──
    import copy
    registre = load_yaml(REGISTRE)
    axe = next(i for i in registre["integrations"]
               if i.get("nom") == "Zigbee2MQTT")["axe_communication_effective"]
    doc_obs = load_yaml(ROOT / axe["fichier_observation"])
    ent, bloc = _entite_par_id(doc_obs, "sensor", axe["etat_n2"])
    assert violations_etat_n2(ent, bloc) == [],         f"selftest R21-b: faux positif ({violations_etat_n2(ent, bloc)})"

    def muter_etat(ancien, nouveau):
        e = copy.deepcopy(ent)
        assert ancien in e["state"], f"selftest R21-b: motif de mutation absent ({ancien})"
        e["state"] = e["state"].replace(ancien, nouveau)
        return e
    assert violations_etat_n2(muter_etat("else prec", "else 'indeterminee'"), bloc),         "selftest R21-b: échec isolé rendu concluant non détecté"
    assert violations_etat_n2(muter_etat(">= 2", ">= 3"), bloc),         "selftest R21-b: seuil de perte modifié non détecté"
    sans_demarrage = copy.deepcopy(bloc)
    sans_demarrage["trigger"] = [t for t in sans_demarrage["trigger"]
                                 if t.get("platform") != "homeassistant"]
    assert violations_etat_n2(ent, sans_demarrage),         "selftest R21-b: forçage au démarrage retiré non détecté"
    volatil = copy.deepcopy(ent)
    volatil["attributes"]["derniere_sonde"] = "{{ now().isoformat() }}"
    assert violations_etat_n2(volatil, bloc),         "selftest R21-b: attribut volatil dans l'entité enregistrée non détecté"
    assert violations_variables_entite(doc_obs) == [], "selftest R21-h: faux positif"
    regression = copy.deepcopy(doc_obs)
    for e, _b in _entites_template(regression, "sensor"):
        if e.get("default_entity_id") == axe["etat_n2"]:
            e["variables"] = {"resultat": "{{ trigger.event.data.get('resultat') }}"}
    assert violations_variables_entite(regression),         "selftest R21-h: variable d'entité lisant trigger non détectée"
    enreg = {axe["etat_n2"]}
    assert violations_recorder_n2(axe, enreg) == [], "selftest R21-c: faux positif"
    assert violations_recorder_n2(axe, set()), "selftest R21-c: état N2 non enregistré non détecté"
    assert violations_recorder_n2(axe, enreg | {axe["horodatage_reponse_correlee"]}),         "selftest R21-c: horodatage volatil enregistré non détecté"

    ess, bloc_e = _entite_par_id(doc_obs, "binary_sensor", axe["moyen_essai"])
    duree = axe["duree_essai_min"]
    assert violations_essai(ess, bloc_e, duree) == [],         f"selftest R21-d: faux positif ({violations_essai(ess, bloc_e, duree)})"
    long = copy.deepcopy(ess)
    long["auto_off"] = "00:30:00"
    assert violations_essai(long, bloc_e, duree), "selftest R21-d: expiration allongée non détectée"
    persistant = copy.deepcopy(ess)
    persistant["state"] = "{{ trigger.id == 'commande' or this.state == 'on' }}"
    assert violations_essai(persistant, bloc_e, duree),         "selftest R21-d: essai survivant au démarrage non détecté"

    doc_scr = load_yaml(ROOT / axe["fichier_scripts_essai"])
    assert violations_scripts_essai(doc_scr, axe) == [],         f"selftest R21-e: faux positif ({violations_scripts_essai(doc_scr, axe)})"
    faible = copy.deepcopy(doc_scr)
    nom = axe["scripts_essai"][0].split(".", 1)[1]
    for st in faible[nom]["sequence"]:
        if isinstance(st, dict) and "if" in st:
            st["if"][0]["value_template"] = "{{ not essai_actif and stable }}"
    assert violations_scripts_essai(faible, axe),         "selftest R21-e: garde N2 retirée non détectée"

    doc_aut = load_yaml(ROOT / axe["sonde"]["fichier"])
    sonde = _automatisation(doc_aut, axe["sonde"]["id"])
    journal = _automatisation(doc_aut, axe["journal"]["id"])
    assert violations_sonde(sonde, axe) == [],         f"selftest R21-f: faux positif ({violations_sonde(sonde, axe)})"
    assert violations_journal(journal, axe) == [],         f"selftest R21-g: faux positif ({violations_journal(journal, axe)})"

    def muter_sonde(nom_var, gabarit):
        m = copy.deepcopy(sonde)
        for st in m["action"]:
            if isinstance(st, dict) and nom_var in (st.get("variables") or {}):
                st["variables"][nom_var] = gabarit
        return m
    remediation = copy.deepcopy(sonde)
    remediation["action"].append({"service": "hassio.addon_restart", "data": {"addon": "x"}})
    assert violations_sonde(remediation, axe), "selftest R21-f: remédiation dans la sonde non détectée"
    assert violations_sonde(muter_sonde("essai", "{{ essai_arme }}"), axe),         "selftest R21-f: échéance d'essai ignorée non détectée"
    assert violations_sonde(muter_sonde("simule", "{{ essai }}"), axe),         "selftest R21-f: panne réelle pendant l'essai qualifiée de simulée non détectée"
    sans_requalif = copy.deepcopy(journal)
    sans_requalif["trigger"] = [t for t in sans_requalif["trigger"] if t.get("attribute") != "essai"]
    assert violations_journal(sans_requalif, axe),         "selftest R21-g: suivi de la requalification retiré non détecté"

    # ── R22-presence — ni un binaire temporisé ni un âge bas ne prouvent la présence ──
    def presence_x(lecture, delai="00:02:00"):
        return [{"binary_sensor": [{"unique_id": "ok_x", "delay_on": delai, "state":
                 "{{ is_state('binary_sensor.rec_x', 'on')" + lecture
                 + " and (states('sensor.age_x') | int(999)) < 10"
                 + " and is_state('binary_sensor.indispo_x', 'off') }}"}]}]
    lus = " and expand('group.x') | rejectattr('state', 'in', {}) | list | count {}"
    absents = "['unknown', 'unavailable']"
    cible = ("binary_sensor.ok_x", "binary_sensor.rec_x", "sensor.age_x", "group.x", ["sensor.a", "sensor.b"])
    assert violations_presence(presence_x(lus.format(absents, "> 0")), *cible) == [], \
        "selftest R22-presence: faux positif"
    for cas, doc_x in {
        "membres non lus": presence_x(""),
        "`unknown` compté présent": presence_x(lus.format("['unavailable']", "> 0")),
        "`unavailable` compté présent": presence_x(lus.format("['unknown']", "> 0")),
        "tous les membres exigés": presence_x(lus.format(absents, "== 2")),
        "autre groupe lu": presence_x(lus.format(absents, "> 0").replace("group.x", "group.y")),
        "temporisation absente": presence_x(lus.format(absents, "> 0"), delai=None),
    }.items():
        assert violations_presence(doc_x, *cible), f"selftest R22-presence: « {cas} » non détecté"

    print("selftest OK")


if __name__ == "__main__":
    try:
        if "--selftest" in sys.argv:
            selftest_n1()
            selftest()
            sys.exit(0)
        sys.exit(main())
    except SystemExit:
        raise
    except AssertionError as exc:
        print(f"❌ SELFTEST ÉCHOUÉ : {exc}")
        sys.exit(1)
    except Exception as exc:  # filet de sécurité -> code 2
        print(f"❌ ERREUR INTERNE non rattrapée : {exc}")
        sys.exit(2)
