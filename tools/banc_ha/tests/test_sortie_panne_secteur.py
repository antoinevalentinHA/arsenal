"""Sortie de panne secteur : l'épisode se referme quel que soit le chemin de retour.

Capteurs réels (UPS, Bluetti, coupure, signal canonique) ; seules les sources
physiques sont simulées. Tant que l'épisode reste ouvert,
`binary_sensor.panne_secteur_en_cours` inhibe les remédiations automatiques.
"""
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError

UPS = "sensor.ups_code_d_etat"
COUPURE = "binary_sensor.coupure_secteur"
EPISODE = "input_boolean.panne_secteur_active"
CONFORT = "input_boolean.mode_confort_chauffage"
EN_COURS = "binary_sensor.panne_secteur_en_cours"
STABLE = "input_boolean.systeme_stable"
CONSIGNE_ECS = "script.ecs_appliquer_consigne_confirmee"

SOURCES = {
    UPS: "OL",
    "sensor.ups_autonomie_de_la_batterie": "3000",
    "sensor.ups_autonomie_de_la_batterie_faible": "300",
    "sensor.bluetti_ac_input_voltage": "unavailable",
}


def _scripts(b, consigne=None):
    b.simuler("script.mode_panne_coupure_secteur")
    b.simuler("script.notification_envoyer_avance")
    b.simuler(CONSIGNE_ECS, consigne)


async def _coupure(banc, consigne=None):
    b = await banc(
        automatisations=["10040000000001", "10040000000002", "10120000000018"], scripts=[],
        templates=["system/coupure_secteur.yaml", "system/panne_secteur_en_cours.yaml",
                   "system/ups.yaml", "bluetti/secteur_present.yaml"],
        etats=SOURCES)
    _scripts(b, consigne)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.poser(UPS, "OB DISCHRG")
    await b.avancer(minutes=20)
    assert (b.lire(COUPURE), b.lire(EPISODE), b.lire(EN_COURS)) == ("on", "on", "on")
    await b.appeler("input_boolean.turn_on", {"entity_id": CONFORT})
    return b


def _clos(b):
    return (b.lire(EPISODE), b.lire(CONFORT), b.lire(EN_COURS)) == ("off", "off", "off")


async def test_retour_direct_inchange(banc):
    b = await _coupure(banc)
    await b.poser(UPS, "OL")
    await b.avancer(minutes=4, seconds=50)
    assert b.lire(EPISODE) == "on", "confirmation de 5 min exigée (11_temporalite)"
    await b.avancer(seconds=20)
    assert _clos(b)
    assert b.compte(CONSIGNE_ECS, target_temp=10, contexte="retour_basse") == 1
    assert b.compte("script.notification_envoyer_avance") == 1


async def test_temoin_muet_pendant_la_coupure(banc):
    """on → unavailable → off : le serveur UPS s'arrête avant le retour du courant."""
    b = await _coupure(banc)
    await b.poser(UPS, "unavailable")
    await b.avancer(hours=3)
    assert b.lire(EPISODE) == "on", "un signal indéterminé ne clôt rien (socle, monotonicité)"
    await b.poser(UPS, "OL")
    await b.avancer(minutes=6)
    assert _clos(b)


async def test_temoin_tardif_apres_redemarrage(banc):
    """HA redémarre après la coupure ; le témoin ne répond qu'après `systeme_stable`."""
    b = await _coupure(banc)
    await b.redemarrer(arret=timedelta(hours=1), etats={**SOURCES, UPS: "unavailable"})
    _scripts(b)
    await b.avancer(minutes=5)
    assert (b.lire(STABLE), b.lire(EPISODE)) == ("on", "on")
    await b.poser(UPS, "OL")
    await b.avancer(minutes=6)
    assert _clos(b)


async def test_rechargement_des_modeles_pendant_la_confirmation(banc):
    b = await _coupure(banc)
    await b.poser(UPS, "OL")
    await b.avancer(minutes=2)
    await b.recharger("template")
    await b.avancer(minutes=6)
    assert _clos(b)


async def test_consigne_ecs_en_erreur(banc):
    """Une remise à 10 °C qui échoue ne retient plus l'épisode ouvert."""
    def echec(_appel):
        raise HomeAssistantError("pont chaudière")

    b = await _coupure(banc, echec)
    await b.poser(UPS, "OL")
    await b.avancer(minutes=6)
    assert b.compte(CONSIGNE_ECS) == 1
    assert _clos(b)


async def test_aucune_sortie_prematuree(banc):
    """Monotonicité : seul un `off` tenu 5 min d'affilée clôt l'épisode."""
    b = await _coupure(banc)
    for retour in ("unavailable", "OB DISCHRG"):
        await b.poser(UPS, "OL")
        await b.avancer(minutes=4)
        await b.poser(UPS, retour)
        await b.avancer(minutes=20)
        assert b.lire(EPISODE) == "on", retour
    assert b.compte(CONSIGNE_ECS) == 0
    await b.poser(UPS, "OL")
    await b.avancer(minutes=6)
    assert _clos(b)


async def test_redemarrage_pendant_la_coupure(banc):
    """Épisode conservé, un seul régime de secours, clôture au vrai retour."""
    b = await _coupure(banc)
    await b.redemarrer(arret=timedelta(minutes=5), etats={**SOURCES, UPS: "OB DISCHRG"})
    _scripts(b)
    await b.avancer(hours=1)
    assert b.lire(EPISODE) == "on"
    assert b.compte("script.mode_panne_coupure_secteur") == 1
    await b.poser(UPS, "OL")
    await b.avancer(minutes=6)
    assert _clos(b)


@pytest.mark.parametrize("etat", ["OL", "unavailable"])
async def test_hors_episode_aucun_effet(banc, etat):
    """Sans épisode ouvert, un `off` tenu 5 min (démarrage compris) ne fait rien."""
    b = await _coupure(banc)
    await b.poser(UPS, "OL")
    await b.avancer(minutes=6)
    avant = len(b.appels)
    await b.redemarrer(arret=timedelta(minutes=2), etats={**SOURCES, UPS: etat})
    _scripts(b)
    await b.avancer(minutes=3)
    await b.poser(UPS, "OL")
    await b.avancer(minutes=30)
    assert len(b.appels) == avant
