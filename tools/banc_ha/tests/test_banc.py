"""Le banc se contrôle lui-même : un juge défectueux ne juge personne."""
import pathlib
from datetime import timedelta

import pytest
from homeassistant.const import EVENT_HOMEASSISTANT_START
from homeassistant.core import callback

from banc_ha import DEPOT, _SOMMEIL_REEL, _configuration, _origine

Z2M = "10120000000010"
NETATMO = "10120000000008"
PONT = "binary_sensor.zigbee2mqtt_bridge_connection_state"
CANON = "resilience_integration_recover"


async def test_redemarrage_ne_laisse_pas_agir_l_ancienne_instance(banc):
    b = await banc(automatisations=[Z2M], scripts=[], etats={PONT: "on"})
    b.simuler("script.notification_envoyer")
    await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.systeme_stable"})
    await b.poser(PONT, "off")
    await b.avancer(minutes=10)
    avant = b.compte("hassio.addon_restart")
    assert avant == 1
    ancienne = b.hass
    await b.redemarrer(arret=timedelta(minutes=2), etats={PONT: "off"})
    b.simuler("script.notification_envoyer")
    await b.avancer(hours=2)
    assert all(a.hass is not ancienne for a in b.appels[avant:] if a.service == "addon_restart")


def _objets(b, domaine):
    return {e.unique_id: e for e in b.hass.data[domaine].entities}


@pytest.mark.parametrize("domaine,cle,autre", [
    ("automation", NETATMO, Z2M), ("script", CANON, "notification_envoyer")])
async def test_rechargement_conserve_les_blocs_inchanges(banc, domaine, cle, autre):
    """Comme HA : seul un bloc dont le YAML a changé est arrêté puis recréé."""
    b = await banc(automatisations=[NETATMO, Z2M], scripts=[CANON, "notification_envoyer"])
    avant = _objets(b, domaine)
    await b.recharger(domaine)
    inchanges = _objets(b, domaine)
    assert all(inchanges[k] is v for k, v in avant.items())
    await b.recharger(domaine, modifies=[cle])
    apres = _objets(b, domaine)
    assert apres[cle] is not avant[cle]
    assert apres[autre] is avant[autre]


async def test_condition_for_vraie_sur_un_declencheur_for_identique(banc):
    """L'horloge ne doit pas être en retard sur les échéances qu'elle fait partir."""
    b = await banc(etats={"sensor.temoin": "0"})
    attente = {"minutes": 5}
    for i in range(3):
        b.config["automation"].append({
            "id": f"essai_{i}", "alias": f"Essai {i}",
            "triggers": [{"trigger": "state", "entity_id": "sensor.temoin", "to": "1", "for": attente}],
            "conditions": [{"condition": "state", "entity_id": "sensor.temoin", "state": "1", "for": attente}],
            "actions": [{"action": "logbook.log", "data": {"name": "essai", "message": f"{i}"}}]})
    await b.recharger("automation")
    await b.poser("sensor.temoin", "1")
    await b.avancer(minutes=5)
    await b.avancer(seconds=1)
    assert sorted(b.journal()) == ["0", "1", "2"]


async def test_stabiliser_attend_un_fil_encore_occupe(banc):
    """Même si `ThreadPoolExecutor` compte un fil libre de trop, ce qui lui arrive."""
    b, faits = await banc(), []
    await b.hass.async_add_executor_job(int)
    b.hass.loop._default_executor._idle_semaphore.release()
    b.hass.async_add_executor_job(lambda: faits.append(_SOMMEIL_REEL(0.05)))
    await b.stabiliser()
    assert faits == [None]


async def test_avancer_ne_s_arrete_jamais_avant_l_instant_vise(banc):
    """Une microseconde de retard suffit à faire manquer un déclencheur horaire."""
    b = await banc()
    for i in range(1, 40):
        # Échéances à dates irrégulières : chaque pas est arrondi à la microseconde.
        for k in range(1, 12):
            b.hass.loop.call_later(k * 1.2345678 + i / 7, lambda: None)
        fin = b.maintenant + timedelta(seconds=30)
        await b.avancer(seconds=30)
        assert b.maintenant >= fin


async def test_les_modeles_existent_quand_start_est_emis(banc):
    """Comme HA : `start` part après l'ajout de toutes les entités, pas pendant."""
    b = await banc()
    b.config["template"].append({"sensor": [
        {"name": f"Temoin demarrage {i}", "unique_id": f"temoin_demarrage_{i}", "state": "pret"}
        for i in range(50)]})
    vus, installer = [], b._installer

    async def _installer_puis_ecouter():
        await installer()
        b.hass.bus.async_listen_once(EVENT_HOMEASSISTANT_START, callback(
            lambda _: vus.append(len(b.hass.states.async_entity_ids("sensor")))))
    b._installer = _installer_puis_ecouter
    await b.redemarrer(arret=timedelta(minutes=1))
    assert vus == [50]


@pytest.mark.parametrize("inverse", [False, True])
def test_l_ordre_des_dossiers_ne_vient_pas_du_disque(inverse):
    """HA parcourt les sous-dossiers comme le disque les donne : le banc le fixe."""
    blocs = _configuration(str(DEPOT), inverse)["template"]
    racine = DEPOT / "12_template_sensors"
    chemins = [pathlib.Path(_origine(b)).relative_to(racine) for b in blocs]
    dossiers = list(dict.fromkeys(c.parts[0] for c in chemins if len(c.parts) > 1))
    assert len(dossiers) > 10
    assert dossiers == sorted(dossiers, reverse=inverse)


async def test_rien_n_est_copie_dans_le_dossier_commun(banc, hass, tmp_path):
    """Les processus d'essai partagent la configuration de HA : aucun ne doit y écrire."""
    hass.config.config_dir = str(tmp_path)
    await banc()
    assert list(tmp_path.iterdir()) == []
