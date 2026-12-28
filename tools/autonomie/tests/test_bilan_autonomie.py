"""Bilan d'autonomie : résultats connus, bases refusées, confidentialité, accord avec le dépôt.

Les jeux d'essai sont des bases fictives, au schéma réel du recorder.
"""
import hashlib
import json
import re
import shutil
import sqlite3
import sys
import time
from pathlib import Path

import pytest
import yaml

ICI = Path(__file__).resolve().parent
sys.path.insert(0, str(ICI.parent))
import bilan_autonomie as ba  # noqa: E402

DEPOT = Path(__file__).resolve().parents[3]


def _base(numero, dossier):
    """Base au schéma réel du recorder, reconstruite depuis le jeu d'essai relisible."""
    p = Path(dossier) / f"base_{numero}.db"
    c = sqlite3.connect(p)
    c.executescript((ICI / "jeu_essai" / f"scenario_{numero}.sql").read_text(encoding="utf-8"))
    c.close()
    return p


@pytest.fixture(scope="module")
def BASE1(tmp_path_factory):  # noqa: N802
    return _base(1, tmp_path_factory.mktemp("b1"))


@pytest.fixture(scope="module")
def BASE2(tmp_path_factory):  # noqa: N802
    return _base(2, tmp_path_factory.mktemp("b2"))


def bilan(chemin):
    conn = ba.ouvrir(chemin)
    try:
        return ba.bilan(ba.lire(conn))
    finally:
        conn.close()


def _temoins_revenus(base, dossier):
    """Copie du scénario 1 où les capteurs Netatmo reviennent après le redémarrage.

    Le scénario commande les binaires de retour sans remettre ces capteurs : restaurés
    `unavailable` au redémarrage, ils y restent, alors qu'il raconte un retour constaté.
    """
    p = Path(dossier) / "revenus.db"
    p.write_bytes(base.read_bytes())
    c = sqlite3.connect(p)
    n = c.execute("insert into states (metadata_id, state, last_updated_ts) "
                  "select s.metadata_id, '20', s.last_updated_ts + 350 from states s join states_meta m "
                  "using(metadata_id) where s.state = 'unavailable' and m.entity_id like 'sensor.%'").rowcount
    c.commit()
    c.close()
    assert n == 4
    return p


# --- résultats connus ----------------------------------------------------------------------
def test_scenario_1(BASE1, tmp_path):
    brut = bilan(BASE1)["chaines"]["Netatmo"]                   # capteurs jamais revenus : clôture à tort
    assert (brut["clotures_a_tort"], brut["clos_sans_intervention_visible"]) == (1, 2)
    b = bilan(_temoins_revenus(BASE1, tmp_path))
    n = b["chaines"]["Netatmo"]
    assert (n["clotures_a_tort"], n["clotures_non_mesurables"]) == (0, 3)
    assert (n["episodes"], n["clos"], n["bloques"], n["bloques_en_silence"]) == (5, 4, 1, 0)
    assert (n["retour_dans_la_fenetre_d_action"], n["retour_hors_fenetre"]) == (2, 2)
    assert n["tentatives"] == {"total": 11, "retour_fenetre": 2, "echec": 8, "interrompue": 1,
                               "en_cours": 0, "sans_verdict": 0, "lancees_par_un_compte": 0}
    assert n["appels_sans_suite"]["par_motif"] == {"contexte_wan": 1, "backoff_actif": 1}
    assert n["appels_sans_suite"]["inhibes_sans_reprise"] == 1
    assert 230 * 60 < n["appels_sans_suite"]["attente_s"]["max"] < 234 * 60
    assert n["clotures_sans_effet"] == 0
    assert n["clos_sans_intervention_visible"] == 3            # l'épisode bloqué a été repris par un compte
    # la même histoire, racontée par le journal du script canon
    assert n["journal"] == {"succes": 2, "echec": 7, "blocage_epuisement": 1, "episode_clos": 2}
    z = b["chaines"]["Zigbee2MQTT"]
    assert (z["episodes"], z["retour_dans_la_fenetre_d_action"], z["tentatives"]["total"]) == (1, 1, 1)
    r = b["campagnes"]["Réseau — redémarrage de la box"]
    assert (r["episodes"], r["essais"], r["clos"]) == (1, 2, 1)
    assert b["interventions"] == {"total": 1, "comptes_distincts": 1, "par_nature": {"rechargement d'intégration": 1}}
    assert b["base"]["schema_verifie"] is True


