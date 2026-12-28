"""Pont Zigbee2MQTT hors ligne : relances reprises, blocage et retour annoncés.

Automatisation réelle du dépôt, avec la stabilisation au démarrage. Le pont, le
superviseur et le téléphone sont simulés.
"""
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError

CHAINE, STABILISATION = "10120000000010", "10120000000018"
PONT = "binary_sensor.zigbee2mqtt_bridge_connection_state"
SECTEUR = "binary_sensor.panne_secteur_en_cours"
RELANCE = "hassio.addon_restart"
ATTENTE = "timer.zigbee2mqtt_reload_backoff"
ECHEC, BLOCAGE = "🚨 Zigbee2MQTT hors-ligne", "⛔ Zigbee2MQTT — blocage sécurité"
CLOS, DEBLOQUE = "✅ Zigbee2MQTT — épisode clos", "✅ Zigbee2MQTT — chaîne débloquée"


async def _monter(banc, effet=lambda _a: None):
    b = await banc(automatisations=[CHAINE, STABILISATION], scripts=[],
                   etats={PONT: "on", SECTEUR: "off"})
    b.simuler("script.notification_envoyer", lambda _a: None)
    b.simuler(RELANCE, effet)
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    await b.avancer(minutes=10)
    return b


async def _redemarrer(b, pont="off", arret=30):
    await b.redemarrer(arret=timedelta(minutes=arret), etats={PONT: pont, SECTEUR: "off"})


def _bilan(b):
    """Relances faites, compteur, timer d'attente."""
    assert b.compte(RELANCE) == b.compte(RELANCE, addon="45df7312_zigbee2mqtt")
    return (b.compte(RELANCE), int(float(b.lire("input_number.zigbee_reload_tentatives"))),
            b.lire(ATTENTE))


EPUISE = (5, 5, "idle")


# -- cas ordinaires ------------------------------------------------------------------

async def test_relance_efficace(banc):
    """Le pont revient avec la première relance : un seul message, 2 minutes après."""
    b = await _monter(banc)
    b.simuler(RELANCE, lambda _a: b.etat(PONT, "on"))
    await b.poser(PONT, "off")
    await b.avancer(minutes=4)
    assert _bilan(b) == (0, 0, "idle")
    await b.avancer(minutes=2)
    assert (_bilan(b), b.notifications()) == ((1, 1, "active"), [])
    await b.avancer(minutes=2)
    assert (_bilan(b), b.notifications()) == ((1, 0, "idle"), [CLOS])
    await b.avancer(hours=6)
    assert (_bilan(b), b.notifications()) == ((1, 0, "idle"), [CLOS])


async def test_cinquieme_relance_efficace(banc):
    """La chaîne n'a jamais été bloquée : épisode clos, et non débloquée."""
    b = await _monter(banc)
    b.simuler(RELANCE, lambda _a: b.etat(PONT, "on") if b.compte(RELANCE) == 5 else None)
    await b.poser(PONT, "off")
    await b.avancer(hours=6)
    assert (_bilan(b), b.notifications()) == ((5, 0, "idle"), [ECHEC] * 4 + [CLOS])


async def test_cadence_des_relances(banc):
    """Cinq relances au plus, aux mêmes instants que toujours."""
    b = await _monter(banc)
    debut, minutes = b.maintenant, []
    b.simuler(RELANCE, lambda _a: minutes.append(round((b.maintenant - debut).total_seconds() / 60)))
    await b.poser(PONT, "off")
    await b.avancer(hours=24)
    assert minutes == [5, 18, 41, 74, 117]


@pytest.mark.parametrize("action", ["rechargement", "redemarrage"])
async def test_pont_sain(banc, action):
    """Ni relance ni message. Au démarrage, le module revient en 3 minutes."""
    b = await _monter(banc)
    if action == "rechargement":
        await b.recharger("automation", modifies=[CHAINE])
    else:
        await _redemarrer(b)
        await b.avancer(minutes=3)
        await b.poser(PONT, "on")
    await b.avancer(hours=6)
    assert (_bilan(b), b.notifications()) == ((0, 0, "idle"), [])


# -- le blocage et le retour sont annoncés -------------------------------------------

async def test_blocage_annonce_au_cinquieme_echec(banc):
    b = await _monter(banc)
    await b.poser(PONT, "off")
    await b.avancer(minutes=121)
    assert (_bilan(b), b.notifications()) == (EPUISE, [ECHEC] * 4 + [BLOCAGE])
    await b.avancer(hours=24)
    assert (_bilan(b), len(b.notifications())) == (EPUISE, 5)


