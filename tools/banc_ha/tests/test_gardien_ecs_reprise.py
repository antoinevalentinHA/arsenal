"""Gardien de consigne ECS hors cycle : réessayer quand l'empêchement a cessé.

Gardien, scripts, retry, entrée et sortie de panne réels ; seuls la chaudière,
son pont et l'envoi mobile sont simulés.
"""
import json
from datetime import timedelta
from functools import partial

import pytest
from homeassistant.core import callback
from homeassistant.helpers.event import async_call_later

GARDIEN = "10250000000006"
AUTOS = [GARDIEN, "10040000000001", "10040000000002", "10120000000018", "10250000000008",
         "10250000000022", "10250000000025", "10250000000028", "10250000000029",
         "10250000000030", "10250000000031"]
PANNE = "input_boolean.panne_secteur_active"
STABLE = "input_boolean.systeme_stable"
VERROU = "input_boolean.ecs_cycle_en_cours"
PIPELINE = "input_boolean.ecs_pipeline_en_cours"
CYCLE = "script.chauffage_ecs_cycle"
COUPURE = "binary_sensor.coupure_secteur"
COMMANDABLE = "binary_sensor.boiler_commandable_dhw_setpoint"
INCOHERENTE = "binary_sensor.ecs_consigne_hors_cycle_incoherente"
CONSIGNE = "sensor.boiler_dhw_setpoint"
BALLON = "sensor.ecs_temperature_ballon_securisee"
ACK = "sensor.boiler_ack_dhw_set_setpoint"
ENVOIS = ("script.notification_envoyer", "script.notification_envoyer_avance")
SOURCES = {
    COUPURE: "off", COMMANDABLE: "on", CONSIGNE: "10",
    "sensor.ecs_consigne_chaudiere_securisee": "10",
    BALLON: ("35", {"provenance": "mesure"}),
    "binary_sensor.bluetti_sortie_ac_active": "off",
    "binary_sensor.bluetti_batterie_critique": "off",
    "binary_sensor.bluetti_batterie_faible": "off",
    "binary_sensor.presence_famille_unifiee": "on",
    "sensor.chauffage_autorisation_cible": "neutre",
    "sensor.ecs_signature_thermique_chauffe": "nominale",
    f"{ACK}_status": "applied", f"{ACK}_request_id": "ancien",
}


class Chaudiere:
    """Chaudière derrière son pont, muette ou non, avec ses délais en secondes."""

    def __init__(self, b):
        self.b, self.muette, self.recues = b, False, []
        self.reponse, self.telemetrie = 0, 0

    def brancher(self):
        self.b.simuler("system_log.write")
        for envoi in ENVOIS:
            self.b.simuler(envoi)
        self.b.simuler("mqtt.publish", self._recevoir)

    def _plus_tard(self, delai, action, *args):
        if delai:
            async_call_later(self.b.hass, delai, callback(lambda _quand: action(*args)))
        else:
            action(*args)

    def _recevoir(self, appel):
        if appel.data["topic"] != "boilerack/command":
            return
        charge = appel.data["payload"]
        charge = json.loads(charge) if isinstance(charge, str) else charge
        self.recues.append((int(charge["value"]), self.b.lire(PANNE), self.b.lire(PIPELINE)))
        if not self.muette:
            self._plus_tard(self.reponse, self._repondre, charge)

    def _repondre(self, charge):
        self.b.etat(f"{ACK}_request_id", charge["request_id"])
        self.b.etat(f"{ACK}_status", "applied")
        self._plus_tard(self.telemetrie, partial(self.b.etat, CONSIGNE, charge["value"]))

    @property
    def valeurs(self):
        return [valeur for valeur, _, _ in self.recues]

    @property
    def messages(self):
        return [a.data["titre"] for envoi in ENVOIS for a in self.b.liste(envoi)]


async def _maison(banc, **etats):
    b = await banc(automatisations=AUTOS, scripts="*",
                   templates=["ecs/consigne_incoherente.yaml"], etats={**SOURCES, **etats})
    c = Chaudiere(b)
    c.brancher()
    await b.appeler("input_number.set_value",
                    {"entity_id": "input_number.ecs_consigne_temperature", "value": 50})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    return b, c


async def _panne(b, consigne="55"):
    """Panne ouverte depuis 10 min, consigne laissée haute, plus aucun cycle."""
    await b.poser(COUPURE, "on")
    await b.avancer(minutes=1)
    await b.poser(CONSIGNE, consigne)
    await b.avancer(minutes=9)
    assert (b.lire(PANNE), b.lire(INCOHERENTE)) == ("on", "on")


async def _empeche(banc, pont="off"):
    """Hors panne : consigne haute, le gardien a déjà épuisé ses deux essais sans pont."""
    b, c = await _maison(banc, **{COMMANDABLE: pont})
    await b.poser(CONSIGNE, "55")
    await b.avancer(minutes=5)
    assert (b.lire(INCOHERENTE), c.recues) == ("on", [])
    return b, c


# -- le défaut ---------------------------------------------------------------

