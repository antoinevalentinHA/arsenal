"""Cycle ECS interrompu par un arrêt de Home Assistant plus long que son watchdog.

Automatisations et scripts ECS réels ; seuls la chaudière et les capteurs sont
simulés. Hypothèse : la chaudière garde sa consigne haute pendant l'arrêt.
"""
import json
from datetime import timedelta
from functools import partial

import pytest
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later
from homeassistant.util import dt as dt_util

VERROU = "input_boolean.ecs_cycle_en_cours"
PIPELINE = "input_boolean.ecs_pipeline_en_cours"
STABLE = "input_boolean.systeme_stable"
WATCHDOG = "timer.ecs_cycle_watchdog"
CYCLE = "script.chauffage_ecs_cycle"
BRIDGE = "script.ecs_appliquer_consigne_bridge"
CONSIGNE = "sensor.boiler_dhw_setpoint"
CONSIGNE_SURE = "sensor.ecs_consigne_chaudiere_securisee"
BALLON = "sensor.ecs_temperature_ballon_securisee"
COMMANDABLE = "binary_sensor.boiler_commandable_dhw_setpoint"
ACK = "sensor.boiler_ack_dhw_set_setpoint"
COUPURE = "binary_sensor.coupure_secteur"
CRENEAU = "binary_sensor.ecs_creneau_ponctuel_en_cours"
PANNE = "input_boolean.panne_secteur_active"
OFFSET = "input_number.ecs_off_normal"
RESUME = "input_text.ecs_dernier_cycle_resume"
FIGE = "input_text.ecs_resume_dernier_cycle_fige"
DETTE = "input_boolean.ecs_desinfection_retour_due"
VERDICT = "input_select.ecs_desinfection_retour_verdict"
CLOS = "🔄 ECS – Cycle interrompu clos"

STABILISATION = "10120000000018"
AUTOS = ["10250000000001", "10250000000002", "10250000000005", "10250000000006",
         "10250000000008", "10250000000022", "10250000000025", "10250000000027",
         "10040000000001", "10040000000002", STABILISATION]
# Suite d'un cycle : résumé, pic, gel, signal, réglage des offsets, verdict de retour.
AUTOS_GEL = [*AUTOS, "10250000000009", "10250000000011", "10250000000019", "10250000000021",
             "10250000000024", "10250000000026", "10250000000033"]

SOURCES = {
    COUPURE: "off", CRENEAU: "off", COMMANDABLE: "on", CONSIGNE: "10", CONSIGNE_SURE: "10",
    BALLON: ("35", {"provenance": "mesure"}),
    "binary_sensor.ecs_creneau_desinfection_en_cours": "off",
    "binary_sensor.bluetti_sortie_ac_active": "on",
    "binary_sensor.bluetti_batterie_critique": "off",
    "binary_sensor.bluetti_batterie_faible": "off",
    "binary_sensor.presence_famille_unifiee": "on",
    "sensor.chauffage_autorisation_cible": "neutre",
    "sensor.ecs_signature_thermique_chauffe": "nominale",
    f"{ACK}_status": "applied", f"{ACK}_request_id": "ancien",
}


class Chaudiere:
    """Chaudière derrière son pont : applique et acquitte, sauf si `muette`.

    `delai` : secondes entre la commande et son acquittement.
    """

    def __init__(self, b):
        self.b, self.muette, self.recues, self.delai = b, False, [], 0

    def recevoir(self, appel):
        if appel.data["topic"] != "boilerack/command":
            return
        charge = appel.data["payload"]
        charge = json.loads(charge) if isinstance(charge, str) else charge
        self.recues.append((charge["value"], self.b.lire(VERROU)))
        if self.muette:
            return
        if self.delai:
            async_call_later(self.b.hass, self.delai, callback(partial(self._appliquer, charge)))
        else:
            self._appliquer(charge)

    def _appliquer(self, charge, _quand=None):
        self.b.etat(CONSIGNE, charge["value"])
        self.b.etat(CONSIGNE_SURE, charge["value"])
        self.b.etat(f"{ACK}_request_id", charge["request_id"])
        self.b.etat(f"{ACK}_status", "applied")


