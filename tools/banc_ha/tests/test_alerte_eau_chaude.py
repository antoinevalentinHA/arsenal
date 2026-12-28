"""Eau chaude : une alerte, en dernier recours, quand Arsenal a épuisé ses essais.

Cycle, boost, watchdog, gardiens, retry, entrée et sortie de panne réels ; seuls la
chaudière, son pont et l'envoi mobile sont simulés. Le pont peut rester commandable
et n'exécuter aucune commande : c'est le cas que l'alerte du pont ne voit pas.
"""
import asyncio
import json

import pytest
from homeassistant.exceptions import HomeAssistantError

SANS_EFFET, HAUTE = "10250000000034", "10250000000035"
AUTOS = [SANS_EFFET, HAUTE, "10040000000001", "10040000000002", "10120000000018",
         "10250000000005", "10250000000006", "10250000000008", "10250000000022",
         "10250000000025", "10250000000028", "10250000000029", "10250000000030",
         "10250000000031"]
STABLE = "input_boolean.systeme_stable"
CYCLE = "input_boolean.ecs_cycle_en_cours"
PIPELINE = "input_boolean.ecs_pipeline_en_cours"
PANNE = "input_boolean.panne_secteur_active"
COUPURE = "binary_sensor.coupure_secteur"
PONT = "binary_sensor.boiler_commandable_dhw_setpoint"
CONSIGNE = "sensor.boiler_dhw_setpoint"
SECURISEE = "sensor.ecs_consigne_chaudiere_securisee"
BALLON = "sensor.ecs_temperature_ballon_securisee"
ACK = "sensor.boiler_ack_dhw_set_setpoint"
MOBILE = "notify.telephone"
FROID, CHAUD = "🚿 ECS – Chauffe sans effet", "🚿 ECS – Consigne restée haute"
SOURCES = {
    COUPURE: "off", PONT: "on", "binary_sensor.boiler_bridge_online": "on",
    CONSIGNE: 10, SECURISEE: 10, BALLON: (35, {"provenance": "mesure"}),
    "sensor.mode_bruleur_chaudiere": "Arrêt",
    "binary_sensor.bluetti_sortie_ac_active": "off",
    "binary_sensor.bluetti_batterie_critique": "off",
    "binary_sensor.bluetti_batterie_faible": "off",
    "binary_sensor.presence_famille_unifiee": "on",
    "sensor.chauffage_autorisation_cible": "neutre",
    f"{ACK}_request_id": "ancienne", f"{ACK}_status": "applied", f"{ACK}_reason": "",
}


class Chaudiere:
    """Chaudière et ballon. `sourde` : prédicat sur la valeur commandée, sans réponse ni effet."""

    def __init__(self, b):
        self.b, self.recues, self.ballon = b, [], 35.0
        self.sourde, self.refuse = lambda _valeur: False, False

    def recevoir(self, appel):
        if appel.data["topic"] != "boilerack/command":
            return
        charge = appel.data["payload"]
        charge = json.loads(charge) if isinstance(charge, str) else charge
        valeur = int(charge["value"])
        self.recues.append(valeur)
        if self.sourde(valeur):
            return
        self.b.etat(f"{ACK}_request_id", charge["request_id"])
        if not self.refuse:
            self.regler(valeur)
        self.b.etat(f"{ACK}_status", "rejected" if self.refuse else "applied")

    def regler(self, valeur):
        self.b.etat(CONSIGNE, valeur)
        self.b.etat(SECURISEE, valeur)

    async def passer(self, minutes):
        """Avance de `minutes` ; le ballon suit une consigne haute, un degré par minute."""
        for _ in range(minutes * 2):
            await self.b.avancer(seconds=30)
            consigne = self.b.lire(CONSIGNE)
            if consigne not in ("unknown", "unavailable") and self.ballon < float(consigne):
                self.ballon = min(float(consigne), self.ballon + 0.5)
                await self.b.poser(BALLON, self.ballon, {"provenance": "mesure"})


    async def refroidir(self, a=35.0):
        self.ballon = a
        await self.b.poser(BALLON, a, {"provenance": "mesure"})


