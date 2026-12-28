"""VMC : la décision courante est réappliquée au retour des relais, et la VMC à
l'arrêt (deux relais ouverts) est signalée.

Automatisations, scripts de vitesse, décision exécutoire et capteurs réels. Les
relais et la décision agrégée sont simulés.
"""
from datetime import timedelta

import pytest

REQUISE = "binary_sensor.vmc_haute_vitesse_requise"
L1, L2 = "switch.vmc_l1", "switch.vmc_l2"
STABLE = "input_boolean.systeme_stable"
HAUTE, BASSE, ARRET, DOUBLE = ("on", "off"), ("off", "on"), ("off", "off"), ("on", "on")
MOBILES = ["script.notification_envoyer", "script.notification_envoyer_famille",
           "script.notification_envoyer_avance"]


class Relais:
    """Relais simulés. `perdus` : ordres restant sans effet (« turn_on », « turn_off »)."""

    def __init__(self, b, vitesse):
        self.b, self.vitesse, self.presents, self.perdus = b, vitesse, True, set()
        for ordre in ("turn_on", "turn_off"):
            b.simuler(f"switch.{ordre}", self._obeir)

    def _obeir(self, appel):
        if self.presents and appel.service not in self.perdus:
            cible = appel.data["entity_id"]
            cible = cible if isinstance(cible, str) else cible[0]
            valeur = appel.service.removeprefix("turn_")
            self.vitesse = ((valeur, self.vitesse[1]) if cible == L1
                            else (self.vitesse[0], valeur))
            self.b.etat(cible, valeur)

    def etats(self):
        return dict(zip((L1, L2), self.vitesse if self.presents else ("unavailable",) * 2))

    async def passer(self, vitesse=None, *, presents=True):
        """Change les relais sans ordre d'Arsenal : panne, retour ou appui."""
        self.vitesse, self.presents = vitesse or self.vitesse, presents
        for entite, valeur in self.etats().items():
            self.b.etat(entite, valeur)
        await self.b.stabiliser()

    def ordres(self):
        return self.b.compte("switch.turn_on") + self.b.compte("switch.turn_off")


async def _choisir(b, liste, option):
    await b.appeler("input_select.select_option",
                    {"entity_id": f"input_select.{liste}", "option": option})


async def _decider(b, titulaire, vitesse):
    """Change la décision exécutoire par la voie du titulaire courant."""
    if titulaire == "automatique":
        await b.poser(REQUISE, "on" if vitesse == HAUTE else "off")
    else:
        await _choisir(b, "vmc_consigne_manuelle", "haute" if vitesse == HAUTE else "basse")


async def _en_marche(banc, vitesse=BASSE, titulaire="automatique", stabilisation=()):
    """VMC conforme à sa décision depuis 30 min, durée minimale de 15 min."""
    b = await banc(
        automatisations=["10190000000001", "10190000000003", "10190000000005", *stabilisation],
        scripts=["vmc_basse_vitesse", "vmc_haute_vitesse"],
        templates=["vmc/coherence.yaml", "vmc/conformite_decision.yaml",
                   "vmc/haute_vitesse_commandee.yaml"],
        etats={REQUISE: "on" if vitesse == HAUTE else "off", **dict(zip((L1, L2), vitesse)),
               "sensor.atmo_france_pm10_bordeaux": "1", "sensor.atmo_france_pm25_bordeaux": "1"})
    relais = Relais(b, vitesse)
    for script in MOBILES:
        b.simuler(script)
    await _choisir(b, "vmc_consigne_manuelle", "haute" if vitesse == HAUTE else "basse")
    await _choisir(b, "vmc_titulaire_autorite", titulaire)
    await b.appeler("input_number.set_value",
                    {"entity_id": "input_number.vmc_duree_min_haute", "value": 15})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.avancer(minutes=30)
    assert (relais.vitesse, relais.ordres(), _alerte(b)) == (vitesse, 0, None)
    return b, relais


def _alerte(b):
    """Motif de l'alerte affichée : « arrêt », « écart » ou rien. Jamais de mobile."""
    assert not any(b.compte(script) for script in MOBILES)
    fiche = b.hass.data["persistent_notification"].get("vmc_non_conformite_decision")
    if fiche is None:
        return None
    assert ("arrêtée" in fiche["message"]) != ("ne suit pas" in fiche["message"])
    return "arrêt" if "arrêtée" in fiche["message"] else "écart"


# -- retour des relais --------------------------------------------------------

@pytest.mark.parametrize("titulaire", ["automatique", "manuel"])
@pytest.mark.parametrize("avant, apres", [(BASSE, HAUTE), (HAUTE, BASSE)])
async def test_decision_prise_sans_relais(banc, titulaire, avant, apres):
    b, relais = await _en_marche(banc, avant, titulaire)
    await relais.passer(presents=False)
    await b.avancer(minutes=5)
    await _decider(b, titulaire, apres)
    await b.avancer(minutes=20)
    assert relais.ordres() == 0, "aucun ordre vers un relais absent"
    await relais.passer()
    await b.avancer(minutes=1)
    assert relais.vitesse == apres
    await b.avancer(hours=24)
    assert (relais.vitesse, relais.ordres(), _alerte(b)) == (apres, 2, None)


