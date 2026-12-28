"""C56 — une tentative inhibée (secteur, WAN) est reportée, jamais perdue.

Chaînes jouées sur le YAML réel : Netatmo (cloud_wan, axe fraîcheur) et
SwitchBot BLE (local_lan, axe disponibilité seul).
"""
from datetime import timedelta

import pytest

SECTEUR = "binary_sensor.panne_secteur_en_cours"
WAN = "binary_sensor.contexte_wan_indisponible"
RELOAD = "homeassistant.reload_config_entry"
CANON = "resilience_integration_recover"

CHAINES = {
    "netatmo": {
        "id": "10120000000008", "domaine": "netatmo", "groupe": "group.netatmo_capteurs",
        "axe": "binary_sensor.gel_avere_netatmo", "retour": "binary_sensor.retour_ok_netatmo",
        "age": "sensor.netatmo_age_donnees",
        "indispo": "binary_sensor.indisponibilite_franche_netatmo",
        "timer": "timer.netatmo_reload_backoff",
        "compteur": "input_number.netatmo_reload_tentatives",
    },
    "switchbot_ble": {
        "id": "10120000000011", "domaine": "switchbot", "groupe": "group.switchbot_ble_capteurs",
        "axe": "binary_sensor.indisponibilite_franche_switchbot_ble",
        "retour": "binary_sensor.retour_ok_switchbot_ble",
        "age": "sensor.switchbot_ble_age_donnees",
        "indispo": "binary_sensor.indisponibilite_franche_switchbot_ble",
        "timer": "timer.switchbot_ble_reload_backoff",
        "compteur": "input_number.switchbot_ble_reload_tentatives",
    },
}


def _sources(c, *, incident=False):
    etats = {SECTEUR: "off", WAN: "off", c["axe"]: "off", c["indispo"]: "off",
             c["retour"]: "off", c["age"]: "3"}
    if incident:
        etats[c["age"]] = "200"
        etats[c["axe"]] = "on"
    return etats


async def _monter(banc, nom):
    c = CHAINES[nom]
    b = await banc(automatisations=[c["id"]], scripts=[CANON],
                   etats=_sources(c))
    b.simuler("script.notification_envoyer")
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    b.entree(c["domaine"], b.hass.states.get(c["groupe"]).attributes["entity_id"])
    return b, c


async def _incident(b, c):
    b.etat(c["age"], "200")
    await b.poser(c["axe"], "on")


async def _guerir(b, c):
    """L'intégration revient : ce que publierait la couche observation."""
    b.etat(c["age"], "1")
    await b.poser(c["axe"], "off")


@pytest.mark.parametrize("chaine,garde", [
    ("netatmo", SECTEUR), ("netatmo", WAN), ("switchbot_ble", SECTEUR)])
async def test_premier_incident_sous_garde_repris_a_la_levee(banc, chaine, garde):
    """L'incident naît SOUS la garde : aucun épisode n'est encore ouvert."""
    b, c = await _monter(banc, chaine)
    await b.poser(garde, "on")
    await _incident(b, c)
    await b.avancer(hours=2)
    assert b.compte(RELOAD) == 0, "aucune action sous garde (invariants 8 et 11)"
    assert b.lire(c["compteur"]) == "0.0", "un report n'est pas une tentative (R-RECOV-6)"
    assert b.notifications() == [], "un KO attendu ne notifie rien"
    assert b.lire(c["timer"]) == "active", "le bail tient pendant l'inhibition"
    await b.poser(garde, "off")
    await b.avancer(minutes=11)
    assert b.compte(RELOAD) == 1
    assert b.lire(c["compteur"]) == "1.0"


async def test_expiration_du_backoff_sous_garde(banc):
    """Le cas décrit par la dette : épisode ouvert, backoff expiré sous la garde."""
    b, c = await _monter(banc, "netatmo")
    await _incident(b, c)
    await b.avancer(minutes=4)
    assert (b.compte(RELOAD), b.lire(c["compteur"])) == (1, "1.0")
    await b.poser(WAN, "on")
    await b.avancer(hours=3)
    assert (b.compte(RELOAD), b.lire(c["compteur"])) == (1, "1.0")
    await b.poser(WAN, "off")
    await b.avancer(minutes=11)
    assert b.compte(RELOAD) == 2


async def test_retour_spontane_pendant_l_inhibition(banc):
    """L'intégration revient seule : rien n'est tenté, rien n'est notifié."""
    b, c = await _monter(banc, "netatmo")
    await b.poser(SECTEUR, "on")
    await _incident(b, c)
    await b.avancer(minutes=5)
    await _guerir(b, c)
    await b.poser(c["retour"], "on")
    assert b.lire(c["timer"]) == "idle"
    await b.poser(SECTEUR, "off")
    await b.avancer(hours=2)
    assert (b.compte(RELOAD), b.notifications(), b.lire(c["compteur"])) == (0, [], "0.0")


