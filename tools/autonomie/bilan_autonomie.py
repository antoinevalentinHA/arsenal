#!/usr/bin/env python3
# ==========================================================
# 🧠 ARSENAL — OUTIL HORS LIGNE : bilan d'autonomie
# ----------------------------------------------------------
# 🎯 RÔLE
#   Lire une COPIE de la base du recorder (sauvegarde Home
#   Assistant) et dresser, par chaîne de remédiation, le bilan
#   de ce qu'Arsenal a réellement traité seul : épisodes,
#   durées, tentatives, retours constatés, inhibitions sans
#   reprise, blocages, récidives, interventions par un compte.
#
# 📐 SOURCES — architecture/03_doctrines/solvabilite_probatoire.md
#   L'outil n'exige aucune instrumentation. Il lit ce que le
#   recorder conserve déjà (R-L2-1) :
#     - `call_service`  : écritures des compteurs et des timers,
#                         actions, appels au script canon ;
#     - `logbook_entry` : lignes du journal de l'action canon
#                         et du journal N2 ;
#     - `states`        : entités de la liste blanche seulement
#                         (coupure secteur, Internet, témoins).
#   Le contexte (`context_id_bin`) relie une action, son
#   résultat et sa ligne de journal.
#
# 🚫 CE QUE LE BILAN NE DIT PAS
#   - Un retour constaté juste après une action est une
#     ASSOCIATION TEMPORELLE. Il ne prouve ni que l'action l'a
#     provoqué, ni quelle était la cause (R-Z2M-6).
#   - Une absence de trace n'est pas une preuve d'absence
#     (R-VERDICT-1).
#
# 🔒 CONFIDENTIALITÉ
#   La sortie ne contient ni identifiant d'entrée, ni compte,
#   ni texte de notification, ni nom d'entité. Les dates ne
#   sortent qu'avec --episodes (usage local, à ne pas versionner).
#
# 🔒 INNOCUITÉ
#   Ouverture SQLite en lecture seule. Une base vivante ou une
#   copie incomplète (fichier -shm, journal non vide) est
#   refusée. --json n'écrase jamais un fichier existant.
#
# ▶️ USAGE — voir README.md
#   python bilan_autonomie.py <copie.db> [--json f] [--episodes]
#   Codes retour : 0 bilan produit · 2 base illisible ou refusée.
# ==========================================================
"""Bilan d'autonomie d'Arsenal à partir d'une copie de la base du recorder."""

from __future__ import annotations

import argparse
import bisect
import json
import math
import re
import sqlite3
import statistics
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path

SCHEMA_VERIFIE = 53  # Home Assistant 2026.10
SCHEMA_MINIMAL = 37  # table event_types

SCRIPT_CANON = "script.resilience_integration_recover"
ACTIONS = {"homeassistant.reload_config_entry", "hassio.addon_restart"}
SECTEUR = "binary_sensor.coupure_secteur"
SECTEUR_LATCH = "input_boolean.panne_secteur_active"
INTERNET = "binary_sensor.internet_disponible"
CAMPAGNE_BOX = "input_boolean.reboot_box_en_cours"

PLAFOND = 5
DELAI_WAN_S = 600        # delay_off 5 min du contexte WAN, plus marge
FENETRE_PONCTUELLE_S = 600
RECIDIVE_S = 86400
PANNE_TEMOIN_MIN_S = 900
DEMARRAGE_S = 600
EFFECTIF_MIN = 5
# Relance inhibée PERDUE : incident encore présent plus de 15 min après la levée
# de la garde, sans aucune tentative (10 min pour un report, plus 5 de marge).
PERTE_S = 900
LEVEE_WAN_S = 300        # delay_off de binary_sensor.contexte_wan_indisponible
EN_COURS_S = 3600        # transaction sans verdict : en cours si armée depuis moins


# ----------------------------------------------------------
# Catalogue — confronté au dépôt par tests/test_bilan_autonomie.py
# ----------------------------------------------------------
@dataclass(frozen=True)
class Chaine:
    """Chaîne à compteur : tentative = écriture > 0, clôture = écriture de 0."""

    nom: str
    compteur: str
    timer: str
    canon: bool = True
    wan: bool = False
    # Entités du périmètre déjà inscrites au recorder : elles datent la panne
    # indépendamment de la remédiation.
    temoins: tuple[str, ...] = ()


@dataclass(frozen=True)
class Campagne:
    """Remédiation à drapeau : on = ouverture, off = clôture, compteur = essais."""

    nom: str
    drapeau: str
    compteur: str
    plafond: int | None = None


def _c(nom: str, racine: str, **kw) -> Chaine:
    return Chaine(nom, f"input_number.{racine}_reload_tentatives",
                  f"timer.{racine}_reload_backoff", **kw)


CHAINES = (
    _c("Netatmo", "netatmo", wan=True,
       temoins=("sensor.pression_chambre_enfants", "sensor.temperature_bobst",
                "sensor.temperature_komori", "sensor.temperature_media")),
    _c("Airstage", "airstage", temoins=("switch.clim_power",)),
    _c("Overkiz", "overkiz", wan=True,
       temoins=("sensor.petite_maison_modbuslink_1_2_electric_energy_consumption",)),
    _c("SwitchBot BLE", "switchbot_ble",
       temoins=("sensor.temperature_cave", "sensor.temperature_garage",
                "sensor.temperature_sdb_enfants")),
    _c("SwitchBot Cloud", "switchbot_cloud", wan=True,
       temoins=("sensor.temperature_stock_pf", "sensor.temperature_stock_carton",
                "sensor.temperature_direction", "sensor.temperature_compta")),
    _c("Synology", "synology"),
    _c("HomeKit Station Enfants", "homekit_station_enfants",
       temoins=("sensor.co2_chambre_enfants", "sensor.co2_chambre_parents",
                "sensor.co2_sejour", "sensor.co2_petite_maison")),
    _c("HomeKit Station Salle de Jeux", "homekit_station_salle_de_jeux",
       temoins=("sensor.co2_salle_de_jeux", "sensor.co2_entree")),
    _c("HomeKit Prise Control", "homekit_prise_control"),
    Chaine("Zigbee2MQTT", "input_number.zigbee_reload_tentatives",
           "timer.zigbee2mqtt_reload_backoff", canon=False),
)

CAMPAGNES = (
    Campagne("Réseau — redémarrage de la box", CAMPAGNE_BOX, "counter.reboot_box_tentatives"),
    Campagne("Climatisation — exécution", "input_boolean.clim_execution_echec",
             "counter.clim_execution_retry_count", plafond=3),
)

