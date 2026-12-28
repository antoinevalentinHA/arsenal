"""Campagne de remédiation Internet : toujours ouverte, jamais figée, jamais doublée.

Automatisations et script de la box réels ; l'accès externe, le secteur et la
prise de la box sont simulés.
"""
from datetime import timedelta

import pytest

ACCES = "binary_sensor.acces_externe"
SECTEUR = "binary_sensor.panne_secteur_en_cours"
PRISE = "switch.prise_box"
CAMPAGNE = "input_boolean.reboot_box_en_cours"
TIMER = "timer.reboot_box"
COMPTEUR = "counter.reboot_box_tentatives"
STABLE = "input_boolean.systeme_stable"
AUTOS = ["10120000000022", "10120000000023", "10120000000024", "10120000000025",
         "10120000000018"]


class Prise:
    """Prise de la box ; `sourde` : l'ordre de rallumage se perd."""

    def __init__(self, b):
        self.b, self.sourde, self.coupures, self.rallumages = b, False, [], []
        b.simuler("switch.turn_off", self._couper)
        b.simuler("switch.turn_on", self._rallumer)

    def _couper(self, _appel):
        self.coupures.append(self.b.maintenant)
        self.b.etat(PRISE, "off")

    def _rallumer(self, _appel):
        self.rallumages.append(self.b.maintenant)
        if not self.sourde:
            self.b.etat(PRISE, "on")


async def _monter(banc):
    b = await banc(automatisations=AUTOS, scripts="*",
                   etats={ACCES: "on", SECTEUR: "off", PRISE: "on"})
    b.simuler("script.notification_envoyer")
    p = Prise(b)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.avancer(minutes=1)
    return b, p


async def _campagne(banc, minutes=6):
    """Internet perdu ; campagne ouverte à 5 min, cycle 2 prévu à 7 min 10 s."""
    b, p = await _monter(banc)
    await b.poser(ACCES, "off")
    await b.avancer(minutes=minutes)
    assert b.lire(CAMPAGNE) == "on"
    return b, p


async def _redemarrer(b, arret, **etats):
    await b.redemarrer(arret=arret, etats={
        ACCES: "off", SECTEUR: "off", PRISE: b.lire(PRISE), **etats})
    b.simuler("script.notification_envoyer")


def _ouvertures(b):
    return b.notifications().count("🌐 Remédiation réseau — cycle 1")


def _figee(b):
    return b.lire(CAMPAGNE) == "on" and b.lire(TIMER) == "idle"


async def test_nominal_inchange(banc):
    b, p = await _monter(banc)
    debut = b.maintenant
    await b.poser(ACCES, "off")
    await b.avancer(hours=36)
    minutes = [round((c - debut).total_seconds() / 60) for c in p.coupures]
    assert minutes == [5, 7, 67, 187, 428, 1868]
    assert _ouvertures(b) == 1 and b.lire(COMPTEUR) == "6"
    await b.poser(ACCES, "on")
    await b.avancer(hours=48)
    assert len(p.coupures) == 6
    assert (b.lire(CAMPAGNE), b.lire(TIMER), b.lire(PRISE)) == ("off", "idle", "on")


async def test_internet_perdu_pendant_une_panne_secteur(banc):
    b, p = await _monter(banc)
    await b.poser(SECTEUR, "on")
    await b.poser(ACCES, "off")
    await b.avancer(hours=1)
    assert p.coupures == []
    await b.poser(SECTEUR, "off")
    await b.avancer(minutes=4, seconds=50)
    assert p.coupures == [], "la box a 5 min pour revenir seule"
    await b.avancer(minutes=10)
    assert len(p.coupures) == 2 and _ouvertures(b) == 1


@pytest.mark.parametrize("au_demarrage", ["off", "unavailable"])
async def test_demarrage_sans_internet(banc, au_demarrage):
    b, p = await _monter(banc)
    await _redemarrer(b, timedelta(hours=1), **{ACCES: au_demarrage})
    await b.avancer(minutes=2)
    await b.poser(ACCES, "off")
    await b.avancer(minutes=2)
    assert p.coupures == []
    await b.avancer(minutes=10)
    assert len(p.coupures) == 2 and _ouvertures(b) == 1


@pytest.mark.parametrize("cycles,delai", [(1, 2), (2, 60), (3, 120), (4, 240), (5, 1440)])
async def test_echeance_pendant_un_arret(banc, cycles, delai):
    """Le délai contractuel repart entier ; la box n'est pas recoupée aussitôt."""
    b, p = await _campagne(banc, {1: 6, 2: 8, 3: 70, 4: 190, 5: 430}[cycles])
    assert len(p.coupures) == cycles
    await _redemarrer(b, timedelta(days=2))
    assert _figee(b)
    await b.avancer(minutes=1 + delai)
    assert len(p.coupures) == cycles, "aucune coupure avant la fin du délai"
    await b.avancer(minutes=2)
    assert len(p.coupures) == cycles + 1 == int(b.lire(COMPTEUR))
    assert not _figee(b) and _ouvertures(b) == 1


