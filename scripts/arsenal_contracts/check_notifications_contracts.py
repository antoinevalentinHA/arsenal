#!/usr/bin/env python3
"""
Arsenal — Validation contractuelle : Notifications
Contrat (source normative) : 00_documentation_arsenal/contrats/notifications.md
Script  : scripts/arsenal_contracts/check_notifications_contracts.py

`--selftest` : vérifie T7 sur des séquences types, conformes et fautives.
"""

import re
import sys
from contextlib import suppress
from pathlib import Path

import yaml

# ---------------------------------------------------------------------------
# Racine du repo Arsenal
# ---------------------------------------------------------------------------
REPO_ROOT = Path(__file__).resolve().parents[2]

# ---------------------------------------------------------------------------
# Dossiers à scanner
# ---------------------------------------------------------------------------
DIR_AUTOMATIONS = REPO_ROOT / "11_automations"
DIR_SCRIPTS     = REPO_ROOT / "10_scripts"

# ---------------------------------------------------------------------------
# Séparateur normatif (demi-cadratin U+2013)
# Le cadratin long (U+2014 —) est interdit comme séparateur de titre.
# ---------------------------------------------------------------------------
SEPARATEUR_NORMATIF = "\u2013"   # –
SEPARATEUR_INTERDIT = "\u2014"   # —

# ---------------------------------------------------------------------------
# Emoji normatif de tête
#
# Le test ne se contente pas de vérifier un caractère non-ASCII :
#   - "Énergie – Batterie faible" est non-ASCII mais n'est pas conforme.
#   - "🔋 Énergie – Batterie faible" est conforme.
#
# Le pattern couvre les blocs Unicode utilisés par les emojis courants,
# avec prise en charge des sélecteurs de variation et séquences ZWJ.
# ---------------------------------------------------------------------------
EMOJI_AT_START = re.compile(
    r"^("
    r"[\U0001F1E6-\U0001F1FF]{2}"                  # drapeaux régionaux
    r"|[\U0001F300-\U0001FAFF]"                    # emojis principaux
    r"|[\u2139\u2600-\u27BF]"                      # symboles emoji BMP (dont ℹ U+2139)
    r")"
    r"(?:\ufe0f)?"
    r"(?:\u200d(?:[\U0001F300-\U0001FAFF]|[\u2600-\u27BF])(?:\ufe0f)?)*"
    r"\s+"
)

# Verbes et formulations interdits dans les titres (§ Format normatif)
MOTS_INTERDITS_TITRE = [
    "relance", "relancé",
    "arrêt", "arret",
    "tentative",
    "échoué", "echoue",
    "mise à jour", "mise a jour",
    "déblocage", "deblocage",
    "redémarrage", "redemarrage",
]

# Patterns de référence temporelle interdits dans les blocs create (§ Interdiction du passé)
TEMPORAL_PATTERNS = [
    re.compile(r"\bnow\(\)", re.IGNORECASE),
    re.compile(r"\bas_timestamp\b", re.IGNORECASE),
    re.compile(r"\bstrftime\b", re.IGNORECASE),
    re.compile(r"\brelative_time\b", re.IGNORECASE),
    re.compile(r"\btimedelta\b", re.IGNORECASE),
]

ERRORS: list[str] = []


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------

def yaml_files(*directories: Path) -> list[Path]:
    result = []
    for d in directories:
        if d.is_dir():
            result.extend(p for p in d.rglob("*.yaml") if p.is_file())
    return result


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="ignore")


def extract_persistent_create_blocks(content: str) -> list[str]:
    """
    Extrait les blocs de texte dans un rayon de 300 chars après chaque
    appel persistent_notification.create (hors commentaires).
    Retourne une liste de fenêtres de contexte.
    """
    blocks = []
    for m in re.finditer(r"persistent_notification\.create", content):
        start = m.start()
        # Remonter pour vérifier que ce n'est pas un commentaire
        line_start = content.rfind("\n", 0, start) + 1
        line = content[line_start:start]
        if line.strip().startswith("#"):
            continue
        window = content[start:start + 400]
        blocks.append(window)
    return blocks


