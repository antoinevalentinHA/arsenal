"""Cumulus de la Petite Maison : début et fin de séjour constatés sur le chauffe-eau.

Automatisations, scripts et capteur local réels. Le chauffe-eau simulé reproduit le
pilote Overkiz modbuslink de Home Assistant : en absence il publie `off` avec
`away_mode: "on"`, et l'ordre « eco » lève l'absence. Une commande reçue pendant
qu'il est indisponible est ignorée sans erreur, comme dans Home Assistant.
"""
from datetime import timedelta

import pytest
from homeassistant.core import callback
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.event import async_call_later

AUTOMATISATIONS = ["10050000000001", "10050000000002", "10120000000018"]
SCRIPTS = ["ecs_petite_maison_mode_eco", "ecs_petite_maison_arret_absence"]
PROGRAMMATION = "input_boolean.ecs_petite_maison_programmation"
CHAUFFE_EAU = "water_heater.petite_maison"
STABLE = "input_boolean.systeme_stable"
DEBUT, FIN = "Début séjour", "Fin séjour"
ECHEC_ECO, ECHEC_ABSENCE = "Échec passage mode Éco", "Absence non confirmée"


class ChauffeEau:
    """Le vrai état (`absence`) et ce que Home Assistant en voit sont distincts."""

    def __init__(self, absence):
        self.absence, self.joignable = absence, True
        self.ordres = []  # ordres de haut niveau reçus
        self.perdus = 0  # prochaines commandes d'absence acceptées, sans effet
        self.poses_ratees = 0  # prochaines mises en absence acceptées, sans effet
        self.erreurs = 0  # prochains appels refusés par le service en ligne
        self.delai = 0  # secondes entre l'effet réel et sa publication
        self.b = None

    def etat(self):
        if not self.joignable:
            return {CHAUFFE_EAU: ("unavailable", {})}
        mode = "off" if self.absence else "eco"
        return {CHAUFFE_EAU: (mode, {"operation_mode": mode,
                                     "away_mode": "on" if self.absence else "off"})}

    async def publier(self, **valeurs):
        for nom, valeur in valeurs.items():
            setattr(self, nom, valeur)
        await self.b.poser(CHAUFFE_EAU, *self.etat()[CHAUFFE_EAU])

    def _absence(self, voulue):
        if self.perdus:
            self.perdus -= 1
        else:
            self.absence = voulue
            if self.delai:
                async_call_later(self.b.hass, self.delai, self._montrer)
            else:
                self._montrer()

    @callback
    def _montrer(self, *_):
        self.b.etat(CHAUFFE_EAU, *self.etat()[CHAUFFE_EAU])

    def _recevoir(self, ordre):
        if not self.joignable:
            return False
        self.ordres.append(ordre)
        if self.erreurs:
            self.erreurs -= 1
            raise HomeAssistantError("Failed to connect")
        return True

    def brancher(self, b):
        self.b = b

        def _mode(appel):
            vu_absent = b.hass.states.get(CHAUFFE_EAU).attributes.get("away_mode") == "on"
            if self._recevoir(appel.data["operation_mode"]) and vu_absent:
                self._absence(False)

        def _away(appel):
            voulue = appel.data["away_mode"] in (True, "on")
            if self._recevoir("absence" if voulue else "présence"):
                if voulue and self.poses_ratees:
                    self.poses_ratees -= 1
                else:
                    self._absence(voulue)

        b.simuler("script.notification_envoyer")
        b.simuler("water_heater.set_operation_mode", _mode)
        b.simuler("water_heater.set_away_mode", _away)


async def _installer(banc, *, absence, debut, fin, heure=23, minute=50, active=True):
    """Programmation bornée en jours relatifs, observée à `heure:minute`."""
    c = ChauffeEau(absence)
    b = await banc(automatisations=AUTOMATISATIONS, scripts=SCRIPTS,
                   templates=["cumulus/cumulus_petite_maison.yaml"], etats=c.etat())
    c.brancher(b)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    cible = b.maintenant.replace(hour=heure, minute=minute, second=0, microsecond=0)
    if cible <= b.maintenant:
        cible += timedelta(days=1)
    await b.avancer(cible - b.maintenant)
    await _dates(b, debut=debut, fin=fin)
    await b.appeler(f"input_boolean.turn_{'on' if active else 'off'}", {"entity_id": PROGRAMMATION})
    return b, c


async def _dates(b, **bornes):
    for borne, jours in bornes.items():
        await b.appeler("input_datetime.set_datetime", {
            "entity_id": f"input_datetime.{borne}_ecs_petite_maison_programmee",
            "date": (b.maintenant + timedelta(days=jours)).strftime("%Y-%m-%d")})


async def _redemarrer(b, c, arret):
    await b.redemarrer(arret=arret, etats=c.etat())
    c.brancher(b)


def _titres(b):
    return [t for m in b.notifications() for t in (DEBUT, FIN, ECHEC_ECO, ECHEC_ABSENCE)
            if t in str(m)]


