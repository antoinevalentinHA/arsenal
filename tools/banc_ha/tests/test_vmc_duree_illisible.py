"""VMC : une durée minimale illisible suspend la descente, en régime automatique seul.

Automatisation, scripts de vitesse, décision exécutoire et capteurs de cohérence
et de réglages réels. Les relais et la décision agrégée sont simulés.
"""
from datetime import timedelta

import pytest

DUREE = "input_number.vmc_duree_min_haute"
REQUISE = "binary_sensor.vmc_haute_vitesse_requise"
L1, L2 = "switch.vmc_l1", "switch.vmc_l2"
STABLE = "input_boolean.systeme_stable"
HAUTE, BASSE = ("on", "off"), ("off", "on")
SOURCES = {REQUISE: "off", L1: "off", L2: "on",
           "sensor.atmo_france_pm10_bordeaux": "1", "sensor.atmo_france_pm25_bordeaux": "1"}


def _vitesse(b):
    return b.lire(L1), b.lire(L2)


async def _choisir(b, liste, option):
    await b.appeler("input_select.select_option",
                    {"entity_id": f"input_select.{liste}", "option": option})


async def _en_haute(banc):
    """Régime automatique, haute vitesse établie depuis 30 min, durée de 15 min."""
    b = await banc(automatisations=["10190000000001"],
                   scripts=["vmc_basse_vitesse", "vmc_haute_vitesse"],
                   templates=["vmc/coherence.yaml", "vmc/haute_vitesse_commandee.yaml",
                              "system/integrite_reglages/vmc.yaml"], etats=SOURCES)

    def _relais(valeur):
        def _effet(appel):
            cibles = appel.data["entity_id"]
            for relais in [cibles] if isinstance(cibles, str) else cibles:
                b.etat(relais, valeur)
        return _effet

    b.simuler("switch.turn_on", _relais("on"))
    b.simuler("switch.turn_off", _relais("off"))
    await _choisir(b, "vmc_titulaire_autorite", "automatique")
    await b.appeler("input_number.set_value", {"entity_id": DUREE, "value": 15})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.poser(REQUISE, "on")
    await b.avancer(minutes=30)
    assert _vitesse(b) == HAUTE
    return b


async def test_descente_nominale_inchangee(banc):
    b = await _en_haute(banc)
    await b.poser(REQUISE, "off")
    await b.avancer(minutes=14)
    assert _vitesse(b) == HAUTE, "descente différée de 15 min (§8.2)"
    await b.avancer(minutes=2)
    assert _vitesse(b) == BASSE


@pytest.mark.parametrize("valeur", ["unavailable", "unknown"])
async def test_duree_illisible_descente_suspendue(banc, valeur):
    b = await _en_haute(banc)
    await b.poser(DUREE, valeur)
    await b.poser(REQUISE, "off")
    await b.avancer(seconds=5)
    assert _vitesse(b) == HAUTE, "ni descente immédiate, ni durée inventée"
    await b.avancer(hours=3)
    assert _vitesse(b) == HAUTE
    assert b.lire("binary_sensor.parametres_invalides_vmc") == "on", "cause exposée"


async def test_descente_reprise_a_la_transition_suivante(banc):
    b = await _en_haute(banc)
    await b.poser(DUREE, "unavailable")
    await b.poser(REQUISE, "off")
    await b.avancer(hours=1)
    await b.poser(DUREE, "15")
    await b.poser(REQUISE, "on")
    await b.avancer(minutes=5)
    await b.poser(REQUISE, "off")
    await b.avancer(minutes=14)
    assert _vitesse(b) == HAUTE
    await b.avancer(minutes=2)
    assert _vitesse(b) == BASSE


async def test_descente_reprise_au_redemarrage(banc):
    """Le réglage restauré suffit : la décision est appliquée à la stabilisation."""
    b = await _en_haute(banc)
    await b.poser(DUREE, "unavailable")
    await b.poser(REQUISE, "off")
    await b.avancer(hours=1)
    assert _vitesse(b) == HAUTE
    await b.poser(DUREE, "15")
    await b.redemarrer(arret=timedelta(minutes=2), etats={**SOURCES, L1: "on", L2: "off"})
    await b.appeler("input_boolean.turn_off", {"entity_id": STABLE})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.avancer(minutes=1)
    assert _vitesse(b) == BASSE


async def test_regime_manuel_non_concerne(banc):
    """§16.5 : la descente manuelle est immédiate, même réglage illisible."""
    b = await _en_haute(banc)
    await b.poser(DUREE, "unavailable")
    await _choisir(b, "vmc_consigne_manuelle", "basse")
    await _choisir(b, "vmc_titulaire_autorite", "manuel")
    await b.avancer(seconds=5)
    assert _vitesse(b) == BASSE


async def test_montee_non_concernee(banc):
    b = await _en_haute(banc)
    await b.poser(REQUISE, "off")
    await b.avancer(minutes=16)
    await b.poser(DUREE, "unavailable")
    await b.poser(REQUISE, "on")
    await b.avancer(seconds=5)
    assert _vitesse(b) == HAUTE