def extract_title_from_block(block: str) -> str | None:
    """Extrait la valeur du champ title: dans un bloc."""
    m = re.search(r'title\s*:\s*["\']?([^"\'\n]+)["\']?', block)
    if m:
        return m.group(1).strip().strip('"\'')
    return None


def extract_mobile_titre_blocks(content: str) -> list[str]:
    """
    Extrait une fenêtre de contexte après chaque appel au canal mobile central
    (script.notification_envoyer / _famille / _avance), hors commentaires.

    L'ancrage sur le préfixe `script.` ne capture que les SITES D'APPEL : la
    définition des wrappers (`notification_envoyer:` en tête de ligne, sans
    préfixe) n'est jamais matchée, ce qui évite de lire les `titre:` de
    description de champ du fichier de définition.
    """
    blocks = []
    for m in re.finditer(r"script\.notification_envoyer\w*", content):
        start = m.start()
        line_start = content.rfind("\n", 0, start) + 1
        line = content[line_start:start]
        if line.strip().startswith("#"):
            continue
        blocks.append(content[start:start + 500])
    return blocks


def extract_titre_from_block(block: str) -> str | None:
    """Extrait la valeur du champ titre: (canal mobile) dans un bloc."""
    m = re.search(r'titre\s*:\s*["\']([^"\'\n]+)["\']', block)
    if not m:
        m = re.search(r'titre\s*:\s*([^\n#]+)', block)
    if m:
        return m.group(1).strip().strip('"\'')
    return None


# ---------------------------------------------------------------------------
# T1 — Chaque titre de notification persistante commence par un emoji
#
# Invariant (§ Format normatif) : tout titre doit commencer par un emoji
# identifiant le domaine fonctionnel.
# Méthode : le premier caractère doit être hors de la plage ASCII standard.
# Scope : tous les fichiers YAML des automations et scripts.
# ---------------------------------------------------------------------------

def test_titre_commence_par_emoji() -> None:
    files = yaml_files(DIR_AUTOMATIONS, DIR_SCRIPTS)
    violations = []

    for path in files:
        content = read(path)
        for block in extract_persistent_create_blocks(content):
            title = extract_title_from_block(block)
            if title is None:
                continue
            # Ignorer les titres dynamiques (templates Jinja)
            if title.startswith("{{"):
                continue
            if not EMOJI_AT_START.match(title):
                violations.append(
                    f"{path.relative_to(REPO_ROOT)} : "
                    f"titre sans emoji normatif en tête : «{title}»"
                )

    if violations:
        for v in violations:
            ERRORS.append(f"T1 — Emoji de tête obligatoire : {v}")
    else:
        print("✔ T1 — Tous les titres de notifications persistantes commencent par un emoji normatif")


# ---------------------------------------------------------------------------
# T2 — Présence du séparateur normatif – (U+2013) dans les titres à deux parties
#
# Invariant (§ Format normatif) : le séparateur canonique est –.
# Le cadratin long — (U+2014) est interdit comme séparateur.
# Un titre sans séparateur est acceptable s'il est d'une seule partie
# (ex. « 🔒 Alarme activée »).
# Ce test vérifie uniquement que, quand un séparateur est présent,
# c'est bien – et non —.
# ---------------------------------------------------------------------------

def test_separateur_normatif() -> None:
    files = yaml_files(DIR_AUTOMATIONS, DIR_SCRIPTS)
    violations = []

    for path in files:
        content = read(path)
        for block in extract_persistent_create_blocks(content):
            title = extract_title_from_block(block)
            if title is None or title.startswith("{{"):
                continue
            if SEPARATEUR_INTERDIT in title:
                violations.append(
                    f"{path.relative_to(REPO_ROOT)} : "
                    f"séparateur — (cadratin) au lieu de – (demi-cadratin) : «{title}»"
                )

    if violations:
        for v in violations:
            ERRORS.append(f"T2 — Séparateur non conforme : {v}")
    else:
        print("✔ T2 — Aucun séparateur — (cadratin) dans les titres de notifications persistantes")


