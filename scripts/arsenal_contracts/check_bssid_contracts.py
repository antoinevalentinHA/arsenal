#!/usr/bin/env python3
"""
Arsenal — Vérification contractuelle : Référentiel BSSID Maison
Contrat (source normative) : 00_documentation_arsenal/contrats/bssid.md
"""

import sys
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ERRORS = []


def error(msg: str) -> None:
    ERRORS.append(msg)


def ok(label: str) -> None:
    print(f"  ✔ {label}")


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


def yaml_files(folder: Path) -> list[Path]:
    if not folder.exists():
        return []
    return [p for p in folder.rglob("*.yaml") if p.is_file()]


# ──────────────────────────────────────────────────────────────
# Dossiers canoniques Arsenal
# ──────────────────────────────────────────────────────────────

DIR_INPUT_TEXTS      = ROOT / "04_input_texts"
DIR_TEMPLATE_SENSORS = ROOT / "12_template_sensors"
DIR_AUTOMATIONS      = ROOT / "11_automations"
DIR_SCRIPTS          = ROOT / "10_scripts"
DIR_BSSID_AUTO       = ROOT / "11_automations" / "system"

# Fichiers canoniques
FILE_BSSID_MAISON    = DIR_INPUT_TEXTS / "system" / "bssid.yaml"
FILE_NOUVEAU_BSSID   = DIR_TEMPLATE_SENSORS / "system" / "bssid" / "nouveau.yaml"
FILE_WIFI_PRESENCE   = DIR_TEMPLATE_SENSORS / "presence" / "securite" / "wifi.yaml"
FILE_BSSID_WIFI_AUTO = DIR_BSSID_AUTO / "bssid_wifi.yaml"
FILE_BSSID_ALERTE    = DIR_BSSID_AUTO / "bssid_alerte.yaml"
FILE_COHERENCE       = DIR_TEMPLATE_SENSORS / "system" / "bssid" / "telephones_coherence.yaml"
FILE_COHERENCE_NOTIF = DIR_BSSID_AUTO / "telephones_coherence_notification.yaml"


# ──────────────────────────────────────────────────────────────
# Détection de déclaration
# ──────────────────────────────────────────────────────────────

def is_declared_as_mapping_key(entity_id: str, folder: Path) -> bool:
    pattern = re.compile(
        rf'^\s*{re.escape(entity_id)}\s*:', re.MULTILINE
    )
    for p in yaml_files(folder):
        if pattern.search(read(p)):
            return True
    return False


def is_declared_as_unique_id(entity_id: str, folder: Path) -> bool:
    pattern = re.compile(
        rf'unique_id\s*:\s*{re.escape(entity_id)}\b'
    )
    for p in yaml_files(folder):
        if pattern.search(read(p)):
            return True
    return False


# ──────────────────────────────────────────────────────────────
# Tests
# ──────────────────────────────────────────────────────────────

def test_input_text_bssid_maison_declared() -> None:
    """T01 — input_text.bssid_maison déclaré dans 04_input_texts/system/"""
    folder = DIR_INPUT_TEXTS / "system"
    if not is_declared_as_mapping_key("bssid_maison", folder):
        error(f"T01: input_text.bssid_maison introuvable dans {folder.relative_to(ROOT)}/")
    ok("T01 — input_text.bssid_maison")


def test_binary_sensor_nouveau_bssid_declared() -> None:
    """T02 — binary_sensor.wifi_nouveau_bssid déclaré dans 12_template_sensors/system/bssid/"""
    folder = DIR_TEMPLATE_SENSORS / "system" / "bssid"
    if not is_declared_as_unique_id("wifi_nouveau_bssid", folder):
        error(
            f"T02: binary_sensor.wifi_nouveau_bssid introuvable dans "
            f"{folder.relative_to(ROOT)}/"
        )
    ok("T02 — binary_sensor.wifi_nouveau_bssid")


def test_binary_sensor_presence_wifi_declared() -> None:
    """T03 — binary_sensor.presence_wifi_maison déclaré dans 12_template_sensors/presence/securite/"""
    folder = DIR_TEMPLATE_SENSORS / "presence" / "securite"
    if not is_declared_as_unique_id("presence_wifi_maison", folder):
        error(
            f"T03: binary_sensor.presence_wifi_maison introuvable dans "
            f"{folder.relative_to(ROOT)}/"
        )
    ok("T03 — binary_sensor.presence_wifi_maison")


