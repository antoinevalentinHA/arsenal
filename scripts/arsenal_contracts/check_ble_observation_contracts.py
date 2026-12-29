#!/usr/bin/env python3
"""
Arsenal — Validation contractuelle : Observation BLE (pilote C58 L10)
Contrat (source normative) : 00_documentation_arsenal/contrats/ble_observation.md
Script  : scripts/arsenal_contracts/check_ble_observation_contracts.py

T1 — O-1 : aucune entité ble_parent_* / ble_ibeacon_* lue hors du périmètre ; périmètre
           dérivé des !include de configuration.yaml (+ YAML racine, Lovelace, button-card),
           tout dossier dérivé doit exister ; aucune automatisation embarquée (on_*,
           homeassistant.*) sous un capteur ble_presence / ble_rssi des passerelles
T2 — O-2 : ESPHome lit l'identifiant de balise par !secret seulement
T3 — O-3 : symétrie parent_1 / parent_2 sur les quatre passerelles
T4 — O-8 : timeout 30s des ble_presence, échantillonnage 10s des ble_rssi
T5 — O-5 : bloc microscope recorder L10 : entités listées dans le bloc, RSSI jamais
           historisé, six champs obligatoires, documents d'autorité existants
T6 — O-7 : chaque projection déclare une disponibilité
T7 — O-6 : aucune projection ne porte device_class presence/occupancy/motion
T8 — O-4 : presence.md ne mentionne aucune entité d'observation BLE
"""
import re
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]

PROXIES = {
    "1": ("jardin", REPO_ROOT / "esphome/esp32-ble-proxy-1.yaml"),
    "3": ("cave", REPO_ROOT / "esphome/esp32-ble-proxy-3.yaml"),
    "4": ("sdb_enfants", REPO_ROOT / "esphome/esp32-ble-proxy-4.yaml"),
    "5": ("petite_maison", REPO_ROOT / "esphome/esp32-ble-proxy-5.yaml"),
}
F_TEMPLATES = REPO_ROOT / "12_template_sensors/system/telephones/observation_ble.yaml"
F_RECORDER = REPO_ROOT / "recorder.yaml"
F_CONFIG = REPO_ROOT / "configuration.yaml"
F_CONTRAT = REPO_ROOT / "00_documentation_arsenal/contrats/ble_observation.md"
F_PRESENCE = REPO_ROOT / "00_documentation_arsenal/contrats/presence.md"
DOCS_ROOT = REPO_ROOT / "00_documentation_arsenal"

# Périmètre autorisé à référencer les entités du contrat (O-1)
PERIMETRE = {F_TEMPLATES, F_RECORDER}
# Dossiers chargés hors !include de configuration.yaml (ressources Lovelace)
DIRS_EXTRA = ["18_lovelace", "19_button_card_templates"]
ENTITES_RE = re.compile(r"\b(?:binary_sensor|sensor|device_tracker)\.ble_(?:parent_|ibeacon_)[a-z0-9_]+")
# Automatisation embarquée sous un capteur ESPHome : interdite sur les capteurs du contrat
EMBARQUE_RE = re.compile(r"^\s*(?:on_press|on_release|on_state|on_value|on_click|on_multi_click|on_raw_value|homeassistant\.(?:service|action|event)|automation)\s*:", re.M)
CHAMPS_MICROSCOPE = ("Ajouté", "Autorité", "Preuve", "Échéance", "Sortie", "Dépassement")

ERRORS: list[str] = []


def read(p: Path) -> str:
    return p.read_text(encoding="utf-8", errors="ignore") if p.is_file() else ""


def rel(p: Path) -> str:
    return str(p.relative_to(REPO_ROOT)).replace("\\", "/")


def check(cond: bool, msg: str) -> None:
    if not cond:
        ERRORS.append(msg)


def ok(msg: str) -> None:
    print(f"✔ {msg}")