# ---------------------------------------------------------------------------
# T3 — Absence de formulations événementielles dans les titres
#
# Invariant (§ Format normatif) : le titre décrit un état, jamais un fait
# passé ni une action. Les verbes et formulations événementiels sont interdits.
# Scope : automations et scripts.
# ---------------------------------------------------------------------------

def test_titre_sans_formulation_evenementielle() -> None:
    files = yaml_files(DIR_AUTOMATIONS, DIR_SCRIPTS)
    violations = []

    for path in files:
        content = read(path)
        for block in extract_persistent_create_blocks(content):
            title = extract_title_from_block(block)
            if title is None or title.startswith("{{"):
                continue
            title_lower = title.lower()
            for mot in MOTS_INTERDITS_TITRE:
                if mot in title_lower:
                    violations.append(
                        f"{path.relative_to(REPO_ROOT)} : "
                        f"formulation événementielle «{mot}» dans le titre : «{title}»"
                    )
                    break  # une violation par titre suffit

    if violations:
        for v in violations:
            ERRORS.append(f"T3 — Formulation événementielle : {v}")
    else:
        print("✔ T3 — Aucune formulation événementielle dans les titres de notifications persistantes")


# ---------------------------------------------------------------------------
# T4 — Absence de référence temporelle dans les blocs create (§ Interdiction du passé)
#
# Invariant (§ Interdictions temporelles) : une notification persistante
# ne doit contenir aucune information temporelle (now(), as_timestamp,
# strftime, relative_time, timedelta).
# Scope : fenêtre de 400 chars après chaque persistent_notification.create.
# ---------------------------------------------------------------------------

def test_absence_reference_temporelle() -> None:
    files = yaml_files(DIR_AUTOMATIONS, DIR_SCRIPTS)
    violations = []

    for path in files:
        content = read(path)
        for block in extract_persistent_create_blocks(content):
            for pattern in TEMPORAL_PATTERNS:
                m = pattern.search(block)
                if m:
                    # Extraire le titre pour le contexte
                    title = extract_title_from_block(block) or "(titre non extrait)"
                    violations.append(
                        f"{path.relative_to(REPO_ROOT)} : "
                        f"référence temporelle «{m.group(0)}» dans la notification «{title}»"
                    )
                    break  # une violation par bloc suffit

    if violations:
        for v in violations:
            ERRORS.append(f"T4 — Référence temporelle interdite : {v}")
    else:
        print("✔ T4 — Aucune référence temporelle dans les blocs persistent_notification.create")


# ---------------------------------------------------------------------------
# T5 — Unicité des notification_id dans le repo
#
# Invariant (§ Identité & Unicité) : une notification persistante est unique
# par état métier. Un même notification_id dans plusieurs fichiers distincts
# peut signifier soit un remplacement légitime (create + dismiss pairs),
# soit un doublon invalide.
# Ce test signale les notification_id présents dans 4 fichiers ou plus —
# seuil calibré pour tolérer les paires create/dismiss réparties sur
# plusieurs automations d'un même domaine (ex. vacances : create, dismiss,
# dismiss fin, réconciliation = 3 fichiers légitimes).
# ---------------------------------------------------------------------------

def test_unicite_notification_id() -> None:
    files = yaml_files(DIR_AUTOMATIONS, DIR_SCRIPTS)
    id_to_files: dict[str, list[str]] = {}

    pattern = re.compile(r'notification_id\s*:\s*["\']?([^\s"\']+)["\']?')

    for path in files:
        content = read(path)
        for line in content.splitlines():
            if line.strip().startswith("#"):
                continue
            m = pattern.search(line)
            if m:
                nid = m.group(1)
                rel = str(path.relative_to(REPO_ROOT))
                if nid not in id_to_files:
                    id_to_files[nid] = []
                if rel not in id_to_files[nid]:
                    id_to_files[nid].append(rel)

    violations = {
        nid: files_list
        for nid, files_list in id_to_files.items()
        if len(files_list) >= 4
    }

    if violations:
        for nid, files_list in sorted(violations.items()):
            ERRORS.append(
                f"T5 — notification_id «{nid}» présent dans {len(files_list)} fichiers "
                f"(seuil ≥ 4) : {', '.join(files_list[:4])}{'…' if len(files_list) > 4 else ''}"
            )
    else:
        print("✔ T5 — Aucun notification_id présent dans 4 fichiers ou plus (unicité)")


