"""Fixtures du banc d'essai Arsenal."""
import logging
import os
import pathlib
import sys
from datetime import datetime, timezone
from unittest.mock import patch

import pytest

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

DEPART = datetime.fromisoformat(os.environ.get("ARSENAL_DEPART", "2026-12-28T17:40:30"))  # UTC


def pytest_collection_modifyitems(config, items):
    """`ARSENAL_PART=2/3` ne joue que la deuxième part : la CI les joue toutes, en parallèle."""
    if part := os.environ.get("ARSENAL_PART"):
        rang, total = map(int, part.split("/"))
        config.hook.pytest_deselected(items=[e for i, e in enumerate(items) if i % total != rang - 1])
        items[:] = items[rang - 1::total]


@pytest.fixture(autouse=True)
def _journal_sobre():
    for nom in ("", "homeassistant", "asyncio"):
        logging.getLogger(nom).setLevel(logging.ERROR)


# La fixture d'origine patche un attribut absent de la version installée de
# habluetooth. Le Bluetooth n'intervient dans aucun essai : on la neutralise.
@pytest.fixture(name="mock_bluetooth_adapters")
def _bluetooth_neutralise():
    yield


# Au premier démarrage, HA copie ses blueprints d'exemple dans un dossier commun à
# tous les processus d'essai : sur une machine neuve, deux copies simultanées
# échouaient. Arsenal n'utilise aucun blueprint : le banc ne copie rien.
@pytest.fixture(autouse=True)
def _sans_blueprints_d_exemple():
    async def _rien(_blueprints):
        return None

    with patch("homeassistant.components.blueprint.models.DomainBlueprints.async_populate", _rien):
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
    # Départ fixe : à l'heure réelle du lancement, un essai qui juge à la limite
    # d'un délai réussissait 59 fois sur 60, selon la seconde.
    # Départ au milieu d'une seconde. Les minuteries expirent sur une seconde
    # pleine et `avancer` s'arrête 10 ms après chaque échéance : un départ dans
    # ces 10 ms confondrait deux échéances, et l'essai échouerait au hasard.
    freezer.move_to(DEPART.replace(microsecond=500_000, tzinfo=timezone.utc))
    montes = []

    async def _monter(**kw):
        b = await Banc.monter(hass, freezer, **kw)
        montes.append(b)
        return b

    yield _monter
    for b in montes:
        await b.fermer()
