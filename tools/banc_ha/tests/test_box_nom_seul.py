"""Nom d'accès seul en panne : un redémarrage de la box, puis attente.

Automatisations et script de la box réels. La box est simulée avec son temps de
démarrage : après une coupure, Internet et le nom d'accès sont muets tous les deux.
"""
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError

from test_campagne_internet import (
    ACCES, CAMPAGNE, COMPTEUR, PRISE, SECTEUR, STABLE, _monter, _redemarrer)

INTERNET = "binary_sensor.internet_disponible"
VRAIE_PANNE = [5, 7, 67, 187]  # coupures d'une panne d'Internet, en minutes


class Reseau:
    """Fait vivre les deux signaux d'après la ligne, le nom et la box."""

    def __init__(self, b, p, demarrage=3.0):
        self.b, self.p, self.demarrage = b, p, demarrage
        self.debut, self.ligne, self.nom, self.muet = b.maintenant, True, True, "off"

    def depuis(self, instant):
        return (self.b.maintenant - instant).total_seconds() / 60

    async def publier(self):
        allumee = self.b.lire(PRISE) != "off" and (
            not self.p.rallumages or self.depuis(self.p.rallumages[-1]) >= self.demarrage)
        internet = allumee and self.ligne
        for entite, etat in ((INTERNET, "on" if internet else self.muet),
                             (ACCES, "on" if internet and self.nom else "off")):
            if self.b.lire(entite) != etat:
                await self.b.poser(entite, etat)

    async def vivre(self, minutes, **changements):
        for nom, valeur in changements.items():
            setattr(self, nom, valeur)
        await self.publier()
        for _ in range(round(minutes * 2)):
            await self.b.avancer(seconds=30)
            await self.publier()

    @property
    def coupures(self):
        return [round((c - self.debut).total_seconds() / 60) for c in self.p.coupures]


async def _reseau(banc, **options):
    b, p = await _monter(banc)
    r = Reseau(b, p, **options)
    b.etat(INTERNET, "on")
    return b, r


@pytest.mark.parametrize("demarrage", [1, 3, 4.5])
async def test_nom_seul_un_seul_redemarrage(banc, demarrage):
    b, r = await _reseau(banc, demarrage=demarrage)
    await r.vivre(24 * 60, nom=False)
    assert (r.coupures, b.lire(CAMPAGNE), b.lire(COMPTEUR)) == ([5], "on", "1")
    assert b.notifications() == ["🌐 Remédiation réseau — cycle 1"]
    await r.vivre(5, nom=True)
    assert (r.coupures, b.lire(CAMPAGNE)) == ([5], "off")
    assert b.notifications()[1:] == ["✅ Internet rétabli"]


async def test_nom_repare_par_le_redemarrage(banc):
    """Résolution de noms bloquée dans la box : le cycle 1 la répare."""
    b, r = await _reseau(banc)
    await r.vivre(6, nom=False)
    await r.vivre(60, nom=True)
    assert (r.coupures, b.lire(CAMPAGNE)) == ([5], "off")


def _coupures_ratees(b, r, fois, mode):
    """Les `fois` premiers ordres de coupure se perdent, ou échouent."""
    ordres, couper = [], r.p._couper

    def _ordre(appel):
        ordres.append(b.maintenant)
        if len(ordres) > fois:
            couper(appel)
        elif mode == "erreur":
            raise HomeAssistantError("prise injoignable")

    b.simuler("switch.turn_off", _ordre)
    return ordres


@pytest.mark.parametrize("mode", ["perdu", "erreur"])
async def test_premiere_coupure_ratee_puis_refaite(banc, mode):
    """Internet répond : la coupure est refaite quand même, et annoncée une seule fois."""
    b, r = await _reseau(banc)
    _coupures_ratees(b, r, 1, mode)
    await r.vivre(6, nom=False)
    assert (r.coupures, b.lire(COMPTEUR), b.notifications()) == ([], "0", [])
    await r.vivre(6)
    assert len(r.coupures) == 1 and r.coupures[0] <= 9
    assert (b.lire(COMPTEUR), b.notifications()) == ("1", ["🌐 Remédiation réseau — cycle 1"])
    await r.vivre(24 * 60)
    assert len(r.coupures) == 1
    await r.vivre(5, nom=True)
    assert b.lire(CAMPAGNE) == "off"


async def test_prise_sourde_deux_ordres_au_plus(banc):
    """Nom seul en panne et prise qui n'obéit jamais : pas de relance sans fin."""
    b, r = await _reseau(banc)
    ordres = _coupures_ratees(b, r, 99, "perdu")
    await r.vivre(12 * 60, nom=False)
    assert len(ordres) == 2 and r.coupures == []


async def test_internet_par_moments(banc):
    """Vraie panne : Internet répond 30 s toutes les 5 min, le nom jamais. Cadence tenue."""
    b, r = await _reseau(banc)
    await r.vivre(4, ligne=False, nom=False)
    for _ in range(100):
        await r.vivre(4.5, ligne=False)
        await r.vivre(0.5, ligne=True)
    assert r.coupures[:4] == VRAIE_PANNE and len(r.coupures) == 5