def test_automation_apprentissage_declared() -> None:
    """T04 — automation d'apprentissage BSSID présente dans 11_automations/system/"""
    if not FILE_BSSID_WIFI_AUTO.is_file():
        error("T04: bssid_wifi.yaml introuvable dans 11_automations/system/")
    ok("T04 — automation apprentissage bssid_wifi.yaml")


def test_automation_alerte_declared() -> None:
    """T05 — automation d'alerte BSSID présente dans 11_automations/system/"""
    if not FILE_BSSID_ALERTE.is_file():
        error("T05: bssid_alerte.yaml introuvable dans 11_automations/system/")
    ok("T05 — automation alerte bssid_alerte.yaml")


def test_nouveau_bssid_consumes_bssid_maison() -> None:
    """
    T06 — binary_sensor.wifi_nouveau_bssid lit input_text.bssid_maison.
    Contrat §11 : seul point d'accès décisionnel au référentiel.
    Scope : 12_template_sensors/system/bssid/nouveau.yaml
    """
    if not FILE_NOUVEAU_BSSID.is_file():
        error("T06: nouveau.yaml introuvable")
        return
    content = read(FILE_NOUVEAU_BSSID)
    if not re.search(r'input_text\.bssid_maison', content):
        error("T06: binary_sensor.wifi_nouveau_bssid ne lit pas input_text.bssid_maison")
    ok("T06 — wifi_nouveau_bssid consomme bssid_maison")


def test_nouveau_bssid_enforces_source_person_coupling() -> None:
    """
    T07 — binary_sensor.wifi_nouveau_bssid applique le couplage source ↔ personne (§7).
    Vérifie la présence des deux sources canoniques ET de leurs personnes couplées.
    Scope : 12_template_sensors/system/bssid/nouveau.yaml
    """
    if not FILE_NOUVEAU_BSSID.is_file():
        error("T07: nouveau.yaml introuvable")
        return
    content = read(FILE_NOUVEAU_BSSID)

    REQUIRED = [
        (r'telephone_parent_1_bssid_dynamic', "source Parent 1"),
        (r'telephone_parent_2_bssid_dynamic', "source Parent 2"),
        (r'person\.parent_1', "person.parent_1"),
        (r'person\.parent_2', "person.parent_2"),
        (r'Maison securite', "zone Maison securite"),
    ]
    for pattern, label in REQUIRED:
        if not re.search(pattern, content):
            error(
                f"T07: binary_sensor.wifi_nouveau_bssid ne référence pas {label} "
                f"— couplage source ↔ personne incomplet"
            )
    ok("T07 — wifi_nouveau_bssid applique le couplage source ↔ personne")


def test_nouveau_bssid_normalisation() -> None:
    """
    T08 — binary_sensor.wifi_nouveau_bssid applique la normalisation canonique (§6).
    Vérifie la présence des transformations lower, replace(':', ''), replace('-', '').
    Scope : 12_template_sensors/system/bssid/nouveau.yaml
    """
    if not FILE_NOUVEAU_BSSID.is_file():
        error("T08: nouveau.yaml introuvable")
        return
    content = read(FILE_NOUVEAU_BSSID)

    for transform, label in [
        (r'\|\s*lower', "| lower"),
        (r"replace\(['\"]:['\"]", "replace(':','')"),
        (r"replace\(['\"][-]['\"]", "replace('-','')"),
    ]:
        if not re.search(transform, content):
            error(
                f"T08: normalisation '{label}' absente dans wifi_nouveau_bssid "
                f"— contrat §6 non respecté"
            )
    ok("T08 — wifi_nouveau_bssid applique la normalisation canonique")


def test_presence_wifi_reads_bssid_maison_only() -> None:
    """
    T09 — binary_sensor.presence_wifi_maison lit input_text.bssid_maison
    comme source unique du référentiel (§11).
    Scope : 12_template_sensors/presence/securite/wifi.yaml
    """
    if not FILE_WIFI_PRESENCE.is_file():
        error("T09: wifi.yaml introuvable dans 12_template_sensors/presence/securite/")
        return
    content = read(FILE_WIFI_PRESENCE)
    if not re.search(r'input_text\.bssid_maison', content):
        error(
            "T09: binary_sensor.presence_wifi_maison ne lit pas input_text.bssid_maison "
            "— source unique du référentiel non respectée"
        )
    ok("T09 — presence_wifi_maison consomme bssid_maison")


