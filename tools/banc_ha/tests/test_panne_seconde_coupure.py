"""Nouvelle coupure pendant le cycle ECS de secours : elle ouvre un épisode.

Entrée, sortie, capteurs et cycle ECS réels ; seuls l'onduleur, la chaudière et
l'envoi mobile sont simulés.
"""
import json
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError

UPS = "sensor.ups_code_d_etat"
COUPURE = "binary_sensor.coupure_secteur"
EPISODE = "input_boolean.panne_secteur_active"
CONFORT = "input_boolean.mode_confort_chauffage"
STABLE = "input_boolean.systeme_stable"
CYCLE = "script.chauffage_ecs_cycle"
VERROU = "input_boolean.ecs_cycle_en_cours"
CONSIGNE = "sensor.boiler_dhw_setpoint"
BALLON = "sensor.ecs_temperature_ballon_securisee"
ACK = "sensor.boiler_ack_dhw_set_setpoint"
ENVOI = "script.notification_envoyer_avance"
CRENEAU = "binary_sensor.ecs_creneau_ponctuel_en_cours"
FIGE = "input_text.ecs_resume_dernier_cycle_fige"
OFFSET = "input_number.ecs_off_normal"
COUPE, RETABLI = "⚠️ Coupure secteur détectée", "✅ Courant rétabli"
SOURCES = {
    UPS: "OL", "sensor.ups_autonomie_de_la_batterie": "3000",
    "sensor.ups_autonomie_de_la_batterie_faible": "300",
    "sensor.bluetti_ac_input_voltage": "unavailable",
    "binary_sensor.bluetti_sortie_ac_active": "on",
    "binary_sensor.bluetti_batterie_critique": "off",
    "binary_sensor.bluetti_batterie_faible": "off",
    "binary_sensor.presence_famille_unifiee": "on",
    "sensor.chauffage_autorisation_cible": "neutre",
    "sensor.ecs_signature_thermique_chauffe": "nominale",
    "binary_sensor.boiler_commandable_dhw_setpoint": "on",
    CONSIGNE: "10", "sensor.ecs_consigne_chaudiere_securisee": "10",
    BALLON: ("35", {"provenance": "mesure"}),
    CRENEAU: "off", f"{ACK}_status": "applied", f"{ACK}_request_id": "ancien",
}


class Maison:
    """Banc, consignes reçues par la chaudière et messages datés (minutes)."""

    def __init__(self, b):
        self.b, self.debut, self.consignes, self.messages = b, b.maintenant, [], []
        self.pont_muet = False

    def brancher(self):
        self.b.simuler(ENVOI, self._message)
        self.b.simuler("script.notification_envoyer")
        self.b.simuler("system_log.write")
        self.b.simuler("mqtt.publish", self._commande)

    def _minute(self):
        return round((self.b.maintenant - self.debut).total_seconds() / 60)

    def _message(self, appel):
        self.messages.append((self._minute(), appel.data["titre"]))

    def _commande(self, appel):
        if appel.data["topic"] != "boilerack/command":
            return
        charge = appel.data["payload"]
        charge = json.loads(charge) if isinstance(charge, str) else charge
        self.consignes.append((self._minute(), charge["value"]))
        if self.pont_muet:
            return
        for entite in (CONSIGNE, "sensor.ecs_consigne_chaudiere_securisee"):
            self.b.etat(entite, charge["value"])
        self.b.etat(f"{ACK}_request_id", charge["request_id"])
        self.b.etat(f"{ACK}_status", "applied")

    @property
    def chauffes(self):
        """Consignes hautes : une par cycle tant que la chauffe est nominale."""
        return [minute for minute, valeur in self.consignes if int(valeur) > 40]

    async def ups(self, code, **duree):
        await self.b.poser(UPS, code)
        await self.b.avancer(**duree)

    def lire(self, *entites):
        return tuple(self.b.lire(e) for e in entites)


async def _maison(banc, **etats):
    b = await banc(
        automatisations=["10040000000001", "10040000000002", "10250000000006",
                         "10250000000008", "10250000000022", "10120000000018",
                         "10250000000001", "10250000000009", "10250000000011", "10250000000019",
                         "10250000000024", "10250000000026", "10250000000027"],
        scripts="*", templates=["system/coupure_secteur.yaml", "system/panne_secteur_en_cours.yaml",
                                "system/ups.yaml", "bluetti/secteur_present.yaml",
                                "ecs/consigne_incoherente.yaml", "ecs/log/temperature_max.yaml",
                                "ecs/temperature_max_reelle_cycle.yaml"],
        etats={**SOURCES, **etats})
    m = Maison(b)
    m.brancher()
    await b.appeler("input_number.set_value",
                    {"entity_id": "input_number.ecs_temperature_desinfection", "value": 60})
    await b.appeler("input_number.set_value",
                    {"entity_id": "input_number.ecs_consigne_temperature", "value": 50})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    return m