async def test_descente_respecte_la_duree_minimale(banc):
    """Retour 4 min après la décision : seul le temps restant est attendu."""
    b, relais = await _en_marche(banc, HAUTE)
    await relais.passer(presents=False)
    await b.poser(REQUISE, "off")
    await b.avancer(minutes=4)
    await relais.passer()
    await b.avancer(minutes=10)
    assert relais.vitesse == HAUTE
    await b.avancer(minutes=2)
    assert relais.vitesse == BASSE


async def test_absence_pendant_l_attente_de_descente(banc):
    """L'échéance ne bouge pas."""
    b, relais = await _en_marche(banc, HAUTE)
    await b.poser(REQUISE, "off")
    await b.avancer(minutes=5)
    await relais.passer(presents=False)
    await b.avancer(minutes=1)
    await relais.passer()
    await b.avancer(minutes=8)
    assert relais.vitesse == HAUTE
    await b.avancer(minutes=2)
    assert (relais.vitesse, relais.ordres()) == (BASSE, 2)


async def test_retours_repetes_sans_ordre_inutile(banc):
    """VMC conforme : un relais qui clignote ne provoque aucun ordre."""
    b, relais = await _en_marche(banc, HAUTE)
    for _ in range(10):
        await relais.passer(presents=False)
        await b.avancer(minutes=1)
        await relais.passer()
        await b.avancer(minutes=5)
    assert (relais.vitesse, relais.ordres()) == (HAUTE, 0)


async def test_retour_trop_bref_puis_stable(banc):
    b, relais = await _en_marche(banc)
    await relais.passer(presents=False)
    await b.poser(REQUISE, "on")
    await relais.passer()
    await b.avancer(seconds=3)
    await relais.passer(presents=False)
    await b.avancer(minutes=1)
    assert relais.ordres() == 0
    await relais.passer()
    await b.avancer(minutes=1)
    assert (relais.vitesse, relais.ordres()) == (HAUTE, 2)


async def test_ordre_du_retour_perdu(banc):
    """Il n'est pas répété ; l'alerte existante reste affichée."""
    b, relais = await _en_marche(banc)
    await relais.passer(presents=False)
    await b.poser(REQUISE, "on")
    await b.avancer(minutes=20)
    relais.perdus = {"turn_on", "turn_off"}
    await relais.passer()
    await b.avancer(minutes=4)
    assert (relais.ordres(), _alerte(b)) == (2, "écart")
    await b.avancer(hours=24)
    assert (relais.vitesse, relais.ordres(), _alerte(b)) == (BASSE, 2, "écart")


async def test_decision_indisponible_au_retour(banc):
    """Aucune vitesse n'est inventée (§16.2)."""
    b, relais = await _en_marche(banc, HAUTE)
    await relais.passer(presents=False)
    await b.poser(REQUISE, "unavailable")
    await b.avancer(minutes=20)
    await relais.passer()
    await b.avancer(hours=1)
    assert (relais.vitesse, relais.ordres()) == (HAUTE, 0)


async def test_retour_relais_ouverts(banc):
    """Le watchdog rétablit la basse vitesse, puis la décision est réappliquée."""
    b, relais = await _en_marche(banc)
    await relais.passer(presents=False)
    await b.poser(REQUISE, "on")
    await b.avancer(minutes=20)
    await relais.passer(ARRET)
    await b.avancer(minutes=1)
    assert (relais.vitesse, _alerte(b)) == (HAUTE, None)


@pytest.mark.parametrize("retour", [20, 300])
async def test_redemarrage_relais_absents(banc, retour):
    """Relais revenus avant ou après la stabilité, avec une décision déjà prise."""
    b, relais = await _en_marche(banc, stabilisation=["10120000000018"])
    await relais.passer(presents=False)
    await b.poser(REQUISE, "on")
    await b.redemarrer(etats={
        **relais.etats(), REQUISE: "on",
        "sensor.atmo_france_pm10_bordeaux": "1", "sensor.atmo_france_pm25_bordeaux": "1"})
    await b.avancer(seconds=retour)
    await relais.passer()
    await b.avancer(minutes=1)
    assert (relais.vitesse, relais.ordres()) == (HAUTE, 2)


# -- VMC à l'arrêt ------------------------------------------------------------

async def _arreter(b, relais):
    """Deux relais ouverts, et des ordres qui n'aboutissent plus."""
    relais.perdus = {"turn_on"}
    await relais.passer(ARRET)