# Reprises transactionnelles : leurs jalons sont des messages déjà émis.
TRANSACTIONS = ("ECS", "Chauffage")
_TRANSACTION = re.compile(r"^(ECS|Chauffage) retry (arme|bloque|declenche|annule|epuise)\b")
_TRANSACTION_OK = "Retry transactionnel reussi"

# Gestes de réparation reconnus. Tout autre appel d'un compte est ignoré :
# c'est l'usage normal de la maison.
INTERVENTIONS = {
    "homeassistant.reload_config_entry": "rechargement d'intégration",
    "homeassistant.restart": "redémarrage de Home Assistant",
    "homeassistant.stop": "redémarrage de Home Assistant",
    "hassio.addon_restart": "redémarrage d'add-on",
    "hassio.addon_start": "redémarrage d'add-on",
    "hassio.addon_stop": "redémarrage d'add-on",
    "hassio.host_reboot": "redémarrage de l'hôte",
    "hassio.host_shutdown": "redémarrage de l'hôte",
    "automation.trigger": "automatisation déclenchée à la main",
    "script.redemarrer_box": "redémarrage de la box",
    "script.reboot_netatmo": "coupure d'alimentation d'un équipement",
}
_ETAT_INTERNE = {c.compteur for c in CHAINES} | {c.timer for c in CHAINES} | {
    x for c in CAMPAGNES for x in (c.drapeau, c.compteur)}
ETAT_INTERNE = "correction d'un état interne de remédiation"

# Préfiltre sur le texte brut : évite de décoder tous les appels de la maison.
_UTILE = re.compile("|".join(
    [re.escape(x) for x in sorted(_ETAT_INTERNE | {SECTEUR_LATCH} | {
        s for s in INTERVENTIONS if s.startswith("script.")})]
    + [r'"service":\s*"(?:%s)"' % "|".join(sorted(
        {s.split(".")[1] for s in INTERVENTIONS} | {SCRIPT_CANON.split(".")[1]})),
       r"\b(?:ECS|Chauffage) retry ", _TRANSACTION_OK]))
_CLE = re.compile(r"(\w+)=(\S*)")


# ----------------------------------------------------------
# Lecture
# ----------------------------------------------------------
class BaseRefusee(Exception):
    """La base ne peut pas être lue sans risque ou sans erreur."""


@dataclass
class Evt:
    ts: float
    ctx: bytes | None
    compte: bytes | None
    service: str                      # "domaine.service" ou type d'événement
    donnees: dict
    entites: frozenset[str] = frozenset()
    rang: int = 0                     # ordre d'écriture : départage deux faits de même date


@dataclass
class Base:
    evts: list[Evt]
    journal: list[Evt]                # lignes logbook_entry (clé=valeur)
    demarrages: list[float]
    arrets: list[float]
    arrets_brutaux: int
    debut: float
    fin: float
    schema: int | None
    etats: dict[str, list[tuple[float, str]]]
    par_ctx: dict[bytes, list[Evt]] = field(default_factory=lambda: defaultdict(list))

    def __post_init__(self) -> None:
        for e in self.evts:
            if e.ctx:
                self.par_ctx[e.ctx].append(e)

    def meme_contexte(self, e: Evt) -> list[Evt]:
        return self.par_ctx[e.ctx] if e.ctx else [e]

    def etat(self, entite: str, ts: float) -> str | None:
        serie = self.etats.get(entite) or []
        i = bisect.bisect_right(serie, (ts, "\uffff"))
        return serie[i - 1][1] if i else None


def ouvrir(chemin: str | Path) -> sqlite3.Connection:
    p = Path(chemin).resolve()        # lien suivi : les voisins sont ceux du vrai fichier
    if not p.is_file():
        raise BaseRefusee(f"fichier introuvable : {Path(chemin).name}")
    # -shm n'existe que tant qu'une base est ouverte ; une sauvegarde l'exclut.
    voisins = {s: p.with_name(p.name + s) for s in ("-shm", "-wal", "-journal")}
    if voisins["-shm"].exists() or any(
            voisins[s].exists() and voisins[s].stat().st_size for s in ("-wal", "-journal")):
        raise BaseRefusee(
            "base vivante ou copie incomplète (fichier -shm ou journal non vide à côté). "
            "Fournir la base extraite d'une sauvegarde Home Assistant, ou intégrer d'abord "
            "le fichier -wal à la copie (voir README).")
    # immutable : ni verrou, ni fichier créé à côté de la base.
    conn = sqlite3.connect(p.as_uri() + "?mode=ro&immutable=1", uri=True)
    conn.execute("PRAGMA query_only=ON")
    return conn


def _entites(donnees: dict) -> frozenset[str]:
    v = donnees.get("entity_id")
    if isinstance(v, str):
        return frozenset(x.strip() for x in v.split(","))
    return frozenset(v) if isinstance(v, list) else frozenset()


def lire(conn: sqlite3.Connection) -> Base:
    try:
        schema = conn.execute("SELECT max(schema_version) FROM schema_changes").fetchone()[0]
        if schema is not None and schema < SCHEMA_MINIMAL:
            raise BaseRefusee(f"schéma {schema} antérieur à {SCHEMA_MINIMAL} : non pris en charge")
        brut = conn.execute(
            """SELECT t.event_type, e.time_fired_ts, e.context_id_bin, e.context_user_id_bin, d.shared_data
               FROM events e JOIN event_types t ON t.event_type_id = e.event_type_id
               LEFT JOIN event_data d ON d.data_id = e.data_id
               WHERE t.event_type IN ('call_service','logbook_entry','homeassistant_start','homeassistant_stop')
               ORDER BY e.time_fired_ts, e.event_id""")
        evts, journal, demarrages, arrets = [], [], [], []
        for typ, ts, ctx, compte, data in brut:
            if ts is None:
                continue
            if typ == "homeassistant_start":
                demarrages.append(ts)
            elif typ == "homeassistant_stop":
                arrets.append(ts)
            elif typ == "logbook_entry":
                if data and "=" in data:
                    d = _json(data)
                    journal.append(Evt(ts, ctx, compte, typ, dict(_CLE.findall(str(d.get("message", ""))))
                                       | {"_message": str(d.get("message", ""))}))
            elif data and _UTILE.search(data):
                d = _json(data)
                s = d.get("service_data")
                s = s if isinstance(s, dict) else {}
                evts.append(Evt(ts, ctx, compte, f"{d.get('domain')}.{d.get('service')}",
                                s, _entites(s), len(evts)))
        debut, fin = conn.execute("SELECT min(time_fired_ts), max(time_fired_ts) FROM events").fetchone()
        voulus = {SECTEUR, INTERNET} | {t for c in CHAINES for t in c.temoins}
        etats: dict[str, list[tuple[float, str]]] = {}
        for ent in sorted(voulus):
            serie = conn.execute(
                """SELECT s.last_updated_ts, s.state FROM states s
                   JOIN states_meta m ON m.metadata_id = s.metadata_id
                   WHERE m.entity_id = ? AND s.last_updated_ts IS NOT NULL
                   ORDER BY s.last_updated_ts, s.state_id""", (ent,)).fetchall()
            condense: list[tuple[float, str]] = []
            for ts, st in serie:
                st = "unavailable" if st is None else st
                if ent.startswith("sensor."):
                    st = st if st in ("unavailable", "unknown") else "ok"
                if not condense or condense[-1][1] != st:
                    condense.append((ts, st))
            etats[ent] = condense
        brutaux = conn.execute("SELECT count(*) FROM recorder_runs WHERE closed_incorrect").fetchone()[0]
    except sqlite3.DatabaseError as err:
        raise BaseRefusee(f"base illisible : {err}") from err
    return Base(evts, journal, demarrages, arrets, brutaux, debut or 0.0, fin or 0.0, schema, etats)