async def test_echeance_pendant_une_panne_secteur(banc):
    b, p = await _campagne(banc)
    await b.poser(SECTEUR, "on")
    await b.avancer(minutes=20)
    assert _figee(b) and len(p.coupures) == 1
    await b.poser(SECTEUR, "off")
    await b.avancer(minutes=2, seconds=50)
    assert len(p.coupures) == 1
    await b.avancer(minutes=2)
    assert len(p.coupures) == 2 and _ouvertures(b) == 1


@pytest.mark.parametrize("arrets", [1, 2])
async def test_arret_pendant_les_dix_secondes(banc, arrets):
    """Prise restée coupée : rallumée d'abord, recoupée seulement après le délai."""
    b, p = await _monter(banc)
    await b.poser(ACCES, "off")
    await b.avancer(minutes=5, seconds=3)
    assert b.lire(PRISE) == "off"
    for _ in range(arrets):
        await _redemarrer(b, timedelta(minutes=2))
        await b.avancer(seconds=30)
    await b.avancer(minutes=2)
    assert b.lire(PRISE) == "on" and len(p.coupures) == 1
    assert (p.rallumages[0] - p.coupures[0]) > timedelta(minutes=2)
    await b.avancer(minutes=4)
    assert len(p.coupures) == 2
    # Le timer de HA tronque son échéance à la seconde.
    assert p.coupures[1] - p.rallumages[0] > timedelta(minutes=1, seconds=58)
    await b.avancer(hours=12)
    assert int(b.lire(COMPTEUR)) == len(p.coupures) == 5, "cadence normale, cycle interrompu compté"


async def test_prise_muette_au_redemarrage(banc):
    """Prise coupée, illisible au moment de la reprise : rallumée une minute après son retour."""
    b, p = await _monter(banc)
    await b.poser(ACCES, "off")
    await b.avancer(minutes=67, seconds=24)
    assert (len(p.coupures), b.lire(PRISE)) == (3, "off")
    await _redemarrer(b, timedelta(minutes=2), **{PRISE: "unavailable"})
    await b.avancer(minutes=10)
    await b.poser(PRISE, "off")
    await b.avancer(minutes=1, seconds=30)
    assert (b.lire(PRISE), len(p.coupures)) == ("on", 3)


async def test_rallumage_perdu(banc):
    """Cadence active, prise restée coupée : rallumée sans toucher à l'échéance."""
    b, p = await _monter(banc)
    await b.poser(ACCES, "off")
    await b.avancer(minutes=7)
    p.sourde = True
    await b.avancer(minutes=1)
    assert (b.lire(PRISE), b.lire(TIMER), b.lire(COMPTEUR)) == ("off", "active", "2")
    p.sourde = False
    echeance = b.hass.states.get(TIMER).attributes["finishes_at"]
    await b.avancer(minutes=1)
    assert b.lire(PRISE) == "on"
    assert b.hass.states.get(TIMER).attributes["finishes_at"] == echeance
    assert (len(p.coupures), b.lire(COMPTEUR)) == (2, "2")


async def test_arret_court_inchange(banc):
    """Cadence encore active au redémarrage : même échéance, aucune reprise."""
    b, p = await _campagne(banc, 8)
    echeance = b.hass.states.get(TIMER).attributes["finishes_at"]
    await _redemarrer(b, timedelta(minutes=5))
    await b.avancer(minutes=30)
    assert b.hass.states.get(TIMER).attributes["finishes_at"] == echeance
    assert (len(p.coupures), len(p.rallumages)) == (2, 2)


@pytest.mark.parametrize("apres", [30, 90])
async def test_internet_revient_pendant_la_reprise(banc, apres):
    """Retour avant ou après le réarmement : aucune coupure de plus."""
    b, p = await _campagne(banc)
    await _redemarrer(b, timedelta(hours=2))
    await b.avancer(seconds=45 + apres)
    await b.poser(ACCES, "on")
    await b.avancer(hours=48)
    assert len(p.coupures) == 1
    assert (b.lire(CAMPAGNE), b.lire(TIMER)) == ("off", "idle")


async def test_incidents_repetes_une_seule_campagne(banc):
    """Pannes secteur et redémarrages en série : une campagne, jamais deux coupures rapprochées."""
    b, p = await _campagne(banc)
    for _ in range(3):
        await b.poser(SECTEUR, "on")
        await b.avancer(minutes=15)
        await _redemarrer(b, timedelta(minutes=10), **{SECTEUR: "on"})
        await b.avancer(minutes=5)
        await b.poser(SECTEUR, "off")
        await b.avancer(minutes=4)
    await b.avancer(hours=12)
    assert _ouvertures(b) == 1
    ecarts = [y - x for x, y in zip(p.coupures, p.coupures[1:])]
    assert ecarts and min(ecarts) >= timedelta(minutes=2)
    assert int(b.lire(COMPTEUR)) == len(p.coupures)


@pytest.mark.parametrize("acces", ["on", "off"])
async def test_prise_coupee_a_la_main_hors_campagne(banc, acces):
    """Trouvée coupée au démarrage, sans campagne : jamais rallumée."""
    b, p = await _monter(banc)
    await b.poser(PRISE, "off")
    await _redemarrer(b, timedelta(minutes=5), **{ACCES: acces})
    await b.avancer(hours=48)
    assert (p.coupures, p.rallumages, b.lire(PRISE)) == ([], [], "off")