def _muets(b):
    for service in ("script.notification_envoyer", "script.notification_envoyer_avance",
                    "system_log.write"):
        b.simuler(service)


async def _monter(banc, autos=AUTOS):
    b = await banc(automatisations=autos, scripts="*",
                   templates=["ecs/consigne_incoherente.yaml", "ecs/log/temperature_max.yaml",
                              "ecs/temperature_max_reelle_cycle.yaml"], etats=SOURCES)
    _muets(b)
    c = Chaudiere(b)
    b.simuler("mqtt.publish", c.recevoir)
    for nom, valeur in (("ecs_temperature_desinfection", 60), ("ecs_consigne_temperature", 50)):
        await b.appeler("input_number.set_value",
                        {"entity_id": f"input_number.{nom}", "value": valeur})
    await b.appeler("input_boolean.turn_on",
                    {"entity_id": [STABLE, "input_boolean.ecs_desinfection_active"]})
    return b, c


async def _cycle(banc, autos=AUTOS):
    """Désinfection lancée par une coupure, en cours depuis 20 min (watchdog : 30 min)."""
    b, c = await _monter(banc, autos)
    await b.poser(COUPURE, "on")
    await b.avancer(minutes=20)
    assert (b.lire(VERROU), b.lire(WATCHDOG), b.lire(CONSIGNE)) == ("on", "active", "60")
    c.recues.clear()
    return b, c


async def _redemarrer(b, arret, **etats):
    """La chaudière garde sa consigne ; le courant est revenu, le ballon est tiède."""
    consigne = b.lire(CONSIGNE)
    await b.redemarrer(arret=arret, etats={
        **SOURCES, CONSIGNE: consigne, CONSIGNE_SURE: consigne,
        BALLON: ("48", {"provenance": "mesure"}), **etats})
    _muets(b)


def _clos(b):
    return [a.data["message"] for a in b.liste("script.notification_envoyer", titre=CLOS)]


def _libre(b):
    return (b.lire(VERROU), b.lire(PIPELINE), b.lire(WATCHDOG)) == ("off", "off", "idle")


def _chauffe(b):
    """Consigne haute appliquée (sa valeur exacte dépend des offsets du cycle)."""
    return int(b.lire(CONSIGNE)) > 40


async def _cycle_suivant_part(b):
    await b.avancer(hours=6)
    b.etat(BALLON, "35", {"provenance": "mesure"})
    await b.poser(CRENEAU, "on")
    await b.avancer(minutes=5)
    return b.lire(CYCLE) == "on" and _chauffe(b)


async def test_arret_long(banc):
    """Watchdog expiré pendant l'arrêt : rabaisser, puis libérer, puis repartir."""
    b, c = await _cycle(banc)
    await _redemarrer(b, timedelta(hours=4))
    assert (b.lire(VERROU), b.lire(WATCHDOG), b.lire(CONSIGNE)) == ("on", "idle", "60")
    await b.avancer(minutes=2)
    assert _libre(b)
    assert c.recues == [(10, "on")], "10 °C demandé une fois, verrou encore tenu"
    assert b.lire(CONSIGNE) == "10"
    assert len(_clos(b)) == 1 and "10 °C confirmé" in _clos(b)[0]
    assert await _cycle_suivant_part(b)


async def test_arret_court_inchange(banc):
    """Watchdog encore actif : lui seul solde le cycle, à son échéance."""
    b, c = await _cycle(banc)
    await _redemarrer(b, timedelta(minutes=2))
    await b.avancer(minutes=3)
    assert (b.lire(VERROU), b.lire(WATCHDOG), c.recues) == ("on", "active", [])
    await b.avancer(minutes=7)
    assert (b.lire(VERROU), b.lire(CONSIGNE)) == ("off", "10")
    assert c.recues == [(10, "on")] and _clos(b) == []