def _mot(texte: str) -> str:
    """Mot-clé du journal, jamais un texte libre : rien d'autre ne passe en sortie."""
    return texte if re.fullmatch(r"[a-z_]{1,40}", texte) else "autre"


def _json(texte: str) -> dict:
    try:
        d = json.loads(texte)
    except ValueError:
        return {}
    return d if isinstance(d, dict) else {}


# ----------------------------------------------------------
# Chaînes à compteur
# ----------------------------------------------------------
@dataclass
class Tentative:
    ts: float
    ctx: bytes | None
    n: int
    action_ts: float
    par_compte: bool
    rang: int = 0
    issue: str = "sans_verdict"       # retour_fenetre | echec | interrompue | en_cours | sans_verdict
    verdict_ts: float | None = None


@dataclass
class Episode:
    debut: float
    tentatives: list[Tentative] = field(default_factory=list)
    fin: float | None = None
    # retour_fenetre  : retour constaté pendant l'attente qui suit l'action
    # retour_hors     : retour constaté entre deux tentatives ou après blocage
    # remise_manuelle : compteur remis à zéro par un compte
    # a_tort          : refermé par la chaîne, tous les témoins étant indisponibles
    cloture: str = "ouvert"
    cloture_non_mesurable: bool = False   # aucun témoin ne dit si l'équipement répondait
    bloque: bool = False
    # Plafond atteint sans verdict : la 5e tentative a été coupée, le blocage
    # n'a donc jamais été notifié.
    bloque_en_silence: bool = False
    tronque: bool = False             # commencé avant la base
    interventions: int = 0


def _valeur(e: Evt) -> float | None:
    try:
        return float(e.donnees.get("value"))
    except (TypeError, ValueError):
        return None


def _qualifier(base: Base, ch: Chaine, t: Tentative) -> None:
    """Verdict d'une tentative, lu dans SON contexte d'exécution."""
    suite = [e for e in (base.par_ctx.get(t.ctx, []) if t.ctx else []) if e.rang >= t.rang]
    actions = [e.ts for e in suite if e.service in ACTIONS]
    if actions:
        t.action_ts = actions[-1]
    vu = False
    for e in suite:
        if e.service == "input_number.set_value" and ch.compteur in e.entites:
            if vu and _valeur(e) == 0:
                t.issue, t.verdict_ts = "retour_fenetre", e.ts
                return
            vu = True
        elif vu and ch.timer in e.entites and e.service in ("timer.start", "timer.cancel"):
            t.issue, t.verdict_ts = "echec", e.ts
            # pas de retour : l'annulation du timer précède la remise à zéro
    if t.issue == "echec":
        return
    if any(t.ts <= a <= t.ts + 900 for a in base.arrets) or (
            base.arrets_brutaux and any(t.ts < d <= t.ts + 3600 for d in base.demarrages)):
        t.issue = "interrompue"
    elif base.fin - t.ts < 600:
        t.issue = "en_cours"


def episodes(base: Base, ch: Chaine) -> list[Episode]:
    sortie: list[Episode] = []
    ouvert: Episode | None = None
    for e in base.evts:
        if e.service != "input_number.set_value" or ch.compteur not in e.entites:
            continue
        v = _valeur(e)
        if v is None:
            continue
        if v > 0:
            if ouvert is None:
                ouvert = Episode(e.ts, tronque=v > 1)
                sortie.append(ouvert)
            t = Tentative(e.ts, e.ctx, int(v), e.ts, e.compte is not None, e.rang)
            _qualifier(base, ch, t)
            ouvert.tentatives.append(t)
            if v >= PLAFOND and t.issue in ("echec", "interrompue", "sans_verdict"):
                ouvert.bloque = True
                ouvert.bloque_en_silence = t.issue != "echec"
        elif ouvert is not None:
            dernier = ouvert.tentatives[-1]
            if dernier.ctx is not None and e.ctx == dernier.ctx:
                ouvert.cloture = "retour_fenetre"
            elif e.compte is not None:
                ouvert.cloture = "remise_manuelle"
            else:
                ouvert.cloture = "retour_hors"
            if ouvert.cloture != "remise_manuelle":
                vus = {base.etat(t, e.ts) for t in ch.temoins}
                if vus == {"unavailable"}:
                    ouvert.cloture = "a_tort"
                else:                 # vrai aussi sans aucun témoin
                    ouvert.cloture_non_mesurable = vus <= {None, "unknown", "unavailable"}
            ouvert.fin, ouvert = e.ts, None
    return sortie


def clotures_a_tort(eps: list[Episode], mesurable: bool = True) -> dict:
    """Épisodes refermés par la chaîne, tous ses témoins étant indisponibles. None : non mesurable."""
    par_chaine = [e for e in eps if e.fin is not None and e.cloture != "remise_manuelle"]
    muettes = sum(e.cloture_non_mesurable for e in par_chaine)
    if muettes and muettes == len(par_chaine):
        mesurable = False
    return {"clotures_a_tort": sum(e.cloture == "a_tort" for e in par_chaine) if mesurable else None,
            "clotures_non_mesurables": muettes}


