"""Cumulus de la Petite Maison : la fin de séjour est appliquée même si HA était arrêté.

Script d'absence et capteur local réels ; seuls le chauffe-eau et la notification
sont simulés.
"""
from datetime import timedelta

import pytest

AUTOMATISATIONS = ["10050000000001", "10050000000002", "10120000000018"]
PROGRAMMATION = "input_boolean.ecs_petite_maison_programmation"
CHAUFFE_EAU = "water_heater.petite_maison"
STABLE = "input_boolean.systeme_stable"
ABSENT = {CHAUFFE_EAU: ("unavailable", {})}


def _present(absence=False):
    return {CHAUFFE_EAU: ("eco", {"operation_mode": "eco", "away_mode": absence})}


def _simuler(b):
    b.simuler("script.notification_envoyer")
    b.simuler("water_heater.set_operation_mode")
    b.simuler("water_heater.set_away_mode", lambda a: b.etat(
        CHAUFFE_EAU, *_present(a.data["away_mode"] in (True, "on"))[CHAUFFE_EAU]))


def _absences(b):
    return sum(a.data["away_mode"] in (True, "on") for a in b.liste("water_heater.set_away_mode"))


async def _sejour(banc, *, debut=-3, fin=0, heure=23, minute=50, active=True):
    """Séjour borné en jours relatifs, observé à `heure:minute` du jour courant."""
    b = await banc(automatisations=AUTOMATISATIONS, scripts=["ecs_petite_maison_arret_absence"],
                   templates=["cumulus/cumulus_petite_maison.yaml"], etats=_present())
    _simuler(b)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    cible = b.maintenant.replace(hour=heure, minute=minute, second=0, microsecond=0)
    if cible <= b.maintenant:
        cible += timedelta(days=1)
    await b.avancer(cible - b.maintenant)
    for borne, jours in (("debut", debut), ("fin", fin)):
        await b.appeler("input_datetime.set_datetime", {
            "entity_id": f"input_datetime.{borne}_ecs_petite_maison_programmee",
            "date": (cible + timedelta(days=jours)).strftime("%Y-%m-%d")})
    await b.appeler(f"input_boolean.turn_{'on' if active else 'off'}",
                    {"entity_id": PROGRAMMATION})
    return b


async def _redemarrer(b, arret, etats=None):
    await b.redemarrer(arret=arret, etats=etats or _present(_absences(b) > 0))
    _simuler(b)


def _bilan(b):
    return _absences(b), b.lire(PROGRAMMATION), len(b.notifications())


async def test_echeance_ordinaire_inchangee(banc):
    b = await _sejour(banc)
    await b.avancer(minutes=4, seconds=50)
    assert _bilan(b) == (0, "on", 0)
    await b.avancer(seconds=20)
    assert _bilan(b) == (1, "off", 1)
    await b.avancer(hours=49)
    assert _bilan(b) == (1, "off", 1)


@pytest.mark.parametrize("arret", [timedelta(minutes=10), timedelta(days=3)])
async def test_arret_pendant_l_echeance(banc, arret):
    b = await _sejour(banc)
    await _redemarrer(b, arret)
    await b.avancer(seconds=40)
    assert (b.lire(STABLE), _bilan(b)) == ("off", (0, "on", 0)), "rien avant la stabilité"
    await b.avancer(minutes=1)
    assert _bilan(b) == (1, "off", 1)
    await _redemarrer(b, timedelta(minutes=5))
    await b.avancer(hours=49)
    assert _bilan(b) == (1, "off", 1), "un second démarrage ne rejoue rien"


async def test_chauffe_eau_tardif_au_demarrage(banc):
    """Aucune commande tant que le chauffe-eau n'a pas été relu après le démarrage."""
    b = await _sejour(banc)
    await _redemarrer(b, timedelta(minutes=10), ABSENT)
    await b.avancer(minutes=4)
    assert _bilan(b) == (0, "on", 0)
    await b.poser(CHAUFFE_EAU, _present()[CHAUFFE_EAU])
    await b.avancer(minutes=1)
    assert _bilan(b) == (1, "off", 1)


async def test_trois_redemarrages_de_suite(banc):
    """Chacun interrompt l'attente ; une seule clôture au bout du compte."""
    b = await _sejour(banc)
    for _ in range(3):
        await _redemarrer(b, timedelta(minutes=3), ABSENT)
        await b.avancer(minutes=3)
        assert _bilan(b) == (0, "on", 0)
    await _redemarrer(b, timedelta(minutes=3))
    await b.avancer(hours=49)
    assert _bilan(b) == (1, "off", 1)


async def test_stabilisation_juste_apres_l_echeance(banc):
    """Les deux déclencheurs se suivent à 15 s : une seule clôture."""
    b = await _sejour(banc)
    await _redemarrer(b, timedelta(minutes=4, seconds=30), ABSENT)
    await b.avancer(minutes=1)
    await b.poser(CHAUFFE_EAU, _present()[CHAUFFE_EAU])
    await b.avancer(minutes=30)
    assert _bilan(b) == (1, "off", 1)


async def test_demarrage_avant_l_echeance(banc):
    """Dernier jour, midi : le séjour continue jusqu'à 23:55."""
    b = await _sejour(banc, heure=12, minute=0)
    await _redemarrer(b, timedelta(minutes=10))
    await b.avancer(hours=11)
    assert _bilan(b) == (0, "on", 0)
    await b.avancer(hours=1)
    assert _bilan(b) == (1, "off", 1)


@pytest.mark.parametrize("cas", [
    {"active": False},          # programmation inactive, dates anciennes
    {"debut": 5, "fin": -20},   # nouveau début saisi, ancienne fin encore en place
    {"debut": 1, "fin": 5},     # séjour à venir
])
async def test_demarrage_sans_cloture_due(banc, cas):
    b = await _sejour(banc, **cas)
    avant = b.lire(PROGRAMMATION)
    await _redemarrer(b, timedelta(minutes=30))
    await b.avancer(minutes=20)
    assert _bilan(b)[:2] == (0, avant)