@pytest.mark.parametrize("muette", [False, True])
async def test_watchdog_expire_juste_avant_la_stabilisation(banc, muette):
    """Le watchdog travaille encore quand le système devient stable : il garde la main."""
    b, c = await _cycle(banc)
    c.muette = muette
    echeance = dt_util.parse_datetime(b.hass.states.get(WATCHDOG).attributes["finishes_at"])
    await _redemarrer(b, echeance - b.maintenant - timedelta(seconds=38))
    await b.avancer(seconds=50)
    assert (b.lire(STABLE), c.recues) == ("on", [(10, "on")])
    await b.avancer(seconds=15)
    assert b.lire(VERROU) == "off" and _clos(b) == []


async def test_cycle_legitime_lance_avant_la_stabilisation(banc):
    """Aucun verrou orphelin ; un créneau s'ouvre dès le démarrage."""
    b, c = await _monter(banc)
    await _redemarrer(b, timedelta(hours=4), **{BALLON: ("35", {"provenance": "mesure"})})
    await b.avancer(seconds=10)
    await b.poser(CRENEAU, "on")
    await b.avancer(minutes=3)
    assert (b.lire(STABLE), b.lire(CYCLE), b.lire(VERROU)) == ("on", "on", "on")
    assert _chauffe(b) and (b.lire(WATCHDOG), _clos(b)) == ("active", [])
    assert 10 not in [valeur for valeur, _ in c.recues]


async def test_cycle_lance_a_la_main_malgre_un_verrou_orphelin(banc):
    """Le script tourne sans watchdog (ouverture refusée) : ne pas le couper."""
    b, c = await _cycle(banc)
    await _redemarrer(b, timedelta(hours=4))
    await b.avancer(seconds=10)
    b.etat(BALLON, "35", {"provenance": "mesure"})
    await b.appeler("script.turn_on", {"entity_id": CYCLE, "variables": {"mode": "ponctuel"}})
    await b.avancer(minutes=3)
    assert (b.lire(CYCLE), b.lire(VERROU), b.lire(WATCHDOG)) == ("on", "on", "idle")
    assert _chauffe(b) and _clos(b) == []


@pytest.mark.parametrize("panne", ["pont absent", "chaudière muette", "script en erreur"])
async def test_rabaissement_impossible(banc, panne):
    """Le verrou est levé quand même, sans annoncer un rabaissement."""
    def echec(_appel):
        raise HomeAssistantError("pont chaudière")

    b, c = await _cycle(banc)
    c.muette = panne == "chaudière muette"
    await _redemarrer(b, timedelta(hours=4),
                      **{COMMANDABLE: "unavailable" if panne == "pont absent" else "on"})
    if panne == "script en erreur":
        b.simuler(BRIDGE, echec)
    await b.avancer(minutes=2)
    assert _libre(b)
    assert len(_clos(b)) == 1
    assert "non confirmé" in _clos(b)[0] and "Consigne lue : 60" in _clos(b)[0]
    if panne != "script en erreur":
        c.muette = False
        await b.poser(COMMANDABLE, "on")
        assert await _cycle_suivant_part(b), "les cycles suivants repartent"


async def test_second_redemarrage(banc):
    """Nouvel arrêt avant la stabilisation, puis redémarrage sans objet."""
    b, c = await _cycle(banc)
    await _redemarrer(b, timedelta(hours=4))
    await b.avancer(seconds=20)
    assert b.lire(VERROU) == "on"
    await _redemarrer(b, timedelta(minutes=2))
    await b.avancer(minutes=2)
    assert _libre(b) and c.recues == [(10, "on")]
    await _redemarrer(b, timedelta(minutes=2))
    await b.avancer(minutes=10)
    assert c.recues == [(10, "on")] and len(_clos(b)) == 1