def cloture_sans_debut(base: Base, ch: Chaine) -> bool:
    """La base ne montre que la fin d'un épisode : clôture journalisée, aucune tentative avant."""
    fins = {e.ctx for e in base.journal if e.ctx and e.donnees.get("issue") in ("episode_clos", "succes")}
    for e in base.evts:
        if e.service == "input_number.set_value" and ch.compteur in e.entites:
            if (_valeur(e) or 0) > 0:
                return False
            if e.ctx in fins:
                return True
    return False


def _backoff_actif(base: Base, ch: Chaine, appel: Evt) -> bool:
    fin = None
    for e in base.evts[:appel.rang]:
        if ch.timer in e.entites:
            if e.service == "timer.start":
                m = re.fullmatch(r"(\d+):(\d+):(\d+)", str(e.donnees.get("duration", "")))
                fin = e.ts + (int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else 0)
            elif e.service in ("timer.cancel", "timer.finish"):
                fin = None
    return fin is not None and fin > appel.ts


def _drapeau(base: Base, entite: str, ts: float) -> bool:
    actif = False
    for e in base.evts:
        if e.ts > ts:
            break
        if entite in e.entites and e.service in ("input_boolean.turn_on", "input_boolean.turn_off"):
            actif = e.service.endswith("on")
    return actif


def _periodes(serie: list[tuple[float, str]], actif: str, prolonge: float = 0.0) -> list[tuple[float, float]]:
    """Intervalles où la série vaut `actif`, prolongés ; sans fin si l'état dure encore."""
    sortie, debut = [], None
    for ts, etat in serie:
        if etat == actif and debut is None:
            debut = ts
        elif etat != actif and debut is not None:
            sortie.append((debut, ts + prolonge))
            debut = None
    return sortie + ([(debut, math.inf)] if debut is not None else [])


def gardes(base: Base, ch: Chaine) -> list[list[float]]:
    """Périodes sous garde. Une levée de moins de 15 min ne sépare pas deux périodes."""
    def drapeau(entite: str) -> list[tuple[float, str]]:
        return [(e.ts, e.service.rpartition("_")[2]) for e in base.evts if entite in e.entites
                and e.service in ("input_boolean.turn_on", "input_boolean.turn_off")]

    periodes = _periodes(base.etats.get(SECTEUR) or [], "on") + _periodes(drapeau(SECTEUR_LATCH), "on")
    if ch.wan:
        internet = [(ts, "on" if etat == "on" else "coupe") for ts, etat in base.etats.get(INTERNET) or []]
        periodes += _periodes(internet, "coupe", LEVEE_WAN_S)
        periodes += _periodes(drapeau(CAMPAGNE_BOX), "on", LEVEE_WAN_S)
    fusion: list[list[float]] = []
    for debut, fin in sorted(periodes):
        if fusion and debut - fusion[-1][1] < PERTE_S:
            fusion[-1][1] = max(fusion[-1][1], fin)
        else:
            fusion.append([debut, fin])
    return fusion


def _panne_franche(base: Base, ch: Chaine, ts: float) -> bool:
    return bool(ch.temoins) and all(base.etat(t, ts) == "unavailable" for t in ch.temoins)


def appels_sans_suite(base: Base, ch: Chaine) -> list[dict]:
    """Appels au script canon qui n'ont produit aucune tentative.

    Le script n'écrit pas ce motif : il est INFÉRÉ des états voisins, sauf si une
    ligne de journal du même contexte le donne (`issue=inhibee motif=…`).

    `verdict` d'un appel arrêté par une garde (secteur, Internet) :
      - perte       : incident encore présent plus de PERTE_S après la levée de la
                      garde, sans aucune tentative ;
      - indetermine : incident ou garde non observables, ou base finie trop tôt ;
      - None        : relance ou retour constaté avant cette échéance.
    L'incident est observable après un appel `attempt` (un axe ou l'échéance du
    backoff l'a déclenché) ou dans un épisode ouvert, jusqu'au prochain `reset`.
    Un appel `reprise` sans épisode n'en dit rien : seuls les témoins le font.
    La règle ne lit pas le timer : que le script reporte ou non une relance
    inhibée, deux bases se comparent avec la même définition.
    """
    if not ch.canon:
        return []
    ecritures = [e for e in base.evts
                 if e.service == "input_number.set_value" and ch.compteur in e.entites]
    lignes = {e.ctx: e.donnees for e in base.journal if e.ctx and "issue" in e.donnees}
    appels = [e for e in base.evts if e.service == SCRIPT_CANON
              and str(e.donnees.get("notify_title_prefix", "")).strip('"') == ch.nom]
    fins_d_attente = sorted(ecritures + [e for e in appels if e.donnees.get("op") == "reset"],
                            key=lambda e: e.rang)
    sous_garde = gardes(base, ch)
    sortie = []
    for a in appels:
        op = a.donnees.get("op")
        if op not in ("attempt", "reprise"):
            continue
        if any(e.ctx == a.ctx and e.rang > a.rang for e in ecritures if e.ctx):
            continue
        avant = [_valeur(e) or 0 for e in ecritures if e.rang < a.rang]
        n = avant[-1] if avant else 0
        ligne = lignes.get(a.ctx, {})
        if ligne.get("issue") in ("inhibee", "refus_anomalie_domaine"):
            motif, prouve = _mot(ligne.get("motif") or ligne["issue"]), True
        elif n >= PLAFOND:
            motif, prouve = "plafond", False
        elif base.etat(SECTEUR, a.ts) == "on" or _drapeau(base, SECTEUR_LATCH, a.ts):
            motif, prouve = "panne_secteur", False
        elif ch.wan and (_drapeau(base, CAMPAGNE_BOX, a.ts)
                         or base.etat(INTERNET, a.ts) == "off"
                         or base.etat(INTERNET, a.ts - DELAI_WAN_S) == "off"):
            motif, prouve = "contexte_wan", False
        elif op == "reprise" and _backoff_actif(base, ch, a):
            motif, prouve = "backoff_actif", False
        elif op == "reprise" and n == 0:
            continue                  # réévaluation ordinaire au démarrage : aucun incident
        else:
            motif, prouve = "indetermine", False
        inhibe = ligne.get("issue") == "inhibee" or motif in ("panne_secteur", "contexte_wan")
        # Fin de l'attente : première tentative, ou retour constaté.
        fin = next((e.ts for e in fins_d_attente if e.rang > a.rang), None)
        echeance = next((f for d, f in sous_garde if d <= a.ts < f), a.ts) + PERTE_S
        verdict = None
        if (inhibe or motif == "indetermine") and not (fin is not None and fin <= echeance):
            present = op == "attempt" or n > 0 or (
                _panne_franche(base, ch, a.ts) and _panne_franche(base, ch, echeance))
            verdict = "perte" if inhibe and present and echeance <= base.fin else "indetermine"
        sortie.append({
            "ts": a.ts, "attente": sum(e.rang < a.rang for e in fins_d_attente), "motif": motif,
            "motif_prouve": prouve, "inhibe": inhibe, "verdict": verdict,
            "attente_s": None if fin is None else round(fin - a.ts),
        })
    return sortie