# ---------------------------------------------------------------------------
# T6 — Chaque titre de notification mobile commence par un emoji
#
# Invariant (§ Titre mobile — Emoji obligatoire / § Format normatif) : toute
# notification mobile émise via le canal central (script.notification_envoyer*)
# doit fournir un `titre:` commençant par un emoji de domaine.
# Scope : sites d'appel script.notification_envoyer{,_famille,_avance} dans les
# automations et scripts.
# Exception : un titre entièrement dynamique (template Jinja {{ … }}) ne peut
# pas être vérifié statiquement — même tolérance que pour T1 (persistant).
# ---------------------------------------------------------------------------

def test_titre_mobile_commence_par_emoji() -> None:
    files = yaml_files(DIR_AUTOMATIONS, DIR_SCRIPTS)
    violations = []

    for path in files:
        content = read(path)
        for block in extract_mobile_titre_blocks(content):
            titre = extract_titre_from_block(block)
            if titre is None:
                continue
            # Ignorer les titres dynamiques (templates Jinja) — non vérifiables
            if titre.startswith("{{"):
                continue
            if not EMOJI_AT_START.match(titre):
                violations.append(
                    f"{path.relative_to(REPO_ROOT)} : "
                    f"titre mobile sans emoji normatif en tête : «{titre}»"
                )

    if violations:
        for v in violations:
            ERRORS.append(f"T6 — Emoji de tête obligatoire (mobile) : {v}")
    else:
        print("✔ T6 — Tous les titres de notifications mobiles commencent par un emoji normatif")


# ---------------------------------------------------------------------------
# T7 — Agir, puis notifier
#
# Invariant (§ Ordre — agir, puis notifier) : dans une séquence, aucune action
# ne suit une notification mobile. Un service notify absent arrête la séquence,
# même avec `continue_on_error` : ce qui suit n'est pas exécuté.
# Méthode : parcours du YAML analysé. Pour chaque notification mobile, relever
# les étapes encore atteignables dans le même bloc : suite de la séquence,
# suite des séquences englobantes, tour suivant d'un `repeat`. Un `stop` de même
# niveau ferme le chemin ; une branche sœur n'est pas une suite.
# N'est pas une action : une autre notification, une ligne de journal, une
# attente, une condition.
# Un script appelé qui notifie arrête lui aussi l'appelant : son appel compte
# comme une notification, quel que soit le nombre de scripts intermédiaires.
# Une notification détachée (`script.turn_on`) n'arrête rien : elle peut précéder
# une action.
# Limite : un service notify désigné par un gabarit n'est pas reconnu (canal
# central et commandes mobiles seulement).
# ---------------------------------------------------------------------------

NOTIFICATION_MOBILE = re.compile(r"^(script\.notification_envoyer\w*|notify\.\w+)$")
SANS_EFFET = re.compile(
    r"^(script\.notification_envoyer\w*|notify\.\w+|persistent_notification\.\w+"
    r"|logbook\.log|system_log\.write)$"
)

# Ordre inverse assumé : (fichier, bloc) → motif. Une dérogation sans objet est
# un écart.
DEROGATIONS_ORDRE = {
    ("10_scripts/system/coupure_internet.yaml", "redemarrer_box"):
        "action manuelle : prévenir tant que la box est alimentée",
    ("10_scripts/ecs/vaisselle/vaisselle_bouclage.yaml", "lancer_vaisselle_et_bouclage"):
        "annonce du départ, 30 min au plus avant le bouclage",
    ("11_automations/system/batteries/notification.yaml", "10120000000001"):
        "le verrou du jour atteste un envoi : un envoi manqué reste à refaire",
}