async def test_seconde_coupure_pendant_le_cycle(banc):
    """Retour de 10 min, puis nouvelle coupure : second épisode, un seul cycle à la fois."""
    m = await _maison(banc)
    await m.ups("OB DISCHRG", minutes=5)
    assert m.lire(EPISODE, CYCLE, VERROU) == ("on", "on", "on")
    await m.ups("OL", minutes=10)
    assert m.lire(EPISODE, CONFORT, CYCLE) == ("off", "off", "on"), "le cycle va à son terme"
    await m.ups("OB DISCHRG", minutes=1)
    assert m.lire(EPISODE, CONFORT, CYCLE) == ("on", "on", "on")
    await m.b.avancer(minutes=5)
    assert [t for _, t in m.messages] == [COUPE, RETABLI, COUPE]
    assert "cycle précédent non terminé" in m.b.liste(ENVOI)[-1].data["message"]
    m.b.etat(BALLON, "61", {"provenance": "mesure"})
    await m.b.avancer(hours=3)
    assert m.lire(EPISODE, CYCLE, VERROU, CONSIGNE) == ("on", "off", "off", "10")
    assert len(m.chauffes) == 1, "pas de second cycle"
    await m.ups("OL", minutes=6)
    assert m.lire(EPISODE, CONFORT) == ("off", "off")
    assert [t for _, t in m.messages] == [COUPE, RETABLI, COUPE, RETABLI]


async def test_trois_coupures_pendant_le_cycle(banc):
    """Rien ne reste bloqué d'un épisode à l'autre."""
    m = await _maison(banc)
    for _ in range(3):
        await m.ups("OB DISCHRG", minutes=2)
        assert m.lire(EPISODE) == ("on",)
        await m.ups("OL", minutes=6)
        assert m.lire(EPISODE) == ("off",)
    assert m.lire(CYCLE) == ("on",)
    assert len(m.chauffes) == 1
    assert [t for _, t in m.messages] == [COUPE, RETABLI] * 3


async def test_message_au_debut_de_la_coupure(banc):
    """L'alerte part avec la réponse de la chaudière, pas à la fin du cycle."""
    m = await _maison(banc)
    await m.ups("OB DISCHRG", minutes=2)
    assert [t for _, t in m.messages] == [COUPE]
    assert "cycle désinfection déclenché — statut applied" in m.b.liste(ENVOI)[0].data["message"]
    await m.ups("OL", hours=3)
    assert [t for _, t in m.messages] == [COUPE, RETABLI], "aucune alerte après le retour"


async def test_chaudiere_muette(banc):
    """Consigne sans réponse : le message part quand même, avec son statut."""
    m = await _maison(banc, **{f"{ACK}_status": "timeout"})
    m.pont_muet = True
    await m.ups("OB DISCHRG", minutes=2)
    assert "statut timeout" in m.b.liste(ENVOI)[0].data["message"]
    assert m.lire(EPISODE, CYCLE) == ("on", "off")


async def test_retour_court(banc):
    """Retour de moins de 5 min, ou de quelques secondes : même épisode, rien n'est rejoué."""
    m = await _maison(banc)
    await m.ups("OB DISCHRG", minutes=5)
    for duree in ({"seconds": 20}, {"minutes": 3}, {"seconds": 5}):
        await m.ups("OL", **duree)
        await m.ups("OB DISCHRG", minutes=6)
        assert m.lire(EPISODE) == ("on",)
    assert len(m.chauffes) == 1
    assert [t for _, t in m.messages] == [COUPE]


async def test_coupures_breves_rapprochees(banc):
    """Moins de 30 s de coupure, plusieurs fois de suite : aucun épisode."""
    m = await _maison(banc)
    for _ in range(4):
        await m.ups("OB DISCHRG", seconds=20)
        await m.ups("OL", seconds=10)
    await m.b.avancer(minutes=10)
    assert m.lire(EPISODE) == ("off",)
    assert (m.chauffes, m.messages) == ([], [])


