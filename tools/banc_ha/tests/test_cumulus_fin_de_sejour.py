"""Cumulus de la Petite Maison : la fin de séjour est appliquée même si HA était
arrêté, ou le chauffe-eau absent, à l'échéance.

Script d'absence et capteur local réels ; seuls le chauffe-eau et la notification
sont simulés. Comme Home Assistant, le chauffe-eau simulé ignore sans erreur une
commande reçue pendant qu'il est indisponible.
"""
from datetime import timedelta

import pytest

AUTOMATISATIONS = ["10050000000001", "10050000000002", "10120000000018"]
PROGRAMMATION = "input_boolean.ecs_petite_maison_programmation"
CHAUFFE_EAU = "water_heater.petite_maison"
STABLE = "input_boolean.systeme_stable"
ABSENT = {CHAUFFE_EAU: ("unavailable", {})}


def _present(absence=False):
    """États publiés par le pilote Overkiz modbuslink : `off` / `on` en absence."""
    mode = "off" if absence else "eco"
    return {CHAUFFE_EAU: (mode, {"operation_mode": mode, "away_mode": "on" if absence else "off"})}


def _simuler(b):
    def _recevoir(appel):
        if b.lire(CHAUFFE_EAU) != "unavailable":
            absence = appel.data["away_mode"] in (True, "on")
            b.recues.append(absence)
            b.etat(CHAUFFE_EAU, *_present(absence)[CHAUFFE_EAU])

    b.simuler("script.notification_envoyer")
    b.simuler("water_heater.set_operation_mode")
    b.simuler("water_heater.set_away_mode", _recevoir)


def _absences(b):
    """Demandes d'absence réellement reçues par le chauffe-eau."""
    return b.recues.count(True)


async def _sejour(banc, *, debut=-3, fin=0, heure=23, minute=50, active=True):
    """Séjour borné en jours relatifs, observé à `heure:minute` du jour courant."""
    b = await banc(automatisations=AUTOMATISATIONS, scripts=["ecs_petite_maison_arret_absence"],
                   templates=["cumulus/cumulus_petite_maison.yaml"], etats=_present())
    b.recues = []
    _simuler(b)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    cible = b.maintenant.replace(hour=heure, minute=minute, second=0, microsecond=0)
    if cible <= b.maintenant:
        cible += timedelta(days=1)
    await b.avancer(cible - b.maintenant)
    await _dates(b, debut=debut, fin=fin)
    await b.appeler(f"input_boolean.turn_{'on' if active else 'off'}",
                    {"entity_id": PROGRAMMATION})
    return b


async def _dates(b, **bornes):
    """Bornes en jours relatifs au jour courant."""
    for borne, jours in bornes.items():
        await b.appeler("input_datetime.set_datetime", {
            "entity_id": f"input_datetime.{borne}_ecs_petite_maison_programmee",
            "date": (b.maintenant + timedelta(days=jours)).strftime("%Y-%m-%d")})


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


@pytest.mark.parametrize("retour", [timedelta(seconds=20), timedelta(minutes=4)])
async def test_chauffe_eau_tardif_au_demarrage(banc, retour):
    """Clôture une fois le système stable ET le chauffe-eau joignable, pas avant."""
    b = await _sejour(banc)
    await _redemarrer(b, timedelta(minutes=10), ABSENT)
    await b.avancer(retour)
    assert _bilan(b) == (0, "on", 0)
    await b.poser(CHAUFFE_EAU, _present()[CHAUFFE_EAU])
    assert (_absences(b) > 0) == (b.lire(STABLE) == "on")
    await b.avancer(minutes=1)
    assert _bilan(b) == (1, "off", 1)


@pytest.mark.parametrize("redemarrage", [False, True])
async def test_chauffe_eau_absent_longtemps(banc, redemarrage):
    """Rien n'est annoncé ni désactivé tant que la demande ne peut pas être reçue."""
    b = await _sejour(banc)
    if redemarrage:
        await _redemarrer(b, timedelta(minutes=10), ABSENT)
        await b.avancer(minutes=12)
    else:
        await b.poser(CHAUFFE_EAU, *ABSENT[CHAUFFE_EAU])
        await b.avancer(minutes=15)  # 23:55 + 10 min
    assert _bilan(b) == (0, "on", 0)
    await b.poser(CHAUFFE_EAU, _present()[CHAUFFE_EAU])
    await b.avancer(minutes=1)
    assert _bilan(b) == (1, "off", 1)


async def test_chauffe_eau_qui_clignote(banc):
    """Trois pertes avant la clôture, trois après : une seule clôture, un seul message."""
    b = await _sejour(banc)
    await b.poser(CHAUFFE_EAU, *ABSENT[CHAUFFE_EAU])
    await b.avancer(minutes=15)
    for _ in range(6):
        await b.poser(CHAUFFE_EAU, _present(_absences(b) > 0)[CHAUFFE_EAU])
        await b.avancer(seconds=20)
        await b.poser(CHAUFFE_EAU, *ABSENT[CHAUFFE_EAU])
        await b.avancer(seconds=20)
    await b.poser(CHAUFFE_EAU, _present(True)[CHAUFFE_EAU])
    await b.avancer(hours=49)
    assert _bilan(b) == (1, "off", 1)


@pytest.mark.parametrize("bornes, redemarrage", [
    ({"fin": 3}, False), ({"fin": 3}, True),  # séjour prolongé
    ({"debut": 1, "fin": 5}, False), ({"debut": 1, "fin": 5}, True),  # nouveau séjour
    ({"debut": 1}, True),  # nouveau séjour, fin pas encore saisie
    (None, False), (None, True),  # programmation coupée à la main
])
async def test_saisie_pendant_l_attente(banc, bornes, redemarrage):
    """Une saisie faite pendant l'attente du chauffe-eau prime sur l'échéance."""
    b = await _sejour(banc)
    if redemarrage:
        await _redemarrer(b, timedelta(minutes=6), ABSENT)
        await b.avancer(seconds=90)
    else:
        await b.poser(CHAUFFE_EAU, *ABSENT[CHAUFFE_EAU])
        await b.avancer(minutes=6)
    if bornes:
        await _dates(b, **bornes)
    else:
        await b.appeler("input_boolean.turn_off", {"entity_id": PROGRAMMATION})
    await b.poser(CHAUFFE_EAU, _present()[CHAUFFE_EAU])
    await b.avancer(minutes=30)
    assert _bilan(b)[:2] == (0, "on" if bornes else "off")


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
