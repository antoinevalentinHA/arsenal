"""Climatisation : la décision courante est appliquée après une coupure ou un redémarrage.

Chaîne réelle du dépôt : décision, modes lus, incohérence, exécution, reprise,
watchdog et réarmement. Seule l'unité est simulée : sans courant elle disparaît,
et elle revient éteinte sauf mention contraire.
"""
from datetime import timedelta

import pytest
from homeassistant.helpers.event import async_call_later

AUTOMATISATIONS = [
    "10030000000101", "10030000000105", "10030000000106", "10030000000108",
    "10030000000111", "10030000000114", "10030000000116",
    "10030000000121",  # climatisation
    "10040000000001", "10040000000002", "10120000000018",  # panne, stabilisation
]
SCRIPTS = ["clim_execution", "clim_exec_apply_cool", "clim_exec_apply_dry",
           "clim_exec_apply_heat", "clim_exec_apply_off"]
MODELES = ["climatisation/coherence/incoherence_decision.yaml",
           "climatisation/decision/mode.yaml", "climatisation/decision/mode_commande.yaml",
           "climatisation/decision/mode_target.yaml",
           "climatisation/besoin/cool_admissible.yaml", "climatisation/besoin/dry_admissible.yaml",
           "climatisation/besoin/heat_admissible.yaml", "system/panne_secteur_en_cours.yaml"]
MUETS = ["script.notification_envoyer", "script.notification_envoyer_avance",
         "script.mode_panne_coupure_secteur", "script.ecs_appliquer_consigne_confirmee"]

CLIM, PRISE = "climate.clim", "switch.clim_power"
BESOIN, AUTORISATION = "binary_sensor.besoin_clim_cool", "binary_sensor.autorisation_clim_cool"
COUPURE, EN_COURS = "binary_sensor.coupure_secteur", "binary_sensor.panne_secteur_en_cours"
STABLE = "input_boolean.systeme_stable"
EPISODE = "input_boolean.panne_secteur_active"
ECHEC, COMPTEUR = "input_boolean.clim_execution_echec", "counter.clim_execution_retry_count"
INCOHERENCE = "binary_sensor.clim_incoherence_decision_reel"
SOURCES = {COUPURE: "off", BESOIN: "on", AUTORISATION: "on",
           "binary_sensor.clim_seuil_extinction_cool_atteint": "off",
           "binary_sensor.retour_ok_airstage": "off",
           "binary_sensor.bluetti_batterie_faible": "off",
           "sensor.chauffage_autorisation_cible": "reduced",
           "binary_sensor.presence_famille_unifiee": "on"}


class Unite:
    """Unité simulée. `refus` : nombre de commandes de mode restant sans effet."""

    def __init__(self, b):
        self.b, self.vive, self.mode, self.refus = b, True, "off", 0
        b.simuler("switch.turn_on", lambda a: self._prise(a, "on"))
        b.simuler("switch.turn_off", lambda a: self._prise(a, "off"))
        b.simuler("climate.set_hvac_mode", lambda a: self._mode(a.data["hvac_mode"]))
        b.simuler("climate.turn_off", lambda a: self._mode("off"))

    def etats(self):
        if not self.vive:
            return {CLIM: "unavailable", PRISE: "unavailable"}
        return {CLIM: (self.mode, {"temperature": 25}),
                PRISE: "off" if self.mode == "off" else "on"}

    def _publier(self):
        for entite, etat in self.etats().items():
            self.b.etat(entite, etat)

    def _prise(self, appel, etat):
        if PRISE not in appel.data["entity_id"] or not self.vive:
            return
        if etat == "off":
            self.mode = "off"
            self._publier()
        else:
            self.b.etat(PRISE, "on")

    def _mode(self, mode):
        if not self.vive:
            return
        if self.refus:
            self.refus -= 1
            return
        self.mode = mode
        self._publier()

    async def couper(self):
        self.vive = False
        self._publier()
        await self.b.poser(COUPURE, "on")

    async def revenir(self, mode="off"):
        self.vive, self.mode = True, mode
        self._publier()
        await self.b.stabiliser()

    def commandes(self):
        return self.b.compte("climate.set_hvac_mode")