async def _maison(banc, **etats):
    b = await banc(automatisations=AUTOS, scripts="*", etats={**SOURCES, **etats},
                   templates=["ecs/consigne_incoherente.yaml", "ecs/signature_thermique_chauffe.yaml"])
    for service in (MOBILE, "system_log.write"):
        b.simuler(service, lambda _appel: None)
    await b.appeler("input_text.set_value", {
        "entity_id": "input_text.telephone_parent_1_notify", "value": MOBILE})
    c = Chaudiere(b)
    b.simuler("mqtt.publish", c.recevoir)
    await b.appeler("input_number.set_value",
                    {"entity_id": "input_number.ecs_consigne_temperature", "value": 50})
    await b.appeler("input_number.set_value",
                    {"entity_id": "input_number.ecs_temperature_desinfection", "value": 60})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    return b, c


async def _chauffer(b, mode="ponctuel"):
    await b.appeler("script.turn_on", {"entity_id": "script.chauffage_ecs_cycle",
                                       "variables": {"mode": mode}})


def _mobiles(b):
    """Titres des alertes d'eau chaude envoyées sur le téléphone, dans l'ordre."""
    titres = [a.data["title"] for a in b.liste(MOBILE)]
    return [t for t in titres if t in (FROID, CHAUD)]


def _affichees(b):
    fiches = b.hass.data.get("persistent_notification", {}).values()
    return [f["title"] for f in fiches if f["title"] in (FROID, CHAUD)]


# -- chauffe sans effet --------------------------------------------------------

async def test_chauffe_sans_effet(banc):
    """Pont commandable mais sourd : un message pour toute la panne, retiré à la chauffe suivante."""
    b, c = await _maison(banc)
    c.sourde = lambda _valeur: True
    await _chauffer(b)
    await c.passer(20)
    assert (b.lire(CYCLE), _mobiles(b), _affichees(b)) == ("on", [], []), "des essais restent à faire"
    await c.passer(40)
    assert (b.lire(CYCLE), b.lire(CONSIGNE), c.ballon) == ("off", "10", 35.0)
    assert (_mobiles(b), _affichees(b)) == ([FROID], [FROID])
    for _ in range(3):
        await b.avancer(hours=8)
        await _chauffer(b)
        await c.passer(60)
    assert (_mobiles(b), _affichees(b)) == ([FROID], [FROID]), "même panne : rien de plus"
    c.sourde = lambda _valeur: False
    await _chauffer(b)
    await c.passer(60)
    assert (b.lire(CONSIGNE), _mobiles(b), _affichees(b)) == ("10", [FROID], [])
    c.sourde = lambda _valeur: True
    await c.refroidir()
    await _chauffer(b)
    await c.passer(60)
    assert _mobiles(b) == [FROID, FROID], "une nouvelle panne est de nouveau signalée"


async def test_consigne_refusee(banc):
    b, c = await _maison(banc)
    c.refuse = True
    await _chauffer(b)
    await c.passer(2)
    assert (b.lire(CYCLE), _mobiles(b), _affichees(b)) == ("off", [FROID], [FROID])


async def test_ballon_illisible(banc):
    """La chauffe est refusée avant toute commande : l'eau chaude manque tout autant."""
    b, c = await _maison(banc, **{BALLON: ("unavailable", {"provenance": "indisponible"})})
    await _chauffer(b)
    await c.passer(2)
    assert (c.recues, _mobiles(b)) == ([], [FROID])


@pytest.mark.parametrize("mode", ["ponctuel", "desinfection"])
@pytest.mark.parametrize("perdues", [0, 1, 2, 3])
async def test_alerte_si_et_seulement_si_rien_n_a_chauffe(banc, mode, perdues):
    """Premières commandes perdues. Un essai tardif qui passe, même après le watchdog, suffit."""
    b, c = await _maison(banc)
    c.sourde = lambda _valeur: len(c.recues) <= perdues
    await _chauffer(b, mode)
    await c.passer(120)
    assert (b.lire(CYCLE), b.lire(CONSIGNE)) == ("off", "10")
    attendu = [FROID] if c.ballon == 35 else []
    assert (_mobiles(b), _affichees(b)) == (attendu, attendu)
    assert perdues > 1 or not attendu


# -- pont non commandable : une autre alerte s'en charge -----------------------

async def test_pont_absent_plus_de_30_min(banc):
    b, c = await _maison(banc, **{PONT: "off"})
    await _chauffer(b)
    await c.passer(100)
    await b.poser(PONT, "on")
    await c.passer(60)
    assert (b.lire(CYCLE), _mobiles(b), _affichees(b)) == ("off", [], [])


