"""Bilan d'autonomie : résultats connus, bases refusées, confidentialité, accord avec le dépôt.

Les jeux d'essai sont des bases fictives, au schéma réel du recorder.
"""
import hashlib
import json
import re
import sqlite3
import sys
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


# --- résultats connus ----------------------------------------------------------------------
def test_scenario_1(BASE1):
    b = bilan(BASE1)
    n = b["chaines"]["Netatmo"]
    assert (n["episodes"], n["clos"], n["bloques"], n["bloques_en_silence"]) == (5, 4, 1, 0)
    assert (n["retour_dans_la_fenetre_d_action"], n["retour_hors_fenetre"]) == (2, 2)
    assert n["tentatives"] == {"total": 11, "retour_fenetre": 2, "echec": 8, "interrompue": 1,
                               "en_cours": 0, "sans_verdict": 0, "lancees_par_un_compte": 0}
    assert n["appels_sans_suite"]["par_motif"] == {"contexte_wan": 1, "backoff_actif": 1}
    assert n["appels_sans_suite"]["inhibes_sans_reprise"] == 1
    assert 230 * 60 < n["appels_sans_suite"]["attente_avant_retour_s"]["max"] < 234 * 60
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
    assert a["attente_avant_retour_s"] == avant["attente_avant_retour_s"]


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