def test_presence_wifi_normalisation_deux_cotes() -> None:
    """
    T16 — binary_sensor.presence_wifi_maison normalise le référentiel ET la
    valeur observée avant comparaison (§6, §11). Le capteur Companion publie le
    format brut aa:bb:cc:dd:ee:ff ; le référentiel est canonique (12 hex). Une
    comparaison sans normalisation de la valeur observée est structurellement
    toujours fausse (défaut C58 : branche inerte du 2026-03-31 au correctif).
    Exige au moins deux occurrences de chaque transformation (référentiel +
    valeur observée).
    Scope : 12_template_sensors/presence/securite/wifi.yaml
    """
    if not FILE_WIFI_PRESENCE.is_file():
        error("T16: wifi.yaml introuvable dans 12_template_sensors/presence/securite/")
        return
    content = read(FILE_WIFI_PRESENCE)
    code = "\n".join(l for l in content.splitlines() if not l.lstrip().startswith("#"))
    for transform, label in [
        (r'\|\s*lower', "| lower"),
        (r"replace\(\s*['\"]:['\"]", "replace(':','')"),
        (r"replace\(\s*['\"]-['\"]", "replace('-','')"),
    ]:
        n = len(re.findall(transform, code))
        if n < 2:
            error(
                f"T16: normalisation '{label}' présente {n} fois dans presence_wifi_maison "
                f"(attendu ≥ 2 : référentiel ET valeur observée) — contrat §6/§11 non respecté"
            )
    ok("T16 — presence_wifi_maison normalise le référentiel et la valeur observée")


def test_presence_wifi_fraicheur_gps() -> None:
    """
    T17 — binary_sensor.presence_wifi_maison applique la règle de fraîcheur
    (§11.1) : le Wi-Fi d'un téléphone ne compte plus si le GPS du même
    téléphone (helper input_text.telephone_*_tracker) a signalé `not_home`
    plus récemment que le dernier changement de son BSSID (comparaison de
    last_changed).
    Scope : 12_template_sensors/presence/securite/wifi.yaml
    """
    if not FILE_WIFI_PRESENCE.is_file():
        error("T17: wifi.yaml introuvable dans 12_template_sensors/presence/securite/")
        return
    content = read(FILE_WIFI_PRESENCE)
    code = "\n".join(l for l in content.splitlines() if not l.lstrip().startswith("#"))
    for pattern, label in [
        (r"input_text\.telephone_parent_1_tracker", "tracker parent_1 (helper)"),
        (r"input_text\.telephone_parent_2_tracker", "tracker parent_2 (helper)"),
        (r"['\"]not_home['\"]", "état not_home"),
        (r"last_changed\s*>\s*\w+\.last_changed", "comparaison des last_changed GPS > BSSID"),
        (r"last_updated\)\s*-\s*as_timestamp\(\s*\w+\.last_changed\s*\)\s*>\s*600",
         "clause de durée (GPS not_home > 10 min après le changement du BSSID)"),
    ]:
        if not re.search(pattern, code):
            error(f"T17: règle de fraîcheur incomplète — {label} absent de presence_wifi_maison (§11.1)")
    ok("T17 — presence_wifi_maison applique la règle de fraîcheur GPS (§11.1)")


def test_apprentissage_triggered_by_nouveau_bssid() -> None:
    """
    T10 — L'automation d'apprentissage se déclenche sur binary_sensor.wifi_nouveau_bssid.
    Contrat §17.3 : déclenchement sur signal métier.
    Scope : 11_automations/system/bssid_wifi.yaml
    """
    if not FILE_BSSID_WIFI_AUTO.is_file():
        error("T10: bssid_wifi.yaml introuvable")
        return
    content = read(FILE_BSSID_WIFI_AUTO)
    if not re.search(r'wifi_nouveau_bssid', content):
        error(
            "T10: automation apprentissage ne se déclenche pas sur "
            "binary_sensor.wifi_nouveau_bssid"
        )
    ok("T10 — automation apprentissage déclenchée sur wifi_nouveau_bssid")