async def test_arret_pendant_la_reprise(banc):
    """Arrêt en attente d'ACK : la demande restée ouverte n'empêche pas le retour à 10 °C."""
    b, c = await _cycle(banc)
    c.muette = True
    await _redemarrer(b, timedelta(hours=4))
    await b.avancer(seconds=50)
    assert b.lire(VERROU) == "on"
    assert b.lire("input_text.boiler_req_dhw_set_setpoint") != ""
    c.muette = False
    await _redemarrer(b, timedelta(minutes=2))
    await b.avancer(minutes=10)
    assert _libre(b) and b.lire(CONSIGNE) == "10"


async def test_stabilisation_tardive(banc):
    """`systeme_stable` ne passe à `on` que 20 min après le démarrage."""
    b, c = await _cycle(banc, [a for a in AUTOS if a != STABILISATION])
    await _redemarrer(b, timedelta(hours=4))
    await b.appeler("input_boolean.turn_off", {"entity_id": STABLE})
    await b.avancer(minutes=20)
    assert (b.lire(VERROU), c.recues) == ("on", [])
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.avancer(minutes=1)
    assert _libre(b) and c.recues == [(10, "on")]


async def test_consigne_deja_basse_inchange(banc):
    """Branche thermique existante : verrou levé, aucune commande, même notification."""
    b, c = await _cycle(banc)
    await _redemarrer(b, timedelta(hours=4), **{
        CONSIGNE: "10", CONSIGNE_SURE: "10", BALLON: ("25", {"provenance": "retenue"})})
    await b.avancer(minutes=2)
    assert (b.lire(VERROU), c.recues, _clos(b)) == ("off", [], [])
    assert b.notifications().count("🔄 ECS – Verrou cycle levé") == 1


async def test_temperature_inconnue(banc):
    """Le filet ne lit aucune température : il vaut aussi quand le ballon est inconnu."""
    b, _ = await _cycle(banc)
    await _redemarrer(b, timedelta(hours=4), **{BALLON: "unknown", CONSIGNE_SURE: "unknown"})
    await b.avancer(minutes=2)
    assert _libre(b) and b.lire(CONSIGNE) == "10"


async def test_sans_cycle_aucun_effet(banc):
    b, c = await _monter(banc)
    await _redemarrer(b, timedelta(hours=4))
    await b.avancer(minutes=30)
    assert (c.recues, b.notifications()) == ([], [])


async def _cycle_ponctuel(banc, *, depuis_la_veille=True):
    """Cycle ponctuel (35 → 50 °C) coupé à 42 °C, réglage automatique des offsets actif."""
    b, c = await _monter(banc, AUTOS_GEL)
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.ecs_autocorrect_active"})
    await b.appeler("input_number.set_value", {"entity_id": OFFSET, "value": 3.2})
    if depuis_la_veille:
        await b.poser(CRENEAU, "on")
    else:
        await b.appeler("script.turn_on", {"entity_id": CYCLE, "variables": {"mode": "ponctuel"}})
    await b.avancer(minutes=5)
    await b.poser(BALLON, "42", {"provenance": "mesure"})
    await b.avancer(minutes=5)
    assert (b.lire(VERROU), b.lire(CYCLE)) == ("on", "on")
    c.recues.clear()
    return b, c


async def test_cycle_interrompu_sans_effet_sur_les_offsets(banc):
    """Le cycle soldé est figé comme non valide : aucun offset n'est réglé dessus."""
    b, _ = await _cycle_ponctuel(banc)
    await _redemarrer(b, timedelta(hours=4))
    await b.avancer(minutes=25)
    assert _libre(b)
    assert b.lire(FIGE).split("|")[1:] == ["ponctuel", "50.0", "35.0", "non", "non"]
    assert float(b.lire(OFFSET)) == 3.2


