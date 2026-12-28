"""Déshumidificateur : aucune commande sans mesure, décision réévaluée au démarrage.

Critères d'humidité réels, avec leur hystérésis : la cave s'assèche en marche et
se charge à l'arrêt. Imposer le critère à la main fait apparaître de faux défauts.
"""
from datetime import datetime, timedelta, timezone

import pytest
from homeassistant.const import EVENT_STATE_CHANGED
from test_deshum_convergence import (
    AUTOMATISATIONS, BOT, CONFORME, MESURE, MODELES, SCRIPTS, STABLE, Appareil, _choisir)

RH, TEMPERATURE = "sensor.humidite_relative_cave", "sensor.temperature_cave"
BESOIN = "binary_sensor.deshumidificateur_cave_demarrage_recommande"
GUARD = "input_text.deshum_guard_last_"
ECRIVAIN = "script.set_deshumidificateur_state"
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
    b = await banc(automatisations=AUTOMATISATIONS, scripts=SCRIPTS + ["deshumidificateur_entrer_mode_manuel"],
                   templates=REELS,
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


# --- Ordre perdu, puis prise ou SwitchBot absent --------------------------------

async def _repos(banc):
    """À l'arrêt sans besoin, critère réellement éteint. Compte les appels de l'écrivain."""
    b, cave = await _cave(banc, marche=False)
    await cave.fixer(60)
    await b.avancer(minutes=70)
    assert (b.lire(BESOIN), cave.appareil.marche) == ("off", False)
    appels = []

    def compter(ev):
        if ev.data["entity_id"] == ECRIVAIN and ev.data["new_state"].state == "on" != ev.data["old_state"].state:
            appels.append(b.maintenant)

    b.hass.bus.async_listen(EVENT_STATE_CHANGED, compter)
    cave.appareil.commandes.clear()
    return b, cave, appels


@pytest.mark.parametrize("absents", [("prise",), ("bot",), ("prise", "bot")], ids="+".join)
@pytest.mark.parametrize("minutes", [3, 240])
async def test_ordre_perdu_puis_absence(banc, minutes, absents):
    """Le retry attend le retour, puis donne la seconde correction. Il ne boucle pas."""
    b, cave, appels = await _repos(banc)
    ap = cave.appareil
    ap.obeit = False
    await cave.fixer(80.5)
    await b.avancer(minutes=6)
    assert ap.commandes == ["on"]
    await ap.changer(**dict.fromkeys(absents, False))
    await cave.vivre(heures=minutes / 60) if minutes > 9 else await b.avancer(minutes=minutes)
    n = len(appels)
    assert ap.commandes == ["on"] and n <= 2, "au plus un appel refusé, sans suite"
    ap.obeit = True
    await ap.changer(prise=True, bot=True)
    await b.avancer(minutes=1, seconds=50)
    assert ap.commandes == ["on"], "la prise republie d'abord sa dernière valeur"
    await b.avancer(minutes=1)
    assert (ap.marche, ap.commandes, len(appels)) == (True, ["on", "on"], n + 1)


async def test_deux_corrections_malgre_les_absences(banc):
    """Appareil sourd : les absences ne rendent jamais de correction."""
    b, cave, appels = await _repos(banc)
    ap = cave.appareil
    ap.obeit = False
    await cave.fixer(80.5)
    await b.avancer(minutes=6)
    for _ in range(6):
        await ap.changer(prise=False)
        await b.avancer(minutes=4)
        await ap.changer(prise=True)
        await b.avancer(minutes=8)
    assert (ap.commandes, b.lire(CONFORME)) == (["on", "on"], "off") and len(appels) <= 3


@pytest.mark.parametrize("absent", ["prise", "bot"])
async def test_arret_perdu_puis_absence(banc, absent):
    """L'arrêt est redonné au retour. Prise revenue : après un nouveau cycle minimal de 45 min."""
    b, cave, appels = await _repos(banc)
    ap = cave.appareil
    await cave.fixer(80.5)
    await b.avancer(hours=1)
    assert ap.marche
    ap.obeit = False
    await cave.fixer(69)
    await b.avancer(minutes=6)
    assert ap.commandes == ["on", "off"]
    await ap.changer(**{absent: False})
    await b.avancer(hours=1)
    n = len(appels)
    assert ap.commandes == ["on", "off"] and n <= 4
    ap.obeit = True
    await ap.changer(prise=True, bot=True)
    await b.avancer(minutes=3 if absent == "bot" else 50)
    assert (ap.marche, ap.commandes, len(appels)) == (False, ["on", "off", "off"], n + 1)


@pytest.mark.parametrize("microseconde, refus", [(500_000, 2), (1_000, 3)],
                         ids=["echeances_distinctes", "echeances_simultanees"])
async def test_ordre_deja_perdu_avant_la_coupure(banc, freezer, microseconde, refus):
    """Un ancien échec en mémoire, puis un besoin sans mesure : des refus, pas de boucle.

    La minuterie de blocage expire sur une seconde pleine. Si le besoin arrive au
    même instant, la décision est relue une fois de plus : un refus de plus, sans ordre.
    """
    freezer.move_to(datetime.now(timezone.utc).replace(microsecond=microseconde))
    b, cave, appels = await _repos(banc)
    await _couper(cave, bot=True)
    for cle, valeur in (("verdict", "not_confirmed"), ("expected_state", "on"),
                        ("reason", "timeout_reached"),
                        ("request_source", "automation.deshumidificateur_application")):
        await b.appeler("input_text.set_value", {"entity_id": GUARD + cle, "value": valeur})
    await cave.fixer(80.5)
    await cave.vivre(heures=6)
    assert (cave.appareil.commandes, len(appels)) == ([], refus)
    await _retablir(cave)
    await b.avancer(minutes=5)
    assert (cave.appareil.marche, cave.appareil.commandes) == (True, ["on"])


async def test_besoin_disparu_pendant_l_attente(banc):
    """La décision est relue : rien n'est donné si le besoin n'est plus là."""
    b, cave, appels = await _repos(banc)
    ap = cave.appareil
    ap.obeit = False
    await cave.fixer(80.5)
    await b.avancer(minutes=6)
    await ap.changer(prise=False)
    await b.avancer(minutes=10)
    await cave.fixer(60)
    await b.avancer(hours=1)
    ap.obeit = True
    await ap.changer(prise=True)
    await b.avancer(hours=1)
    assert (ap.marche, ap.commandes) == (False, ["on"])


@pytest.mark.parametrize("bascule", ["avant l'ordre", "pendant l'attente"])
async def test_manuel_aucun_retry_au_retour(banc, bascule):
    """En manuel, un geste au bouton prime : la consigne perdue est à redonner."""
    b, cave, appels = await _repos(banc)
    ap = cave.appareil
    ap.obeit = False
    if bascule == "avant l'ordre":
        await _choisir(b, "consigne_manuelle", "off")
        await _choisir(b, "titulaire_autorite", "manuel")
        await _choisir(b, "consigne_manuelle", "on")
    else:
        await cave.fixer(80.5)
        await b.avancer(minutes=6)
    assert ap.commandes == ["on"]
    await ap.changer(prise=False)
    await b.avancer(minutes=10)
    if bascule == "pendant l'attente":
        await _choisir(b, "consigne_manuelle", "on")
        await _choisir(b, "titulaire_autorite", "manuel")
        await b.avancer(minutes=1)
    ap.obeit = True
    await ap.changer(prise=True)
    await b.avancer(hours=1)
    assert (ap.marche, ap.commandes) == (False, ["on"])


# --- Geste au bouton ----------------------------------------------------------

@pytest.mark.parametrize("vers", ["on", "off"])
async def test_choix_manuel_apres_un_geste_au_bouton(banc, vers):
    """La décision vaut déjà le choix demandé : l'ordre part quand même (inchangé)."""
    b, cave = await _cave(banc, marche=True)
    ap = cave.appareil
    await ap.changer(marche=vers == "off")
    ap.commandes.clear()
    await b.appeler("script.deshumidificateur_entrer_mode_manuel", {"consigne": vers})
    await b.avancer(minutes=2)
    assert (ap.marche, ap.commandes) == (vers == "on", [vers])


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
