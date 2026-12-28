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


# --------------------------------------------------------------------------
# Campagne Internet (contrats pannes/internet 10 et 20) : timer.reboot_box est
# sa seule cadence. La campagne s'ouvre sur l'état, et une campagne active dont
# la cadence s'est perdue est reprise sans nouvelle coupure de la box.
# --------------------------------------------------------------------------

CAMPAGNE_INTERNET = {
    "10120000000022": ROOT / "11_automations/panne/internet/remediation_ouverture.yaml",
    "10120000000024": ROOT / "11_automations/panne/internet/remediation_cadence.yaml",
}

ENTITES = {
    "campagne": "input_boolean.reboot_box_en_cours",
    "acces": "binary_sensor.acces_externe",
    "secteur": "binary_sensor.panne_secteur_en_cours",
    "stable": "input_boolean.systeme_stable",
    "cycle": "script.cycle_alimentation_box",
    "timer": "timer.reboot_box",
    "prise": "switch.prise_box",
    "internet": "binary_sensor.internet_disponible",
    "compteur": "counter.reboot_box_tentatives",
}

# Campagne figée : panne en cours, campagne ouverte, plus aucune cadence.
CAMPAGNE_FIGEE = {ENTITES[nom]: etat for nom, etat in (
    ("campagne", "on"), ("acces", "off"), ("secteur", "off"), ("stable", "on"),
    ("cycle", "off"), ("timer", "idle"), ("prise", "on"), ("internet", "off"),
    ("compteur", "1"))}

# Âge du dernier changement d'état d'Internet, en minutes (clé du monde simulé).
AGE_INTERNET = "âge du signal Internet"
# Âge du dernier changement d'état de la prise, en secondes.
AGE_PRISE = "âge de la prise"

DELAIS_CANONIQUES = {0: "00:02:00", 1: "00:02:00", 2: "01:00:00", 3: "02:00:00",
                     4: "04:00:00", 5: "24:00:00", 6: "24:00:00"}


def _rendre(gabarit, monde, **variables):
    from datetime import datetime, timedelta
    from types import SimpleNamespace

    from jinja2 import Environment

    maintenant = datetime(2026, 1, 1)
    internet = ENTITES["internet"]

    class Etats:
        """`states('x.y')` et `states.binary_sensor.internet_disponible`."""

        binary_sensor = {internet.split(".")[1]: None if monde.get(internet) is None else (
            SimpleNamespace(state=monde[internet], last_changed=maintenant
                            - timedelta(minutes=monde.get(AGE_INTERNET, 60))))}
        switch = {ENTITES["prise"].split(".")[1]: SimpleNamespace(
            state=monde.get(ENTITES["prise"]),
            last_changed=maintenant - timedelta(seconds=monde.get(AGE_PRISE, 3600)))}

        def __call__(self, entite):
            return monde.get(entite, "unknown")

    moteur = Environment()
    moteur.filters["int"] = lambda valeur, defaut=0: int(valeur or defaut)
    return moteur.from_string(str(gabarit)).render(
        **variables,
        states=Etats(),
        now=lambda: maintenant,
        timedelta=timedelta,
        is_state=lambda e, v: monde.get(e, "unknown") == v,
    ).strip()


def _vraie(condition, monde, declencheur, **variables):
    if "enabled" in condition:
        raise ValueError(f"condition désactivable : {condition}")
    if condition.get("condition") == "trigger":
        return condition.get("id") == declencheur
    if condition.get("condition") == "state":
        return monde.get(condition.get("entity_id")) == condition.get("state")
    if condition.get("condition") == "template":
        return _rendre(condition["value_template"], monde, **variables) == "True"
    if condition.get("condition") == "or":
        return any(_vraie(c, monde, declencheur, **variables) for c in condition["conditions"])
    raise ValueError(f"condition non reconnue : {condition}")