@pytest.mark.parametrize("duree,relances,titre", [(10, 1, CLOS), (300, 5, DEBLOQUE)])
async def test_retour_annonce(banc, duree, relances, titre):
    """Le retour est annoncé, et l'incident suivant dispose de cinq relances neuves."""
    b = await _monter(banc)
    await b.poser(PONT, "off")
    await b.avancer(minutes=duree)
    await b.poser(PONT, "on")
    await b.avancer(minutes=3)
    assert _bilan(b) == (relances, 0, "idle")
    assert b.notifications()[-1] == titre
    await b.poser(PONT, "off")
    await b.avancer(hours=24)
    assert _bilan(b) == (relances + 5, 5, "idle")


@pytest.mark.parametrize("action", ["rechargement", "redemarrage"])
async def test_blocage_rappele_sans_relance(banc, action):
    """Pont toujours absent après un rechargement ou un redémarrage : un rappel, aucune relance."""
    b = await _monter(banc)
    await b.poser(PONT, "off")
    await b.avancer(hours=5)
    avant = len(b.notifications())
    if action == "rechargement":
        await b.recharger("automation")
    else:
        await _redemarrer(b)
    await b.avancer(hours=6)
    assert (_bilan(b), b.notifications()[avant:]) == (EPUISE, [BLOCAGE])


# -- un retour bref ne clôt rien ------------------------------------------------------

@pytest.mark.parametrize("tenu", [1, 20, 100, 115])
async def test_module_qui_retombe_apres_chaque_relance(banc, tenu):
    """Revenu 30 s après chaque relance, puis perdu : relancé cinq fois, puis signalé.
    Chaque relance attend la fin du délai armé par la précédente."""
    b = await _monter(banc)
    debut, minutes = b.maintenant, []

    def relancer(_a):
        minutes.append(round((b.maintenant - debut).total_seconds() / 60))
        b.hass.loop.call_later(30, lambda: b.etat(PONT, "on"))
        b.hass.loop.call_later(30 + tenu, lambda: b.etat(PONT, "off"))
    b.simuler(RELANCE, relancer)
    await b.poser(PONT, "off")
    await b.avancer(hours=24)
    assert minutes == [5, 15, 35, 65, 105]
    assert (_bilan(b), b.notifications()) == (EPUISE, [BLOCAGE])


async def test_retour_tenu_apres_un_retour_bref(banc):
    """Le retour bref ne dit rien ; le retour tenu clôt l'épisode, une seule fois."""
    b = await _monter(banc)
    await b.poser(PONT, "off")
    await b.avancer(minutes=6)
    await b.poser(PONT, "on")
    await b.avancer(minutes=1, seconds=50)
    await b.poser(PONT, "off")
    await b.avancer(minutes=6)
    assert (_bilan(b), b.notifications()) == ((1, 1, "active"), [])
    await b.poser(PONT, "on")
    await b.avancer(hours=3)
    assert (_bilan(b), b.notifications()) == ((1, 0, "idle"), [CLOS])