def clotures_sans_effet(base: Base, ch: Chaine) -> int:
    """Retours constatés (`op: reset`) que le script canon n'a pas exécutés.

    Le compteur reste alors ouvert malgré le retour : la chaîne s'use d'un
    incident à l'autre jusqu'au plafond (R-RECOV-2 non tenue).
    """
    return sum(1 for a in base.evts
               if a.service == SCRIPT_CANON and a.donnees.get("op") == "reset"
               and str(a.donnees.get("notify_title_prefix", "")).strip('"') == ch.nom
               and not any(ch.compteur in e.entites and _valeur(e) == 0
                           for e in base.meme_contexte(a) if e.rang > a.rang))


def pannes_temoins(base: Base, ch: Chaine) -> list[tuple[float, float | None]] | None:
    """Intervalles où TOUS les témoins enregistrés sont indisponibles, hors démarrages.

    None : non mesurable, aucun témoin déclaré ou un témoin sans donnée dans la base.
    """
    series = [base.etats.get(t) or [] for t in ch.temoins]
    if not series or not all(series):
        return None
    bornes = sorted({ts for s in series for ts, _ in s})
    sortie, debut = [], None
    for ts in bornes:
        ko = _panne_franche(base, ch, ts)
        if ko and debut is None:
            debut = ts
        elif not ko and debut is not None:
            sortie.append((debut, ts))
            debut = None
    if debut is not None:
        sortie.append((debut, None))
    return [(d, f) for d, f in sortie
            if (f or base.fin) - d >= PANNE_TEMOIN_MIN_S
            and not any(d - 60 <= x <= d + DEMARRAGE_S and f is not None and f <= x + DEMARRAGE_S
                        for x in base.demarrages)]


# ----------------------------------------------------------
# Campagnes à drapeau, transactions, N2, interventions
# ----------------------------------------------------------
def campagnes(base: Base, c: Campagne) -> list[Episode]:
    sortie: list[Episode] = []
    ouvert: Episode | None = None
    depuis_remise = 0                 # un budget rendu en cours d'épisode repart de zéro
    for e in base.evts:
        if c.drapeau in e.entites and e.service == "input_boolean.turn_on":
            if ouvert is None:
                ouvert = Episode(e.ts)
                sortie.append(ouvert)
        elif c.compteur in e.entites and e.service == "counter.reset":
            depuis_remise = 0
        elif c.compteur in e.entites:
            if e.service == "counter.increment":
                if ouvert is None:    # essai sans ouverture visible : elle précède la base
                    ouvert = Episode(e.ts, tronque=True)
                    sortie.append(ouvert)
                depuis_remise += 1
                ouvert.tentatives.append(Tentative(e.ts, e.ctx, len(ouvert.tentatives) + 1, e.ts, False))
                ouvert.bloque = ouvert.bloque or (
                    c.plafond is not None and depuis_remise >= c.plafond)
        elif c.drapeau in e.entites and e.service == "input_boolean.turn_off" and ouvert is not None:
            if e.compte is not None:
                ouvert.cloture = "remise_manuelle"
            elif not ouvert.tentatives:
                ouvert.cloture = "retour_hors"
            else:
                proche = e.ts - ouvert.tentatives[-1].ts <= FENETRE_PONCTUELLE_S
                ouvert.cloture = "retour_fenetre" if proche else "retour_hors"
            ouvert.fin, ouvert = e.ts, None
    return sortie


def transactions(base: Base) -> dict[str, dict]:
    """Jalons appariés dans l'ordre : un verdict ne solde que la transaction qui le précède."""
    compte: dict[str, Counter] = {t: Counter() for t in TRANSACTIONS}
    armee: dict[str, float] = {}

    def jalon(nom: str, mot: str, ts: float) -> None:
        compte[nom][mot] += 1
        if mot == "arme":
            compte[nom]["abandon"] += nom in armee
            armee[nom] = ts
        elif mot in ("annule", "reussi", "epuise") and armee.pop(nom, None) is None:
            compte[nom]["sans_debut"] += 1

    for e in base.evts:
        msg = str(e.donnees.get("message", ""))
        if e.service == "system_log.write" and (m := _TRANSACTION.match(msg.strip())):
            jalon(m[1], m[2], e.ts)
        elif e.service == "logbook.log" and msg.strip().startswith(_TRANSACTION_OK):
            if e.donnees.get("name") in compte:
                jalon(e.donnees["name"], "reussi", e.ts)
    for nom, ts in armee.items():
        compte[nom]["en_cours" if base.fin - ts < EN_COURS_S else "abandon"] += 1
    return {n: {
        "armees": c["arme"], "refusees": c["bloque"], "declenchees": c["declenche"],
        "annulees": c["annule"], "reussies": c["reussi"], "epuisees": c["epuise"],
        "abandonnees_sans_verdict": c["abandon"], "en_cours_en_fin_de_base": c["en_cours"],
        "commencees_avant_la_base": c["sans_debut"],
    } for n, c in compte.items()}


def n2(base: Base) -> dict:
    durees, essais, isoles, debut = [], 0, 0, None
    for e in base.journal:
        d = e.donnees
        if d.get("axe") != "n2":
            continue
        reel = d.get("essai") != "oui"
        if d.get("op") == "sonde" and d.get("issue") == "echec" and reel:
            isoles += 1
        elif d.get("op") == "transition" and d.get("vers") == "perdue":
            if reel:
                debut = e.ts
            else:
                essais += 1
        elif d.get("op") == "requalification":
            debut = debut or e.ts
        elif d.get("op") == "transition" and d.get("vers") == "verifiee" and debut is not None:
            durees.append(e.ts - debut)
            debut = None
    return {"pertes_reelles": len(durees) + (debut is not None), "perte_en_cours": debut is not None,
            "pertes_simulees": essais, "sondes_en_echec_reel": isoles, "duree_s": _resume(durees)}