@pytest.mark.parametrize("regime", ["automatique", "manuel", "decision_indisponible"])
async def test_arret_signale(banc, regime):
    b, relais = await _en_marche(
        banc, titulaire="manuel" if regime == "manuel" else "automatique")
    if regime == "decision_indisponible":
        await b.poser(REQUISE, "unavailable")
    await _arreter(b, relais)
    await b.avancer(minutes=2, seconds=50)
    assert _alerte(b) is None
    await b.avancer(seconds=20)
    assert _alerte(b) == "arrêt"
    await b.avancer(hours=24)
    assert _alerte(b) == "arrêt"
    await relais.passer(BASSE)
    assert _alerte(b) is None


async def test_bascules_normales_sans_alerte(banc):
    b, relais = await _en_marche(banc)
    for _ in range(4):
        await b.poser(REQUISE, "on")
        await b.avancer(minutes=5)
        assert (relais.vitesse, _alerte(b)) == (HAUTE, None)
        await b.poser(REQUISE, "off")
        await b.avancer(minutes=20)
        assert (relais.vitesse, _alerte(b)) == (BASSE, None)


async def test_arret_bref_corrige_sans_alerte(banc):
    b, relais = await _en_marche(banc)
    await relais.passer(ARRET)
    await b.avancer(minutes=10)
    assert (relais.vitesse, _alerte(b)) == (BASSE, None)


@pytest.mark.parametrize("absent", [L1, L2])
async def test_relais_illisible_n_est_pas_un_arret(banc, absent):
    """Ni alerte à tort, ni alerte maintenue ; un arrêt toujours vrai revient en 3 min."""
    b, relais = await _en_marche(banc)
    await _arreter(b, relais)
    await b.poser(absent, "unavailable")
    await b.avancer(hours=1)
    assert _alerte(b) is None
    await b.poser(absent, "off")
    await b.avancer(minutes=4)
    assert _alerte(b) == "arrêt"
    await b.poser(absent, "unavailable")
    assert _alerte(b) is None


async def test_deux_relais_fermes_non_couverts(banc):
    """Cas distinct (§13.3) : le watchdog agit, cette alerte n'en dit rien."""
    b, relais = await _en_marche(banc)
    relais.perdus = {"turn_off"}
    await relais.passer(DOUBLE)
    await b.avancer(hours=1)
    assert (relais.vitesse, _alerte(b)) == (DOUBLE, None)


@pytest.mark.parametrize("presents", [True, False])
async def test_arret_pendant_un_redemarrage(banc, presents):
    """HA ne restaure pas les persistantes : l'alerte est recréée."""
    b, relais = await _en_marche(banc, stabilisation=["10120000000018"])
    await _arreter(b, relais)
    await b.avancer(minutes=10)
    relais.presents = presents
    await b.redemarrer(etats={
        **relais.etats(), REQUISE: "off",
        "sensor.atmo_france_pm10_bordeaux": "1", "sensor.atmo_france_pm25_bordeaux": "1"})
    await b.avancer(minutes=2)
    assert _alerte(b) == ("arrêt" if presents else None)
    await relais.passer()
    await b.avancer(minutes=4)
    assert _alerte(b) == "arrêt"
    await relais.passer(BASSE)
    assert _alerte(b) is None


@pytest.mark.parametrize("domaine", ["template", "automation"])
async def test_arret_pendant_un_rechargement(banc, domaine):
    b, relais = await _en_marche(banc)
    await _arreter(b, relais)
    await b.avancer(minutes=10)
    await b.recharger(domaine)
    await b.avancer(minutes=4)
    assert _alerte(b) == "arrêt"
    await relais.passer(BASSE)
    await b.avancer(minutes=1)
    assert _alerte(b) is None


async def test_ecart_seul_inchange(banc):
    b, relais = await _en_marche(banc)
    relais.perdus = {"turn_on", "turn_off"}
    await b.poser(REQUISE, "on")
    await b.avancer(minutes=2, seconds=50)
    assert _alerte(b) is None
    await b.avancer(seconds=30)
    assert _alerte(b) == "écart"
    await relais.passer(HAUTE)
    assert _alerte(b) is None


async def test_d_un_motif_a_l_autre(banc):
    """Chaque motif attend ses 3 min ; le message ne décrit jamais l'état précédent."""
    b, relais = await _en_marche(banc)
    relais.perdus = {"turn_on", "turn_off"}
    await b.poser(REQUISE, "on")
    await b.avancer(minutes=4)
    assert _alerte(b) == "écart"
    await relais.passer(ARRET)
    await b.avancer(minutes=2, seconds=50)
    assert _alerte(b) is None
    await b.avancer(seconds=20)
    assert _alerte(b) == "arrêt"
    await relais.passer(BASSE)
    await b.avancer(minutes=2, seconds=50)
    assert _alerte(b) is None
    await b.avancer(seconds=30)
    assert _alerte(b) == "écart"
