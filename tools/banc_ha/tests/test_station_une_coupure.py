"""Stations Netatmo : une seule coupure par silence (homekit_diagnostic.md §9.1, v1.8).

Diagnostic, automatisations et script réels. Seuls le ping, une mesure par
station et les prises sont simulés.
"""
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError

from test_redemarrages_electriques import (
    DIAG, ENFANTS, JEUX, SECTEUR, STABLE, TITRE, _coupures, _prises)

AUTO = {ENFANTS: "10160000000007", JEUX: "10160000000008"}
PING = {ENFANTS: "binary_sensor.station_meteo_netatmo_1",
        JEUX: "binary_sensor.station_meteo_netatmo_2"}
MESURE = {ENFANTS: "sensor.temperature_chambre_enfants_1", JEUX: "sensor.co2_salle_de_jeux"}
CAMPAGNE = "input_boolean.reboot_box_en_cours"
VIVANTES = {**dict.fromkeys(PING.values(), "on"), **dict.fromkeys(MESURE.values(), "20.1")}


async def _monter(banc, **prises):
    b = await banc(automatisations=list(AUTO.values()), scripts=["reboot_netatmo"],
                   templates=["system/connectivite/netatmo/homekit.yaml"],
                   etats={SECTEUR: "off", "binary_sensor.acces_externe": "on",
                          ENFANTS: "on", JEUX: "on", **VIVANTES})
    ordres = _prises(b, **prises)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.avancer(minutes=5)
    assert [b.lire(d) for d in DIAG.values()] == ["ok", "ok"]
    return b, ordres


async def _figer(b, prise, ping="on"):
    await b.poser(PING[prise], ping)
    await b.poser(MESURE[prise], "unavailable")


async def _revenir(b, prise):
    await b.poser(PING[prise], "on")
    await b.poser(MESURE[prise], "20.2")