class _Loader(yaml.SafeLoader):
    """YAML Home Assistant : tags opaques, numéro de ligne sur chaque étape."""


def _mapping(loader, node):
    valeur = yaml.SafeLoader.construct_mapping(loader, node, deep=True)
    valeur["__ligne__"] = node.start_mark.line + 1
    return valeur


_Loader.add_constructor(yaml.resolver.BaseResolver.DEFAULT_MAPPING_TAG, _mapping)
_Loader.add_multi_constructor("!", lambda loader, suffix, node: None)


def _liste(valeur) -> list:
    if valeur is None:
        return []
    return valeur if isinstance(valeur, list) else [valeur]


def _service(etape: dict) -> str | None:
    for cle in ("action", "service"):
        if isinstance(etape.get(cle), str):
            return etape[cle].strip()
    return None


def _detachee(etape: dict) -> bool:
    """Notification lancée par `script.turn_on` : son échec n'arrête pas la séquence."""
    if _service(etape) != "script.turn_on":
        return False
    cibles = _liste(etape.get("entity_id"))
    for cle in ("target", "data"):
        if isinstance(etape.get(cle), dict):
            cibles += _liste(etape[cle].get("entity_id"))
    return bool(cibles) and all(NOTIFICATION_MOBILE.match(str(c)) for c in cibles)


def _branches(etape: dict):
    """Séquences contenues dans une étape."""
    for choix in _liste(etape.get("choose")):
        yield _liste(choix.get("sequence"))
    for cle in ("default", "then", "else", "sequence"):
        if cle in etape:
            yield _liste(etape[cle])
    if isinstance(etape.get("repeat"), dict):
        yield _liste(etape["repeat"].get("sequence"))
    for branche in _liste(etape.get("parallel")):
        yield _liste(branche)


def _actions(sequence: list) -> list[str]:
    """Actions utiles d'une séquence, branches comprises."""
    trouvees = []
    for etape in sequence:
        if not isinstance(etape, dict):
            continue
        service = _service(etape)
        if service and not SANS_EFFET.match(service) and not _detachee(etape):
            trouvees.append(service)
        if "event" in etape:
            trouvees.append(f"event {etape['event']}")
        for branche in _branches(etape):
            trouvees += _actions(branche)
    return trouvees


def _services(sequence: list):
    """Services appelés par une séquence, branches comprises."""
    for etape in sequence:
        if isinstance(etape, dict):
            yield _service(etape) or ""
            for branche in _branches(etape):
                yield from _services(branche)


def scripts_qui_notifient(sequences: dict[str, list]) -> set[str]:
    """Scripts dont l'exécution passe par une notification bloquante."""
    appels = {f"script.{nom}": set(_services(seq)) for nom, seq in sequences.items()}
    relais: set[str] = set()
    while nouveaux := {
        nom for nom, services in appels.items()
        if nom not in relais and any(NOTIFICATION_MOBILE.match(s) or s in relais for s in services)
    }:
        relais |= nouveaux
    return relais


def notifications_et_suites(sequence: list, apres: list[str], relais: set[str]):
    """(ligne, service, actions encore atteignables) pour chaque notification."""
    for rang, etape in enumerate(sequence):
        if not isinstance(etape, dict):
            continue
        reste, ferme = [], False
        for suivante in sequence[rang + 1:]:
            if isinstance(suivante, dict) and "stop" in suivante:
                ferme = True
                break
            reste.append(suivante)
        suite = _actions(reste) + ([] if ferme else apres)
        service = _service(etape) or ""
        if NOTIFICATION_MOBILE.match(service) or service in relais:
            yield etape["__ligne__"], service, suite
        elif _detachee(etape):
            yield etape["__ligne__"], service, []
        for branche in _branches(etape):
            tour_suivant = _actions(branche) if "repeat" in etape else []
            yield from notifications_et_suites(branche, tour_suivant + suite, relais)