@pytest.mark.parametrize("resume", ["26/12 06:00|ponctuel|50.0|35.0|non|oui", None])
async def test_cycle_interrompu_sans_resume_en_attente(banc, resume):
    """Cycle lancé par `script.turn_on` : le résumé est celui d'un autre cycle, ou inconnu."""
    b, _ = await _cycle_ponctuel(banc, depuis_la_veille=False)
    if resume:
        await b.appeler("input_text.set_value", {"entity_id": RESUME, "value": resume})
    await _redemarrer(b, timedelta(hours=4))
    await b.avancer(minutes=25)
    assert _libre(b)
    assert b.lire(FIGE) == (resume[:-3] + "non" if resume else "unknown")
    assert float(b.lire(OFFSET)) == 3.2


async def test_cycle_suivant_de_nouveau_valide(banc):
    """L'invalidation ne porte que sur le cycle interrompu."""
    b, _ = await _cycle_ponctuel(banc)
    await _redemarrer(b, timedelta(hours=4))
    await b.avancer(minutes=25)
    assert await _cycle_suivant_part(b)
    assert b.lire(RESUME).endswith("|pending")
    await b.poser(BALLON, "50", {"provenance": "mesure"})
    await b.avancer(minutes=30)
    assert b.lire(VERROU) == "off" and b.lire(FIGE).endswith("|oui")


async def test_desinfection_de_retour_interrompue(banc):
    """La chaudière atteint la cible pendant l'arrêt : ce n'est pas une réussite."""
    b, _ = await _monter(banc, AUTOS_GEL)
    await b.appeler("input_number.set_value",
                    {"entity_id": "input_number.ecs_eps_desinfection", "value": 0.7})
    await b.appeler("input_boolean.turn_on", {"entity_id": DETTE})
    await b.appeler("input_select.select_option", {"entity_id": VERDICT, "option": "en_cours"})
    await b.appeler(CYCLE, {"mode": "desinfection"}, attendre=False)
    await b.avancer(minutes=10)
    await b.poser(BALLON, "50", {"provenance": "mesure"})
    await b.avancer(minutes=10)
    assert b.lire(CYCLE) == "on"
    await _redemarrer(b, timedelta(hours=4), **{BALLON: ("59.6", {"provenance": "mesure"})})
    await b.avancer(minutes=25)
    assert _libre(b)
    assert (b.lire(VERDICT), b.lire(DETTE)) == ("echec", "on")


@pytest.mark.parametrize("delai", [0, 2])
@pytest.mark.parametrize("ordre", ["ecs avant panne", "panne avant ecs"])
async def test_panne_ouverte_au_demarrage(banc, ordre, delai):
    """Secteur coupé au démarrage : le cycle de secours garde la consigne haute."""
    b, c = await _cycle_ponctuel(banc)
    c.delai = delai
    b.config["automation"].sort(key=lambda a: a["id"], reverse=ordre == "ecs avant panne")
    await _redemarrer(b, timedelta(hours=4), **{COUPURE: "on"})
    await b.avancer(minutes=5)
    assert (b.lire(PANNE), b.lire(CYCLE), b.lire(VERROU)) == ("on", "on", "on")
    assert _chauffe(b) and 10 not in [valeur for valeur, _ in c.recues]


@pytest.mark.parametrize("coupure", ["on", "unavailable"])
async def test_redemarrage_pendant_une_panne_deja_ouverte(banc, coupure):
    """La panne dure encore : aucun cycle de secours ne repart, le verrou est soldé."""
    b, c = await _cycle(banc)
    assert b.lire(PANNE) == "on"
    await _redemarrer(b, timedelta(hours=4), **{COUPURE: coupure})
    await b.avancer(minutes=2)
    assert b.lire(PANNE) == "on"
    assert _libre(b) and c.recues == [(10, "on")] and b.lire(CONSIGNE) == "10"
