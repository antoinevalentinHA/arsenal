"""Fixtures du banc d'essai Arsenal."""
import logging
import pathlib
import sys
from datetime import datetime, timezone

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))


@pytest.fixture(autouse=True)
def _journal_sobre():
    for nom in ("", "homeassistant", "asyncio"):
        logging.getLogger(nom).setLevel(logging.ERROR)


# La fixture d'origine patche un attribut absent de la version installée de
# habluetooth. Le Bluetooth n'intervient dans aucun essai : on la neutralise.
@pytest.fixture(name="mock_bluetooth_adapters")
def _bluetooth_neutralise():
    yield


# Les automatisations réelles laissent des échéances en cours : c'est voulu.
@pytest.fixture
def expected_lingering_timers() -> bool:
    return True


@pytest.fixture
def expected_lingering_tasks() -> bool:
    return True


@pytest.fixture
async def banc(hass, freezer):
    """Fabrique de banc : `b = await banc(automatisations=[...], ...)`."""
    from banc_ha import Banc

    await hass.config.async_set_time_zone("Europe/Paris")
    # Départ au milieu d'une seconde. Les minuteries expirent sur une seconde
    # pleine et `avancer` s'arrête 10 ms après chaque échéance : un départ dans
    # ces 10 ms confondrait deux échéances, et l'essai échouerait au hasard.
    freezer.move_to(datetime.now(timezone.utc).replace(microsecond=500_000))
    montes = []

    async def _monter(**kw):
        b = await Banc.monter(hass, freezer, **kw)
        montes.append(b)
        return b

    yield _monter
    for b in montes:
        await b.fermer()