def test_apprentissage_writes_bssid_maison() -> None:
    """
    T11 — L'automation d'apprentissage écrit sur input_text.bssid_maison.
    Scope : 11_automations/system/bssid_wifi.yaml
    Distingue lecture passive et écriture réelle.
    """
    if not FILE_BSSID_WIFI_AUTO.is_file():
        error("T11: bssid_wifi.yaml introuvable")
        return
    content = read(FILE_BSSID_WIFI_AUTO)
    WRITE_PATTERN = re.compile(
        r'input_text\.set_value[\s\S]{0,300}bssid_maison',
        re.MULTILINE
    )
    if not WRITE_PATTERN.search(content):
        error(
            "T11: automation apprentissage ne contient pas d'écriture "
            "input_text.set_value sur bssid_maison"
        )
    ok("T11 — automation apprentissage écrit sur bssid_maison")


def test_apprentissage_enforces_source_person_coupling() -> None:
    """
    T12 — L'automation d'apprentissage applique le couplage source ↔ personne (§7, §8.6).
    Vérifie que les deux personnes couplées sont référencées dans la garde.
    Scope : 11_automations/system/bssid_wifi.yaml
    """
    if not FILE_BSSID_WIFI_AUTO.is_file():
        error("T12: bssid_wifi.yaml introuvable")
        return
    content = read(FILE_BSSID_WIFI_AUTO)
    for pattern, label in [
        (r'person\.parent_1', "person.parent_1"),
        (r'person\.parent_2', "person.parent_2"),
        (r'Maison securite', "zone Maison securite"),
    ]:
        if not re.search(pattern, content):
            error(
                f"T12: automation apprentissage ne référence pas {label} "
                f"— garde source ↔ personne incomplète"
            )
    ok("T12 — automation apprentissage applique le couplage source ↔ personne")


def test_apprentissage_consumes_candidats_par_source() -> None:
    """
    T13 — L'automation d'apprentissage consomme les attributs candidats par source
    (candidats_parent_1, candidats_parent_2) — pas la fusion globale (§7.4, §16).
    Scope : 11_automations/system/bssid_wifi.yaml
    """
    if not FILE_BSSID_WIFI_AUTO.is_file():
        error("T13: bssid_wifi.yaml introuvable")
        return
    content = read(FILE_BSSID_WIFI_AUTO)
    for attr, label in [
        (r'candidats_parent_1', "attribut candidats_parent_1"),
        (r'candidats_parent_2', "attribut candidats_parent_2"),
    ]:
        if not re.search(attr, content):
            error(
                f"T13: automation apprentissage ne consomme pas {label} "
                f"— étanchéité inter-sources non garantie"
            )
    ok("T13 — automation apprentissage consomme les candidats par source")


def test_bssid_maison_written_only_by_authorized() -> None:
    """
    T14 — input_text.bssid_maison n'est écrit que par l'automation d'apprentissage.
    Scope : 11_automations/ entier, exclusion de bssid_wifi.yaml.
    Scope : 10_scripts/ entier.
    """
    WRITE_PATTERN = re.compile(
        r'input_text\.set_value[\s\S]{0,300}bssid_maison',
        re.MULTILINE
    )

    # Scan automations hors bssid_wifi.yaml
    for p in yaml_files(DIR_AUTOMATIONS):
        if p.resolve() == FILE_BSSID_WIFI_AUTO.resolve():
            continue
        content = read(p)
        if WRITE_PATTERN.search(content):
            error(
                f"T14: écriture sur input_text.bssid_maison hors automation "
                f"d'apprentissage : {p.relative_to(ROOT)}"
            )

    # Scan scripts
    for p in yaml_files(DIR_SCRIPTS):
        content = read(p)
        if WRITE_PATTERN.search(content):
            error(
                f"T14: écriture sur input_text.bssid_maison depuis un script "
                f"interdit : {p.relative_to(ROOT)}"
            )

    ok("T14 — bssid_maison écrit uniquement par l'automation d'apprentissage")


def test_alerte_triggered_on_bssid_maison() -> None:
    """
    T15 — L'automation d'alerte se déclenche sur input_text.bssid_maison (§9.1).
    Scope : 11_automations/system/bssid_alerte.yaml
    """
    if not FILE_BSSID_ALERTE.is_file():
        error("T15: bssid_alerte.yaml introuvable")
        return
    content = read(FILE_BSSID_ALERTE)
    if not re.search(r'input_text\.bssid_maison', content):
        error(
            "T15: automation alerte ne se déclenche pas sur input_text.bssid_maison"
        )
    ok("T15 — automation alerte déclenchée sur bssid_maison")


