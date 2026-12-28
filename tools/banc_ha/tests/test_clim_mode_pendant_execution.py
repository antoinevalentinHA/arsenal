"""Climatisation : une décision qui change pendant une exécution est appliquée ensuite.

Chaîne réelle du dépôt : décision, incohérence, exécution, reprise, watchdog et garde.
Seule l'unité est simulée. Une exécution dure 15 à 25 s : l'allumage, la commande de
mode, puis le constat.
"""
import pytest
from homeassistant.helpers.event import async_call_later

AUTOMATISATIONS = ["10030000000101", "10030000000105", "10030000000106", "10030000000108"]
SCRIPTS = ["clim_execution", "clim_exec_apply_cool", "clim_exec_apply_dry",
           "clim_exec_apply_heat", "clim_exec_apply_off"]
MODELES = ["climatisation/coherence/incoherence_decision.yaml",
           "climatisation/decision/mode.yaml", "climatisation/decision/mode_commande.yaml",
           "climatisation/decision/mode_target.yaml",
           "climatisation/besoin/cool_admissible.yaml", "climatisation/besoin/dry_admissible.yaml",
           "climatisation/besoin/heat_admissible.yaml"]
CLIM, PRISE = "climate.clim", "switch.clim_power"
ECHEC, COMPTEUR = "input_boolean.clim_execution_echec", "counter.clim_execution_retry_count"
INCOHERENCE, SCRIPT = "binary_sensor.clim_incoherence_decision_reel", "script.clim_execution"
TENTATIVES = [10, 55, 160]  # secondes : la première commande, puis les deux reprises


class Unite:
    """Unité simulée. `refuse` : les commandes de mode restent sans effet."""

    def __init__(self, b):
        self.b, self.mode, self.refuse, self.instants = b, "off", False, []
        b.simuler("switch.turn_on", lambda a: b.etat(PRISE, "on"))
        b.simuler("switch.turn_off", lambda a: self.passer("off"))
        b.simuler("climate.turn_off", lambda a: self.passer("off"))
        b.simuler("climate.set_hvac_mode", self.commander)

    def passer(self, mode):
        self.mode = mode
        self.b.etat(CLIM, mode, {"temperature": 25})
        self.b.etat(PRISE, "off" if mode == "off" else "on")

    def commander(self, appel):
        self.instants.append(self.b.maintenant)
        if not self.refuse:
            self.passer(appel.data["hvac_mode"])

    def commandes(self):
        return [a.data["hvac_mode"] for a in self.b.appels
                if (a.domain, a.service) == ("climate", "set_hvac_mode")]


async def _monter(banc, forme=None):
    # `modeles` : la décision revient avant le détecteur, qui ne se réarme pas.
    # L'autre ordre a son propre essai, `test_rechargement_qui_rearme_le_detecteur`.
    ordre = {"modeles": {"dossiers_inverses": True}, "detecteur": {"dossiers_inverses": False}}
    b = await banc(automatisations=AUTOMATISATIONS, scripts=SCRIPTS, templates=MODELES, etats={
        "binary_sensor.panne_secteur_en_cours": "off",
        CLIM: ("off", {"temperature": 25}), PRISE: "off"}, **ordre.get(forme, {}))
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    unite = Unite(b)
    await _manuel(b, "off")
    await b.avancer(minutes=5)
    return b, unite


async def _manuel(b, mode):
    """Geste de l'utilisateur : la consigne, puis le titulaire."""
    for entite, option in (("clim_consigne_manuelle", mode), ("clim_titulaire_autorite", "manuel")):
        await b.appeler("input_select.select_option",
                        {"entity_id": f"input_select.{entite}", "option": option})


async def _besoin(b, mode, etat):
    await b.appeler(f"input_boolean.turn_{etat}",
                    {"entity_id": f"input_boolean.besoin_clim_{mode}_admissible"})


async def _automatique(b):
    await b.appeler("input_select.select_option", {
        "entity_id": "input_select.clim_titulaire_autorite", "option": "automatique"})


async def _reprise_en_cours(b, unite, secondes):
    """L'unité s'est arrêtée seule ; le watchdog la relance depuis `secondes`."""
    await b.avancer(minutes=5)
    unite.passer("off")
    await b.avancer(seconds=60 + secondes)
    assert (b.lire(SCRIPT), b.lire(INCOHERENCE)) == ("on", "on")


def _bilan(b, unite):
    return unite.mode, b.lire(ECHEC), b.lire(INCOHERENCE), b.lire(COMPTEUR)


# -- la décision change pendant une exécution ----------------------------------

@pytest.mark.parametrize("secondes", [2, 12, 20])
async def test_geste_pendant_une_reprise(banc, secondes):
    """L'incohérence est déjà active : aucun nouveau front ne réveillera le watchdog."""
    b, unite = await _monter(banc)
    await _manuel(b, "cool")
    await _reprise_en_cours(b, unite, secondes)
    await _manuel(b, "heat")
    await b.avancer(minutes=1)
    assert unite.mode == "heat"
    await b.avancer(hours=6)
    assert _bilan(b, unite) == ("heat", "off", "off", "0")
    assert unite.commandes() == ["cool", "cool", "heat"], "une commande par exécution"