def test_scenario_2(BASE2):
    b = bilan(BASE2)
    z = b["chaines"]["Zigbee2MQTT"]
    assert (z["episodes"], z["bloques"], z["tentatives"]["echec"], z["retour_hors_fenetre"]) == (1, 1, 5, 1)
    n = b["chaines"]["Netatmo"]
    assert (n["bloques"], n["bloques_en_silence"], n["remise_a_zero_manuelle"]) == (1, 1, 1)
    assert n["clos_sans_intervention_visible"] == 0
    ble = b["chaines"]["SwitchBot BLE"]
    assert (ble["episodes"], ble["appels_sans_suite"]["par_motif"]) == (0, {"panne_secteur": 1})
    assert (ble["temoins"]["pannes_franches"], ble["temoins"]["sans_aucune_tentative"]) == (1, 1)
    assert ble["clotures_sans_effet"] == 1                     # reset demandé, compteur resté ouvert
    e = b["transactions"]["ECS"]
    assert (e["armees"], e["reussies"], e["epuisees"], e["abandonnees_sans_verdict"]) == (2, 1, 1, 0)


# --- innocuité, confidentialité ------------------------------------------------------------
def test_base_intacte_et_sortie_sans_donnee_personnelle(BASE1, tmp_path, capsys):
    copie = tmp_path / "copie.db"
    copie.write_bytes(BASE1.read_bytes())
    avant = hashlib.sha256(copie.read_bytes()).hexdigest()
    sortie = tmp_path / "bilan.json"
    assert ba.main([str(copie), "--json", str(sortie), "--episodes"]) == 0
    assert hashlib.sha256(copie.read_bytes()).hexdigest() == avant
    assert sorted(p.name for p in tmp_path.iterdir()) == ["bilan.json", "copie.db"]
    texte = capsys.readouterr().out + sortie.read_text(encoding="utf-8")
    brut = copie.read_bytes().decode("latin-1")
    conn = sqlite3.connect(f"file:{copie}?mode=ro", uri=True)
    comptes = {c.hex() for (c,) in conn.execute(
        "select distinct context_user_id_bin from events where context_user_id_bin is not null")}
    entrees = set(re.findall(r'"entry_id":"([^"]+)"', brut))
    conn.close()
    assert comptes and entrees and "destinataire_factice" in brut   # la base contient bien ces données
    for interdit in (*comptes, *entrees, "destinataire_factice", "relance en échec", "sensor.", "input_", "timer."):
        assert interdit not in texte, interdit
    # aucune date dans la sortie JSON
    assert not re.search(r"20\d\d-\d\d-\d\d|\b17\d{8}\b|\b18\d{8}\b", sortie.read_text(encoding="utf-8"))


def test_ecriture_impossible(BASE1):
    conn = ba.ouvrir(BASE1)
    with pytest.raises(sqlite3.OperationalError):
        conn.execute("delete from events")
    conn.close()


def test_aucun_fichier_ecrase(BASE1, tmp_path, capsys):
    """Même en désignant la base elle-même comme sortie JSON."""
    copie = tmp_path / "copie.db"
    copie.write_bytes(BASE1.read_bytes())
    assert ba.main([str(copie), "--json", str(copie)]) == 2
    assert "existe déjà" in capsys.readouterr().err
    assert copie.read_bytes() == BASE1.read_bytes()


@pytest.mark.parametrize("cas", ["absente", "wal", "shm", "journal", "texte", "sans_tables", "vieux_schema"])
def test_bases_refusees(cas, BASE1, tmp_path, capsys):
    p = tmp_path / "x.db"
    if cas in ("wal", "shm", "journal"):
        p.write_bytes(BASE1.read_bytes())
        (tmp_path / f"x.db-{cas}").write_bytes(b"" if cas == "shm" else b"abc")
    elif cas == "texte":
        p.write_text("pas une base " * 200)
    elif cas in ("sans_tables", "vieux_schema"):
        c = sqlite3.connect(p)
        c.execute("create table schema_changes (schema_version integer)" if cas == "vieux_schema" else "create table t (x)")
        if cas == "vieux_schema":
            c.execute("insert into schema_changes values (30)")
        c.commit()
        c.close()
    assert ba.main([str(p)]) == 2
    assert "⛔" in capsys.readouterr().err


