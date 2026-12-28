"""Déshumidificateur : la décision courante est appliquée au démarrage et au retour du SwitchBot.

Chaîne réelle du dépôt. Le SwitchBot (commande) et la prise (mesure) sont simulés
séparément : chacun peut disparaître pendant que l'appareil garde son état.
"""
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError

STABILISATION = "10120000000018"
AUTOMATISATIONS = [
    "10060000000003", "10060000000004", "10060000000005", "10060000000006",
    "10060000000007", "10060000000008", "10060000000009", "10060000000011",
    "10060000000012", STABILISATION]
SCRIPTS = ["set_deshumidificateur_state", "guard_deshumidificateur",
           "deshumidificateur_converger_auto"]
MODELES = [f"deshumidificateur/{nom}.yaml" for nom in (
    "etat", "etat_commande", "demarrage_recommande", "conformite_execution")]

BOT, MESURE = "switch.deshumidificateur", "sensor.prise_deshumidificateur_power"
CRITERE = "binary_sensor.critere_deshumidification_cave"
STABLE = "input_boolean.systeme_stable"
CONFORME = "binary_sensor.deshumidificateur_conformite_execution"
GEL = "timer.deshumidificateur_blocage_redemarrage"


class Appareil:
    """État physique, vu par la prise et commandé par le SwitchBot."""

    def __init__(self, b):
        self.b, self.marche, self.bot, self.prise = b, False, True, True
        self.obeit, self.erreur, self.commandes = True, False, []
        b.simuler("switch.turn_on", lambda a: self._commande(True))
        b.simuler("switch.turn_off", lambda a: self._commande(False))

    def _commande(self, marche):
        self.commandes.append("on" if marche else "off")
        if self.erreur:
            raise HomeAssistantError("SwitchBot injoignable")
        if self.obeit and self.bot:
            self.marche = marche
            self.publier()

    def etats(self):
        return {BOT: ("on" if self.marche else "off") if self.bot else "unavailable",
                MESURE: (250 if self.marche else 0) if self.prise else "unavailable"}

    def publier(self):
        for entite, etat in self.etats().items():
            self.b.etat(entite, etat)

    async def changer(self, **kw):
        for cle, valeur in kw.items():
            setattr(self, cle, valeur)
        self.publier()
        await self.b.stabiliser()


def _besoin(etat):
    return {CRITERE: etat, "binary_sensor.critere_deshumidification_ha_cave": "off",
            "sensor.humidite_relative_cave": 60}


async def _choisir(b, entite, option):
    await b.appeler("input_select.select_option", {
        "entity_id": f"input_select.deshumidificateur_{entite}", "option": option})


async def _monter(banc, marche=False):
    """Régime automatique, appareil à l'arrêt ou en marche depuis plus d'un cycle minimal."""
    b = await banc(automatisations=AUTOMATISATIONS, scripts=SCRIPTS, templates=MODELES,
                   etats={**_besoin("off"), BOT: "off", MESURE: 0})
    b.simuler("script.notification_envoyer")
    appareil = Appareil(b)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await _choisir(b, "titulaire_autorite", "automatique")
    for nom, valeur in (("duree_mini_cycle", 45), ("delai_min_redemarrage", 30)):
        await b.appeler("input_number.set_value", {
            "entity_id": f"input_number.deshumidificateur_{nom}", "value": valeur})
    await b.poser(CRITERE, "on")
    await b.avancer(minutes=8)
    assert appareil.marche
    await b.avancer(hours=1)
    if not marche:
        await b.poser(CRITERE, "off")
        await b.avancer(hours=1)
        assert not appareil.marche
    appareil.commandes.clear()
    return b, appareil


async def _redemarrer(b, appareil, besoin, *, stabilisation="derniere", arret=30):
    """L'ordre de chargement des automatisations dépend du système de fichiers."""
    blocs = b.config["automation"]
    blocs.sort(key=lambda a: (str(a["id"]) == STABILISATION) == (stabilisation == "derniere"))
    await b.redemarrer(arret=timedelta(minutes=arret), etats={**_besoin(besoin), **appareil.etats()})
    b.simuler("script.notification_envoyer")


# -- démarrage ----------------------------------------------------------------

@pytest.mark.parametrize("stabilisation", ["premiere", "derniere"])
async def test_demarrage_decision_a_appliquer(banc, stabilisation):
    """Le besoin est apparu pendant l'arrêt ; `systeme_stable` est restauré à `on`."""
    b, appareil = await _monter(banc)
    await _redemarrer(b, appareil, "on", stabilisation=stabilisation)
    await b.avancer(minutes=5, seconds=40)
    assert appareil.commandes == [], "le besoin doit d'abord tenir 5 min"
    await b.avancer(minutes=3)
    assert (appareil.marche, b.lire(CONFORME)) == (True, "on")
    await b.avancer(hours=6)
    assert appareil.commandes == ["on"]


