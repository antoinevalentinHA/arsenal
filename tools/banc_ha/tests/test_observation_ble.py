"""Projections d'observation BLE (C58, L10) : synthèses finies, symétriques, jamais fausses par défaut.

`binary_sensor.ble_parent_N_vu` et `sensor.ble_parent_N_proxies` agrègent les quatre
capteurs ESPHome `binary_sensor.ble_parent_N_<lieu>` ; `binary_sensor.ble_ibeacon_parent_N`
projette `device_tracker.ble_ibeacon_parent_N`. Aucun consommateur : mesure seule.
"""
import pytest

TEMPLATES = ["system/telephones/observation_ble.yaml"]
LIEUX = ["jardin", "cave", "sdb_enfants", "petite_maison"]
parents = pytest.mark.parametrize("n", ["1", "2"])


def _proxies(n, etat):
    return {f"binary_sensor.ble_parent_{n}_{lieu}": etat for lieu in LIEUX}


@parents
async def test_indisponible_sans_aucune_passerelle(banc, n):
    """Aucun capteur ESPHome chargé : les projections sont indisponibles, jamais `off` / `0`."""
    b = await banc(templates=TEMPLATES, etats={})
    assert b.lire(f"binary_sensor.ble_parent_{n}_vu") == "unavailable"
    assert b.lire(f"sensor.ble_parent_{n}_proxies") == "unavailable"


@parents
async def test_passerelles_indisponibles_sans_lecture(banc, n):
    """Quatre capteurs présents mais `unavailable` : projection indisponible."""
    b = await banc(templates=TEMPLATES, etats=_proxies(n, "unavailable"))
    assert b.lire(f"binary_sensor.ble_parent_{n}_vu") == "unavailable"


@parents
async def test_vu_des_une_passerelle(banc, n):
    b = await banc(templates=TEMPLATES, etats=_proxies(n, "off"))
    assert b.lire(f"binary_sensor.ble_parent_{n}_vu") == "off"
    assert b.lire(f"sensor.ble_parent_{n}_proxies") == "0"
    await b.poser(f"binary_sensor.ble_parent_{n}_cave", "on")
    assert b.lire(f"binary_sensor.ble_parent_{n}_vu") == "on"
    assert b.lire(f"sensor.ble_parent_{n}_proxies") == "1"
    await b.poser(f"binary_sensor.ble_parent_{n}_jardin", "on")
    await b.poser(f"binary_sensor.ble_parent_{n}_sdb_enfants", "on")
    assert b.lire(f"sensor.ble_parent_{n}_proxies") == "3"
    await b.poser(f"binary_sensor.ble_parent_{n}_cave", "off")
    await b.poser(f"binary_sensor.ble_parent_{n}_jardin", "off")
    await b.poser(f"binary_sensor.ble_parent_{n}_sdb_enfants", "off")
    assert b.lire(f"binary_sensor.ble_parent_{n}_vu") == "off"
    assert b.lire(f"sensor.ble_parent_{n}_proxies") == "0"


@parents
async def test_une_passerelle_muette_ne_compte_pas(banc, n):
    """Une passerelle `unavailable` est ignorée ; une seule lisible suffit à la projection."""
    etats = _proxies(n, "unavailable")
    etats[f"binary_sensor.ble_parent_{n}_petite_maison"] = "on"
    b = await banc(templates=TEMPLATES, etats=etats)
    assert b.lire(f"binary_sensor.ble_parent_{n}_vu") == "on"
    assert b.lire(f"sensor.ble_parent_{n}_proxies") == "1"


async def test_parents_independants(banc):
    """La balise de Parent 2 vue ne change rien aux projections de Parent 1."""
    etats = {**_proxies("1", "off"), **_proxies("2", "off")}
    b = await banc(templates=TEMPLATES, etats=etats)
    await b.poser("binary_sensor.ble_parent_2_cave", "on")
    assert b.lire("binary_sensor.ble_parent_2_vu") == "on"
    assert b.lire("binary_sensor.ble_parent_1_vu") == "off"
    assert b.lire("sensor.ble_parent_1_proxies") == "0"


@parents
@pytest.mark.parametrize("etat,attendu", [("home", "on"), ("not_home", "off"),
                                          ("unknown", "unavailable"), ("unavailable", "unavailable")])
async def test_ibeacon_projette_le_tracker(banc, n, etat, attendu):
    b = await banc(templates=TEMPLATES, etats={f"device_tracker.ble_ibeacon_parent_{n}": etat})
    assert b.lire(f"binary_sensor.ble_ibeacon_parent_{n}") == attendu


@parents
async def test_ibeacon_indisponible_sans_tracker(banc, n):
    b = await banc(templates=TEMPLATES, etats={})
    assert b.lire(f"binary_sensor.ble_ibeacon_parent_{n}") == "unavailable"