def _jouer(actions, monde, declencheur):
    """Services appelés par une séquence, dans l'ordre ; le timer avec sa durée."""
    faits, variables = [], {}

    def vraie(condition):
        return _vraie(condition, monde, declencheur, **variables)

    def suite(etapes):
        """Faux si la séquence s'arrête."""
        for etape in etapes or []:
            if "choose" in etape:
                branche = next((b.get("sequence") for b in etape["choose"]
                                if all(map(vraie, b["conditions"]))), etape.get("default"))
                if not suite(branche):
                    return False
            elif "if" in etape:
                if not suite(etape.get("then" if all(map(vraie, etape["if"])) else "else")):
                    return False
            elif "stop" in etape:
                return False
            elif "condition" in etape:
                if not vraie(etape):
                    return False
            elif "variables" in etape:
                for nom, valeur in etape["variables"].items():
                    rendu = _rendre(valeur, monde, **variables)
                    variables[nom] = int(rendu) if rendu.isdigit() else rendu
            elif "action" in etape:
                service = etape["action"]
                if service == "counter.increment":
                    compteur = etape["target"]["entity_id"]
                    monde[compteur] = str(int(monde.get(compteur, 0)) + 1)
                if service == "timer.start":
                    service += " " + _rendre(etape["data"]["duration"], monde, **variables)
                faits.append(service)
            else:
                raise ValueError(f"étape non reconnue : {etape}")
        return True

    monde = dict(monde)
    suite(actions)
    return faits