@pytest.mark.parametrize("periode", [7, 10, 13, 20, 30, 45, 60, 120])
async def test_retours_brefs_repetes(banc, periode):
    """Un retour de 20, 60 puis 115 secondes toutes les `periode` minutes, 12 heures chacun :
    cinq relances à chaque fois. Seul un retour tenu en rend cinq autres."""
    b = await _monter(banc)
    for rang, bref in enumerate((20, 60, 115), start=1):
        avant = len(b.notifications())
        await b.poser(PONT, "off")
        for _ in range(12 * 60 // periode):
            await b.avancer(seconds=periode * 60 - bref)
            await b.poser(PONT, "on")
            await b.avancer(seconds=bref)
            await b.poser(PONT, "off")
        assert (bref, _bilan(b)) == (bref, (5 * rang, 5, "idle"))
        assert BLOCAGE in b.notifications()[avant:]
        assert not {CLOS, DEBLOQUE} & set(b.notifications()[avant:])
        await b.poser(PONT, "on")
        await b.avancer(minutes=3)
        assert b.notifications()[-1] == DEBLOQUE


# -- une série interrompue reprend ---------------------------------------------------

async def test_pont_deja_mort_au_demarrage(banc):
    b = await _monter(banc)
    await _redemarrer(b)
    await b.avancer(hours=24)
    assert (_bilan(b), b.notifications()[-1]) == (EPUISE, BLOCAGE)


async def test_hors_ligne_avant_la_stabilisation(banc):
    b = await _monter(banc)
    await b.appeler("input_boolean.turn_off", {"entity_id": "input_boolean.systeme_stable"})
    await b.poser(PONT, "unavailable")
    await b.avancer(minutes=8)
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    await b.avancer(hours=24)
    assert _bilan(b) == EPUISE


@pytest.mark.parametrize("minutes", [6, 10])
async def test_arret_pendant_la_serie(banc, minutes):
    """Arrêt pendant une relance (6 min) ou pendant l'attente (10 min), échue entre-temps."""
    b = await _monter(banc)
    await b.poser(PONT, "off")
    await b.avancer(minutes=minutes)
    assert _bilan(b)[0] == 1
    await _redemarrer(b)
    await b.avancer(hours=24)
    assert (_bilan(b), b.notifications()[-1]) == (EPUISE, BLOCAGE)


async def test_attente_en_cours_au_demarrage(banc):
    """L'attente restaurée n'est ni raccourcie ni doublée."""
    b = await _monter(banc)
    await b.poser(PONT, "off")
    await b.avancer(minutes=9)
    await _redemarrer(b, arret=2)
    await b.avancer(minutes=6)
    assert _bilan(b) == (1, 1, "active")
    await b.avancer(hours=24)
    assert _bilan(b) == EPUISE


@pytest.mark.parametrize("modifies", [[], [CHAINE]])
@pytest.mark.parametrize("minutes", [3, 6, 10])
async def test_rechargement_pendant_la_serie(banc, minutes, modifies):
    """Pendant la confirmation, la relance ou l'attente ; bloc conservé ou recréé."""
    b = await _monter(banc)
    await b.poser(PONT, "off")
    await b.avancer(minutes=minutes)
    await b.recharger("automation", modifies=modifies)
    await b.avancer(hours=24)
    assert (_bilan(b), b.notifications()[-1]) == (EPUISE, BLOCAGE)


async def test_superviseur_en_erreur(banc):
    """L'erreur compte comme un échec : elle n'arrête plus la série."""
    def refuser(_a):
        raise HomeAssistantError("superviseur occupé")
    b = await _monter(banc, refuser)
    await b.poser(PONT, "off")
    await b.avancer(hours=24)
    assert (_bilan(b), b.notifications()[-1]) == (EPUISE, BLOCAGE)


# -- limites connues -----------------------------------------------------------------

async def test_etat_unknown_non_traite(banc):
    b = await _monter(banc)
    await b.poser(PONT, "unknown")
    await b.avancer(hours=24)
    assert (_bilan(b), b.notifications()) == ((0, 0, "idle"), [])


@pytest.mark.parametrize("pont_revient", [True, False])
async def test_coupure_de_courant_pendant_la_serie(banc, pont_revient):
    """Aucune inhibition : la coupure consomme les relances. Si le pont ne revient pas
    avec le courant, la chaîne est bloquée et ne le relance plus."""
    b = await _monter(banc)
    await b.poser(PONT, "off")
    await b.avancer(minutes=10)
    await b.poser(SECTEUR, "on")
    await b.avancer(hours=3)
    assert _bilan(b) == EPUISE
    if pont_revient:
        await b.poser(PONT, "on")
    await b.poser(SECTEUR, "off")
    await b.avancer(hours=24)
    assert _bilan(b) == ((5, 0, "idle") if pont_revient else EPUISE)


async def test_retour_pendant_un_arret(banc):
    """Le retour n'est pas constaté : la chaîne bloquée le reste à l'incident suivant."""
    b = await _monter(banc)
    await b.poser(PONT, "off")
    await b.avancer(hours=5)
    await _redemarrer(b, pont="on")
    await b.avancer(hours=3)
    await b.poser(PONT, "off")
    await b.avancer(hours=24)
    assert (_bilan(b), b.notifications()[-1]) == (EPUISE, BLOCAGE)


async def test_arret_juste_apres_une_relance_reussie(banc):
    """Moins de 2 minutes après le retour : l'épisode n'est ni clos ni annoncé, et
    l'incident suivant dispose d'une relance de moins."""
    b = await _monter(banc)
    b.simuler(RELANCE, lambda _a: b.etat(PONT, "on"))
    await b.poser(PONT, "off")
    await b.avancer(minutes=6)
    await _redemarrer(b, pont="on", arret=2)
    await b.avancer(hours=3)
    assert (_bilan(b), b.notifications()) == ((1, 1, "idle"), [])
    b.simuler(RELANCE, lambda _a: None)
    await b.poser(PONT, "off")
    await b.avancer(hours=24)
    assert (_bilan(b), b.notifications()[-1]) == (EPUISE, BLOCAGE)
