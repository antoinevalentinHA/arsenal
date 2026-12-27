"""Points de rosée sans état restauré : entité neuve ou cache d'états perdu.

Le capteur lit ses sources dans ses propres attributs. Sans état restauré, ils
sont vides : l'état ne se calcule pas, les attributs ne s'écrivent pas, et le
capteur reste indisponible pour toujours.
"""
from datetime import timedelta
import os
from pathlib import Path
import re

import pytest

FICHIER = "meteo/mesures/point_de_rosee/base.yaml"
CORPS = (Path(os.environ["ARSENAL_DEPOT"]) / "12_template_sensors" / FICHIER).read_text()
ZONES = re.findall(r"unique_id: point_de_rosee_(\w+)", CORPS)
JARDIN = "sensor.point_de_rosee_jardin"
T, H = "sensor.temperature_jardin", "sensor.humidite_relative_jardin"


def _sources(valeur_t, valeur_h):
    return {f"sensor.{g}_{z}": v for z in ZONES
            for g, v in (("temperature", valeur_t), ("humidite_relative", valeur_h))}


async def _capteurs(banc, etats):
    return await banc(automatisations=[], scripts=[], templates=[FICHIER], etats=etats)


async def test_tous_les_capteurs_neufs_sont_calcules(banc):
    """Les 16 capteurs sortent d'indisponibilité, avec les sources déclarées."""
    b = await _capteurs(banc, _sources(20, 50))
    for zone in ZONES:
        await b.poser(f"sensor.temperature_{zone}", 21)
    assert len(ZONES) == 16
    for zone in ZONES:
        etat = b.hass.states.get(f"sensor.point_de_rosee_{zone}")
        assert etat.state == "10.2", zone
        assert etat.attributes["temperature_source"] == f"sensor.temperature_{zone}"
        assert etat.attributes["humidite_source"] == f"sensor.humidite_relative_{zone}"


@pytest.mark.parametrize("absente", ["unavailable", "unknown"])
async def test_source_absente_puis_revenue(banc, absente):
    """Aucune valeur inventée sans mesure ; calcul dès le retour de la source."""
    b = await _capteurs(banc, _sources(20, absente))
    await b.poser(T, 21)
    assert b.lire(JARDIN) in ("unknown", "unavailable")
    await b.poser(H, 50)
    assert b.lire(JARDIN) == "10.2"


async def test_humidite_hors_plage_rejetee(banc):
    b = await _capteurs(banc, _sources(21, 50))
    await b.poser(T, 21.1)
    avant = b.lire(JARDIN)
    assert avant == "10.3"
    for valeur in (0, 101, "unavailable"):
        await b.poser(H, valeur)
        assert b.lire(JARDIN) == avant, valeur


async def test_capteur_deja_etabli_inchange(banc):
    """État restauré avec ses attributs : même calcul qu'avant, après redémarrage."""
    b = await _capteurs(banc, _sources(21, 50))
    b.etat(JARDIN, "10.2", {"temperature_source": T, "humidite_source": H})
    await b.redemarrer(arret=timedelta(minutes=5), etats=_sources(21, 50))
    await b.poser(T, 25)
    assert b.lire(JARDIN) == "13.9"
    await b.poser(T, "unavailable")
    assert b.lire(JARDIN) == "13.9", "dernière valeur conservée"