def ecarts_campagne_internet(ouverture, cadence):
    """Écarts des deux automatisations à leurs contrats ; liste vide si conforme."""
    ecarts = []

    def tenu(automatisation, duree, **ecart):
        """Un déclencheur sur l'état, tenu `duree`, est-il vrai dans ce monde ?"""
        monde = {**CAMPAGNE_FIGEE, **{ENTITES.get(nom, nom): v for nom, v in ecart.items()}}
        return any(t.get("platform") == "template" and str(t.get("for")) == duree
                   and "enabled" not in t and _rendre(t["value_template"], monde) == "True"
                   for t in automatisation.get("trigger") or [])

    hors_panne = [{"acces": v} for v in ("on", "unknown", "unavailable")]
    hors_panne += [{"secteur": v} for v in ("on", "unknown", "unavailable")]
    hors_panne += [{"stable": "off"}]

    if not all(tenu(ouverture, "00:05:00", campagne="off", prise=v) for v in ("on", "unavailable")):
        ecarts.append("une panne dont le front a été manqué n'ouvre aucune campagne")
    if any(tenu(ouverture, "00:05:00", **{"campagne": "off", **ecart})
           for ecart in hors_panne + [{"campagne": "on"}, {"prise": "off"}]):
        ecarts.append("ouverture sur l'état hors panne avérée, ou prise coupée volontairement")

    if not all(tenu(cadence, "00:01:00", **ecart)
               for ecart in ({}, {"prise": "off"}, {"prise": "off", "timer": "active"})):
        ecarts.append("campagne figée, ou prise restée coupée, jamais reprise")
    if any(tenu(cadence, "00:01:00", **ecart)
           for ecart in hors_panne + [{"campagne": "off"}, {"timer": "active"}, {"cycle": "on"}]):
        ecarts.append("reprise sans campagne figée")

    # Nom d'accès seul en panne : Internet répond, ou ne manque que depuis le
    # démarrage de la box. Un signal illisible ou absent ne prouve rien.
    internet_perdu = [{"internet": v, AGE_INTERNET: age} for v, age in (
        ("off", 5), ("off", 600), ("unknown", 5), ("unavailable", 5), (None, 0))]
    internet_repond = [{"internet": v, AGE_INTERNET: age} for v, age in (
        ("on", 0), ("on", 600), ("off", 0), ("off", 4.9), ("unavailable", 4.9))]
    if (not all(tenu(cadence, "00:01:00", **ecart) for ecart in internet_perdu)
            or any(tenu(cadence, "00:01:00", **ecart) for ecart in internet_repond)):
        ecarts.append("cadence réarmée alors qu'Internet répond, ou jamais réarmée sans Internet")
    if not all(tenu(cadence, "00:01:00", prise="off", **ecart) for ecart in internet_repond):
        ecarts.append("prise restée coupée non rallumée tant qu'Internet n'est pas tenu pour perdu")

    def admis(declencheur, **ecart):
        monde = {**CAMPAGNE_FIGEE, **{ENTITES.get(nom, nom): v for nom, v in ecart.items()}}
        return all(_vraie(c, monde, declencheur) for c in cadence.get("condition") or [])

    if (not all(admis("echeance", **ecart) for ecart in internet_perdu)
            or any(admis("echeance", **ecart) for ecart in internet_repond)):
        ecarts.append("cycle N ≥ 2 alors qu'Internet répond, ou aucun cycle sans Internet")
    # Au-delà du cycle 2, les délais couvrent le démarrage de la box : l'état du
    # moment suffit. Compteur à 0, le cycle 1 n'a pas eu lieu : il est refait.
    for n, ecart, attendu in (
            [("2", {"internet": "off", AGE_INTERNET: 0}, True), ("5", {"internet": "unavailable", AGE_INTERNET: 0}, True)]
            + [("2", {"internet": "on", AGE_INTERNET: age}, False) for age in (0, 600)]
            + [("0", ecart, True) for ecart in internet_perdu + internet_repond]):
        if {tenu(cadence, "00:01:00", compteur=n, **ecart),
                admis("echeance", compteur=n, **ecart)} != {attendu}:
            ecarts.append(f"compteur à {n}, {ecart} : cadence {'refusée' if attendu else 'admise'}")
    if any(admis("echeance", **ecart) for ecart in hors_panne[:-1] + [{"campagne": "off"}]):
        ecarts.append("cycle N ≥ 2 sans campagne active ou hors panne avérée")
    if not all(admis("reprise", prise="off", **ecart) for ecart in internet_repond):
        ecarts.append("rallumage d'une prise restée coupée refusé quand Internet répond")
    if {t.get("platform"): t.get("id") for t in cadence.get("trigger") or []} != {
            "event": "echeance", "template": "reprise"}:
        ecarts.append("échéance et reprise non distinguées par leur id")
    if not any(t.get("event_type") == "timer.finished"
               and t.get("event_data") == {"entity_id": ENTITES["timer"]}
               for t in cadence.get("trigger") or [] if t.get("id") == "echeance"):
        ecarts.append("la cadence n'est plus portée par la fin de timer.reboot_box")

    compteur, prise = ENTITES["compteur"], ENTITES["prise"]
    debut = ["input_boolean.turn_on", "counter.reset", "persistent_notification.create",
             "script.cycle_alimentation_box"]
    for nom, age, suite in (
            ("cycle 1", 0, ["counter.increment", "timer.start 00:02:00", "script.notification_envoyer"]),
            ("cycle 1, coupure perdue", 3600, ["timer.start 00:02:00"])):
        faits = _jouer(ouverture.get("action"), {**CAMPAGNE_FIGEE, AGE_PRISE: age}, "")
        if faits != debut + suite:
            ecarts.append(f"{nom} : {faits} au lieu de {debut + suite}")
    for n in range(6):
        monde = {**CAMPAGNE_FIGEE, compteur: str(n)}
        delai = f"timer.start {DELAIS_CANONIQUES[n]}"
        suivant = f"timer.start {DELAIS_CANONIQUES[n + 1]}"
        attendus = (
            ("cycle normal", "echeance", monde, [
                "script.cycle_alimentation_box", "counter.increment", suivant,
                "script.notification_envoyer"]),
            ("reprise, prise alimentée", "reprise", monde, [delai]),
            ("reprise, prise coupée", "reprise", {**monde, prise: "off"}, [
                "switch.turn_on", "counter.increment", suivant]),
            ("prise coupée, cadence en cours", "reprise",
             {**monde, prise: "off", ENTITES["timer"]: "active"}, ["switch.turn_on"]),
        )
        for nom, declencheur, etats, attendu in attendus:
            faits = _jouer(cadence.get("action"), etats, declencheur)
            if faits != attendu:
                ecarts.append(f"{nom}, compteur à {n} : {faits} au lieu de {attendu}")
    return ecarts