async def test_sortie_de_panne_pont_revenu_plus_tard(banc):
    """Pont absent à la clôture, revenu 15 min après : la consigne redescend."""
    b, c = await _maison(banc)
    await _panne(b)
    await b.poser(COMMANDABLE, "off")
    await b.poser(COUPURE, "off")
    await b.avancer(minutes=6)
    assert (b.lire(PANNE), c.recues) == ("off", [])
    await b.avancer(minutes=15)
    await b.poser(COMMANDABLE, "on")
    await b.avancer(minutes=2)
    assert (b.lire(CONSIGNE), c.valeurs) == ("10", [10])
    await b.avancer(hours=12)
    assert c.valeurs == [10], "rien n'est rejoué ensuite"
    assert c.messages == ["⚠️ Coupure secteur détectée", "✅ Courant rétabli"]


async def test_sortie_de_panne_commande_perdue(banc):
    """La commande de la sortie reste sans réponse : le gardien reprend une minute après."""
    b, c = await _maison(banc)
    await _panne(b)
    c.muette = True
    await b.poser(COUPURE, "off")
    await b.avancer(minutes=5, seconds=20)
    assert (b.lire(PANNE), c.valeurs) == ("off", [10])
    c.muette = False
    await b.avancer(minutes=2)
    assert (b.lire(CONSIGNE), c.valeurs) == ("10", [10, 10])


@pytest.mark.parametrize("absent", ["off", "unknown", "unavailable"])
async def test_retour_du_pont(banc, absent):
    """Retour depuis `off`, `unknown` ou `unavailable` : même reprise."""
    b, c = await _empeche(banc, absent)
    await b.poser(COMMANDABLE, "on")
    await b.avancer(minutes=2)
    assert (b.lire(CONSIGNE), c.valeurs, c.messages) == ("10", [10], [])


async def test_redemarrage_pont_revenu_apres_3_min(banc):
    """Stabilisation sans pont : l'essai du démarrage échoue, le retour le reprend."""
    b, c = await _empeche(banc)
    await b.redemarrer(etats={**SOURCES, CONSIGNE: "55", COMMANDABLE: "unavailable"})
    c.brancher()
    await b.avancer(minutes=3)
    assert (b.lire(STABLE), b.lire(INCOHERENTE), c.recues) == ("on", "on", [])
    await b.poser(COMMANDABLE, "on")
    await b.avancer(minutes=2)
    assert (b.lire(CONSIGNE), c.valeurs) == ("10", [10])


async def test_redemarrage_pendant_un_cycle_pont_revenu_apres_3_min(banc):
    """Cycle interrompu par un arrêt de 4 h : une fois le verrou levé, même reprise."""
    b, c = await _maison(banc)
    if "ecs_cycle_watchdog" not in str(next(
            a for a in b.config["automation"] if a["id"] == "10250000000022")):
        pytest.skip("verrou de cycle non soldé au démarrage : le gardien reste inhibé (C61 §5, W6)")
    await b.appeler(CYCLE, {"mode": "ponctuel"}, attendre=False)
    await b.avancer(minutes=5)
    assert (b.lire(VERROU), b.lire(CONSIGNE)) == ("on", str(c.valeurs[0]))
    haute = c.valeurs[0]
    c.recues.clear()
    await b.redemarrer(arret=timedelta(hours=4), etats={
        **SOURCES, CONSIGNE: haute, COMMANDABLE: "unavailable"})
    c.brancher()
    await b.avancer(minutes=3)
    assert (b.lire(VERROU), b.lire(PIPELINE), c.recues) == ("off", "off", [])
    await b.poser(COMMANDABLE, "on")
    await b.avancer(minutes=2)
    assert (b.lire(CONSIGNE), c.valeurs) == ("10", [10])


# -- signal reçu pendant une exécution (`mode: single`) ------------------------

@pytest.mark.parametrize("retour", [5, 12])
async def test_pont_revenu_pendant_ou_juste_apres_l_execution(banc, retour):
    """Retour pendant les 10 s d'attente (2e essai) ou juste après (reprise à 1 min)."""
    b, c = await _maison(banc, **{COMMANDABLE: "off"})
    await b.poser(CONSIGNE, "55")
    await b.avancer(seconds=20 + retour)
    await b.poser(COMMANDABLE, "on")
    await b.avancer(minutes=2)
    assert (b.lire(CONSIGNE), c.valeurs) == ("10", [10])


async def test_deux_retours_dans_la_meme_execution(banc):
    """Fin de panne pendant l'exécution lancée par le pont : un seul jeu d'essais."""
    b, c = await _maison(banc)
    await _panne(b)
    await b.poser(COMMANDABLE, "off")
    c.muette = True
    await b.appeler("input_boolean.turn_off", {"entity_id": PANNE})
    await b.avancer(seconds=5)
    await b.poser(COMMANDABLE, "on")
    await b.avancer(minutes=1, seconds=40)
    assert c.valeurs == [10, 10]
    assert b.lire(CONSIGNE) == "55"


# -- ne jamais écrire pendant un cycle, un pipeline ou une panne ---------------