def test_base_sans_evenement(BASE1, tmp_path):
    p = tmp_path / "vide.db"
    p.write_bytes(BASE1.read_bytes())
    c = sqlite3.connect(p)
    c.executescript("delete from events; delete from states;")
    c.close()
    b = bilan(p)
    assert b["synthese"]["episodes"] == 0 and b["base"]["jours_couverts"] == 0
    ba.texte(b)


# --- appels inhibés ------------------------------------------------------------------------
def _copie(base, dossier):
    """Copie modifiable, et l'appel Netatmo resté sans suite (contexte WAN)."""
    p = dossier / "x.db"
    p.write_bytes(base.read_bytes())
    c = sqlite3.connect(p)
    appels = c.execute(
        """select e.time_fired_ts, e.context_id_bin, e.data_id, e.event_type_id
           from events e join event_data d using(data_id)
           where d.shared_data like '%resilience_integration_recover%' and d.shared_data like '%"op":"attempt"%'
        """).fetchall()
    seul = [a for a in appels if c.execute(
        "select count(*) from events where context_id_bin = ?", (a[1],)).fetchone()[0] == 1]
    assert len(seul) == 1
    return p, c, seul[0]


@pytest.mark.parametrize("ecrit, attendu", [("wan", "wan"), ("Texte-Libre@2", "autre")])
def test_motif_ecrit_prime_sur_le_motif_infere(BASE1, tmp_path, ecrit, attendu):
    """Un motif journalisé est repris tel quel, sauf s'il n'est pas un mot-clé."""
    p, c, (ts, ctx, _, _) = _copie(BASE1, tmp_path)
    typ = c.execute("select event_type_id from event_types where event_type='logbook_entry'").fetchone()[0]
    c.execute("insert into event_data (data_id, shared_data) values (999999, ?)",
              (json.dumps({"name": "x", "message": f"chaine=Netatmo op=attempt issue=inhibee motif={ecrit}"}),))
    c.execute("insert into events (event_type_id, time_fired_ts, context_id_bin, data_id) values (?,?,?,999999)",
              (typ, ts, ctx))
    c.commit()
    c.close()
    a = bilan(p)["chaines"]["Netatmo"]["appels_sans_suite"]
    assert a["par_motif"] == {attendu: 1, "backoff_actif": 1} and a["motif_infere"] == 1


def test_inhibition_reevaluee_comptee_une_fois(BASE1, tmp_path):
    """Trois appels inhibés pendant la même attente : une seule inhibition, datée du premier."""
    avant = bilan(BASE1)["chaines"]["Netatmo"]["appels_sans_suite"]
    p, c, (ts, _, data, typ) = _copie(BASE1, tmp_path)
    for k in (1, 2):
        c.execute("insert into events (event_type_id, time_fired_ts, context_id_bin, data_id) values (?,?,?,?)",
                  (typ, ts + 60 * k, bytes([k] * 16), data))
    c.commit()
    c.close()
    a = bilan(p)["chaines"]["Netatmo"]["appels_sans_suite"]
    assert a["par_motif"]["contexte_wan"] == 3
    assert a["inhibes_sans_reprise"] == avant["inhibes_sans_reprise"] == 1
    assert a["attente_s"] == avant["attente_s"]


# --- bases écrites événement par événement ---------------------------------------------------
T0 = 1_790_000_000.0
JOUR = 86400
COMPTEUR, TIMER = "input_number.netatmo_reload_tentatives", "timer.netatmo_reload_backoff"
LATCH = "input_boolean.panne_secteur_active"