async def test_demarrage_regime_manuel(banc):
    b, appareil = await _monter(banc)
    appareil.bot = False
    await appareil.changer()
    await _choisir(b, "consigne_manuelle", "on")
    await _choisir(b, "titulaire_autorite", "manuel")
    await b.avancer(minutes=1)
    appareil.bot = True
    await _redemarrer(b, appareil, "off")
    await b.avancer(minutes=9)
    assert (appareil.marche, appareil.commandes) == (True, ["on"])


@pytest.mark.parametrize("marche", [False, True])
async def test_demarrage_conforme(banc, marche):
    b, appareil = await _monter(banc, marche)
    await _redemarrer(b, appareil, "on" if marche else "off")
    await b.avancer(hours=6)
    assert (appareil.marche, appareil.commandes) == (marche, [])


@pytest.mark.parametrize("bot_absent", [False, True])
async def test_demarrage_besoin_revise(banc, bot_absent):
    """Un besoin restauré, démenti 30 s après la stabilité, ne lance pas de cycle."""
    b, appareil = await _monter(banc)
    appareil.bot = not bot_absent
    await _redemarrer(b, appareil, "on")
    await b.avancer(seconds=50)
    await appareil.changer(bot=True)
    await b.avancer(seconds=25)
    await b.poser(CRITERE, "off")
    await b.avancer(hours=6)
    assert (appareil.marche, appareil.commandes) == (False, [])


@pytest.mark.parametrize("stabilisation", ["premiere", "derniere"])
@pytest.mark.parametrize("arret", [1, 40])
async def test_demarrage_pendant_le_gel(banc, arret, stabilisation):
    """Le gel de 30 min survit à l'arrêt ; échu pendant l'arrêt, il ne bloque rien."""
    b, appareil = await _monter(banc, marche=True)
    await appareil.changer(marche=False)
    await b.avancer(minutes=2)
    await _redemarrer(b, appareil, "on", stabilisation=stabilisation, arret=arret)
    if arret == 1:
        await b.avancer(minutes=20)
        assert (b.lire(GEL), appareil.commandes) == ("active", [])
        await b.avancer(minutes=15)
    else:
        await b.avancer(minutes=9)
    assert (appareil.marche, appareil.commandes) == (True, ["on"])


@pytest.mark.parametrize("retour", [2, 4, 5, 6, 20])
@pytest.mark.parametrize("marche", [False, True])
async def test_demarrage_sans_mesure(banc, marche, retour):
    """Aucune commande avant le retour de la prise, qui prend le relais à tout moment."""
    b, appareil = await _monter(banc, marche)
    appareil.prise = False
    await _redemarrer(b, appareil, "on")
    await b.avancer(minutes=retour)
    assert appareil.commandes == []
    await appareil.changer(prise=True)
    await b.avancer(minutes=8)
    assert (appareil.marche, appareil.commandes) == (True, [] if marche else ["on"])


async def test_rechargement_des_timers_pendant_le_gel(banc):
    """`timer.reload` ne libère pas le gel en cours et ne le prolonge pas."""
    b, appareil = await _monter(banc, marche=True)
    await appareil.changer(marche=False)
    await b.avancer(minutes=10)
    await b.recharger("timer")
    await b.avancer(minutes=19)
    assert (b.lire(GEL), appareil.commandes) == ("active", [])
    await b.avancer(minutes=2)
    assert (appareil.marche, appareil.commandes) == (True, ["on"])


# -- retour du SwitchBot ------------------------------------------------------

@pytest.mark.parametrize("decision", ["on", "off"])
async def test_decision_prise_sans_switchbot(banc, decision):
    b, appareil = await _monter(banc, marche=decision == "off")
    await appareil.changer(bot=False)
    await b.poser(CRITERE, decision)
    await b.avancer(hours=2)
    assert appareil.commandes == []
    await appareil.changer(bot=True)
    await b.avancer(minutes=3)
    assert (appareil.marche, b.lire(CONFORME)) == (decision == "on", "on")
    await b.avancer(hours=6)
    assert appareil.commandes == [decision]


async def _manuel(b, consigne):
    await _choisir(b, "consigne_manuelle", consigne)
    await _choisir(b, "titulaire_autorite", "manuel")
    await b.avancer(minutes=10)