def interventions(base: Base) -> list[tuple[float, str, bytes, bytes | None]]:
    """Gestes de réparation passés par un compte, un par contexte."""
    vus, sortie = set(), []
    for e in base.evts:
        if e.compte is None or (e.ctx is not None and e.ctx in vus):
            continue
        nature = INTERVENTIONS.get(e.service) or (ETAT_INTERNE if e.entites & _ETAT_INTERNE else None)
        if e.service == "script.turn_on":
            nature = next((INTERVENTIONS[x] for x in sorted(e.entites) if x in INTERVENTIONS), None)
        elif e.service == "automation.trigger" and not any(
                x.service in ACTIONS or x.entites & _ETAT_INTERNE for x in base.meme_contexte(e)):
            nature = None             # bouton de tableau de bord ordinaire
        if nature:
            vus.add(e.ctx)
            sortie.append((e.ts, nature, e.compte, e.ctx))
    return sortie


# ----------------------------------------------------------
# Bilan
# ----------------------------------------------------------
def _resume(valeurs: list[float]) -> dict | None:
    if not valeurs:
        return None
    return {"n": len(valeurs), "mediane": round(statistics.median(valeurs)), "max": round(max(valeurs))}


def _bilan_episodes(eps: list[Episode], gestes: list, fin_base: float) -> dict:
    for ep in eps:
        borne = ep.fin if ep.fin is not None else fin_base
        ep.interventions = sum(ep.debut <= g[0] <= borne for g in gestes)
    clos = [e for e in eps if e.fin is not None]
    recidives = sum(1 for a, b in zip(eps, eps[1:]) if a.fin is not None and b.debut - a.fin < RECIDIVE_S)
    return {
        "episodes": len(eps),
        "clos": len(clos),
        "clos_sans_intervention_visible": sum(
            e.interventions == 0 and e.cloture not in ("remise_manuelle", "a_tort") for e in clos),
        "ouverts_en_fin_de_base": len(eps) - len(clos),
        "bloques": sum(e.bloque for e in eps),
        "bloques_en_silence": sum(e.bloque_en_silence for e in eps),
        "recidives_24h": recidives,
        "retour_dans_la_fenetre_d_action": sum(e.cloture == "retour_fenetre" for e in clos),
        "retour_hors_fenetre": sum(e.cloture == "retour_hors" for e in clos),
        "remise_a_zero_manuelle": sum(e.cloture == "remise_manuelle" for e in clos),
        # sans durée connue : commencé avant la base, ou refermé à tort
        "duree_s": _resume([e.fin - e.debut for e in clos if not e.tronque and e.cloture != "a_tort"]),
        "commences_avant_la_base": sum(e.tronque for e in eps),
    }


def _exposition(eps: list[Episode], fin_base: float) -> dict:
    """Temps passé dans et hors fenêtre d'action : sert à comparer, pas à conclure."""
    dedans = dehors = 0.0
    retours_in = retours_out = 0
    for e in eps:
        duree = (e.fin if e.fin is not None else fin_base) - e.debut
        fen = sum(t.verdict_ts - t.action_ts for t in e.tentatives if t.verdict_ts)
        dedans += fen
        dehors += max(0.0, duree - fen)
        retours_in += e.cloture == "retour_fenetre"
        retours_out += e.cloture == "retour_hors"
    taux = None
    if retours_in + retours_out >= EFFECTIF_MIN and dedans > 0 and dehors > 0:
        taux = {"dans_la_fenetre_par_heure": round(retours_in / dedans * 3600, 3),
                "hors_fenetre_par_heure": round(retours_out / dehors * 3600, 3)}
    return {"minutes_dans_la_fenetre": round(dedans / 60, 1), "minutes_hors_fenetre": round(dehors / 60, 1),
            "taux_de_retour": taux,
            "lecture": "effectif insuffisant" if taux is None else "association temporelle, pas causalité"}


def bilan(base: Base) -> dict:
    gestes = interventions(base)
    chaines = {}
    for ch in CHAINES:
        eps = episodes(base, ch)
        tent = [t for e in eps for t in e.tentatives]
        sans_suite = appels_sans_suite(base, ch)
        # Une même attente peut être réévaluée plusieurs fois : la compter une fois, depuis
        # son premier appel. Une perte l'emporte sur un appel indéterminé.
        attentes: dict[int, list[dict]] = defaultdict(list)
        for s in sans_suite:
            if s["verdict"]:
                attentes[s["attente"]].append(s)
        pertes = [a for a in attentes.values() if any(s["verdict"] == "perte" for s in a)]
        pannes = pannes_temoins(base, ch)
        mesurable, pannes = pannes is not None, pannes or []
        essais_ts = [t.ts for t in tent]
        orphelines = [(d, f) for d, f in pannes
                      if not any(d <= t <= (f or base.fin) for t in essais_ts)
                      and not any(e.debut <= d <= (e.fin or base.fin) for e in eps)]
        # Déjà visibles dans les relances inhibées : à ne pas compter deux fois au total.
        inhibees = [(d, f) for d, f in orphelines
                    if any(s["inhibe"] and d <= s["ts"] <= (f or base.fin) for s in sans_suite)]
        detection = [min(vus) - d for d, f in pannes
                     if (vus := [t for t in essais_ts if d <= t <= (f or base.fin)])]
        r = _bilan_episodes(eps, gestes, base.fin)
        r |= clotures_a_tort(eps, any(base.etats.get(t) for t in ch.temoins))
        r["vus_seulement_a_leur_cloture"] = int(cloture_sans_debut(base, ch))
        r["tentatives"] = {
            "total": len(tent), **{k: sum(t.issue == k for t in tent) for k in
                                   ("retour_fenetre", "echec", "interrompue", "en_cours", "sans_verdict")},
            "lancees_par_un_compte": sum(t.par_compte for t in tent)}
        r["delai_action_retour_s"] = _resume(
            [t.verdict_ts - t.action_ts for t in tent if t.issue == "retour_fenetre"])
        r["comparaison"] = _exposition(eps, base.fin)
        r["appels_sans_suite"] = {
            "total": len(sans_suite), "par_motif": dict(Counter(s["motif"] for s in sans_suite)),
            "motif_infere": sum(not s["motif_prouve"] for s in sans_suite),
            "inhibes_sans_reprise": len(pertes), "inhibes_indetermines": len(attentes) - len(pertes),
            "attente_s": _resume([a[0]["attente_s"] for a in pertes if a[0]["attente_s"]])}
        r["clotures_sans_effet"] = clotures_sans_effet(base, ch) if ch.canon else 0
        r["temoin_sans_donnee"] = bool(ch.temoins) and not mesurable
        r["temoins"] = None if not mesurable else {
            "pannes_franches": len(pannes), "sans_aucune_tentative": len(orphelines),
            "dont_relance_inhibee": len(inhibees),
            "duree_s": _resume([(f or base.fin) - d for d, f in pannes]),
            "delai_panne_action_s": _resume(detection)}
        # Contrôle croisé : la même histoire racontée par le journal du script canon.
        if ch.canon:
            lignes = [e.donnees.get("issue") for e in base.journal
                      if e.donnees.get("_message", "").startswith(f"chaine={ch.nom} op=")]
            r["journal"] = dict(Counter(_mot(x) for x in lignes if x))
        r["_episodes"] = eps
        chaines[ch.nom] = r
    camp = {}
    for c in CAMPAGNES:
        eps = campagnes(base, c)
        r = _bilan_episodes(eps, gestes, base.fin)
        r["essais"] = sum(len(e.tentatives) for e in eps)
        r["_episodes"] = eps
        camp[c.nom] = r
    tous = [r for r in (*chaines.values(), *camp.values())]
    comptes = {g[2] for g in gestes}
    return {
        "base": {
            "jours_couverts": round((base.fin - base.debut) / 86400, 1),
            "schema": base.schema, "schema_verifie": base.schema == SCHEMA_VERIFIE,
            "demarrages_ha": len(base.demarrages), "arrets_propres": len(base.arrets),
            "arrets_non_propres": base.arrets_brutaux},
        "synthese": {
            "episodes": sum(r["episodes"] for r in tous),
            "clos_sans_intervention_visible": sum(r["clos_sans_intervention_visible"] for r in tous),
            **clotures_a_tort([e for r in chaines.values() for e in r["_episodes"]]),
            "ouverts_en_fin_de_base": sum(r["ouverts_en_fin_de_base"] for r in tous),
            "bloques": sum(r["bloques"] for r in tous),
            "bloques_en_silence": sum(r["bloques_en_silence"] for r in tous),
            "inhibes_sans_reprise": sum(
                r["appels_sans_suite"]["inhibes_sans_reprise"] for r in chaines.values()),
            "inhibes_indetermines": sum(
                r["appels_sans_suite"]["inhibes_indetermines"] for r in chaines.values()),
            "clotures_sans_effet": sum(r["clotures_sans_effet"] for r in chaines.values()),
            "pannes_franches_sans_tentative": sum(
                r["temoins"]["sans_aucune_tentative"] - r["temoins"]["dont_relance_inhibee"]
                for r in chaines.values() if r["temoins"]),
            "chaines_a_temoin_sans_donnee": sum(r["temoin_sans_donnee"] for r in chaines.values()),
            "commences_avant_la_base": sum(
                r["commences_avant_la_base"] + r.get("vus_seulement_a_leur_cloture", 0) for r in tous)},
        "chaines": chaines, "campagnes": camp, "transactions": transactions(base),
        "zigbee2mqtt_n2": n2(base),
        "interventions": {"total": len(gestes), "comptes_distincts": len(comptes),
                          "par_nature": dict(Counter(g[1] for g in gestes))},
        "limites": LIMITES,
    }