class Fabrique:
    """Base vide au schéma réel, remplie à la seconde ; elle couvre un jour avant et `fin` s après T0."""

    def __init__(self, dossier, t0=T0):
        self.chemin, self.t0, self.n = _base(1, dossier), t0, 0
        self.c = sqlite3.connect(self.chemin)
        self.c.executescript("delete from events; delete from states; delete from event_data;")
        self.types = dict(self.c.execute("select event_type, event_type_id from event_types"))
        self.evt(-JOUR, "homeassistant_start")

    def evt(self, ts, typ, donnees=None, ctx=None):
        self.n += 1
        self.c.execute("insert into event_data (data_id, shared_data) values (?,?)", (self.n, json.dumps(donnees or {})))
        self.c.execute("insert into events (event_type_id, time_fired_ts, context_id_bin, data_id) values (?,?,?,?)",
                       (self.types[typ], self.t0 + ts, (ctx or f"libre{self.n}").encode(), self.n))

    def service(self, ts, service, entite=None, ctx=None, **donnees):
        domaine, nom = service.split(".")
        if entite:
            donnees["entity_id"] = [entite]
        self.evt(ts, "call_service", {"domain": domaine, "service": nom, "service_data": donnees}, ctx)

    def canon(self, ts, op, nom="Netatmo", ctx=None):
        self.service(ts, ba.SCRIPT_CANON, ctx=ctx or f"{op}{ts}", op=op, notify_title_prefix=nom)

    def tentative(self, ts, n=1):
        self.canon(ts, "attempt")
        self.service(ts, "input_number.set_value", COMPTEUR, f"attempt{ts}", value=n)

    def retour(self, ts, nom="Netatmo", compteur=COMPTEUR, journal=None):
        ctx = f"reset{ts}{nom}"[:16]
        self.canon(ts, "reset", nom, ctx)
        if journal:
            self.evt(ts, "logbook_entry", {"name": "x", "message": f"chaine={nom} op=reset {journal}"}, ctx)
        self.service(ts, "input_number.set_value", compteur, ctx, value=0)

    def garde(self, debut, fin):
        self.service(debut, "input_boolean.turn_on", LATCH)
        self.service(fin, "input_boolean.turn_off", LATCH)

    def etat(self, ts, entite, etat):
        if not self.c.execute("select 1 from states_meta where entity_id = ?", (entite,)).fetchone():
            self.c.execute("insert into states_meta (entity_id) values (?)", (entite,))
        self.c.execute("insert into states (metadata_id, state, last_updated_ts) "
                       "select metadata_id, ?, ? from states_meta where entity_id = ?", (etat, self.t0 + ts, entite))

    def bilan(self, fin=JOUR):
        if fin is not None:
            self.evt(fin, "homeassistant_stop")
        self.c.commit()
        self.c.close()
        return bilan(self.chemin)


# --- relance inhibée : perdue, indéterminée, ou ni l'une ni l'autre ---------------------------
MIN = 60
INHIBITIONS = {
    # garde de T0 à 60 min ; premier appel à 5 min ; attendu : (perdues, indéterminées)
    "retour_pendant_la_garde": (lambda f: f.retour(30 * MIN), (0, 0)),
    "retour_14_min_apres_la_levee": (lambda f: f.retour(74 * MIN), (0, 0)),
    "retour_16_min_apres_la_levee": (lambda f: f.retour(76 * MIN), (1, 0)),
    "tentative_10_min_apres_la_levee": (lambda f: (f.tentative(70 * MIN), f.retour(500 * MIN)), (0, 0)),
    "tentative_40_min_apres_la_levee": (lambda f: (f.tentative(100 * MIN), f.retour(500 * MIN)), (1, 0)),
    "ni_retour_ni_tentative": (lambda f: None, (1, 0)),
    "garde_revenue_10_min_apres": (lambda f: (f.garde(70 * MIN, 90 * MIN), f.retour(100 * MIN)), (0, 0)),
}


@pytest.mark.parametrize("reporte", [False, True], ids=["sans_report", "avec_report"])
@pytest.mark.parametrize("cas", INHIBITIONS)
def test_inhibition_perdue(tmp_path, cas, reporte):
    """Même définition, que le script reporte la relance inhibée par son timer ou l'abandonne."""
    f = Fabrique(tmp_path)
    f.garde(0, 60 * MIN)
    # avec report, la relance est réévaluée toutes les 10 min, jusqu'au retour ou à la levée
    derniere = 60 if cas != "retour_pendant_la_garde" else 30
    for ts in range(5 * MIN, derniere * MIN if reporte else 6 * MIN, 10 * MIN):
        f.canon(ts, "attempt")
        if reporte:
            f.service(ts, "timer.start", TIMER, f"attempt{ts}", duration="00:10:00")
    suite, attendu = INHIBITIONS[cas]
    suite(f)
    b = f.bilan()
    a = b["chaines"]["Netatmo"]["appels_sans_suite"]
    assert (a["inhibes_sans_reprise"], a["inhibes_indetermines"]) == attendu
    assert f"Inhibés sans reprise : {attendu[0]} (indéterminés : {attendu[1]})" in ba.texte(b)


def test_inhibition_base_finie_trop_tot(tmp_path):
    f = Fabrique(tmp_path)
    f.garde(0, 60 * MIN)
    f.canon(5 * MIN, "attempt")
    s = f.bilan(fin=70 * MIN)["synthese"]
    assert (s["inhibes_sans_reprise"], s["inhibes_indetermines"]) == (0, 1)