async def test_prise_coupee_au_retour_du_secteur(banc):
    """Trouvée coupée au retour du courant, sans campagne : jamais rallumée."""
    b, p = await _monter(banc)
    await b.poser(SECTEUR, "on")
    await b.poser(PRISE, "off")
    await b.poser(ACCES, "off")
    await b.avancer(hours=1)
    await b.poser(SECTEUR, "off")
    await b.avancer(hours=48)
    assert (p.coupures, p.rallumages) == ([], [])


async def test_prise_coupee_a_la_main_en_marche_inchange(banc):
    """Limite existante : l'accès tombe, la campagne s'ouvre à 5 min et rallume."""
    b, p = await _monter(banc)
    await b.poser(PRISE, "off")
    await b.poser(ACCES, "off")
    await b.avancer(minutes=4)
    assert p.rallumages == []
    await b.avancer(minutes=2)
    assert b.lire(PRISE) == "on" and _ouvertures(b) == 1


# -- box lente après une coupure de courant : détection réelle de l'épisode -----

UPS = "sensor.ups_code_d_etat"
COURANT = {
    UPS: "OL",
    "sensor.ups_autonomie_de_la_batterie": "3000",
    "sensor.ups_autonomie_de_la_batterie_faible": "300",
    "sensor.bluetti_ac_input_voltage": "unavailable",
}


@pytest.mark.parametrize("coupure,retour,cycles", [
    # Épisode clos 5 min après le courant : la campagne attend 5 min de plus.
    (timedelta(minutes=20), 4, []), (timedelta(minutes=20), 8, []), (timedelta(minutes=20), 11, [10]),
    # Moins de 30 s : aucun épisode, les 5 min courent aussitôt.
    (timedelta(seconds=20), 4, []), (timedelta(seconds=20), 8, [5, 7]),
])
async def test_box_lente_apres_une_coupure(banc, coupure, retour, cycles):
    """Internet revient `retour` min après le courant ; `cycles` : minutes des coupures de la box."""
    b = await banc(
        automatisations=AUTOS + ["10040000000001", "10040000000002"], scripts="*",
        templates=["system/coupure_secteur.yaml", "system/panne_secteur_en_cours.yaml",
                   "system/ups.yaml", "bluetti/secteur_present.yaml"],
        etats={ACCES: "on", PRISE: "on", **COURANT})
    for script in ("notification_envoyer", "notification_envoyer_avance",
                   "mode_panne_coupure_secteur", "ecs_appliquer_consigne_confirmee"):
        b.simuler(f"script.{script}")
    p = Prise(b)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.avancer(minutes=1)
    await b.poser(UPS, "OB DISCHRG")
    await b.poser(ACCES, "off")
    await b.avancer(coupure)
    assert (b.lire(SECTEUR), p.coupures) == ("on", [])
    await b.poser(UPS, "OL")
    courant = b.maintenant
    await b.avancer(minutes=retour)
    await b.poser(ACCES, "on")
    await b.avancer(hours=6)
    assert [round((c - courant).total_seconds() / 60) for c in p.coupures] == cycles
    assert (b.lire(CAMPAGNE), b.lire(TIMER), b.lire(PRISE)) == ("off", "idle", "on")


# -- accès externe indéterminé au démarrage --------------------------------------

@pytest.mark.parametrize("etat", ["unknown", "unavailable"])
async def test_acces_indetermine_au_demarrage(banc, etat):
    """Un accès inconnu n'est pas une panne : rien ne s'ouvre avant 5 min d'absence avérée."""
    b, p = await _monter(banc)
    await _redemarrer(b, timedelta(hours=1), **{ACCES: etat})
    await b.avancer(hours=6)
    assert (p.coupures, b.lire(CAMPAGNE)) == ([], "off")
    await b.poser(ACCES, "off")
    await b.avancer(minutes=4, seconds=50)
    assert p.coupures == []
    await b.avancer(minutes=1)
    assert (len(p.coupures), b.lire(CAMPAGNE), _ouvertures(b)) == (1, "on", 1)


@pytest.mark.parametrize("etat", ["unknown", "unavailable"])
@pytest.mark.parametrize("ensuite", ["on", "off"])
async def test_campagne_figee_acces_indetermine_au_demarrage(banc, etat, ensuite):
    """La campagne n'est ni reprise ni fermée tant que l'accès n'est pas connu."""
    b, p = await _campagne(banc)
    await _redemarrer(b, timedelta(hours=2), **{ACCES: etat})
    await b.avancer(hours=6)
    assert _figee(b) and len(p.coupures) == 1
    await b.poser(ACCES, ensuite)
    await b.avancer(minutes=4)
    if ensuite == "on":
        assert (b.lire(CAMPAGNE), len(p.coupures)) == ("off", 1)
    else:
        assert (len(p.coupures), b.lire(COMPTEUR), _ouvertures(b)) == (2, "2", 1)