@pytest.mark.parametrize("avant", [2, 4, 20])
async def test_redemarrage_de_ha_avant_une_echeance(banc, avant):
    """Cycle 4 dû à 187 min : un redémarrage juste avant ne le repousse pas."""
    b, r = await _reseau(banc)
    await r.vivre(187 - avant, ligne=False)
    await _redemarrer(b, timedelta(seconds=30), **{INTERNET: "off"})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await r.vivre(30)
    assert len(r.coupures) == 4 and 187 <= r.coupures[3] <= 189


@pytest.mark.parametrize("muet", ["off", "unknown", "unavailable"])
async def test_vraie_panne_inchangee(banc, muet):
    b, r = await _reseau(banc)
    await r.vivre(200, ligne=False, muet=muet)
    assert r.coupures == VRAIE_PANNE
    await r.vivre(5, ligne=True)
    assert (r.coupures, b.lire(CAMPAGNE)) == (VRAIE_PANNE, "off")


async def test_signal_internet_absent_inchange(banc):
    """Sans l'entité Internet, le nom d'accès décide seul, comme avant."""
    b, p = await _monter(banc)
    r = Reseau(b, p)
    await b.poser(ACCES, "off")
    await b.avancer(minutes=200)
    assert b.hass.states.get(INTERNET) is None
    assert r.coupures == VRAIE_PANNE


async def test_internet_revient_sans_le_nom(banc):
    """Adresse changée après une panne : la box n'est plus coupée en attendant le nom."""
    b, r = await _reseau(banc)
    await r.vivre(30, ligne=False)
    assert r.coupures == [5, 7]
    await r.vivre(24 * 60, ligne=True, nom=False)
    assert (r.coupures, b.lire(CAMPAGNE)) == ([5, 7], "on")
    await r.vivre(5, nom=True)
    assert b.lire(CAMPAGNE) == "off"


async def test_internet_tombe_pendant_l_attente(banc):
    """La campagne reprend : 5 min de seuil, 1 min de reprise, 2 min de délai."""
    b, r = await _reseau(banc)
    await r.vivre(120, nom=False)
    await r.vivre(100, ligne=False)
    assert r.coupures[0] == 5 and len(r.coupures) == 3
    assert 127 <= r.coupures[1] <= 130 and 59 <= r.coupures[2] - r.coupures[1] <= 61
    assert b.lire(COMPTEUR) == "3"


async def test_box_qui_ne_repart_pas(banc):
    """Cycle 1 sur le nom seul, puis Internet ne revient pas : le cycle 2 a lieu."""
    b, r = await _reseau(banc, demarrage=24 * 60)
    await r.vivre(30, nom=False)
    assert r.coupures[0] == 5 and len(r.coupures) == 2 and 12 <= r.coupures[1] <= 15


@pytest.mark.parametrize("arret", [2, 120])
async def test_redemarrage_de_ha_pendant_l_attente(banc, arret):
    b, r = await _reseau(banc)
    await r.vivre(60, nom=False)
    await _redemarrer(b, timedelta(minutes=arret), **{INTERNET: "on"})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await r.vivre(12 * 60)
    assert (r.coupures, b.lire(CAMPAGNE)) == ([5], "on")
    await r.vivre(5, nom=True)
    assert b.lire(CAMPAGNE) == "off"


async def test_rallumage_perdu_sans_attendre(banc):
    """Prise restée coupée au cycle 1 : rallumée en 2 min, sans second cycle."""
    b, r = await _reseau(banc)
    await r.vivre(4, nom=False)
    r.p.sourde = True
    await r.vivre(2)
    assert b.lire(PRISE) == "off"
    r.p.sourde = False
    await r.vivre(2)
    assert b.lire(PRISE) == "on"
    await r.vivre(12 * 60)
    assert r.coupures == [5]


async def test_panne_secteur_pendant_l_attente(banc):
    """L'épisode secteur se clôt 5 min après le courant : la box a démarré."""
    b, r = await _reseau(banc)
    await r.vivre(60, nom=False)
    await b.poser(SECTEUR, "on")
    await r.vivre(30 + 3, ligne=False)
    await r.vivre(2, ligne=True)
    await b.poser(SECTEUR, "off")
    await r.vivre(12 * 60)
    assert r.coupures == [5]


async def test_ligne_instable_toujours_remediee(banc):
    """Internet répond 1 min toutes les 20 min, le nom jamais : la campagne continue."""
    b, r = await _reseau(banc)
    for _ in range(36):
        await r.vivre(19, ligne=False, nom=False)
        await r.vivre(1, ligne=True)
    assert len(r.coupures) >= 4, r.coupures


async def test_nom_intermittent_un_redemarrage_par_campagne(banc):
    """Limite connue : chaque retour du nom ferme la campagne ; la chute suivante en ouvre une."""
    b, r = await _reseau(banc)
    for _ in range(3):
        await r.vivre(60, nom=False)
        await r.vivre(60, nom=True)
    assert r.coupures == [5, 125, 245]