def test_inhibition_garde_internet(tmp_path):
    """La garde Internet se lève 5 min après le retour d'Internet."""
    for apres_retour, attendu in ((19, 0), (21, 1)):
        d = tmp_path / str(apres_retour)
        d.mkdir()
        f = Fabrique(d)
        f.etat(0, ba.INTERNET, "off")
        f.etat(60 * MIN, ba.INTERNET, "on")
        f.canon(5 * MIN, "attempt")
        f.retour((60 + apres_retour) * MIN)
        assert f.bilan()["synthese"]["inhibes_sans_reprise"] == attendu


def test_redemarrage_sous_garde_sans_incident(tmp_path):
    """Chaque chaîne appelle `reprise` au démarrage, en panne ou non : ce n'est pas une perte."""
    canons = [c for c in ba.CHAINES if c.canon]
    f = Fabrique(tmp_path)
    f.garde(0, 10 * MIN)
    for c in canons:
        f.canon(9 * MIN, "reprise", c.nom, c.nom[-16:])
        f.retour(12 * MIN, c.nom, c.compteur)
    b = f.bilan()
    assert sum(b["chaines"][c.nom]["appels_sans_suite"]["par_motif"]["panne_secteur"] for c in canons) == 9
    assert (b["synthese"]["inhibes_sans_reprise"], b["synthese"]["inhibes_indetermines"]) == (0, 0)


@pytest.mark.parametrize("temoins, attendu", [(None, (0, 1)), ("20", (0, 1)), ("unavailable", (1, 0))])
def test_reprise_sous_garde_sans_retour(tmp_path, temoins, attendu):
    """Rien ne dit s'il y avait un incident, sauf des témoins tous indisponibles."""
    f = Fabrique(tmp_path)
    f.garde(0, 10 * MIN)
    f.canon(9 * MIN, "reprise")
    for c in ba.CHAINES:
        for t in c.temoins if temoins and c.nom == "Netatmo" else ():
            f.etat(MIN, t, temoins)
    s = f.bilan()["synthese"]
    assert (s["inhibes_sans_reprise"], s["inhibes_indetermines"]) == attendu


# --- clôtures à tort --------------------------------------------------------------------------
def _temoins(f, ts, etat, combien=None):
    for t in next(c for c in ba.CHAINES if c.nom == "Netatmo").temoins[:combien]:
        f.etat(ts, t, etat)


@pytest.mark.parametrize("corrige, attendu", [
    # (à tort, closes sans intervention visible, épisodes, tentatives)
    (False, (48, 1, 49, 49)),
    (True, (0, 1, 1, 5)),
], ids=["retour_bref_accepte", "retour_bref_refuse"])
def test_retour_bref_toutes_les_30_min(tmp_path, capsys, corrige, attendu):
    """Un jour d'absence, 48 retours d'une seconde, puis un vrai retour : un seul épisode réparé."""
    f = Fabrique(tmp_path)
    _temoins(f, 0, "unavailable")
    for i in range(49):
        debut = i * 30 * MIN
        if not corrige or i < ba.PLAFOND:
            f.tentative(debut + 6 * MIN, n=i + 1 if corrige else 1)
        _temoins(f, debut + 20 * MIN, "20")
        if i < 48:
            _temoins(f, debut + 20 * MIN + 1, "unavailable")
        if not corrige or i == 48:
            f.retour(debut + 22 * MIN)
    b = f.bilan(fin=2 * JOUR)
    n, s = b["chaines"]["Netatmo"], b["synthese"]
    assert (n["clotures_a_tort"], n["clos_sans_intervention_visible"], n["episodes"],
            n["tentatives"]["total"]) == attendu
    assert (s["clotures_a_tort"], s["clos_sans_intervention_visible"]) == attendu[:2]
    assert (n["retour_hors_fenetre"], n["duree_s"]["n"], n["clotures_non_mesurables"]) == (1, 1, 0)
    # même chiffre et même définition dans le texte et dans le JSON
    sortie = tmp_path / "bilan.json"
    assert ba.main([str(f.chemin), "--json", str(sortie)]) == 0
    texte, lu = capsys.readouterr().out, json.loads(sortie.read_text(encoding="utf-8"))
    assert texte.count(f"clôtures à tort : {attendu[0]}") == 2 and lu["synthese"]["clotures_a_tort"] == attendu[0]
    definition = next(x for x in lu["limites"] if x.startswith("Clôture à tort : "))
    assert definition in texte