def perimetre_charge() -> tuple[list[Path], list[Path], list[str]]:
    """Dossiers et fichiers YAML réellement chargés par Home Assistant, d'après configuration.yaml."""
    s = read(F_CONFIG)
    dirs, files, manquants = [], [F_CONFIG], []
    for m in re.finditer(r"!include(_dir_\w+)?\s+([\w./-]+)", s):
        cible = REPO_ROOT / m.group(2).rstrip("/")
        if m.group(1):
            (dirs if cible.is_dir() else manquants).append(cible if cible.is_dir() else m.group(2))
        else:
            (files if cible.is_file() else manquants).append(cible if cible.is_file() else m.group(2))
    for d in DIRS_EXTRA:
        cible = REPO_ROOT / d
        (dirs if cible.is_dir() else manquants).append(cible if cible.is_dir() else d)
    return dirs, files, manquants


def blocs_capteurs_ble(s: str) -> list[str]:
    """Texte de chaque bloc `- platform: ble_presence|ble_rssi` jusqu'au bloc ou à la clé suivante."""
    blocs = []
    for m in re.finditer(r"^(\s*)-\s*platform:\s*ble_(?:presence|rssi)\s*$", s, re.M):
        indent = len(m.group(1))
        fin = re.compile(rf"^(?:\s{{0,{indent}}}-\s*platform:|\S)", re.M)
        n = fin.search(s, m.end())
        blocs.append(s[m.start(): n.start() if n else len(s)])
    return blocs


# T1 — O-1 : strictement observationnel
def test_t1_aucun_consommateur() -> None:
    dirs, files, manquants = perimetre_charge()
    check(not manquants, f"T1 — cible(s) de configuration.yaml ou dossier(s) attendu(s) introuvable(s) : {', '.join(manquants)}")
    hors = []
    candidats = list(files)
    for d in dirs:
        candidats += list(d.rglob("*.yaml")) + list(d.rglob("*.yml"))
    for f in candidats:
        if f in PERIMETRE:
            continue
        if ENTITES_RE.search(read(f)):
            hors.append(rel(f))
    check(not hors, f"T1 — entités d'observation BLE lues hors périmètre (O-1) : {', '.join(sorted(set(hors)))}")
    embarque = []
    for _, (_, f) in PROXIES.items():
        for b in blocs_capteurs_ble(read(f)):
            if EMBARQUE_RE.search(b):
                embarque.append(rel(f))
    check(not embarque, f"T1 — automatisation embarquée sous un capteur BLE de passerelle (O-1) : {', '.join(sorted(set(embarque)))}")
    if not manquants and not hors and not embarque:
        ok(f"T1 — aucune entité ble_parent_* / ble_ibeacon_* lue hors du périmètre ({len(dirs)} dossiers, {len(files)} fichiers racine), aucune automatisation embarquée (O-1)")


# T2 — O-2 : !secret seulement
def test_t2_identifiants_hors_depot() -> None:
    bad = []
    uuid_litteral = re.compile(r"[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}")
    for _, (_, f) in PROXIES.items():
        s = read(f)
        for m in re.finditer(r"ibeacon_uuid:\s*(.+)", s):
            if not re.match(r"!secret\s+ble_ibeacon_uuid_parent_[12]\s*$", m.group(1).strip()):
                bad.append(f"{rel(f)} : {m.group(1).strip()[:40]}")
        if uuid_litteral.search(s):
            bad.append(f"{rel(f)} : UUID littéral")
    for f in (F_TEMPLATES, F_RECORDER):
        if uuid_litteral.search(read(f)):
            bad.append(f"{rel(f)} : UUID littéral")
    check(not bad, f"T2 — identifiant de balise exposé ou non lu par !secret (O-2) : {'; '.join(bad)}")
    if not bad:
        ok("T2 — identifiants de balise lus par !secret, aucun UUID littéral (O-2)")


