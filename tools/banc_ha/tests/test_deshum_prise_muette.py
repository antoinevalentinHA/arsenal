"""Déshumidificateur : aucune commande sans mesure, décision réévaluée au démarrage.

Critères d'humidité réels, avec leur hystérésis : la cave s'assèche en marche et
se charge à l'arrêt. Imposer le critère à la main fait apparaître de faux défauts.
"""
from datetime import timedelta

import pytest
from test_deshum_convergence import (
    AUTOMATISATIONS, BOT, CONFORME, MESURE, MODELES, SCRIPTS, STABLE, Appareil, _choisir)

RH, TEMPERATURE = "sensor.humidite_relative_cave", "sensor.temperature_cave"
BESOIN = "binary_sensor.deshumidificateur_cave_demarrage_recommande"
GUARD = "input_text.deshum_guard_last_"
REELS = MODELES + [
    "deshumidificateur/criteres/humidite_relative.yaml",
    "deshumidificateur/criteres/humidite_absolue.yaml",
    "meteo/mesures/humidite_absolue/base.yaml",
    "meteo/mesures/humidite_absolue/cave_seuils.yaml"]


class Cave:
    """Appareil et humidité : -2 points par heure en marche, +1 à l'arrêt."""

    def __init__(self, b, appareil, rh):
        self.b, self.appareil, self.rh = b, appareil, rh

    def etats(self):
        return {RH: round(self.rh, 1), TEMPERATURE: 15.0}

    async def fixer(self, rh):
        self.rh = rh
        for entite, etat in self.etats().items():
            self.b.etat(entite, etat)
        await self.b.stabiliser()

    async def vivre(self, *, heures, jusqu_a=lambda: False):
        for _ in range(int(heures * 6)):
            if jusqu_a():
                return
            await self.fixer(self.rh + (-2 if self.appareil.marche else 1) / 6)
            await self.b.avancer(minutes=10)

    async def redemarrer(self):
        await self.b.redemarrer(arret=timedelta(minutes=2),
                                etats={**self.etats(), **self.appareil.etats()})
        self.b.simuler("script.notification_envoyer")


async def _cave(banc, *, marche):
    """Seuils 80 % et 70 %. En marche à 76 %, ou à l'arrêt juste sous le seuil haut."""
    b = await banc(automatisations=AUTOMATISATIONS, scripts=SCRIPTS, templates=REELS,
                   etats={RH: 79.6, TEMPERATURE: 15.0, BOT: "off", MESURE: 0})
    b.simuler("script.notification_envoyer")
    cave = Cave(b, Appareil(b), 79.6)
    for nom, valeur in (("deshumidificateur_duree_mini_cycle", 45), ("cave_rh_cible_on", 80),
                        ("deshumidificateur_delai_min_redemarrage", 30), ("cave_rh_cible_off", 70)):
        await b.appeler("input_number.set_value", {"entity_id": f"input_number.{nom}", "value": valeur})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await _choisir(b, "titulaire_autorite", "automatique")
    if marche:
        await cave.vivre(heures=6, jusqu_a=lambda: cave.appareil.marche and cave.rh < 76)
    assert cave.appareil.marche is marche
    cave.appareil.commandes.clear()
    return b, cave


async def _couper(cave, *, bot):
    cave.appareil.obeit = False
    await cave.appareil.changer(marche=False, prise=False, bot=bot)


async def _retablir(cave):
    cave.appareil.obeit = True
    await cave.appareil.changer(prise=True, bot=True)


# --- Coupure de courant -------------------------------------------------------

@pytest.mark.parametrize("bot", [True, False], ids=["bot_joignable", "bot_absent"])
@pytest.mark.parametrize("minutes", [20, 240])
@pytest.mark.parametrize("marche", [True, False], ids=["en_marche", "besoin_pendant"])
async def test_coupure_de_courant(banc, marche, minutes, bot):
    """Aucun ordre pendant la coupure ; la cave est ensuite asséchée jusqu'à son seuil."""
    b, cave = await _cave(banc, marche=marche)
    await _couper(cave, bot=bot)
    await cave.vivre(heures=minutes / 60)
    assert cave.appareil.commandes == []
    await _retablir(cave)
    await cave.vivre(heures=1)
    assert (cave.appareil.marche, cave.appareil.commandes) == (True, ["on"])
    await cave.vivre(heures=10, jusqu_a=lambda: not cave.appareil.marche)
    assert (cave.appareil.commandes, b.lire(CONFORME)) == (["on", "off"], "on")
    assert 69 < cave.rh < 70.5
    assert b.notifications() == []