def _taire(b):
    for script in MUETS:
        b.simuler(script)


async def _besoin(b, mode, etat):
    await b.appeler(f"input_boolean.turn_{etat}",
                    {"entity_id": f"input_boolean.besoin_clim_{mode}_admissible"})


async def _en_marche(banc, mode="cool"):
    b = await banc(automatisations=AUTOMATISATIONS, scripts=SCRIPTS, templates=MODELES, etats={
        **SOURCES, CLIM: ("off", {"temperature": 25}), PRISE: "off"})
    _taire(b)
    unite = Unite(b)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.appeler("input_select.select_option", {
        "entity_id": "input_select.clim_titulaire_autorite", "option": "automatique"})
    await unite.revenir()
    await _besoin(b, mode, "on")
    await b.avancer(minutes=3)
    assert (unite.mode, b.lire(ECHEC), unite.commandes()) == (mode, "off", 1)
    return b, unite


async def _redemarrer(b, unite, **etats):
    await b.redemarrer(arret=timedelta(minutes=3), etats={**SOURCES, **unite.etats(), **etats})
    _taire(b)


async def _echec_en_panne(b):
    """La décision change deux fois pendant la coupure : échec latché, budget épuisé."""
    for etat in ("off", "on"):
        await b.avancer(minutes=5)
        await _besoin(b, "cool", etat)
        await b.avancer(minutes=5)
    assert (b.lire(ECHEC), int(b.lire(COMPTEUR)) > 2) == ("on", True)


# -- fin de coupure ----------------------------------------------------------

@pytest.mark.parametrize("mode", ["cool", "heat"])
async def test_unite_revenue_avant_la_cloture(banc, mode):
    """L'unité répond pendant les 5 min de confirmation : son retour est inhibé.

    Elle est réalignée 2 min après la clôture de l'épisode.
    """
    b, unite = await _en_marche(banc, mode)
    await unite.couper()
    await b.avancer(minutes=20)
    await b.poser(COUPURE, "off")
    await b.avancer(minutes=1)
    await unite.revenir()
    await b.avancer(minutes=3, seconds=50)
    assert (b.lire(EN_COURS), unite.commandes()) == ("on", 1), "aucune commande pendant l'épisode"
    await b.avancer(minutes=2)
    assert (b.lire(EN_COURS), unite.commandes()) == ("off", 1), "attente de 2 min"
    await b.avancer(minutes=1)
    assert unite.mode == mode
    await b.avancer(hours=6)
    assert (unite.commandes(), b.lire(ECHEC), b.lire(INCOHERENCE)) == (2, "off", "off")


@pytest.mark.parametrize("refus", [0, 1, 2])
async def test_echec_latche_pendant_la_coupure(banc, refus):
    """Budget neuf à la clôture : les deux reprises différées restent disponibles."""
    b, unite = await _en_marche(banc)
    await unite.couper()
    await _echec_en_panne(b)
    await b.poser(COUPURE, "off")
    await b.avancer(minutes=1)
    await unite.revenir()
    unite.refus = refus
    await b.avancer(minutes=10)
    assert (unite.mode, b.lire(ECHEC), b.lire(COMPTEUR)) == ("cool", "off", "0")
    assert unite.commandes() == 2 + refus
    assert "clim_execution_echec" not in b.hass.data["persistent_notification"]


async def test_refus_durable_reste_borne(banc):
    """Une unité qui n'obéit plus reçoit trois commandes, puis l'échec est notifié."""
    b, unite = await _en_marche(banc)
    await unite.couper()
    await _echec_en_panne(b)
    await b.poser(COUPURE, "off")
    await b.avancer(minutes=1)
    await unite.revenir()
    unite.refus = 1000
    await b.avancer(hours=24)
    assert (unite.commandes(), b.lire(ECHEC)) == (1 + 3, "on")
    assert "clim_execution_echec" in b.hass.data["persistent_notification"]