# T3 — O-3 : symétrie
def test_t3_symetrie() -> None:
    miss = []
    for _, (lieu, f) in PROXIES.items():
        s = read(f)
        if not s:
            miss.append(f"{rel(f)} absent")
            continue
        for n in ("1", "2"):
            pres = re.search(rf"platform:\s*ble_presence\s*\n\s*ibeacon_uuid:\s*!secret ble_ibeacon_uuid_parent_{n}\s*\n\s*name:\s*\"BLE Parent {n} ", s)
            rssi = re.search(rf"platform:\s*ble_rssi\s*\n\s*ibeacon_uuid:\s*!secret ble_ibeacon_uuid_parent_{n}\s*\n\s*name:\s*\"BLE Parent {n} RSSI ", s)
            if not pres:
                miss.append(f"{rel(f)} : ble_presence parent_{n}")
            if not rssi:
                miss.append(f"{rel(f)} : ble_rssi parent_{n}")
    t = read(F_TEMPLATES)
    for n in ("1", "2"):
        for ent in (f"binary_sensor.ble_parent_{n}_vu", f"sensor.ble_parent_{n}_proxies", f"binary_sensor.ble_ibeacon_parent_{n}"):
            if f"default_entity_id: {ent}" not in t:
                miss.append(f"{rel(F_TEMPLATES)} : {ent}")
    check(not miss, f"T3 — symétrie parent_1 / parent_2 rompue (O-3) : {'; '.join(miss)}")
    if not miss:
        ok("T3 — capteurs et projections symétriques parent_1 / parent_2 sur les quatre passerelles (O-3)")


# T4 — O-8 : temporisations
def test_t4_temporisations() -> None:
    bad = []
    for _, (lieu, f) in PROXIES.items():
        s = read(f)
        n_pres = len(re.findall(r"platform:\s*ble_presence", s))
        n_to = len(re.findall(r"platform:\s*ble_presence[\s\S]*?timeout:\s*30s", s))
        if n_pres != 2 or n_to != 2:
            bad.append(f"{rel(f)} : ble_presence={n_pres}, timeout 30s={n_to}")
        n_rssi = len(re.findall(r"platform:\s*ble_rssi", s))
        n_thr = len(re.findall(r"throttle:\s*10s", s))
        if n_rssi != 2 or n_thr != 2:
            bad.append(f"{rel(f)} : ble_rssi={n_rssi}, throttle 10s={n_thr}")
    check(not bad, f"T4 — temporisations contractuelles absentes (O-8) : {'; '.join(bad)}")
    if not bad:
        ok("T4 — ble_presence timeout 30s et ble_rssi throttle 10s sur chaque passerelle (O-8)")


def bloc_microscope_l10(s: str) -> str:
    """Bloc microscope L10 : du marqueur ⏳ qui précède « lot L10 » jusqu'au bloc ou à la section suivante."""
    i = s.find("lot L10")
    if i < 0:
        return ""
    debut = s.rfind("# ⏳", 0, i)
    if debut < 0:
        return ""
    m = re.compile(r"^\s*# (?:⏳|=====)|^\S", re.M).search(s, i)
    return s[debut: m.start() if m else len(s)]