LIMITES = (
    "Clôture à tort : épisode refermé par la chaîne alors que tous ses témoins enregistrés étaient "
    "indisponibles. Elle n'est comptée ni comme un retour, ni dans « clos sans intervention visible », ni dans "
    "les durées. Non mesurable sans témoin. Si seul un équipement non enregistré est revenu, une clôture "
    "justifiée y tombe aussi. Les campagnes réseau et climatisation ne sont pas contrôlées.",
    f"Inhibé sans reprise : incident encore présent plus de {PERTE_S // 60} min après la levée de la garde, "
    "sans aucune tentative. Indéterminé : incident ou garde non observables dans la base, ou base finie "
    f"avant ces {PERTE_S // 60} min. Un arrêt de Home Assistant dans cet intervalle n'est pas décompté.",
    f"Levée de la garde Internet : estimée {LEVEE_WAN_S // 60} min après le retour d'Internet ou la fin de la "
    "campagne réseau. L'accès externe, qui la commande aussi, n'est pas enregistré.",
    "Les lignes de synthèse ne s'additionnent pas : un même incident peut figurer dans les épisodes et dans "
    "les relances inhibées. Les pannes franches déjà vues par une relance inhibée sont hors du total.",
    f"Transaction en cours en fin de base : armée moins de {EN_COURS_S // 3600} h avant la fin, sans verdict. "
    "Au-delà, elle est dite abandonnée.",
    "Une base copiée pendant que Home Assistant tourne, sans son fichier -wal, est acceptée mais ses dernières "
    "écritures manquent. Arrêter Home Assistant avant la copie, ou copier aussi le -wal (voir README).",
    "Retour dans la fenêtre d'action : association temporelle, jamais preuve de cause ni d'efficacité.",
    "Début d'épisode = première tentative. Le début réel de la panne n'est connu que par les témoins enregistrés.",
    "Motif d'un appel sans suite : inféré des états voisins, sauf ligne de journal explicite.",
    "Une intervention « par un compte » n'est pas forcément humaine (jeton d'application). "
    "Un rechargement depuis la page Intégrations, un redémarrage d'add-on depuis le superviseur "
    "et un geste physique ne laissent aucune trace.",
    "Un gel silencieux (valeurs figées, entité disponible) n'apparaît pas dans les témoins.",
)


# ----------------------------------------------------------
# Restitution
# ----------------------------------------------------------
def _d(s: float | None) -> str:
    if s is None:
        return "—"
    s = int(round(s))
    if s < 120:
        return f"{s} s"
    if s < 7200:
        return f"{s // 60} min"
    return f"{s / 3600:.1f} h"


def _r(r: dict | None) -> str:
    return "—" if not r else f"médiane {_d(r['mediane'])}, max {_d(r['max'])}"


def _tort(r: dict) -> str:
    n, muettes = r["clotures_a_tort"], r["clotures_non_mesurables"]
    if n is None:
        return "clôtures à tort : non mesurable" + (f" ({muettes} clôture(s))" if muettes else "")
    return f"clôtures à tort : {n}" + (f" (non mesurables : {muettes})" if muettes else "")