async def test_microcoupures_ne_rendent_pas_de_budget(banc):
    """Une unité qui refuse durablement ne reçoit rien de plus à chaque microcoupure.

    Moins de 30 s sans courant : aucun épisode ne s'ouvre.
    """
    b, unite = await _en_marche(banc)
    unite.refus, unite.mode = 1000, "off"
    unite._publier()
    await b.avancer(hours=1)
    assert (b.lire(ECHEC), int(b.lire(COMPTEUR)) > 2) == ("on", True)
    avant, de_plus = unite.commandes(), []
    for _ in range(3):
        await b.poser(COUPURE, "on")
        await b.avancer(seconds=10)
        assert (b.lire(EN_COURS), b.lire(EPISODE)) == ("on", "off")
        await b.poser(COUPURE, "off")
        await b.avancer(minutes=20)
        de_plus.append(unite.commandes() - avant)
    assert de_plus == [0, 0, 0]


async def test_unite_absente_a_la_cloture(banc):
    """Rien n'est commandé tant que l'unité est absente ; son retour suffit."""
    b, unite = await _en_marche(banc)
    await unite.couper()
    await _echec_en_panne(b)
    await b.poser(COUPURE, "off")
    await b.avancer(hours=1)
    assert (b.lire(EN_COURS), unite.commandes()) == ("off", 1)
    await unite.revenir()
    await b.avancer(minutes=3)
    assert (unite.mode, b.lire(ECHEC), unite.commandes()) == ("cool", "off", 2)


async def test_unite_deja_conforme(banc):
    """Une unité qui reprend seule son mode ne reçoit aucune commande."""
    b, unite = await _en_marche(banc)
    await unite.couper()
    await b.avancer(minutes=20)
    await b.poser(COUPURE, "off")
    await b.avancer(minutes=1)
    await unite.revenir("cool")
    await b.avancer(hours=6)
    assert (unite.mode, unite.commandes(), b.lire(ECHEC)) == ("cool", 1, "off")


# -- redémarrage de Home Assistant --------------------------------------------

async def _incoherence_avant_arret(banc):
    """L'unité n'obéit plus : incohérence active, première reprise en attente."""
    b, unite = await _en_marche(banc)
    unite.refus = 1000
    unite.mode = "off"
    unite._publier()
    await b.avancer(minutes=1, seconds=35)
    assert (b.lire(INCOHERENCE), b.lire(ECHEC)) == ("on", "on")
    return b, unite


@pytest.mark.parametrize("titulaire", ["automatique", "manuel"])
async def test_redemarrage_avec_incoherence_deja_active(banc, titulaire):
    """L'incohérence est restaurée à `on` : aucun front ne réveille le watchdog.

    La décision appliquée est celle du titulaire restauré (contrat 16, §16.4).
    """
    b, unite = await _incoherence_avant_arret(banc)
    if titulaire == "manuel":
        for entite, option in (("clim_consigne_manuelle", "cool"),
                               ("clim_titulaire_autorite", "manuel")):
            await b.appeler("input_select.select_option",
                            {"entity_id": f"input_select.{entite}", "option": option})
        await _besoin(b, "cool", "off")
    unite.refus, avant = 0, unite.commandes()
    await _redemarrer(b, unite)
    await b.avancer(seconds=40)
    assert (b.lire(STABLE), unite.commandes()) == ("off", avant), "rien avant la stabilité"
    await b.avancer(minutes=3)
    assert unite.mode == "cool"
    await b.avancer(hours=6)
    assert (unite.commandes(), b.lire(ECHEC), b.lire(INCOHERENCE)) == (avant + 1, "off", "off")


@pytest.mark.parametrize("attente", [timedelta(seconds=90), timedelta(hours=2)])
async def test_redemarrage_unite_encore_absente(banc, attente):
    b, unite = await _incoherence_avant_arret(banc)
    unite.refus, unite.vive, avant = 0, False, unite.commandes()
    await _redemarrer(b, unite)
    await b.avancer(attente)
    assert unite.commandes() == avant
    await unite.revenir()
    await b.avancer(minutes=5)
    assert (unite.mode, b.lire(ECHEC), unite.commandes()) == ("cool", "off", avant + 1)


async def test_redemarrage_unite_conforme(banc):
    b, unite = await _en_marche(banc)
    await _redemarrer(b, unite)
    await b.avancer(hours=6)
    assert (unite.mode, unite.commandes(), b.lire(ECHEC)) == ("cool", 1, "off")


