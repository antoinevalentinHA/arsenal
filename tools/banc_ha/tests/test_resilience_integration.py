"""Chaîne de résilience Netatmo, représentative du script canon : tentative, relance, reprise."""
from datetime import timedelta

NETATMO = "10120000000008"
GEL = "binary_sensor.gel_avere_netatmo"
AGE = "sensor.netatmo_age_donnees"
RETOUR = "binary_sensor.retour_ok_netatmo"
BAIL = "timer.netatmo_reload_backoff"
COMPTEUR = "input_number.netatmo_reload_tentatives"
RECHARGE = "homeassistant.reload_config_entry"

SAIN = {GEL: "off", RETOUR: "on", AGE: "3",
        "binary_sensor.indisponibilite_franche_netatmo": "off",
        "binary_sensor.panne_secteur_en_cours": "off",
        "binary_sensor.contexte_wan_indisponible": "off"}
# Le gel en dernier : l'automatisation part dès ce changement et relit l'âge.
GELE = {**{k: v for k, v in SAIN.items() if k != GEL}, RETOUR: "off", AGE: "90", GEL: "on"}


async def _monter(banc):
    b = await banc(automatisations=[NETATMO], scripts=["resilience_integration_recover"], etats=SAIN)
    b.simuler("script.notification_envoyer")
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    b.entree("netatmo", b.hass.states.get("group.netatmo_capteurs").attributes["entity_id"])
    return b


async def _etats(b, etats):
    for entite, etat in etats.items():
        b.etat(entite, etat)
    await b.stabiliser()


async def _geler(b):
    await _etats(b, GELE)


async def test_gel_traite_puis_relance_a_l_echeance_du_bail(banc):
    b = await _monter(banc)
    await _geler(b)
    assert b.compte(RECHARGE) == 1
    await b.avancer(minutes=4)
    assert (b.lire(BAIL), b.lire(COMPTEUR)) == ("active", "1.0")
    await b.avancer(minutes=22)
    assert b.compte(RECHARGE) == 2


async def test_plafond_puis_retour(banc):
    b = await _monter(banc)
    await _geler(b)
    await b.avancer(hours=12)
    assert b.compte(RECHARGE) == 5, "cinq tentatives, jamais plus (invariant 7)"
    await _etats(b, SAIN)
    await b.avancer(minutes=5)
    assert (b.lire(BAIL), b.lire(COMPTEUR)) == ("idle", "0.0")


async def test_redemarrage_pendant_un_bail(banc):
    """Le bail et le compteur survivent ; la relance a lieu à son échéance."""
    b = await _monter(banc)
    await _geler(b)
    await b.avancer(minutes=4)
    await b.redemarrer(arret=timedelta(minutes=2), etats=GELE)
    assert (b.lire(BAIL), b.lire(COMPTEUR)) == ("active", "1.0")
    b.simuler("script.notification_envoyer")
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    assert b.compte(RECHARGE) == 1, "un bail actif n'est pas préempté"
    await b.avancer(minutes=12)
    assert b.compte(RECHARGE) == 2