async def test_pont_revenu_apres_la_chauffe(banc):
    """Revenu avant 30 min : l'alerte du pont n'a rien dit, l'eau chaude manque."""
    b, c = await _maison(banc)
    c.sourde = lambda _valeur: True
    await _chauffer(b)
    await c.passer(28)
    await b.poser(PONT, "off")
    await c.passer(20)
    assert (b.lire(CYCLE), _mobiles(b)) == ("off", [])
    await b.poser(PONT, "on")
    await c.passer(1)
    assert _mobiles(b) == [FROID]


@pytest.mark.parametrize("retour", [29, 35, 45, 55, 100])
async def test_pont_perdu_avant_la_chauffe(banc, retour):
    """Absent 31 min ou plus : l'alerte du pont a prévenu, même s'il revient avant la fin."""
    b, c = await _maison(banc)
    await b.poser(PONT, "off")
    await b.avancer(minutes=2)
    await _chauffer(b)
    await c.passer(retour)
    await b.poser(PONT, "on")
    await c.passer(60)
    assert (b.lire(CYCLE), c.recues, _mobiles(b)) == ("off", [], [])


@pytest.mark.parametrize("sourde", [False, True])
async def test_pont_revenu_pendant_la_chauffe_suivante(banc, sourde):
    """On juge à la fin de la chauffe en cours, pas au retour du pont."""
    b, c = await _maison(banc, **{f"{ACK}_status": "timeout"})
    await b.poser(PONT, "off")
    await _chauffer(b)  # se ferme aussitôt : aucune commande possible
    await c.passer(5)
    b.etat(f"{ACK}_status", "applied")
    await _chauffer(b)
    await c.passer(5)
    c.sourde = lambda _valeur: sourde
    await b.poser(PONT, "on")
    await c.passer(5)
    assert _mobiles(b) == []
    await c.passer(80)
    assert (b.lire(CYCLE), _mobiles(b)) == ("off", [FROID] if sourde else [])


# -- la chaudière prend la consigne trop tard, ou le ballon est déjà chaud ------

@pytest.mark.parametrize("retard, statut", [
    (52, "accepted"),  # incident C59 du 2026-11-04 : prise après la fermeture du cycle
    (5, "timeout"), (12, "timeout"), (5, None), (12, None)])
async def test_consigne_prise_trop_tard(banc, retard, statut):
    """Prise, puis rabaissée dans la minute : un seul message, affiché tant que l'eau est froide."""
    b, c = await _maison(banc)

    def recevoir(appel):
        if appel.data["topic"] != "boilerack/command":
            return
        charge = appel.data["payload"]
        charge = json.loads(charge) if isinstance(charge, str) else charge
        valeur = int(charge["value"])
        c.recues.append(valeur)

        def repondre(etat):
            b.etat(f"{ACK}_request_id", charge["request_id"])
            b.etat(f"{ACK}_status", etat)

        if valeur == 10:
            c.regler(valeur)
            repondre("applied")
            return
        b.hass.loop.call_later(retard, c.regler, valeur)
        if statut == "accepted":
            repondre(statut)
        elif statut:
            b.hass.loop.call_later(10, repondre, statut)

    b.simuler("mqtt.publish", recevoir)
    b.etat(f"{ACK}_status", "timeout")
    for _ in range(3):
        await _chauffer(b)
        await c.passer(60)
        await b.avancer(hours=7)
        assert (b.lire(CYCLE), b.lire(CONSIGNE)) == ("off", "10")
        assert (_mobiles(b), _affichees(b)) == ([FROID], [FROID] if c.ballon < 45 else [])


@pytest.mark.parametrize("sourde", [False, True])
@pytest.mark.parametrize("ballon", [50, 58, 62])
async def test_ballon_deja_chaud(banc, ballon, sourde):
    """Rien à refaire : une chauffe sans commande, ou perdue, n'est pas une eau froide."""
    b, c = await _maison(banc, **{BALLON: (ballon, {"provenance": "mesure"})})
    c.ballon, c.sourde = float(ballon), lambda _valeur: sourde
    await _chauffer(b)
    await c.passer(60)
    assert (b.lire(CYCLE), _mobiles(b)) == ("off", [])