def texte(b: dict) -> str:
    x, s = b["base"], b["synthese"]
    L = [f"BILAN D'AUTONOMIE — {x['jours_couverts']} jours, schéma {x['schema']}"
         + ("" if x["schema_verifie"] else f" (outil vérifié sur {SCHEMA_VERIFIE})"),
         f"Home Assistant : {x['demarrages_ha']} démarrage(s), {x['arrets_non_propres']} arrêt(s) non propre(s)",
         "", f"Épisodes : {s['episodes']} — clos sans intervention visible : {s['clos_sans_intervention_visible']}"
         f" — {_tort(s)} — encore ouverts : {s['ouverts_en_fin_de_base']} — bloqués : {s['bloques']}"
         f" (dont {s['bloques_en_silence']} sans notification)",
         f"Inhibés sans reprise : {s['inhibes_sans_reprise']} (indéterminés : {s['inhibes_indetermines']})"
         f" — autres pannes franches sans aucune tentative : {s['pannes_franches_sans_tentative']}"
         f" — clôtures sans effet : {s['clotures_sans_effet']}"]
    if muets := [nom for nom, r in b["chaines"].items() if r["temoin_sans_donnee"]]:
        L.append(f"⚠ Pannes franches NON MESURÉES, un témoin est sans donnée : {', '.join(muets)}")
    if s["commences_avant_la_base"]:
        L.append(f"⚠ Épisodes commencés avant la base : {s['commences_avant_la_base']}, de durée inconnue")
    L.append("")
    for nom, r in (*b["chaines"].items(), *b["campagnes"].items()):
        sans = r.get("appels_sans_suite")
        tem = r.get("temoins")
        vus = r.get("vus_seulement_a_leur_cloture")
        if not (r["episodes"] or vus or r.get("clotures_sans_effet") or (sans and sans["total"])
                or (tem and tem["pannes_franches"])):
            continue
        L.append(f"■ {nom}")
        L.append(f"  épisodes {r['episodes']} (récidives < 24 h : {r['recidives_24h']}, bloqués : {r['bloques']},"
                 f" ouverts : {r['ouverts_en_fin_de_base']}) — durée {_r(r['duree_s'])}")
        if r["commences_avant_la_base"]:
            L.append(f"  ⚠ commencés avant la base : {r['commences_avant_la_base']}, exclus de la durée")
        if vus:
            L.append("  ⚠ un épisode de plus, vu seulement à sa clôture : non compté dans les épisodes")
        L.append(f"  retour dans la fenêtre d'action {r['retour_dans_la_fenetre_d_action']}, hors fenêtre "
                 f"{r['retour_hors_fenetre']}, remise à zéro manuelle {r['remise_a_zero_manuelle']}"
                 + (f" — {_tort(r)}" if "clotures_a_tort" in r else ""))
        if "tentatives" in r:
            t = r["tentatives"]
            L.append(f"  tentatives {t['total']} : {t['retour_fenetre']} suivie(s) d'un retour, {t['echec']} échec(s), "
                     f"{t['interrompue']} interrompue(s) — délai action → retour {_r(r['delai_action_retour_s'])}")
        else:
            L.append(f"  essais {r['essais']}")
        if sans and sans["total"]:
            m = ", ".join(f"{k} {v}" for k, v in sorted(sans["par_motif"].items()))
            L.append(f"  appels sans suite {sans['total']} ({m}) dont {sans['motif_infere']} motif(s) inféré(s) ; "
                     f"inhibés sans reprise {sans['inhibes_sans_reprise']}, attente {_r(sans['attente_s'])} ; "
                     f"indéterminés {sans['inhibes_indetermines']}")
        if r.get("clotures_sans_effet"):
            L.append(f"  ⚠ retours constatés sans remise à zéro du compteur : {r['clotures_sans_effet']}")
        if tem and tem["pannes_franches"]:
            L.append(f"  témoins : {tem['pannes_franches']} panne(s) franche(s), {tem['sans_aucune_tentative']} sans "
                     f"tentative (dont {tem['dont_relance_inhibee']} avec relance inhibée) — durée {_r(tem['duree_s'])}"
                     f" — panne → action {_r(tem['delai_panne_action_s'])}")
        L.append("")
    for nom, t in b["transactions"].items():
        if any(t.values()):
            L.append(f"■ {nom} — reprise transactionnelle : " + ", ".join(
                f"{k.replace('_', ' ')} {v}" for k, v in t.items() if v))
    z = b["zigbee2mqtt_n2"]
    L.append(f"■ Communication Zigbee2MQTT (N2) : {z['pertes_reelles']} perte(s) réelle(s), {z['pertes_simulees']} simulée(s), "
             f"{z['sondes_en_echec_reel']} sonde(s) en échec — durée {_r(z['duree_s'])}")
    i = b["interventions"]
    L.append(f"■ Interventions par un compte : {i['total']}" + "".join(
        f"\n  - {k} : {v}" for k, v in sorted(i["par_nature"].items())))
    L += ["", "Limites :", *(f"- {t}" for t in b["limites"])]
    return "\n".join(L)


def liste_episodes(b: dict) -> str:
    L = ["", "Épisodes datés, à l'heure de ce poste avec son décalage UTC (usage local, ne pas versionner) :"]
    for nom, r in (*b["chaines"].items(), *b["campagnes"].items()):
        for e in r["_episodes"]:
            L.append(f"  {datetime.fromtimestamp(e.debut).astimezone():%Y-%m-%d %H:%M %z}  {nom} — "
                     f"{len(e.tentatives)} tentative(s), {e.cloture}, durée {_d(e.fin - e.debut if e.fin else None)}"
                     + (" (commencé avant la base)" if e.tronque else "") + (", bloqué" if e.bloque else "")
                     + (f", {e.interventions} intervention(s)" if e.interventions else ""))
    return "\n".join(L)


def _public(b: dict) -> dict:
    if isinstance(b, dict):
        return {k: _public(v) for k, v in b.items() if not k.startswith("_")}
    return b


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("base", help="copie de la base (home-assistant_v2.db extraite d'une sauvegarde)")
    ap.add_argument("--json", help="écrire aussi le bilan en JSON")
    ap.add_argument("--episodes", action="store_true", help="ajouter la liste datée (usage local)")
    a = ap.parse_args(argv)
    try:
        if a.json:
            sortie = Path(a.json)
            if sortie.exists():
                raise BaseRefusee(f"{sortie.name} existe déjà : rien n'est écrasé")
            if sortie.name.endswith(("-wal", "-shm", "-journal")):
                raise BaseRefusee(f"{sortie.name} : nom réservé aux fichiers d'une base SQLite")
            if not sortie.parent.is_dir():
                raise BaseRefusee(f"dossier absent pour {sortie.name} : rien n'est écrit")
        conn = ouvrir(a.base)
        try:
            b = bilan(lire(conn))
        finally:
            conn.close()
    except (BaseRefusee, sqlite3.Error) as err:
        print(f"⛔ {err}", file=sys.stderr)
        return 2
    print(texte(b) + (liste_episodes(b) if a.episodes else ""))
    if a.json:
        Path(a.json).write_text(json.dumps(_public(b), ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