def _code(path: Path) -> str:
    """Contenu sans lignes de commentaire YAML (# en tête de ligne)."""
    return "\n".join(l for l in read(path).splitlines() if not l.lstrip().startswith("#"))


def test_diagnostic_coherence_telephones() -> None:
    """
    T18 — binary_sensor.telephone_incoherent_parent_{1,2} existent et leur
    template d'ÉTAT applique les critères de cohérence (§11.2) : registre
    (device_id), même appareil, tracker suivi par la personne, source de la
    personne. L'attribut motif n'est pas pris en compte (il ne décide rien).
    Scope : 12_template_sensors/system/bssid/telephones_coherence.yaml
    """
    if not FILE_COHERENCE.is_file():
        error("T18: telephones_coherence.yaml introuvable dans 12_template_sensors/system/bssid/")
        return
    try:
        import yaml
        docs = yaml.safe_load(read(FILE_COHERENCE)) or []
        capteurs = {b.get("unique_id"): b for d in docs for b in (d.get("binary_sensor") or [])}
    except Exception as exc:  # YAML illisible
        error(f"T18: telephones_coherence.yaml illisible ({exc})")
        return
    n0 = len(ERRORS)
    for n in ("1", "2"):
        uid = f"telephone_incoherent_parent_{n}"
        b = capteurs.get(uid)
        if b is None:
            error(f"T18: unique_id {uid} absent (§11.2)")
            continue
        if b.get("device_class") != "problem":
            error(f"T18: {uid} — device_class problem attendu (on = incohérent)")
        etat = str(b.get("state", ""))
        for pattern, label in [
            (rf"input_text\.telephone_parent_{n}_wifi_bssid", "helper BSSID"),
            (rf"input_text\.telephone_parent_{n}_tracker", "helper tracker"),
            (r"device_id\(\s*w\s*\)", "device_id du capteur BSSID"),
            (r"device_id\(\s*t\s*\)", "device_id du tracker"),
            (r"dw\s+is\s+none", "capteur BSSID absent du registre"),
            (r"dt\s+is\s+none", "tracker absent du registre"),
            (r"dw\s*!=\s*dt", "même appareil"),
            (rf"state_attr\('person\.parent_{n}',\s*'device_trackers'\)", "trackers de la personne"),
            (r"t\s+not\s+in\s+suivis", "tracker suivi par la personne"),
            (rf"state_attr\('person\.parent_{n}',\s*'source'\)", "source de la personne"),
            (r"source\s*!=\s*t", "source = tracker configuré"),
        ]:
            if not re.search(pattern, etat):
                error(f"T18: {uid} — critère « {label} » absent du template d'état (§11.2)")
    if len(ERRORS) == n0:
        ok("T18 — diagnostic de cohérence des téléphones (§11.2)")


def test_presence_wifi_coherence() -> None:
    """
    T19 — binary_sensor.presence_wifi_maison ignore le téléphone d'un parent
    dont le diagnostic de cohérence vaut on (§11.2), et seulement on.
    """
    code = _code(FILE_WIFI_PRESENCE)
    n0 = len(ERRORS)
    for n in ("1", "2"):
        if f"binary_sensor.telephone_incoherent_parent_{n}" not in code:
            error(f"T19: presence_wifi_maison ne lit pas binary_sensor.telephone_incoherent_parent_{n} (§11.2)")
    if not re.search(r"not\s+is_state\(\s*diag_ent\s*,\s*'on'\s*\)", code):
        error("T19: presence_wifi_maison ne coupe pas le Wi-Fi sur diagnostic 'on' (§11.2)")
    if len(ERRORS) == n0:
        ok("T19 — presence_wifi_maison coupe le Wi-Fi d'un téléphone incohérent (§11.2)")