@pytest.mark.parametrize("delai", [0, 10])
async def test_redemarrage_decision_revisee(banc, delai):
    """L'autorisation a disparu pendant l'arrêt : l'unité ne démarre pas pour rien.

    Avec 10 s de délai, la décision restaurée vaut encore `cool` à la stabilité ;
    la réconciliation d'admissibilité la révise juste après.
    """
    b, unite = await _incoherence_avant_arret(banc)
    unite.refus, avant = 0, unite.commandes()
    await _redemarrer(b, unite, **{AUTORISATION: "unavailable" if delai else "off"})
    await b.avancer(seconds=45 + delai)
    await b.poser(AUTORISATION, "off")
    await b.avancer(hours=6)
    assert (b.lire("sensor.clim_mode_commande"), unite.mode) == ("off", "off")
    assert (unite.commandes(), b.lire(INCOHERENCE)) == (avant, "off")


async def test_redemarrage_pendant_la_coupure(banc):
    b, unite = await _en_marche(banc)
    await unite.couper()
    await b.avancer(minutes=20)
    await _redemarrer(b, unite, **{COUPURE: "on"})
    await b.avancer(minutes=30)
    await b.poser(COUPURE, "off")
    await b.avancer(minutes=1)
    await unite.revenir()
    await b.avancer(minutes=8)
    assert (b.lire(EN_COURS), unite.mode, b.lire(ECHEC)) == ("off", "cool", "off")
    assert unite.commandes() == 2


async def _courant_revenu_pendant_l_arret(banc, refus=0, **etats):
    """Échec latché pendant la coupure ; au redémarrage, l'unité répond déjà."""
    b, unite = await _en_marche(banc)
    await unite.couper()
    await _echec_en_panne(b)
    unite.vive, unite.mode, unite.refus = True, "off", refus
    await _redemarrer(b, unite, **etats)
    return b, unite, unite.commandes()


@pytest.mark.parametrize("delai", [0, 10])
async def test_courant_revenu_pendant_l_arret_decision_revisee(banc, delai):
    """L'épisode se clôt dès la stabilité : l'unité ne démarre pas pour rien."""
    b, unite, avant = await _courant_revenu_pendant_l_arret(
        banc, **{AUTORISATION: "unavailable" if delai else "off"})
    await b.avancer(seconds=45 + delai)
    await b.poser(AUTORISATION, "off")
    await b.avancer(hours=1)
    assert (b.lire(EN_COURS), b.lire("sensor.clim_mode_commande")) == ("off", "off")
    assert (unite.mode, unite.commandes() - avant) == ("off", 0)


def _lent(b, secondes):
    """Effet simulé : l'appelant attend `secondes`, comme un script bloquant."""
    def effet(_appel):
        fin = b.hass.loop.create_future()
        async_call_later(b.hass, secondes, lambda _: b.hass.loop.call_soon_threadsafe(
            fin.set_result, None))
        return fin
    return effet


@pytest.mark.parametrize("consigne_ecs", [1, 20])
@pytest.mark.parametrize("refus", [1, 2])
async def test_courant_revenu_pendant_l_arret_reprises(banc, refus, consigne_ecs):
    """Watchdog et réarmement se croisent : aucune reprise n'est perdue.

    La clôture attend d'abord la consigne d'eau chaude, de durée variable.
    """
    b, unite, avant = await _courant_revenu_pendant_l_arret(banc, refus)
    b.simuler("script.ecs_appliquer_consigne_confirmee", _lent(b, consigne_ecs))
    await b.avancer(minutes=20)
    assert (unite.mode, b.lire(ECHEC), b.lire(COMPTEUR)) == ("cool", "off", "0")
    assert unite.commandes() - avant == 1 + refus


async def test_courant_revenu_pendant_l_arret_refus_durable(banc):
    """Une commande sur l'incohérence constatée au démarrage, trois au réarmement."""
    b, unite, avant = await _courant_revenu_pendant_l_arret(banc, refus=1000)
    await b.avancer(hours=24)
    assert (unite.commandes() - avant, b.lire(ECHEC)) == (4, "on")
    assert "clim_execution_echec" in b.hass.data["persistent_notification"]