async def test_decision_automatique_pendant_une_reprise(banc):
    b, unite = await _monter(banc)
    await _besoin(b, "cool", "on")
    await _automatique(b)
    await _reprise_en_cours(b, unite, 5)
    await _besoin(b, "dry", "on")
    await _besoin(b, "cool", "off")
    await b.avancer(hours=6)
    assert _bilan(b, unite) == ("dry", "off", "off", "0")


async def test_commande_lente(banc):
    """L'unité met 100 s à accuser réception : la décision suivante attend."""
    b, unite = await _monter(banc)

    def lente(appel):
        unite.commander(appel)
        if len(unite.commandes()) > 1:
            return None
        fin = b.hass.loop.create_future()
        async_call_later(b.hass, 100, lambda _: b.hass.loop.call_soon_threadsafe(fin.set_result, None))
        return fin
    b.simuler("climate.set_hvac_mode", lente)
    await _manuel(b, "cool")
    await b.avancer(seconds=15)
    await _manuel(b, "heat")
    await b.avancer(hours=6)
    assert (_bilan(b, unite), unite.commandes()) == (("heat", "off", "off", "0"), ["cool", "heat"])


@pytest.mark.parametrize("forme", ["modeles", "detecteur"])
async def test_rechargement_des_modeles_pendant_une_execution(banc, forme):
    b, unite = await _monter(banc, forme)
    await _manuel(b, "cool")
    await b.avancer(seconds=8)
    await _manuel(b, "heat")
    await b.avancer(seconds=3)
    await b.recharger("template")
    await b.avancer(hours=1)
    assert _bilan(b, unite) == ("heat", "off", "off", "0")


async def test_echec_ancien_puis_execution_reussie(banc):
    """L'échec resté marqué est levé par l'exécution réussie avant sa fin : le relais agit."""
    b, unite = await _monter(banc)
    unite.refuse = True
    await _manuel(b, "cool")
    await b.avancer(hours=1)
    unite.refuse = False
    await _manuel(b, "heat")
    await b.avancer(seconds=5)
    assert (b.lire(SCRIPT), b.lire(ECHEC), b.lire(COMPTEUR)) == ("on", "on", "3")
    await _manuel(b, "dry")
    await b.avancer(hours=6)
    assert _bilan(b, unite) == ("dry", "off", "off", "0")
    assert unite.commandes()[-2:] == ["heat", "dry"]


# -- ce qui ne change pas ------------------------------------------------------

async def _changer(b, forme):
    """Changement de décision pendant une exécution, sous trois formes."""
    assert b.lire(SCRIPT) == "on"
    if forme == "modeles":
        await b.recharger("template")
        return
    await _manuel(b, "heat")
    if forme == "aller_retour":
        await b.avancer(seconds=2)
        await _manuel(b, "cool")


def _instants(unite, depart):
    return [(i - depart).total_seconds() for i in unite.instants]


@pytest.mark.parametrize("duree", [50, 90, 150])
@pytest.mark.parametrize("forme", ["geste", "aller_retour", "modeles"])
async def test_refus_passager(banc, forme, duree):
    """L'unité refuse `duree` secondes, puis obéit. La décision a changé dès 11 s.

    La reprise différée l'applique à son heure : aucune tentative n'est avancée.
    """
    b, unite = await _monter(banc, forme)
    unite.refuse, depart = True, b.maintenant
    await _manuel(b, "cool")
    await b.avancer(seconds=11)
    await _changer(b, forme)
    await b.avancer(seconds=duree - (b.maintenant - depart).total_seconds())
    unite.refuse = False
    await b.avancer(hours=6)
    attendu = "heat" if forme == "geste" else "cool"
    assert _bilan(b, unite) == (attendu, "off", "off", "0")
    assert _instants(unite, depart) == pytest.approx(TENTATIVES[:2 if duree == 50 else 3], abs=2)


@pytest.mark.parametrize("pendant", [11, 58, 165])
@pytest.mark.parametrize("forme", ["geste", "aller_retour", "modeles"])
async def test_refus_durable_sans_retry_immediat(banc, forme, pendant):
    """Un changement pendant l'une des trois tentatives n'en ajoute ni n'en avance aucune.

    Pendant la dernière, la décision attend le changement suivant, l'échec marqué.
    """
    b, unite = await _monter(banc, forme)
    unite.refuse, depart = True, b.maintenant
    await _manuel(b, "cool")
    await b.avancer(seconds=pendant)
    await _changer(b, forme)
    await b.avancer(hours=24)
    instants = _instants(unite, depart)
    assert instants == pytest.approx(TENTATIVES, abs=2)
    refusees = list(zip(instants, unite.commandes()))
    assert all(t2 - t1 >= 30 for (t1, m1), (t2, m2) in zip(refusees, refusees[1:]) if m1 == m2)
    assert b.lire(ECHEC) == "on"
    unite.refuse = False
    await _manuel(b, "dry")
    await b.avancer(minutes=1)
    assert (unite.mode, b.lire(ECHEC)) == ("dry", "off")