async def test_gardes_successives_et_bail_non_prolonge(banc):
    b, c = await _monter(banc, "netatmo")
    await b.poser(SECTEUR, "on")
    await _incident(b, c)
    fin = b.hass.states.get(c["timer"]).attributes["finishes_at"]
    await b.avancer(minutes=4)
    await b.poser(c["indispo"], "on")  # second axe : nouvel appel, bail inchangé
    assert b.hass.states.get(c["timer"]).attributes["finishes_at"] == fin
    await b.poser(WAN, "on")
    await b.poser(SECTEUR, "off")  # le secteur revient avant Internet
    await b.avancer(minutes=30)
    assert b.compte(RELOAD) == 0
    await b.poser(WAN, "off")
    await b.avancer(minutes=11)
    assert b.compte(RELOAD) == 1


async def test_pas_de_report_sans_incident_ni_apres_blocage(banc):
    b, c = await _monter(banc, "netatmo")
    await b.poser(SECTEUR, "on")
    await b.appeler("input_boolean.turn_off", {"entity_id": "input_boolean.systeme_stable"})
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    assert b.lire(c["timer"]) == "idle", "reprise sans incident : rien à reporter"
    await b.appeler("input_number.set_value", {"entity_id": c["compteur"], "value": 5})
    await _incident(b, c)
    assert b.lire(c["timer"]) == "idle", "chaîne bloquée : jamais réarmée (R-RECOV-6)"


@pytest.mark.parametrize("domaine,modifies", [
    ("automation", []), ("automation", "*"), ("script", []), ("script", "*")])
async def test_report_survit_a_un_rechargement(banc, domaine, modifies):
    b, c = await _monter(banc, "netatmo")
    await b.poser(SECTEUR, "on")
    await _incident(b, c)
    await b.avancer(minutes=2)
    await b.recharger(domaine, modifies=modifies)
    if domaine == "script":
        b.simuler("script.notification_envoyer")
    await b.poser(SECTEUR, "off")
    await b.avancer(minutes=11)
    assert b.compte(RELOAD) == 1


async def test_coupure_longue_avec_arret_de_ha(banc):
    """Coupure longue : HA s'arrête puis redémarre, épisode secteur encore latché."""
    b, c = await _monter(banc, "netatmo")
    await b.poser(SECTEUR, "on")
    await _incident(b, c)
    await b.redemarrer(arret=timedelta(hours=3),
                       etats={**_sources(c, incident=True), SECTEUR: "on"})
    b.simuler("script.notification_envoyer")
    await b.appeler("input_boolean.turn_off", {"entity_id": "input_boolean.systeme_stable"})
    await b.avancer(seconds=45)
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    assert b.compte(RELOAD) == 0
    await b.avancer(minutes=5)
    await b.poser(SECTEUR, "off")
    await b.avancer(minutes=11)
    assert b.compte(RELOAD) == 1


@pytest.mark.parametrize("revient_seule", [False, True])
async def test_boucle_fermee_coupure_secteur(banc, revient_seule):
    """Capteurs réels du dépôt de bout en bout : seuls les équipements sont simulés."""
    c = CHAINES["netatmo"]
    coupure = "binary_sensor.coupure_secteur"
    b = await banc(automatisations=[c["id"]], scripts=[CANON], etats={coupure: "off"},
                   templates=["system/integrations/etat.yaml",
                              "system/integrations/age_des_donnees.yaml",
                              "system/panne_secteur_en_cours.yaml"])
    membres = b.hass.states.get(c["groupe"]).attributes["entity_id"]

    def equipements(valeur):
        for m in membres:
            b.hass.states.async_set(m, valeur, {}, force_update=True)

    b.entree(c["domaine"], membres)
    equipements("20")
    b.simuler("script.notification_envoyer")
    b.simuler(RELOAD, lambda _appel: equipements("21"))
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    await b.avancer(minutes=5)
    assert b.lire(c["indispo"]) == "off"

    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.panne_secteur_active"})
    await b.poser(coupure, "on")
    equipements("unavailable")
    await b.avancer(hours=2)
    assert (b.lire(SECTEUR), b.lire(c["indispo"]), b.compte(RELOAD)) == ("on", "on", 0)

    await b.poser(coupure, "off")
    await b.appeler("input_boolean.turn_off", {"entity_id": "input_boolean.panne_secteur_active"})
    if revient_seule:
        equipements("20")
    await b.avancer(minutes=20)
    assert b.compte(RELOAD) == (0 if revient_seule else 1)
    assert (b.lire(c["indispo"]), b.lire(c["compteur"]), b.lire(c["timer"])) == ("off", "0.0", "idle")
    assert b.lire("binary_sensor.recovery_en_cours_netatmo") == "off", "épisode refermé"


async def test_nominal_inchange(banc):
    """Sans garde : même tentative, même bail, même plafond qu'avant C56."""
    b, c = await _monter(banc, "netatmo")
    await _incident(b, c)
    await b.avancer(hours=6)
    assert b.compte(RELOAD) == 5
    assert b.lire(c["timer"]) == "idle"
    assert b.notifications().count("⛔ Netatmo — blocage sécurité") == 1