async def test_consigne_illisible_pendant_une_chauffe_reussie(banc):
    b, c = await _maison(banc, **{CONSIGNE: "unavailable"})
    c.regler = lambda valeur: b.etat(SECURISEE, valeur)
    await _chauffer(b)
    await c.passer(120)
    assert (b.lire(CYCLE), _mobiles(b)) == ("off", [])


# -- consigne restée haute -----------------------------------------------------

async def test_consigne_restee_haute(banc):
    b, c = await _maison(banc)
    c.sourde = lambda valeur: valeur == 10
    await _chauffer(b)
    while b.lire(CYCLE) == "off" or c.recues.count(10) == 0:
        await c.passer(1)
    while b.lire(CYCLE) == "on":
        await c.passer(1)
    await b.avancer(minutes=28)
    assert (float(b.lire(CONSIGNE)) > 10, _mobiles(b)) == (True, [])
    await b.avancer(minutes=3)
    assert (_mobiles(b), _affichees(b)) == ([CHAUD], [CHAUD])
    await b.avancer(hours=24)
    assert (_mobiles(b), _affichees(b)) == ([CHAUD], [CHAUD])
    c.regler(10)
    await b.avancer(minutes=1)
    assert (_mobiles(b), _affichees(b)) == ([CHAUD], [])


async def test_pipeline_reste_a_on(banc):
    """Le gardien est inhibé, donc rien ne rabaisse : l'alerte ne doit pas l'être aussi."""
    b, c = await _maison(banc)
    await b.appeler("input_boolean.turn_on", {"entity_id": PIPELINE})
    c.regler(55)
    await b.avancer(minutes=31)
    assert (c.recues, _mobiles(b)) == ([], [CHAUD])


@pytest.mark.parametrize("absence", [10, 45, 600])
async def test_pont_revenu_gardien_efficace(banc, absence):
    b, c = await _maison(banc, **{PONT: "off"})
    c.regler(55)
    await b.avancer(minutes=absence)
    await b.poser(PONT, "on")
    await b.avancer(hours=2)
    assert (b.lire(CONSIGNE), c.recues, _mobiles(b), _affichees(b)) == ("10", [10], [], [])


@pytest.mark.parametrize("panne", [PONT, CONSIGNE])
@pytest.mark.parametrize("secondes", [1735, 1750, 1770, 1790, 1810])
async def test_retour_juste_avant_30_minutes(banc, panne, secondes):
    """Le gardien a 5 minutes, même si le pont ou la consigne revient à la dernière seconde."""
    b, c = await _maison(banc, **{PONT: "off"} if panne == PONT else {})
    c.regler(55)
    if panne == CONSIGNE:
        await b.poser(CONSIGNE, "unavailable")
    await b.avancer(seconds=secondes)
    await b.poser(panne, "on" if panne == PONT else 55)
    await b.avancer(hours=1)
    assert (b.lire(CONSIGNE), _mobiles(b)) == ("10", [])


async def test_pont_revenu_mais_sourd(banc):
    b, c = await _maison(banc, **{PONT: "off"})
    c.sourde = lambda _valeur: True
    c.regler(55)
    await b.avancer(hours=3)
    assert _mobiles(b) == []
    await b.poser(PONT, "on")
    await b.avancer(minutes=4)
    assert (c.recues, _mobiles(b)) == ([10, 10], [])
    await b.avancer(minutes=2)
    assert (_mobiles(b), _affichees(b)) == ([CHAUD], [CHAUD])


async def test_consigne_illisible(banc):
    """Consigne basse illisible : silence. Consigne haute qui clignote : un seul message."""
    b, c = await _maison(banc)
    await b.poser(CONSIGNE, "unavailable")
    await b.avancer(hours=2)
    c.regler(10)
    await b.avancer(minutes=10)
    assert _mobiles(b) == []
    c.sourde = lambda _valeur: True
    c.regler(55)
    for _ in range(12):
        await b.avancer(minutes=20)
        await b.poser(CONSIGNE, "unavailable")
        await b.avancer(minutes=5)
        c.regler(55)
    assert (_mobiles(b), _affichees(b)) == ([CHAUD], [CHAUD])


async def test_chauffe_commencee_pendant_l_attente(banc):
    """Pont revenu, puis chauffe lancée : la consigne haute est voulue."""
    b, c = await _maison(banc, **{PONT: "off"})
    c.sourde = lambda valeur: valeur == 10
    c.regler(55)
    await b.avancer(minutes=40)
    await b.poser(PONT, "on")
    await b.avancer(minutes=3)
    c.sourde = lambda _valeur: False
    await _chauffer(b)
    await c.passer(90)
    assert (b.lire(CONSIGNE), _mobiles(b)) == ("10", [])