@pytest.mark.parametrize("pendant", [11, 58])
async def test_rechargement_qui_rearme_le_detecteur(banc, pendant):
    """Rechargé avant la décision, le détecteur la voit revenir et se réarme.

    Le Watchdog relance donc 60 s après, sans attendre la reprise différée. C'est son
    rôle (contrat 09), avec ou sans le relais. Le budget reste de trois tentatives.
    """
    b, unite = await _monter(banc, "detecteur")
    unite.refuse, depart = True, b.maintenant
    await _manuel(b, "cool")
    await b.avancer(seconds=pendant)
    await _changer(b, "modeles")
    await b.avancer(hours=24)
    assert _instants(unite, depart) == pytest.approx([*TENTATIVES[:2], pendant + 60], abs=2)
    assert b.lire(ECHEC) == "on"
    unite.refuse = False
    await _manuel(b, "dry")
    await b.avancer(minutes=1)
    assert (unite.mode, b.lire(ECHEC)) == ("dry", "off")


async def test_geste_entre_deux_tentatives(banc):
    """Aucune exécution en cours : le geste part aussitôt, l'échec marqué ne le retient pas."""
    b, unite = await _monter(banc)
    unite.refuse, depart = True, b.maintenant
    await _manuel(b, "cool")
    await b.avancer(seconds=40)
    await _manuel(b, "heat")
    await b.avancer(hours=24)
    assert _instants(unite, depart)[:2] == pytest.approx([10, 40], abs=2)
    assert (unite.commandes(), b.lire(ECHEC)) == (["cool", "heat", "heat"], "on")


async def test_plusieurs_gestes_une_seule_relance(banc):
    """Seule la dernière décision est appliquée, l'exécution en cours va à son terme."""
    b, unite = await _monter(banc)
    await _manuel(b, "cool")
    for mode in ("heat", "dry", "cool", "dry"):
        await b.avancer(seconds=3)
        await _manuel(b, mode)
    await b.avancer(hours=1)
    assert (_bilan(b, unite), unite.commandes()) == (("dry", "off", "off", "0"), ["cool", "dry"])


@pytest.mark.parametrize("secondes", [5, 12, 20])
async def test_arret_demande_pendant_une_execution(banc, secondes):
    """La garde coupe sans attendre ; au plus la commande déjà engagée part encore."""
    b, unite = await _monter(banc)
    await _manuel(b, "cool")
    await b.avancer(seconds=secondes)
    await _manuel(b, "off")
    await b.avancer(seconds=1)
    assert unite.mode == "off"
    await b.avancer(hours=1)
    assert (_bilan(b, unite), unite.commandes()) == (("off", "off", "off", "0"), ["cool"])


async def test_attribut_seul_pendant_une_execution(banc):
    """Le mode théorique change en régime manuel : ni commande de plus, ni geste oublié."""
    b, unite = await _monter(banc)
    await _manuel(b, "cool")
    await b.avancer(seconds=8)
    await _manuel(b, "heat")
    for etat in ("on", "off"):
        await b.avancer(seconds=3)
        await _besoin(b, "cool", etat)
    assert b.lire(SCRIPT) == "on"
    await b.avancer(hours=1)
    assert (unite.mode, unite.commandes()) == ("heat", ["cool", "heat"])


async def test_attribut_seul_face_a_un_refus(banc):
    """Un changement pendant chacune des trois tentatives, la dernière comprise."""
    b, unite = await _monter(banc)
    unite.refuse = True
    await _manuel(b, "cool")
    for etat, attente in (("on", 5), ("off", 55), ("on", 105)):
        await b.avancer(seconds=attente)
        assert b.lire(SCRIPT) == "on"
        await _besoin(b, "cool", etat)
    await b.avancer(hours=24)
    assert unite.commandes() == ["cool"] * 3


@pytest.mark.parametrize("secondes", [30, 300])
async def test_hors_execution_application_immediate(banc, secondes):
    """Une décision donne une seule exécution : 30 s après, rien ne retarde la suivante."""
    b, unite = await _monter(banc)
    await _manuel(b, "cool")
    await b.avancer(seconds=secondes)
    await _manuel(b, "heat")
    await b.avancer(seconds=1)
    assert unite.mode == "heat"


async def test_reprise_en_main_apres_un_echec(banc):
    """Budget épuisé : passer en manuel au même mode relance toujours l'exécution."""
    b, unite = await _monter(banc)
    unite.refuse = True
    await _besoin(b, "cool", "on")
    await _automatique(b)
    await b.avancer(hours=1)
    assert (b.lire(ECHEC), len(unite.commandes())) == ("on", 3)
    unite.refuse = False
    await _manuel(b, "cool")
    await b.avancer(minutes=1)
    assert (unite.mode, b.lire(ECHEC)) == ("cool", "off")