# (automatisation, texte, remplacement) : chaque dégradation doit être refusée.
CAS_NEGATIFS_CAMPAGNE = {
    "ouverture sur le seul front": ("10120000000022", "platform: template", "platform: autre"),
    "ouverture pendant une panne secteur": (
        "10120000000022", "is_state('binary_sensor.panne_secteur_en_cours', 'off')", "true"),
    "ouverture sur accès inconnu": (
        "10120000000022", "is_state('binary_sensor.acces_externe', 'off')",
        "not is_state('binary_sensor.acces_externe', 'on')"),
    "prise coupée volontairement rallumée": (
        "10120000000022", "not is_state('switch.prise_box', 'off')", "true"),
    "aucune reprise": ("10120000000024", "platform: template", "platform: autre"),
    "reprise confondue avec une échéance": (
        "10120000000024", '"00:01:00"\n      id: reprise', '"00:01:00"\n      id: echeance'),
    "reprise qui coupe la box": (
        "10120000000024", "sequence: []", "sequence: [{action: script.cycle_alimentation_box}]"),
    "rallumage non compté": ("10120000000024", 'state: "active"', 'state: "idle"'),
    "reprise pendant un cycle": (
        "10120000000024", "is_state('script.cycle_alimentation_box', 'off')", "true"),
    "cycle N ≥ 2 sur le nom seul": (
        "10120000000024", "{{ n == 0 or internet is none or", "{{ true or"),
    "cadence réarmée sur le nom seul": (
        "10120000000024", "internet_perdu = n == 0 or internet is none or",
        "internet_perdu = true or"),
    "démarrage de la box pris pour une panne": (
        "10120000000024", "minutes=5 if n == 1", "minutes=2 if n == 1"),
    "échéance refusée après un redémarrage de Home Assistant": (
        "10120000000024", "minutes=5 if n == 1 else 0", "minutes=5"),
    "cycle 1 perdu, jamais refait": ("10120000000024", "n == 0 or internet", "internet"),
    "coupure perdue comptée et annoncée": (
        "10120000000022", "now() - prise.last_changed < timedelta(seconds=30)", "true"),
    "signal Internet illisible tenu pour bon": (
        "10120000000024", "internet.state != 'on'", "internet.state == 'off'"),
    "prise coupée laissée coupée si Internet répond": (
        "10120000000024", "(is_state('switch.prise_box', 'off')\n                or",
        "(is_state('switch.prise_box', 'off') and internet_perdu\n                or"),
    "cadence sourde à la fin du timer": (
        "10120000000024", "event_type: timer.finished", "event_type: timer.started"),
    "délai raccourci à la reprise": ("10120000000024", "cycle_en_cours <= 1", "cycle_en_cours <= 2"),
}


def test_internet_campaign_opens_and_resumes_on_state():
    import yaml

    textes = {}
    for identifiant, chemin in CAMPAGNE_INTERNET.items():
        if not chemin.is_file():
            add_error(f"Automatisation {identifiant} : fichier absent.")
            return
        textes[identifiant] = read_text(chemin)

    def ecarts(sources):
        lues = []
        for identifiant, texte in sources.items():
            lues += [a for a in yaml.safe_load(texte) if str(a.get("id")) == identifiant]
        if len(lues) != 2:
            return ["automatisation introuvable par son identifiant"]
        try:
            return ecarts_campagne_internet(*lues)
        except (KeyError, TypeError, ValueError) as erreur:
            return [f"forme non reconnue ({erreur!r})"]

    trouves = ecarts(textes)
    for ecart in trouves:
        add_error(f"Campagne Internet : {ecart}.")
    if trouves:
        return

    for nom, (identifiant, avant, apres) in CAS_NEGATIFS_CAMPAGNE.items():
        degrade = textes[identifiant].replace(avant, apres)
        if degrade == textes[identifiant]:
            add_error(f"Campagne Internet : cas négatif sans effet, à mettre à jour : {nom}.")
        elif not ecarts({**textes, identifiant: degrade}):
            add_error(f"Campagne Internet : dégradation acceptée à tort : {nom}.")

    print("✔ test_internet_campaign_opens_and_resumes_on_state "
          f"({len(CAS_NEGATIFS_CAMPAGNE)} cas négatifs)")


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
    "test_internet_campaign_opens_and_resumes_on_state",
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