@pytest.mark.parametrize("cas, attendu", [
    # (à tort, non mesurables, closes sans intervention visible)
    ("tous_absents", (1, 0, 0)),
    ("disparus_une_seconde_apres", (0, 0, 1)),
    ("un_seul_present", (0, 0, 1)),
    ("remise_par_un_compte", (0, 0, 0)),
    ("jamais_vus_avant_la_cloture", (None, 1, 1)),
    ("inconnus", (None, 1, 1)),
])
def test_cloture_normale_ou_a_tort(tmp_path, cas, attendu):
    f = Fabrique(tmp_path)
    f.tentative(0)
    if cas != "jamais_vus_avant_la_cloture":
        _temoins(f, 0, "unavailable")
    if cas == "disparus_une_seconde_apres":
        _temoins(f, 8 * MIN, "20")
    elif cas == "un_seul_present":
        _temoins(f, 8 * MIN, "20", 1)
    elif cas == "inconnus":
        _temoins(f, 8 * MIN, "unknown")
    f.retour(10 * MIN)
    if cas == "remise_par_un_compte":
        f.c.execute("update events set context_user_id_bin = x'01' where time_fired_ts = ?", (T0 + 10 * MIN,))
    if cas == "disparus_une_seconde_apres":
        _temoins(f, 10 * MIN + 1, "unavailable")
    elif cas == "jamais_vus_avant_la_cloture":
        _temoins(f, 20 * MIN, "20")
    n = f.bilan()["chaines"]["Netatmo"]
    assert (n["clotures_a_tort"], n["clotures_non_mesurables"], n["clos_sans_intervention_visible"]) == attendu
    assert n["clos"] == 1


def test_chaine_sans_temoin_non_mesurable(tmp_path):
    """Synology n'a aucun témoin : « non mesurable », jamais zéro, même sans épisode."""
    synology = next(c for c in ba.CHAINES if c.nom == "Synology")
    assert not synology.temoins
    for avec_netatmo, total in ((False, "non mesurable (1 clôture(s))"), (True, "0 (non mesurables : 1)")):
        d = tmp_path / str(avec_netatmo)
        d.mkdir()
        f = Fabrique(d)
        f.service(0, "input_number.set_value", synology.compteur, "essai", value=1)
        f.retour(10 * MIN, "Synology", synology.compteur)
        if avec_netatmo:
            _temoins(f, 0, "20")
            f.tentative(0)
            f.retour(20 * MIN)
        b = f.bilan()
        assert b["chaines"]["Synology"]["clotures_a_tort"] is None
        assert b["chaines"]["HomeKit Prise Control"]["clotures_a_tort"] is None     # ni témoin, ni épisode
        synthese, *_ = (x for x in ba.texte(b).splitlines() if x.startswith("Épisodes : "))
        assert f"clôtures à tort : {total} —" in synthese
        assert "manuelle 0 — clôtures à tort : non mesurable (1 clôture(s))" in ba.texte(b)


# --- un chiffre incomplet le dit -------------------------------------------------------------
def test_panne_vue_et_inhibee_comptee_une_fois(BASE2):
    """Une même coupure : relance inhibée et panne franche, une seule fois au total."""
    b = bilan(BASE2)
    t = b["chaines"]["SwitchBot BLE"]["temoins"]
    assert (t["pannes_franches"], t["sans_aucune_tentative"], t["dont_relance_inhibee"]) == (1, 1, 1)
    assert (b["synthese"]["inhibes_sans_reprise"], b["synthese"]["pannes_franches_sans_tentative"]) == (1, 0)
    assert "1 sans tentative (dont 1 avec relance inhibée)" in ba.texte(b)


def test_temoin_sans_donnee(BASE2, tmp_path):
    """Un témoin sans aucune ligne : pannes franches non mesurées, et non zéro."""
    p = tmp_path / "x.db"
    p.write_bytes(BASE2.read_bytes())
    c = sqlite3.connect(p)
    c.execute("delete from states where metadata_id = (select metadata_id from states_meta "
              "where entity_id = 'sensor.temperature_garage')")
    c.commit()
    c.close()
    def muettes(b):
        return next((x for x in ba.texte(b).splitlines() if "NON MESURÉES" in x), "")
    avant, apres = bilan(BASE2), bilan(p)
    assert avant["chaines"]["SwitchBot BLE"]["temoins"] and "SwitchBot BLE" not in muettes(avant)
    assert apres["chaines"]["SwitchBot BLE"]["temoins"] is None and "SwitchBot BLE" in muettes(apres)
    assert apres["synthese"]["chaines_a_temoin_sans_donnee"] == avant["synthese"]["chaines_a_temoin_sans_donnee"] + 1