def _blocs(document):
    """(identifiant, séquence) des automatisations ou scripts d'un fichier."""
    if isinstance(document, list):
        for bloc in document:
            if isinstance(bloc, dict):
                yield str(bloc.get("id")), _liste(bloc.get("actions", bloc.get("action")))
    elif isinstance(document, dict):
        for nom, bloc in document.items():
            if isinstance(bloc, dict):
                yield nom, _liste(bloc.get("sequence"))


def ecarts_ordre(contenu: str, relais: set[str]) -> tuple[int, dict[str, list[tuple[int, str, list[str]]]]]:
    """(notifications vues, {bloc: [(ligne, service, actions qui suivent)]})."""
    vues, ecarts = 0, {}
    for nom, sequence in _blocs(yaml.load(contenu, _Loader)):
        for ligne, service, suite in notifications_et_suites(sequence, [], relais):
            vues += service not in relais
            if suite:
                ecarts.setdefault(nom, []).append((ligne, service, list(dict.fromkeys(suite))))
    return vues, ecarts


def test_agir_puis_notifier() -> None:
    violations, derogations_vues = [], set()
    files = yaml_files(DIR_AUTOMATIONS, DIR_SCRIPTS)
    total = 0

    sequences = {}
    for path in yaml_files(DIR_SCRIPTS):
        with suppress(yaml.YAMLError):  # fichier illisible : signalé ci-dessous
            sequences.update(_blocs(yaml.load(read(path), _Loader)))
    relais = scripts_qui_notifient(sequences)

    for path in files:
        content = read(path)
        rel = path.relative_to(REPO_ROOT).as_posix()
        try:
            vues, ecarts = ecarts_ordre(content, relais)
        except yaml.YAMLError as err:
            violations.append(f"{rel} : YAML illisible ({err})")
            continue
        total += vues
        # Le parcours doit voir au moins les sites d'appel visibles dans le texte.
        attendues = len(extract_mobile_titre_blocks(content))
        if vues < attendues:
            violations.append(
                f"{rel} : {attendues} notification(s) dans le texte, {vues} vue(s) par le parcours"
            )
        for bloc, trouvees in ecarts.items():
            if (rel, bloc) in DEROGATIONS_ORDRE:
                derogations_vues.add((rel, bloc))
                continue
            for ligne, service, suite in trouvees:
                violations.append(
                    f"{rel}:{ligne} ({bloc}) : notification par {service}, suivie de {', '.join(suite)}"
                )

    for rel, bloc in sorted(set(DEROGATIONS_ORDRE) - derogations_vues):
        violations.append(f"{rel} ({bloc}) : dérogation sans objet, à retirer")

    if violations:
        for v in violations:
            ERRORS.append(f"T7 — Agir, puis notifier : {v}")
    else:
        print(
            f"✔ T7 — Aucune action après une notification mobile "
            f"({total} notifications, {len(relais)} scripts qui notifient, {len(files)} fichiers, "
            f"{len(DEROGATIONS_ORDRE)} dérogations)"
        )