@pytest.mark.parametrize("absents", [("bot",), ("prise",), ("bot", "prise")])
@pytest.mark.parametrize("consigne", ["on", "off"])
async def test_manuel_geste_au_bouton_respecte(banc, consigne, absents):
    """Consigne appliquée, puis geste au bouton de l'appareil : aucun clignotement ne le défait."""
    b, appareil = await _monter(banc, marche=consigne == "on")
    await _manuel(b, consigne)
    await appareil.changer(marche=consigne == "off")
    await b.avancer(minutes=30)
    for _ in range(3):
        await appareil.changer(**dict.fromkeys(absents, False))
        await b.avancer(minutes=1)
        await appareil.changer(**dict.fromkeys(absents, True))
        await b.avancer(minutes=5)
    assert (appareil.marche, appareil.commandes) == (consigne == "off", [])


@pytest.mark.parametrize("cas", ["bot", "prise", "redemarrage", "coupure"])
async def test_manuel_aucune_reprise_au_retour(banc, cas):
    """Limite assumée : une consigne sans effet pendant l'absence attend un nouveau choix."""
    vers = "off" if cas == "prise" else "on"
    autre = "off" if vers == "on" else "on"
    b, appareil = await _monter(banc, marche=cas in ("prise", "coupure"))
    if cas == "coupure":
        await _manuel(b, "on")
        await appareil.changer(marche=False, bot=False, prise=False)
    else:
        await _manuel(b, autre)
        await appareil.changer(**{"prise" if cas == "prise" else "bot": False})
        await _choisir(b, "consigne_manuelle", vers)
    await b.avancer(minutes=5)
    if cas == "redemarrage":
        await _redemarrer(b, appareil, "off")
        await b.avancer(minutes=20)
    await appareil.changer(bot=True, prise=True)
    await b.avancer(hours=1)
    assert (appareil.marche, appareil.commandes) == (vers == "off", [])
    for choix in (autre, vers):
        await _choisir(b, "consigne_manuelle", choix)
        await b.avancer(minutes=1)
    assert (appareil.marche, appareil.commandes) == (vers == "on", [vers])


async def test_switchbot_revenu_avant_la_mesure(banc):
    """Sans mesure, l'état réel est inconnu : aucune commande à l'aveugle."""
    b, appareil = await _monter(banc)
    await appareil.changer(bot=False)
    await b.poser(CRITERE, "on")
    await b.avancer(minutes=10)
    await appareil.changer(prise=False)
    await appareil.changer(bot=True)
    await b.avancer(minutes=10)
    assert appareil.commandes == []
    await appareil.changer(prise=True)
    await b.avancer(minutes=3)
    assert (appareil.marche, appareil.commandes) == (True, ["on"])


async def test_mesure_perimee_au_retour(banc):
    """La prise revient en republiant 1 min 250 W, l'appareil est arrêté, le besoin a disparu."""
    b, appareil = await _monter(banc, marche=True)
    await appareil.changer(bot=False)
    await b.poser(CRITERE, "off")
    await b.avancer(minutes=10)
    await appareil.changer(prise=False, marche=False)
    await b.avancer(minutes=40)
    appareil.bot = appareil.prise = True
    b.etat(BOT, "off")
    await b.poser(MESURE, 250)
    await b.avancer(minutes=1)
    await appareil.changer()
    await b.avancer(hours=1)
    await b.recharger("template")  # republie la décision : une valeur fausse partirait ici
    await b.avancer(minutes=5)
    assert (appareil.marche, appareil.commandes) == (False, [])


@pytest.mark.parametrize("retour", [1, 20])
async def test_switchbot_absent_au_demarrage(banc, retour):
    """Décision de marche en attente ; un retour pendant les 5 min ne les écourte pas."""
    b, appareil = await _monter(banc)
    await appareil.changer(bot=False)
    await b.poser(CRITERE, "on")
    await b.avancer(minutes=10)
    await _redemarrer(b, appareil, "on")
    await b.avancer(minutes=retour)
    await appareil.changer(bot=True)
    if retour == 1:
        await b.avancer(minutes=4)
    assert appareil.commandes == []
    await b.avancer(minutes=3)
    assert (appareil.marche, appareil.commandes) == (True, ["on"])


async def test_deux_corrections_au_plus(banc):
    """Tentative et retry sans effet : les retours suivants ne relancent rien."""
    b, appareil = await _monter(banc)
    await appareil.changer(bot=False)
    await b.poser(CRITERE, "on")
    await b.avancer(minutes=10)
    appareil.obeit = False
    for _ in range(4):
        await appareil.changer(bot=True)
        await b.avancer(minutes=20)
        await appareil.changer(bot=False)
        await b.avancer(minutes=5)
    assert appareil.commandes == ["on", "on"]
    assert b.lire(CONFORME) == "off"