# -- panne secteur -------------------------------------------------------------

async def test_panne_secteur(banc):
    """Consigne de secours : silence. Pas rabaissée 30 min après la panne : alerte."""
    b, c = await _maison(banc)
    await b.poser(COUPURE, "on")
    await b.avancer(minutes=1)
    c.regler(55)
    await b.avancer(hours=3)
    assert (b.lire(PANNE), _mobiles(b)) == ("on", [])
    c.sourde = lambda _valeur: True
    await b.poser(COUPURE, "off")
    await b.avancer(minutes=25)
    assert (b.lire(PANNE), _mobiles(b)) == ("off", [])
    await b.avancer(minutes=15)
    assert _mobiles(b) == [CHAUD]


async def test_chauffe_coupee_par_une_panne(banc):
    b, c = await _maison(banc)
    c.sourde = lambda _valeur: True
    await _chauffer(b)
    await c.passer(5)
    await b.poser(COUPURE, "on")
    await c.passer(60)
    await b.poser(COUPURE, "off")
    await b.avancer(hours=2)
    assert (b.lire(CYCLE), b.lire(PANNE), _mobiles(b)) == ("off", "off", [])


# -- robustesse ----------------------------------------------------------------

def _tolerer_envoi_manque(b):
    """Une alerte détachée qui échoue laisse une erreur au journal : attendue ici."""
    boucle, suite = b.hass.loop, b.hass.loop.get_exception_handler()
    boucle.set_exception_handler(
        lambda b_, c: None if isinstance(c.get("exception"), HomeAssistantError) else suite(b_, c))


@pytest.mark.parametrize("telephone", ["absent", "erreur", "bloque"])
@pytest.mark.parametrize("cas", ["chauffe", "consigne"])
async def test_envoi_mobile_impossible(banc, cas, telephone):
    """La persistante est posée, puis retirée au rétablissement."""
    b, c = await _maison(banc)
    _tolerer_envoi_manque(b)

    async def _envoyer(_appel):
        if telephone == "bloque":
            await asyncio.sleep(3600)
        raise HomeAssistantError("envoi refusé")

    if telephone == "absent":
        await b.appeler("input_text.set_value", {
            "entity_id": "input_text.telephone_parent_1_notify", "value": "notify.disparu"})
    else:
        b.simuler(MOBILE, _envoyer)
    if cas == "chauffe":
        c.refuse = True
        await _chauffer(b)
        await c.passer(2)
        assert _affichees(b) == [FROID]
        c.refuse = False
        await _chauffer(b)
    else:
        c.sourde = lambda _valeur: True
        c.regler(55)
        await b.avancer(minutes=31)
        assert _affichees(b) == [CHAUD]
        c.regler(10)
    await c.passer(4)  # une consigne haute compte si elle tient 2 minutes
    assert _affichees(b) == []


async def test_rechargement_sans_modification(banc):
    """Le suivi continue : ni second message, ni persistante oubliée."""
    b, c = await _maison(banc)
    c.sourde = lambda _valeur: True
    c.regler(55)
    await b.avancer(minutes=20)
    await b.recharger("automation")
    await b.avancer(minutes=11)
    await b.recharger("automation")
    await b.avancer(hours=1)
    assert (_mobiles(b), _affichees(b)) == ([CHAUD], [CHAUD])
    c.regler(10)
    await b.avancer(minutes=1)
    assert _affichees(b) == []


async def test_redemarrage_consigne_haute(banc):
    """Les 30 minutes repartent de la stabilisation ; l'alerte est alors redonnée une fois."""
    b, c = await _maison(banc)
    c.sourde = lambda _valeur: True
    c.regler(55)
    await b.avancer(minutes=31)
    assert _mobiles(b) == [CHAUD]
    await b.redemarrer(etats={**SOURCES, CONSIGNE: 55, SECURISEE: 55})
    b.simuler("mqtt.publish", c.recevoir)
    await b.avancer(minutes=20)
    assert _affichees(b) == []
    await b.avancer(minutes=25)
    assert (_mobiles(b), _affichees(b)) == ([CHAUD, CHAUD], [CHAUD])