@pytest.mark.parametrize("regime", [VERROU, PIPELINE, PANNE])
async def test_silence_dans_les_autres_regimes(banc, regime):
    """Le pont revient, la panne finit : aucun essai si un autre régime est actif."""
    b, c = await _empeche(banc)
    await b.appeler("input_boolean.turn_on", {"entity_id": regime})
    await b.poser(COMMANDABLE, "on")
    await b.avancer(minutes=5)
    if regime != PANNE:
        await b.appeler("input_boolean.turn_on", {"entity_id": PANNE})
        await b.appeler("input_boolean.turn_off", {"entity_id": PANNE})
        await b.avancer(minutes=5)
    assert c.recues == []


async def test_panne_ouverte_entre_les_deux_essais(banc):
    """Le second essai n'a pas lieu si une panne s'ouvre pendant l'attente."""
    b, c = await _empeche(banc)
    c.muette = True
    await b.poser(COMMANDABLE, "on")
    await b.avancer(minutes=1, seconds=5)
    assert c.valeurs == [10]
    await b.appeler("input_boolean.turn_on", {"entity_id": PANNE})
    await b.avancer(minutes=10)
    assert c.recues == [(10, "off", "off")]


async def test_nouvelle_coupure_dans_la_minute(banc):
    """Panne close puis rouverte avant une minute : la reprise est annulée."""
    b, c = await _maison(banc)
    await _panne(b)
    await b.appeler("input_boolean.turn_off", {"entity_id": PANNE})
    await b.avancer(seconds=40)
    await b.appeler("input_boolean.turn_on", {"entity_id": PANNE})
    await b.avancer(minutes=10)
    assert c.recues == []


@pytest.mark.parametrize("avance", [55, 30])
async def test_cycle_demarre_avant_la_reprise(banc, avance):
    """Un cycle part dans la minute : le gardien se tait, la chauffe a lieu."""
    b, c = await _empeche(banc)
    await b.poser(COMMANDABLE, "on")
    await b.avancer(seconds=avance)
    await b.appeler(CYCLE, {"mode": "ponctuel"}, attendre=False)
    await b.avancer(minutes=5)
    assert b.lire(CYCLE) == "on"
    assert len(c.valeurs) == 1 and c.valeurs[0] > 40


# -- charge et silence ---------------------------------------------------------

async def _osciller(b, on, off, heures=24):
    fin = b.maintenant + timedelta(hours=heures)
    while b.maintenant < fin:
        await b.poser(COMMANDABLE, "on")
        await b.avancer(seconds=on)
        await b.poser(COMMANDABLE, "off")
        await b.avancer(seconds=off)


async def test_pont_qui_oscille_vite(banc):
    """Retours de moins d'une minute : aucune commande."""
    b, c = await _empeche(banc)
    await _osciller(b, 45, 45, heures=2)
    assert c.recues == []


async def test_pont_qui_oscille_et_repond(banc):
    """Une seule commande suffit, quel que soit le nombre de retours."""
    b, c = await _empeche(banc)
    await _osciller(b, 90, 90, heures=6)
    assert c.valeurs == [10]


async def test_pont_qui_oscille_sans_repondre(banc):
    """Au plus deux commandes par retour, et rien entre deux retours."""
    b, c = await _empeche(banc)
    c.muette = True
    await _osciller(b, 300, 3300, heures=24)
    assert len(c.valeurs) == 48 and set(c.valeurs) == {10}
    assert c.messages == []


async def test_echec_durable_silencieux(banc):
    """Pont présent mais muet : deux essais, puis plus rien, et aucune alerte."""
    b, c = await _empeche(banc)
    c.muette = True
    await b.poser(COMMANDABLE, "on")
    await b.avancer(hours=24)
    assert (c.valeurs, c.messages, b.lire(CONSIGNE)) == ([10, 10], [], "55")


# -- chemins inchangés ---------------------------------------------------------

@pytest.mark.parametrize("reponse,telemetrie", [(0, 0), (7, 35)])
async def test_sortie_de_panne_nominale(banc, reponse, telemetrie):
    """Pont présent : la sortie rabaisse seule, le gardien n'ajoute aucune commande."""
    b, c = await _maison(banc)
    await _panne(b)
    c.reponse, c.telemetrie = reponse, telemetrie
    await b.poser(COUPURE, "off")
    await b.avancer(minutes=10)
    assert (b.lire(PANNE), b.lire(CONSIGNE), c.valeurs) == ("off", "10", [10])


async def test_correction_nominale(banc):
    """Écart hors panne, pont présent : correction après 20 s, comme avant."""
    b, c = await _maison(banc)
    await b.poser(CONSIGNE, "55")
    await b.avancer(seconds=15)
    assert c.recues == []
    await b.avancer(minutes=5)
    assert (b.lire(CONSIGNE), c.valeurs, c.messages) == ("10", [10], [])


async def test_consigne_deja_basse(banc):
    """Rien à corriger : panne et retours du pont ne produisent aucune commande."""
    b, c = await _maison(banc)
    await _panne(b, consigne="10.5")
    await b.poser(CONSIGNE, "10")
    await b.appeler("input_boolean.turn_off", {"entity_id": PANNE})
    await _osciller(b, 90, 90, heures=1)
    assert c.recues == []