async def _clignoter(b, appareil, fois=3, absence=20, presence=125):
    for _ in range(fois):
        await appareil.changer(bot=False)
        await b.avancer(seconds=absence)
        await appareil.changer(bot=True)
        await b.avancer(seconds=presence)


@pytest.mark.parametrize("erreur", [False, True])
async def test_trois_pertes_pendant_une_tentative(banc, erreur):
    """Le verdict n'est écrit qu'après 2 min : un retour confirmé avant lui ne compte pas."""
    b, appareil = await _monter(banc)
    appareil.obeit, appareil.erreur = False, erreur
    await b.poser(CRITERE, "on")
    await b.avancer(minutes=3)
    await _clignoter(b, appareil, fois=1)  # tenu 2 min à 5 min 20 s, pendant la tentative
    assert appareil.commandes == ["on"]
    await _clignoter(b, appareil)
    await b.avancer(minutes=10)
    await _clignoter(b, appareil)
    await b.avancer(hours=6)
    assert appareil.commandes == ["on", "on"]
    assert b.lire(CONFORME) == "off", "l'échec reste visible"


@pytest.mark.parametrize("ecart", [3, 40])
@pytest.mark.parametrize("obeit", [True, False])
async def test_trois_microcoupures(banc, ecart, obeit):
    """Chaque coupure arrête l'appareil et fait disparaître SwitchBot et prise 1 min."""
    b, appareil = await _monter(banc, marche=True)
    appareil.obeit = obeit
    for _ in range(3):
        await appareil.changer(marche=False, bot=False, prise=False)
        await b.avancer(minutes=1)
        await appareil.changer(bot=True, prise=True)
        await b.avancer(minutes=ecart)
    await b.avancer(hours=6)
    if obeit:  # une relance par arrêt suivi d'un gel complet, jamais plus
        assert (appareil.marche, len(appareil.commandes)) == (True, 1 if ecart == 3 else 3)
    else:
        assert appareil.commandes == ["on", "on"]


async def test_gel_de_redemarrage_respecte(banc):
    """Coupure de courant : l'appareil s'arrête, le SwitchBot revient pendant le gel."""
    b, appareil = await _monter(banc, marche=True)
    await appareil.changer(marche=False, bot=False, prise=False)
    await b.avancer(minutes=2)
    await appareil.changer(bot=True, prise=True)
    await b.avancer(minutes=20)
    assert (b.lire(GEL), appareil.commandes) == ("active", [])
    await b.avancer(minutes=15)
    assert (appareil.marche, appareil.commandes) == (True, ["on"])


async def test_longue_coupure_en_marche(banc):
    """Le gel expire pendant la coupure : la relance tombe sur un SwitchBot absent."""
    b, appareil = await _monter(banc, marche=True)
    await appareil.changer(marche=False, bot=False, prise=False)
    await b.avancer(hours=2)
    assert (b.lire(GEL), appareil.commandes) == ("idle", [])
    await appareil.changer(bot=True, prise=True)
    await b.avancer(minutes=3)
    assert (appareil.marche, appareil.commandes) == (True, ["on"])


async def test_besoin_disparu_pendant_l_absence(banc):
    """La décision est réévaluée au retour, pas rejouée. Les clignotements sont neutres."""
    b, appareil = await _monter(banc)
    await appareil.changer(bot=False)
    await b.poser(CRITERE, "on")
    await b.avancer(minutes=10)
    await b.poser(CRITERE, "off")
    await b.avancer(minutes=10)
    for _ in range(3):
        await appareil.changer(bot=True)
        await b.avancer(minutes=10)
        await appareil.changer(bot=False)
        await b.avancer(minutes=1)
    assert (appareil.marche, appareil.commandes) == (False, [])


async def test_decision_ordinaire_inchangee(banc):
    """Un clignotement du SwitchBot n'écourte pas les 5 min de stabilité du besoin."""
    b, appareil = await _monter(banc)
    await b.poser(CRITERE, "on")
    await b.avancer(minutes=1)
    await appareil.changer(bot=False)
    await b.avancer(seconds=30)
    await appareil.changer(bot=True)
    await b.avancer(minutes=3)
    assert appareil.commandes == []
    await b.avancer(seconds=40)
    assert (appareil.marche, appareil.commandes) == (True, ["on"])