# T5 — O-5 : microscope recorder
def test_t5_microscope() -> None:
    s = read(F_RECORDER)
    bloc = bloc_microscope_l10(s)
    check(bool(bloc), "T5 — bloc microscope « lot L10 » introuvable dans recorder.yaml (O-5)")
    if not bloc:
        return
    attendues = []
    for n in ("1", "2"):
        attendues += [f"binary_sensor.ble_parent_{n}_{lieu}" for _, (lieu, _) in PROXIES.items()]
        attendues += [f"binary_sensor.ble_parent_{n}_vu", f"sensor.ble_parent_{n}_proxies", f"binary_sensor.ble_ibeacon_parent_{n}"]
    attendues.append("sensor.passerelles_ble_synthese")
    manquantes = [e for e in attendues if not re.search(rf"^\s*-\s*{re.escape(e)}\s*$", bloc, re.M)]
    rssi = re.findall(r"^\s*-\s*sensor\.ble_parent_\d_rssi_\w+", s, re.M)
    champs = [c for c in CHAMPS_MICROSCOPE if not re.search(rf"^\s*#\s*{c}\s*:", bloc, re.M)]
    echeance = re.search(r"Échéance\s*:\s*(\d{4}-\d{2}-\d{2})", bloc)
    autorite = re.search(r"#\s*Autorité\s*:(.*?)(?=^\s*#\s*\w+\s*:)", bloc, re.M | re.S)
    docs_absents = []
    if autorite:
        for chemin in re.findall(r"([\w./-]+\.md)", autorite.group(1)):
            if not (DOCS_ROOT / chemin).is_file():
                docs_absents.append(chemin)
    check(not manquantes, f"T5 — entités du microscope L10 absentes du bloc (O-5) : {', '.join(manquantes)}")
    check(not rssi, f"T5 — force de signal historisée, interdit (O-5) : {', '.join(rssi)}")
    check(not champs, f"T5 — champs obligatoires absents du bloc microscope L10 (O-5) : {', '.join(champs)}")
    check(bool(echeance), "T5 — bloc microscope L10 sans échéance datée (O-5)")
    check(not docs_absents, f"T5 — document(s) d'autorité du microscope L10 introuvable(s) : {', '.join(docs_absents)}")
    if not manquantes and not rssi and not champs and echeance and not docs_absents:
        ok(f"T5 — microscope L10 complet (six champs, autorités existantes), échéance {echeance.group(1)}, aucun RSSI historisé (O-5)")


# T6 — O-7 : disponibilité déclarée
def test_t6_disponibilite() -> None:
    s = read(F_TEMPLATES)
    n_ent = len(re.findall(r"^\s*-\s*name:", s, re.M))
    n_av = len(re.findall(r"^\s*availability:", s, re.M))
    check(n_ent == 6 and n_av == 6, f"T6 — {n_ent} projections, {n_av} disponibilités déclarées (attendu 6 / 6, O-7)")
    if n_ent == 6 and n_av == 6:
        ok("T6 — chaque projection déclare une disponibilité (O-7)")


# T7 — O-6 : aucune apparence de présence
def test_t7_pas_de_device_class_presence() -> None:
    s = read(F_TEMPLATES)
    bad = re.findall(r"device_class:\s*(presence|occupancy|motion)", s)
    check(not bad, f"T7 — device_class de présence sur une observation BLE (O-6) : {bad}")
    if not bad:
        ok("T7 — aucune projection BLE ne se présente comme une présence (O-6)")


# T8 — O-4 : presence.md n'admet aucune source BLE
def test_t8_presence_inchangee() -> None:
    s = read(F_PRESENCE)
    check(bool(s), f"T8 — contrat présence introuvable : {rel(F_PRESENCE)}")
    bad = ENTITES_RE.findall(s)
    check(not bad, f"T8 — presence.md mentionne une entité d'observation BLE (O-4) : {sorted(set(bad))}")
    if s and not bad:
        ok("T8 — presence.md ne mentionne aucune entité d'observation BLE (O-4)")


def main() -> int:
    print("=" * 70)
    print("Arsenal — Contrat ble_observation v1.0 — contrôles T1–T8")
    print("=" * 70)
    if not F_CONTRAT.is_file():
        ERRORS.append(f"contrat introuvable : {rel(F_CONTRAT)}")
    for t in (test_t1_aucun_consommateur, test_t2_identifiants_hors_depot, test_t3_symetrie,
              test_t4_temporisations, test_t5_microscope, test_t6_disponibilite,
              test_t7_pas_de_device_class_presence, test_t8_presence_inchangee):
        t()
    if ERRORS:
        print("\n✘ ÉCHEC — " + str(len(ERRORS)) + " erreur(s) :")
        for e in ERRORS:
            print("  - " + e)
        return 1
    print("\n✔ Tous les contrôles ble_observation sont verts.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