async def test_coupure_apres_la_fin_du_cycle(banc):
    """Cycle terminé : un nouvel épisode a droit à son propre cycle, comme avant."""
    m = await _maison(banc)
    await m.ups("OB DISCHRG", minutes=5)
    m.b.etat(BALLON, "61", {"provenance": "mesure"})
    await m.ups("OL", minutes=30)
    assert m.lire(EPISODE, CYCLE) == ("off", "off")
    m.b.etat(BALLON, "40", {"provenance": "mesure"})
    await m.ups("OB DISCHRG", minutes=2)
    assert m.lire(EPISODE, CYCLE) == ("on", "on")
    assert len(m.chauffes) == 2
    assert [t for _, t in m.messages] == [COUPE, RETABLI, COUPE]


@pytest.mark.parametrize("courant", ["OB DISCHRG", "OL"])
async def test_redemarrage_pendant_le_second_episode(banc, courant):
    """Redémarrage après la seconde coupure : ni cycle ni alerte rejoués, sortie normale."""
    m = await _maison(banc)
    await m.ups("OB DISCHRG", minutes=5)
    await m.ups("OL", minutes=6)
    await m.ups("OB DISCHRG", minutes=2)
    assert m.lire(EPISODE) == ("on",)
    avant = len(m.chauffes)
    await m.b.redemarrer(arret=timedelta(minutes=2), etats={
        **SOURCES, UPS: courant, CONSIGNE: "59", "sensor.ecs_consigne_chaudiere_securisee": "59"})
    m.brancher()
    await m.b.avancer(minutes=10)
    assert len(m.chauffes) == avant
    assert m.lire(EPISODE) == (("on",) if courant != "OL" else ("off",))
    await m.ups("OL", hours=2)
    assert m.lire(EPISODE, VERROU) == ("off", "off")
    assert [t for _, t in m.messages] == [COUPE, RETABLI, COUPE, RETABLI]


async def test_bluetti_critique(banc):
    """Budget insuffisant : pas de cycle, l'épisode et le message ne changent pas."""
    m = await _maison(banc, **{"binary_sensor.bluetti_batterie_critique": "on"})
    await m.ups("OB DISCHRG", minutes=2)
    assert m.lire(EPISODE, CYCLE) == ("on", "off")
    assert "non déclenché" in m.b.liste(ENVOI)[0].data["message"]


async def test_cycle_en_erreur(banc):
    """Un cycle qui échoue ne prive plus de l'alerte."""
    m = await _maison(banc)
    b = m.b
    boucle, suite = b.hass.loop, b.hass.loop.get_exception_handler()
    boucle.set_exception_handler(
        lambda b_, c: None if isinstance(c.get("exception"), HomeAssistantError) else suite(b_, c))

    def echec(_appel):
        raise HomeAssistantError("session refusée")

    b.simuler("script.ecs_cycle_session_open", echec)
    await m.ups("OB DISCHRG", minutes=2)
    assert m.lire(EPISODE) == ("on",)
    assert [t for _, t in m.messages] == [COUPE]


async def _cycle_quotidien(m, final):
    """Cycle lancé par la veille, de 35 °C à `final`, jusqu'au gel de son résumé."""
    m.b.etat(BALLON, "35", {"provenance": "mesure"})
    await m.b.poser(CRENEAU, "on")
    await m.b.avancer(minutes=10)
    m.b.etat(BALLON, str(final), {"provenance": "mesure"})
    await m.b.poser(CRENEAU, "off")
    await m.b.avancer(minutes=25)
    assert m.lire(CYCLE, VERROU) == ("off", "off")


async def test_cycle_de_secours_enregistre(banc):
    """Enregistré sous son propre mode : il ne dérègle pas la chauffe quotidienne."""
    m = await _maison(banc)
    b = m.b
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.ecs_autocorrect_active"})
    await b.appeler("input_number.set_value", {"entity_id": OFFSET, "value": 3.2})
    await _cycle_quotidien(m, 50)
    assert "ponctuel" in b.lire(FIGE)
    reglage = b.lire(OFFSET)
    b.etat(BALLON, "38", {"provenance": "mesure"})
    await m.ups("OB DISCHRG", minutes=10)
    b.etat(BALLON, "60", {"provenance": "mesure"})
    await b.avancer(minutes=30)
    assert "desinfection" in b.lire(FIGE)
    assert b.lire(OFFSET) == reglage
    await m.ups("OL", minutes=10)
    m.consignes.clear()
    await _cycle_quotidien(m, 47)
    assert int(m.consignes[0][1]) == 46