async def _arrivee(banc, **options):
    """Veille du séjour, 23:50 : 15 minutes avant la mise en chauffe."""
    return await _installer(banc, **{"absence": True, "debut": 1, "fin": 5, **options})


async def _depart(banc, **options):
    """Dernier soir, 23:50 : 5 minutes avant la coupure."""
    return await _installer(banc, **{"absence": False, "debut": -3, "fin": 0, **options})


# --- Début de séjour --------------------------------------------------------------


async def test_arrivee_ordinaire_inchangee(banc):
    b, c = await _arrivee(banc)
    await b.avancer(minutes=14, seconds=50)
    assert c.absence and not c.ordres
    await b.avancer(seconds=20)
    assert not c.absence and _titres(b) == [DEBUT]
    ordres = list(c.ordres)
    assert ordres == ["présence", "eco"]
    await b.avancer(hours=48)
    assert (c.ordres, _titres(b)) == (ordres, [DEBUT])


@pytest.mark.parametrize("fin", [-1, -6])
@pytest.mark.parametrize("absent", [False, True])
async def test_date_de_fin_oubliee(banc, fin, absent):
    """Fin restée au séjour précédent : la chauffe de 00:05 part quand même."""
    b, c = await _arrivee(banc, fin=fin)
    if absent:
        await c.publier(joignable=False)
        await b.avancer(hours=3)
        assert not c.ordres
        await c.publier(joignable=True)
    await b.avancer(hours=1)
    assert not c.absence and _titres(b) == [DEBUT]


@pytest.mark.parametrize("arret", [timedelta(minutes=20), timedelta(days=2)])
async def test_arret_pendant_le_debut(banc, arret):
    b, c = await _arrivee(banc)
    await b.avancer(minutes=5)
    await _redemarrer(b, c, arret)
    await b.avancer(minutes=5)
    assert not c.absence and _titres(b) == [DEBUT]


@pytest.mark.parametrize("minutes", [40, 190, 60 * 30])
async def test_chauffe_eau_absent_au_debut(banc, minutes):
    """Rien n'est annoncé tant que la demande ne peut pas être reçue."""
    b, c = await _arrivee(banc)
    await c.publier(joignable=False)
    await b.avancer(minutes=minutes)
    assert not c.ordres and _titres(b) == []
    await c.publier(joignable=True)
    await b.avancer(minutes=1)
    assert not c.absence and _titres(b) == [DEBUT]


async def test_arret_puis_chauffe_eau_absent(banc):
    b, c = await _arrivee(banc)
    await c.publier(joignable=False)
    await b.avancer(minutes=5)
    await _redemarrer(b, c, timedelta(minutes=20))
    await b.avancer(minutes=30)
    assert _titres(b) == []
    await c.publier(joignable=True)
    await b.avancer(minutes=1)
    assert not c.absence and _titres(b) == [DEBUT]


@pytest.mark.parametrize("panne, nombre", [
    ("perdus", 1), ("perdus", 2), ("perdus", 4), ("erreurs", 1), ("erreurs", 2), ("erreurs", 4)])
async def test_ordres_perdus_a_l_arrivee(banc, panne, nombre):
    """Jusqu'à deux essais entiers perdus : le troisième aboutit, sans alerte."""
    b, c = await _arrivee(banc)
    setattr(c, panne, nombre)
    await b.avancer(hours=1)
    assert not c.absence and _titres(b) == [DEBUT]


@pytest.mark.parametrize("panne", ["perdus", "erreurs"])
async def test_echec_signale_une_fois_a_l_arrivee(banc, panne):
    b, c = await _arrivee(banc)
    setattr(c, panne, 99)
    await b.avancer(minutes=20)
    assert _titres(b) == [DEBUT]
    await b.avancer(hours=48)
    assert c.absence and _titres(b) == [DEBUT, ECHEC_ECO]
    assert len(c.ordres) == 6, "trois essais au plus"


async def test_redemarrages_pendant_un_sejour_chauffe(banc):
    b, c = await _installer(banc, absence=False, debut=-1, fin=3)
    for _ in range(3):
        await _redemarrer(b, c, timedelta(minutes=5))
        await b.avancer(hours=2)
    assert not c.ordres and _titres(b) == []


@pytest.mark.parametrize("cas", [
    {"active": False, "debut": -1, "fin": 3},  # programmation coupée
    {"debut": 1, "fin": 5},                    # séjour à venir
    {"debut": -9, "fin": -5, "active": False},  # séjour passé
    {"debut": 5, "fin": -2, "active": False},  # saisie en cours
    {"debut": -1, "fin": -5},                  # fin oubliée : aucun rattrapage
])
async def test_redemarrage_hors_sejour_ne_chauffe_pas(banc, cas):
    b, c = await _installer(banc, absence=True, heure=12, **cas)
    await _redemarrer(b, c, timedelta(minutes=5))
    await b.avancer(hours=2)
    assert c.absence and not c.ordres and _titres(b) == []