def test_apprentissage_coherence_fraicheur() -> None:
    """
    T20 — Apprentissage : source éligible seulement si le diagnostic vaut off
    (§8.1), candidat seulement frais et stable (§8.7) ; la garde résiduelle de
    l'automation ré-évalue la cohérence (§8.6).
    """
    code = _code(FILE_NOUVEAU_BSSID)
    auto = _code(FILE_BSSID_WIFI_AUTO)
    n0 = len(ERRORS)
    for n in ("1", "2"):
        diag = rf"is_state\('binary_sensor\.telephone_incoherent_parent_{n}',\s*'off'\)"
        if len(re.findall(diag, code)) < 4:
            error(f"T20: wifi_nouveau_bssid — éligibilité parent_{n} sans diagnostic 'off' dans chaque bloc (§8.1)")
        if len(re.findall(rf"expand\(states\('input_text\.telephone_parent_{n}_wifi_bssid'\)\)", code)) < 3:
            error(f"T20: wifi_nouveau_bssid — fraîcheur parent_{n} non lue sur le capteur Companion (§8.7)")
        if not re.search(diag, auto):
            error(f"T20: garde résiduelle de bssid_wifi.yaml sans diagnostic parent_{n} (§8.6)")
    for pattern, label in [
        (r"src\.last_changed\s*>\s*pers\.last_changed", "BSSID postérieur à l'entrée dans la zone"),
        (r"now\(\)\s*-\s*src\.last_changed\s*>=\s*timedelta\(minutes=2\)", "stabilité de 2 min"),
    ]:
        if len(re.findall(pattern, code)) < 6:
            error(f"T20: wifi_nouveau_bssid — {label} absent d'un bloc candidat (§8.7)")
    if len(re.findall(r"and frais", code)) < 6:
        error("T20: wifi_nouveau_bssid — un bloc candidat n'exige pas la fraîcheur (§8.7)")
    if len(ERRORS) == n0:
        ok("T20 — apprentissage : cohérence, fraîcheur et stabilité (§8.1, §8.6, §8.7)")


def test_notification_coherence() -> None:
    """
    T21 — L'automation 10120000000035 projette l'incohérence en notification
    persistante (création / suppression) et se re-projette au démarrage.
    """
    if not FILE_COHERENCE_NOTIF.is_file():
        error("T21: telephones_coherence_notification.yaml introuvable dans 11_automations/system/")
        return
    code = _code(FILE_COHERENCE_NOTIF)
    n0 = len(ERRORS)
    for pattern, label in [
        (r'id:\s*"10120000000035"', "ID 10120000000035"),
        (r"persistent_notification\.create", "création"),
        (r"persistent_notification\.dismiss", "suppression"),
        (r"input_boolean\.systeme_stable", "re-projection au démarrage"),
        (r'notification_id:\s*"telephone_incoherent_parent_1"', "notification_id parent_1"),
        (r'notification_id:\s*"telephone_incoherent_parent_2"', "notification_id parent_2"),
    ]:
        if not re.search(pattern, code):
            error(f"T21: notification de cohérence — {label} absent (§11.2)")
    if len(ERRORS) == n0:
        ok("T21 — notification persistante de cohérence des téléphones (§11.2)")


# ──────────────────────────────────────────────────────────────
# Exécution
# ──────────────────────────────────────────────────────────────

TESTS = [
    test_input_text_bssid_maison_declared,
    test_binary_sensor_nouveau_bssid_declared,
    test_binary_sensor_presence_wifi_declared,
    test_automation_apprentissage_declared,
    test_automation_alerte_declared,
    test_nouveau_bssid_consumes_bssid_maison,
    test_nouveau_bssid_enforces_source_person_coupling,
    test_nouveau_bssid_normalisation,
    test_presence_wifi_reads_bssid_maison_only,
    test_presence_wifi_normalisation_deux_cotes,
    test_presence_wifi_fraicheur_gps,
    test_apprentissage_triggered_by_nouveau_bssid,
    test_apprentissage_writes_bssid_maison,
    test_apprentissage_enforces_source_person_coupling,
    test_apprentissage_consumes_candidats_par_source,
    test_bssid_maison_written_only_by_authorized,
    test_alerte_triggered_on_bssid_maison,
    test_diagnostic_coherence_telephones,
    test_presence_wifi_coherence,
    test_apprentissage_coherence_fraicheur,
    test_notification_coherence,
]

if __name__ == "__main__":
    print("Arsenal — Contrat Référentiel BSSID Maison\n")
    for test in TESTS:
        test()

    if ERRORS:
        print("\n❌ CONTRAT BSSID NON CONFORME\n")
        for e in ERRORS:
            print(f"  • {e}")
        sys.exit(1)
    else:
        print("\n✅ CONTRAT BSSID CONFORME")