@pytest.mark.parametrize("remise, bloques", [(True, 0), (False, 1)])
def test_budget_rendu_en_cours_d_episode(tmp_path, remise, bloques):
    """Climatisation : trois échecs ne bloquent que si le compteur n'a pas été remis à zéro entre-temps."""
    echec, compteur = "input_boolean.clim_execution_echec", "counter.clim_execution_retry_count"
    f = Fabrique(tmp_path)
    for i, ts in enumerate((0, 45, 150)):
        if i == 2 and remise:
            f.service(ts - 15, "counter.reset", compteur)
        f.service(ts, "input_boolean.turn_on", echec)
        f.service(ts, "counter.increment", compteur)
    f.service(200, "input_boolean.turn_off", echec)
    f.service(200, "counter.reset", compteur)
    r = f.bilan()["campagnes"]["Climatisation — exécution"]
    assert (r["episodes"], r["essais"], r["bloques"]) == (1, 3, bloques)


ARME, EPUISE = "ECS retry arme — type=local", "ECS retry epuise sans applied — x"


@pytest.mark.parametrize("jalons, attendu", [
    # (abandonnées, en cours en fin de base, commencées avant la base)
    ([(0, EPUISE), (5000, ARME)], (1, 0, 1)),
    ([(JOUR - 10, ARME)], (0, 1, 0)),
    ([(JOUR - 3700, ARME)], (1, 0, 0)),
    ([(0, ARME), (5000, ARME), (5100, EPUISE)], (1, 0, 0)),
])
def test_transactions_aux_bords_de_la_base(tmp_path, jalons, attendu):
    f = Fabrique(tmp_path)
    for ts, message in jalons:
        f.service(ts, "system_log.write", message=message)
    b = f.bilan()
    e = b["transactions"]["ECS"]
    assert (e["abandonnees_sans_verdict"], e["en_cours_en_fin_de_base"], e["commencees_avant_la_base"]) == attendu
    assert "armée moins de 1 h avant la fin" in ba.texte(b)


def test_episode_commence_avant_la_base(tmp_path):
    """Sa durée est inconnue : elle sort de la médiane, et le texte le dit."""
    f = Fabrique(tmp_path)
    f.tentative(0, n=4)
    f.retour(10 * MIN)
    f.tentative(200 * MIN)
    f.retour(250 * MIN)
    b = f.bilan()
    n = b["chaines"]["Netatmo"]
    assert (n["episodes"], n["commences_avant_la_base"], n["duree_s"]) == (2, 1, {"n": 1, "mediane": 3000, "max": 3000})
    assert "⚠ commencés avant la base : 1, exclus de la durée" in ba.texte(b)


def test_seule_la_fin_de_l_episode_est_dans_la_base(tmp_path):
    f = Fabrique(tmp_path)
    f.retour(0, journal="issue=episode_clos tentatives=5")
    f.retour(500 * MIN)
    f.service(MIN, "counter.increment", "counter.reboot_box_tentatives")   # campagne réseau ouverte avant
    f.service(5 * MIN, "input_boolean.turn_off", ba.CAMPAGNE_BOX)
    b = f.bilan()
    assert (b["chaines"]["Netatmo"]["episodes"], b["chaines"]["Netatmo"]["vus_seulement_a_leur_cloture"]) == (0, 1)
    assert b["campagnes"]["Réseau — redémarrage de la box"]["commences_avant_la_base"] == 1
    assert "⚠ Épisodes commencés avant la base : 2, de durée inconnue" in ba.texte(b)
    assert "vu seulement à sa clôture" in ba.texte(b)


@pytest.mark.skipif(not hasattr(time, "tzset"), reason="fuseau du processus non modifiable")
def test_heure_affichee_avec_son_decalage(tmp_path, monkeypatch, capsys):
    """La nuit du changement d'heure, 02:30 existe deux fois : le décalage les distingue."""
    f = Fabrique(tmp_path, t0=1_792_888_200.0)                             # 2026-10-25 00:30 UTC
    for ts in (0, 60 * MIN):
        f.tentative(ts)
        f.retour(ts + 5 * MIN)
    f.bilan()
    attendus = {"Europe/Paris": ("02:30 +0200", "02:30 +0100"), "UTC": ("00:30 +0000", "01:30 +0000")}
    try:
        for fuseau, heures in attendus.items():
            monkeypatch.setenv("TZ", fuseau)
            time.tzset()
            assert ba.main([str(f.chemin), "--episodes"]) == 0
            texte = capsys.readouterr().out
            assert all(f"2026-10-25 {h}  Netatmo" in texte for h in heures), fuseau
    finally:
        monkeypatch.undo()
        time.tzset()