@pytest.mark.parametrize("saisie", ["coupée", "reportée"])
async def test_saisie_pendant_l_attente_du_chauffe_eau(banc, saisie):
    """Une saisie faite pendant l'attente prime : aucune chauffe hors séjour."""
    b, c = await _arrivee(banc)
    await c.publier(joignable=False)
    await b.avancer(minutes=30)
    if saisie == "coupée":
        await b.appeler("input_boolean.turn_off", {"entity_id": PROGRAMMATION})
    else:
        await _dates(b, debut=2)
    await c.publier(joignable=True)
    await b.avancer(minutes=30)
    assert c.absence and not c.ordres and _titres(b) == []
    if saisie == "reportée":
        await b.avancer(hours=49)
        assert not c.absence and _titres(b) == [DEBUT]


async def test_chauffe_eau_absent_tout_le_sejour(banc):
    """Revenu après la fin : aucune chauffe, le séjour est clos."""
    b, c = await _arrivee(banc, fin=2)
    await c.publier(joignable=False)
    await b.avancer(hours=49)
    await c.publier(joignable=True)
    await b.avancer(hours=1)
    assert c.absence and DEBUT not in _titres(b) and b.lire(PROGRAMMATION) == "off"


# --- Fin de séjour ----------------------------------------------------------------


async def test_depart_ordinaire_inchange(banc):
    b, c = await _depart(banc)
    await b.avancer(hours=48)
    assert c.absence and c.ordres == ["eco", "absence"] and _titres(b) == [FIN]


@pytest.mark.parametrize("panne, nombre", [
    ("perdus", 1), ("perdus", 2), ("erreurs", 2), ("erreurs", 4)])
async def test_ordres_perdus_au_depart(banc, panne, nombre):
    b, c = await _depart(banc)
    setattr(c, panne, nombre)
    await b.avancer(hours=1)
    assert c.absence and _titres(b) == [FIN]


@pytest.mark.parametrize("panne", ["perdus", "erreurs"])
async def test_echec_signale_une_fois_au_depart(banc, panne):
    b, c = await _depart(banc)
    setattr(c, panne, 99)
    await b.avancer(hours=48)
    assert not c.absence and _titres(b) == [FIN, ECHEC_ABSENCE] and len(c.ordres) == 6


async def test_absence_demandee_deja_en_absence(banc):
    """L'absence est reposée (elle est datée par le pilote), sans alerte."""
    b, c = await _depart(banc, absence=True)
    await b.avancer(hours=1)
    assert c.absence and c.ordres == ["présence", "eco", "absence"] and _titres(b) == [FIN]


@pytest.mark.parametrize("delai", [0, 5, 45])
@pytest.mark.parametrize("ratees", [1, 99])
async def test_absence_reposee_ordre_perdu(banc, delai, ratees):
    """L'ancien état, encore affiché quelques secondes, ne vaut pas constat."""
    b, c = await _depart(banc, absence=True)
    c.delai, c.poses_ratees = delai, ratees
    await b.avancer(hours=2)
    if ratees == 1:
        assert c.absence and _titres(b) == [FIN]
    else:
        assert not c.absence and _titres(b) == [FIN, ECHEC_ABSENCE]


# --- Demandes contraires ----------------------------------------------------------


@pytest.mark.parametrize("vers_absence", [True, False])
async def test_la_derniere_demande_gagne(banc, vers_absence):
    """Un essai encore en cours n'annule pas la demande contraire faite à la main."""
    b, c = await (_arrivee if vers_absence else _depart)(banc)
    c.perdus = 2
    await b.avancer(minutes=16 if vers_absence else 6)  # une minute après l'échéance
    assert len(_titres(b)) == 1
    await b.appeler("script.turn_on", {"entity_id": f"script.{SCRIPTS[vers_absence]}"})
    await b.avancer(hours=2)
    assert c.absence is vers_absence and len(_titres(b)) == 1


@pytest.mark.parametrize("vers_absence, message", [(True, ECHEC_ABSENCE), (False, ECHEC_ECO)])
@pytest.mark.parametrize("retour", [3, None])
async def test_demande_a_la_main_chauffe_eau_absent(banc, vers_absence, message, retour):
    """La dernière valeur connue ne vaut pas constat ; un retour rapide suffit."""
    # Pire cas : le dernier état vu est déjà celui qui est demandé.
    b, c = await _installer(banc, absence=vers_absence, debut=5, fin=9, active=False)
    await c.publier(joignable=False)
    await b.appeler("script.turn_on", {"entity_id": f"script.{SCRIPTS[vers_absence]}"})
    if retour:
        await b.avancer(minutes=retour)
        await c.publier(joignable=True, absence=not vers_absence)
    await b.avancer(minutes=30)
    assert _titres(b) == ([] if retour else [message])
    assert retour is None or c.absence is vers_absence


# --- Service en ligne lent --------------------------------------------------------


@pytest.mark.parametrize("arrivee", [True, False])
async def test_etat_publie_en_retard(banc, arrivee):
    """Ordre appliqué, mais visible 3 minutes plus tard : ni alerte, ni état faux."""
    b, c = await (_arrivee if arrivee else _depart)(banc)
    c.delai = 180
    await b.avancer(hours=2)
    assert c.absence is not arrivee and _titres(b) == [DEBUT if arrivee else FIN]