async def _vaciller(b, prise, heures, toutes_les=60, secondes=30):
    """Le ping se perd `secondes` à la fin de chaque période de `toutes_les` minutes."""
    for _ in range(heures * 60 // toutes_les):
        await b.avancer(minutes=toutes_les - 2)
        await b.poser(PING[prise], "off")
        await b.avancer(seconds=secondes)
        await b.poser(PING[prise], "on")
        await b.avancer(seconds=120 - secondes)


@pytest.mark.parametrize("prise", [ENFANTS, JEUX])
@pytest.mark.parametrize("toutes_les,secondes", [(180, 60), (60, 30), (15, 30)])
async def test_station_muette_ping_qui_vacille(banc, prise, toutes_les, secondes):
    b, ordres = await _monter(banc)
    await _figer(b, prise)
    await _vaciller(b, prise, 72, toutes_les, secondes)
    assert ordres == [(prise, "off"), (prise, "on")]
    assert b.notifications() == [TITRE[ENFANTS][0]]


@pytest.mark.parametrize("ping_depart", ["on", "off"])
@pytest.mark.parametrize("ping_muet,mesures", [(20, 90), (90, 180), (180, 300)])
async def test_reparation_normale(banc, ping_depart, ping_muet, mesures):
    """Le ping disparaît pendant le redémarrage provoqué par la coupure."""
    b, ordres = await _monter(banc)
    await _figer(b, ENFANTS, ping_depart)
    while (ENFANTS, "on") not in ordres:
        await b.avancer(seconds=10)
    await b.poser(PING[ENFANTS], "off")
    await b.avancer(seconds=ping_muet)
    await b.poser(PING[ENFANTS], "on")
    await b.avancer(seconds=mesures - ping_muet)
    await _revenir(b, ENFANTS)
    await b.avancer(hours=2)
    assert (_coupures(ordres, ENFANTS), b.lire(DIAG[ENFANTS])) == (1, "ok")
    assert b.notifications() == [TITRE[ENFANTS][0]]


@pytest.mark.parametrize("ecart", [4, 20, 180])
async def test_second_gel_repare(banc, ecart):
    b, ordres = await _monter(banc)
    for _ in range(2):
        await _figer(b, ENFANTS, "off")
        await b.avancer(minutes=3)
        await _revenir(b, ENFANTS)
        await b.avancer(minutes=ecart)
    assert _coupures(ordres, ENFANTS) == 2


async def test_retour_trop_bref(banc):
    """Une minute de mesures ne clôt pas le silence ; trois minutes le closent."""
    b, ordres = await _monter(banc)
    await _figer(b, ENFANTS, "off")
    await b.avancer(minutes=5)
    for duree, attendues in ((1, 1), (3, 2)):
        await _revenir(b, ENFANTS)
        await b.avancer(minutes=duree)
        await _figer(b, ENFANTS, "off")
        await b.avancer(hours=1)
        assert _coupures(ordres, ENFANTS) == attendues


@pytest.mark.parametrize("heures,attendues", [(20, 1), (30, 2)])
async def test_rattrapage_conserve(banc, heures, attendues):
    """Garde tombée puis levée : le rattrapage agit encore, dans sa borne de 24 h."""
    b, ordres = await _monter(banc)
    await _figer(b, ENFANTS)
    await _vaciller(b, ENFANTS, heures)
    await b.appeler("input_boolean.turn_on", {"entity_id": CAMPAGNE})
    await b.avancer(minutes=10)
    await b.appeler("input_boolean.turn_off", {"entity_id": CAMPAGNE})
    await _vaciller(b, ENFANTS, 12)
    assert _coupures(ordres, ENFANTS) == attendues
    await _revenir(b, ENFANTS)
    await b.avancer(minutes=5)
    await _figer(b, ENFANTS, "off")
    await b.avancer(minutes=5)
    assert _coupures(ordres, ENFANTS) == attendues + 1


async def test_notification_impossible(banc):
    b, ordres = await _monter(banc)

    def _echec(_appel):
        raise HomeAssistantError("service de notification absent")

    b.simuler("script.notification_envoyer", _echec)
    await _figer(b, ENFANTS)
    await _vaciller(b, ENFANTS, 24)
    assert _coupures(ordres, ENFANTS) == 1


async def test_coupure_sans_effet_annoncee_une_fois(banc):
    """Prise sourde à la coupure : un seul message « non confirmé », sans relance."""
    b, ordres = await _monter(banc, perdu="off")
    await _figer(b, ENFANTS)
    await _vaciller(b, ENFANTS, 24)
    assert _coupures(ordres, ENFANTS) == 1
    assert b.notifications() == [TITRE[ENFANTS][1]]


async def test_prise_sans_courant_au_moment_de_la_coupure(banc):
    """Limite connue : la coupure sans effet compte ; elle est signalée, pas rejouée."""
    b, ordres = await _monter(banc, perdu="off")
    await _figer(b, ENFANTS, "off")
    await b.avancer(hours=1)
    await b.poser(PING[ENFANTS], "on")
    await b.avancer(hours=72)
    assert _coupures(ordres, ENFANTS) == 1
    assert b.notifications() == [TITRE[ENFANTS][1]]


async def test_muette_une_semaine_et_rechargement(banc):
    """Gardes stables : une seule coupure. Un rechargement sans modification garde l'attente."""
    b, ordres = await _monter(banc)
    await _figer(b, ENFANTS)
    await b.avancer(hours=1)
    await b.recharger("automation")
    await _vaciller(b, ENFANTS, 6)
    await b.avancer(hours=24 * 7)
    assert _coupures(ordres, ENFANTS) == 1


async def test_autre_station_non_bloquee(banc):
    b, ordres = await _monter(banc)
    await _figer(b, ENFANTS)
    await b.avancer(hours=3)
    await _figer(b, JEUX, "off")
    await b.avancer(minutes=3)
    assert (_coupures(ordres, ENFANTS), _coupures(ordres, JEUX)) == (1, 1)


async def test_redemarrage_de_ha_pendant_l_attente(banc):
    """Limite connue : l'attente est perdue ; une coupure de plus au pire, pas davantage."""
    b, ordres = await _monter(banc)
    await _figer(b, ENFANTS)
    await _vaciller(b, ENFANTS, 4)
    assert _coupures(ordres, ENFANTS) == 1
    await b.redemarrer(arret=timedelta(minutes=2), etats={
        SECTEUR: "off", "binary_sensor.acces_externe": "on", ENFANTS: "on", JEUX: "on",
        **VIVANTES, MESURE[ENFANTS]: "unavailable"})
    ordres = _prises(b)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await _vaciller(b, ENFANTS, 20)
    assert _coupures(ordres, ENFANTS) == 1