async def test_coupures_repetees(banc):
    """Chaque retour relance une fois ; les coupures n'usent pas les corrections."""
    b, cave = await _cave(banc, marche=True)
    for _ in range(3):
        await _couper(cave, bot=True)
        await cave.vivre(heures=1)
        await _retablir(cave)
        await cave.vivre(heures=1)
    assert (cave.appareil.marche, cave.appareil.commandes) == (True, ["on"] * 3)


async def test_ordre_deja_perdu_avant_la_coupure(banc):
    """Un ancien échec qualifié, sans mesure : aucun retry en boucle, aucun ordre."""
    b, cave = await _cave(banc, marche=False)
    await _couper(cave, bot=True)
    for cle, valeur in (("verdict", "not_confirmed"), ("expected_state", "on"),
                        ("reason", "timeout_reached"),
                        ("request_source", "automation.deshumidificateur_application")):
        await b.appeler("input_text.set_value", {"entity_id": GUARD + cle, "value": valeur})
    await cave.vivre(heures=6)
    assert cave.appareil.commandes == []
    assert b.lire("script.set_deshumidificateur_state") == "off"


# --- Démarrage ----------------------------------------------------------------

@pytest.mark.parametrize("quand", ["3 min avant", "pendant l'arrêt"])
async def test_seuil_bas_franchi_autour_d_un_redemarrage(banc, quand):
    """L'appareil s'arrête, et le cycle suivant repart normalement."""
    b, cave = await _cave(banc, marche=True)
    await cave.fixer(69.8 if quand == "3 min avant" else 70.3)
    await b.avancer(minutes=3)
    assert cave.appareil.marche
    cave.rh = 69.7
    await cave.redemarrer()
    await cave.vivre(heures=1)
    assert (cave.appareil.marche, cave.appareil.commandes) == (False, ["off"])
    await cave.vivre(heures=14, jusqu_a=lambda: cave.appareil.marche)
    assert cave.appareil.commandes == ["off", "on"]


async def test_redemarrage_entre_les_deux_seuils(banc):
    """Le besoin garde sa mémoire : la marche continue jusqu'au seuil bas."""
    b, cave = await _cave(banc, marche=True)
    await cave.redemarrer()
    await cave.vivre(heures=2)
    assert (b.lire(BESOIN), cave.appareil.commandes) == ("on", [])
    await cave.vivre(heures=3, jusqu_a=lambda: not cave.appareil.marche)
    assert (cave.appareil.commandes, cave.rh < 70.5) == (["off"], True)


async def test_redemarrage_pendant_la_duree_minimale(banc):
    """Un besoin disparu ne raccourcit pas la durée minimale de marche."""
    b, cave = await _cave(banc, marche=False)
    await cave.fixer(80)
    await b.avancer(minutes=6)
    assert cave.appareil.commandes == ["on"]
    await cave.fixer(69)
    await b.avancer(minutes=1)
    await cave.redemarrer()
    await b.avancer(minutes=30)
    assert cave.appareil.marche
    await b.avancer(minutes=15)
    assert (cave.appareil.marche, cave.appareil.commandes) == (False, ["on", "off"])


async def test_redemarrage_prise_muette(banc):
    """Rien au démarrage sans mesure ; son retour reprend la décision."""
    b, cave = await _cave(banc, marche=True)
    await _couper(cave, bot=True)
    await b.avancer(minutes=5)
    await cave.redemarrer()
    await cave.vivre(heures=2)
    assert cave.appareil.commandes == []
    await _retablir(cave)
    await b.avancer(minutes=3)
    assert (cave.appareil.marche, cave.appareil.commandes) == (True, ["on"])


# --- Régime manuel ------------------------------------------------------------

async def test_manuel_consigne_a_redonner(banc):
    """Effet accepté : sans mesure, la consigne reste sans effet, même au retour."""
    b, cave = await _cave(banc, marche=False)
    await _choisir(b, "consigne_manuelle", "off")
    await _choisir(b, "titulaire_autorite", "manuel")
    await _couper(cave, bot=True)
    await _choisir(b, "consigne_manuelle", "on")
    await cave.vivre(heures=1)
    await _retablir(cave)
    await cave.vivre(heures=1)
    assert cave.appareil.commandes == []
    for consigne in ("off", "on"):
        await _choisir(b, "consigne_manuelle", consigne)
        await b.avancer(minutes=1)
    assert (cave.appareil.marche, cave.appareil.commandes) == (True, ["on"])