def selftest() -> int:
    """T7 sur des séquences types : (nom, étapes, écart attendu)."""
    n = "{action: script.notification_envoyer}"
    a = "{action: timer.start}"
    d = "{action: script.turn_on, target: {entity_id: script.notification_envoyer}}"
    cas = [
        ("action puis notification", f"[{a}, {n}]", False),
        ("notification puis action", f"[{n}, {a}]", True),
        ("continue_on_error ne protège pas",
         f"[{{action: script.notification_envoyer, continue_on_error: true}}, {a}]", True),
        ("variante avancée", f"[{{service: script.notification_envoyer_avance}}, {a}]", True),
        ("service notify direct", f"[{{action: notify.mobile_app_x}}, {a}]", True),
        ("journal ensuite", f"[{n}, {{action: logbook.log}}]", False),
        ("deux notifications", f"[{n}, {n}]", False),
        ("attente ensuite", f"[{n}, {{delay: 5}}]", False),
        ("événement ensuite", f"[{n}, {{event: x}}]", True),
        ("stop ferme le chemin", f"[{n}, {{stop: fin}}, {a}]", False),
        ("stop de branche, action après la branche",
         f"[{{choose: [{{conditions: [], sequence: [{n}, {{stop: fin}}]}}]}}, {a}]", False),
        ("branche sans stop, action après la branche",
         f"[{{choose: [{{conditions: [], sequence: [{n}]}}]}}, {a}]", True),
        ("branches sœurs",
         f"[{{choose: [{{conditions: [], sequence: [{n}]}}], default: [{a}]}}]", False),
        ("then puis suite", f"[{{if: [], then: [{n}], else: []}}, {a}]", True),
        ("action imbriquée ensuite", f"[{n}, {{if: [], then: [{a}]}}]", True),
        ("tour suivant d'une boucle", f"[{{repeat: {{count: 2, sequence: [{a}, {n}]}}}}]", True),
        ("branches parallèles", f"[{{parallel: [{n}, {{sequence: [{a}]}}]}}]", False),
        ("parallel puis suite", f"[{{parallel: [{n}]}}, {a}]", True),
        ("script qui notifie, puis action", f"[{{action: script.alerter}}, {a}]", True),
        ("deux scripts intermédiaires", f"[{{action: script.relayer}}, {a}]", True),
        ("action, puis script qui notifie", f"[{a}, {{action: script.alerter}}]", False),
        ("script qui ne notifie pas", f"[{{action: script.armer}}, {a}]", False),
        ("script à alerte détachée", f"[{{action: script.detacher}}, {a}]", False),
        ("notification détachée", f"[{d}, {a}]", False),
        ("notification détachée ensuite", f"[{n}, {d}]", False),
        ("autre script détaché ensuite",
         f"[{n}, {{action: script.turn_on, target: {{entity_id: script.armer}}}}]", True),
        ("cible mixte ensuite", f"[{n}, {{action: script.turn_on, target: {{entity_id: "
                                f"[script.notification_envoyer, script.armer]}}}}]", True),
    ]
    relais = scripts_qui_notifient({nom: yaml.load(etapes, _Loader) for nom, etapes in {
        "alerter": f"[{{if: [], then: [{n}]}}]", "relayer": "[{action: script.alerter}]",
        "armer": f"[{a}]", "detacher": f"[{d}]"}.items()})
    echecs = []
    for nom, etapes, attendu in cas:
        for forme in (f"- {{id: '1', action: {etapes}}}", f"s: {{sequence: {etapes}}}"):
            if bool(ecarts_ordre(forme, relais)[1]) != attendu:
                echecs.append(f"{nom} — {forme}")
    for e in echecs:
        print(f"  • selftest T7 : {e}")
    print("❌ selftest KO" if echecs else f"✅ selftest T7 : {len(cas)} cas, 2 formes")
    return 1 if echecs else 0


# ---------------------------------------------------------------------------
# Registre des tests
# ---------------------------------------------------------------------------

TESTS = [
    test_titre_commence_par_emoji,
    test_separateur_normatif,
    test_titre_sans_formulation_evenementielle,
    test_absence_reference_temporelle,
    test_unicite_notification_id,
    test_titre_mobile_commence_par_emoji,
    test_agir_puis_notifier,
]

# ---------------------------------------------------------------------------
# Point d'entrée
# ---------------------------------------------------------------------------

if __name__ == "__main__":
    if "--selftest" in sys.argv[1:]:
        sys.exit(selftest())

    print("Arsenal — Validation contractuelle : Notifications (transverse)\n")

    for test_fn in TESTS:
        test_fn()

    if ERRORS:
        print("\n❌ CONTRAT NOTIFICATIONS NON CONFORME\n")
        for err in ERRORS:
            print(f"  • {err}")
        sys.exit(1)
    else:
        print("\n✅ CONTRAT NOTIFICATIONS CONFORME")