# --- fichiers voisins ------------------------------------------------------------------------
def test_copie_et_journal_d_ecriture(BASE1, tmp_path, capsys):
    """Base en service : refusée, même par un lien. Copie sans -wal : acceptée, l'avertissement est affiché."""
    vive = tmp_path / "vive.db"
    vive.write_bytes(BASE1.read_bytes())
    c = sqlite3.connect(vive)
    c.execute("pragma journal_mode=wal")
    c.execute("delete from events")
    c.commit()
    lien = tmp_path / "lien.db"
    lien.symlink_to(vive)
    seule, complete = tmp_path / "seule.db", tmp_path / "complete.db"
    shutil.copy(vive, seule)
    shutil.copy(vive, complete)
    shutil.copy(f"{vive}-wal", f"{complete}-wal")
    assert [ba.main([str(p)]) for p in (vive, lien, complete)] == [2, 2, 2]
    c.close()
    capsys.readouterr()
    assert ba.main([str(seule)]) == 0
    assert "sans son fichier -wal" in capsys.readouterr().out
    # procédure du README : le -wal est intégré à la copie, puis l'outil l'accepte
    commande = re.search(r"python3 -c \"(.+?)\" (\S+)", (ICI.parent / "README.md").read_text(encoding="utf-8"))
    exec(commande[1].replace("sys.argv[1]", repr(str(complete))))          # noqa: S102
    assert ba.main([str(complete)]) == 0
    assert bilan(seule)["synthese"]["episodes"] > bilan(complete)["synthese"]["episodes"] == 0


@pytest.mark.parametrize("nom", ["copie.db-wal", "copie.db-shm", "absent/bilan.json"])
def test_sortie_json_refusee(BASE1, tmp_path, nom, capsys):
    copie = tmp_path / "copie.db"
    copie.write_bytes(BASE1.read_bytes())
    assert ba.main([str(copie), "--json", str(tmp_path / nom)]) == 2
    s = capsys.readouterr()
    assert "⛔" in s.err and not s.out
    assert [p.name for p in tmp_path.iterdir()] == ["copie.db"]


# --- catalogue confronté au dépôt : une chaîne ajoutée sans l'être ici fait échouer --------
def test_catalogue_conforme_au_depot():
    class Chargeur(yaml.SafeLoader):
        pass
    Chargeur.add_multi_constructor("!", lambda ld, suf, n: str(getattr(n, "value", "")))
    lire = lambda p: yaml.load((DEPOT / p).read_text(encoding="utf-8"), Chargeur)  # noqa: E731
    registre = lire("scripts/arsenal_contracts/resilience_integrations_registre.yaml")
    attendus = {}
    for i in registre["integrations"]:
        if (i.get("automation") or {}).get("statut") == "present":
            attendus[i["compteur_tentatives"]["entity_id"]] = i["timer_backoff"]["entity_id"]
    assert {c.compteur: c.timer for c in ba.CHAINES} == attendus
    textes = "\n".join(p.read_text(encoding="utf-8") for p in
                       (DEPOT / "11_automations/system/reload_integrations").glob("*.yaml"))
    enregistrees = set(lire("recorder.yaml")["include"]["entities"])
    for c in ba.CHAINES:
        assert not c.canon or f'notify_title_prefix: "{c.nom}"' in textes, c.nom
        assert set(c.temoins) <= enregistrees, c.nom
        fichier = next((p for p in (DEPOT / "11_automations/system/reload_integrations").glob("*.yaml")
                        if f"attempts_entity: {c.compteur}\n" in p.read_text(encoding="utf-8")), None)
        if fichier:
            assert c.wan == ("wan_entity:" in fichier.read_text(encoding="utf-8")), c.nom
    assert {ba.SECTEUR, ba.INTERNET} <= enregistrees
    canon = (DEPOT / "10_scripts/system/resilience_integration_recover.yaml").read_text(encoding="utf-8")
    assert f"plafond_n: {ba.PLAFOND}" in canon
