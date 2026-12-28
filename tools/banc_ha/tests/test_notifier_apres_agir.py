"""Une notification impossible n'arrête pas la réparation.

La notification passe par le vrai script `notification_envoyer` ; seul le
service `notify` du téléphone varie : reçu, absent (téléphone remplacé), ou en
erreur.
"""
import asyncio
from contextlib import suppress
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError

TELEPHONE = "notify.mobile_app_essai"
DESTINATAIRE = "input_text.telephone_parent_1_notify"
STABLE = "input_boolean.systeme_stable"
PANNES = ["absent", "erreur"]
TOUS = ["recu", *PANNES]


async def _telephone(b, cas):
    def erreur(_appel):
        raise HomeAssistantError("envoi refusé")

    if cas != "absent":
        b.simuler(TELEPHONE, erreur if cas == "erreur" else None)
    await b.appeler("input_text.set_value", {"entity_id": DESTINATAIRE, "value": TELEPHONE})


def _titres(b):
    return [a.data["title"] for a in b.liste(TELEPHONE)]


# --- Campagne de remédiation Internet ---------------------------------------

WAN = "binary_sensor.acces_externe"
CAMPAGNE = "input_boolean.reboot_box_en_cours"
CADENCE = "timer.reboot_box"
COMPTEUR_BOX = "counter.reboot_box_tentatives"
SOURCES_WAN = {WAN: "on", "binary_sensor.panne_secteur_en_cours": "off",
               "switch.prise_box": "on"}


async def _campagne(banc, cas):
    b = await banc(
        automatisations=["10120000000022", "10120000000023", "10120000000024", "10120000000025"],
        scripts=["cycle_alimentation_box", "notification_envoyer"], etats=SOURCES_WAN)
    await _telephone(b, cas)
    for ordre, etat in (("off", "off"), ("on", "on")):  # la prise obéit et le publie
        b.simuler(f"switch.turn_{ordre}", lambda _appel, etat=etat: b.etat("switch.prise_box", etat))
    await b.poser(WAN, "off")
    return b


def _cycles(b):
    return b.compte("switch.turn_off", entity_id="switch.prise_box")


@pytest.mark.parametrize("cas", TOUS)
async def test_cadence_box_tenue(banc, cas):
    """Table canonique : immédiat, 2 min, 1 h, 2 h, 4 h, puis 24 h."""
    b = await _campagne(banc, cas)
    await b.avancer(minutes=4, seconds=50)
    assert _cycles(b) == 0
    await b.avancer(minutes=1)
    assert _cycles(b) == 1
    for rang, delai in enumerate(({"minutes": 3}, {"hours": 1, "minutes": 1},
                                  {"hours": 2, "minutes": 1}, {"hours": 4, "minutes": 1},
                                  {"hours": 24, "minutes": 1}, {"hours": 24, "minutes": 1}), 2):
        await b.avancer(**delai, pas_max=600)
        assert _cycles(b) == rang
        assert b.lire(CADENCE) == "active"
    assert b.compte("switch.turn_on", entity_id="switch.prise_box") == 7
    if cas == "recu":
        assert _titres(b) == [f"🌐 Remédiation réseau — cycle {n}" for n in range(1, 8)]
        assert "dans 01:00:00" in b.liste(TELEPHONE)[1].data["message"]


@pytest.mark.parametrize("cas", TOUS)
async def test_campagne_refermee_au_retour(banc, cas):
    """Au retour d'Internet, plus aucun cycle ; une nouvelle panne rouvre une campagne."""
    b = await _campagne(banc, cas)
    await b.avancer(minutes=9)
    assert _cycles(b) == 2
    await b.poser(WAN, "on")
    await b.avancer(hours=30, pas_max=600)
    assert (_cycles(b), b.lire(CADENCE), b.lire(CAMPAGNE)) == (2, "idle", "off")
    await b.poser(WAN, "off")
    await b.avancer(minutes=9)
    assert (_cycles(b), b.lire(COMPTEUR_BOX)) == (4, "2")


async def test_retour_pendant_la_notification(banc):
    """Internet revient pendant l'envoi : aucune minuterie ne survit à la campagne."""
    b = await _campagne(banc, "recu")

    def retour(_appel):
        b.etat(WAN, "on")

    b.simuler(TELEPHONE, retour)
    await b.avancer(minutes=6)
    assert (_cycles(b), b.lire(CAMPAGNE), b.lire(CADENCE)) == (1, "off", "idle")


@pytest.mark.parametrize("cas", TOUS)
async def test_cadence_reprise_apres_redemarrage(banc, cas):
    """La minuterie armée est restaurée : le cycle suivant a lieu."""
    b = await _campagne(banc, cas)
    await b.avancer(minutes=9)
    assert _cycles(b) == 2
    await b.redemarrer(arret=timedelta(minutes=2), etats={**SOURCES_WAN, WAN: "off"})
    await b.avancer(hours=1, minutes=5)
    assert _cycles(b) == 3


# --- Script canon de relance des intégrations -------------------------------

GEL = "binary_sensor.gel_avere_netatmo"
RETOUR = "binary_sensor.retour_ok_netatmo"
AGE = "sensor.netatmo_age_donnees"
RELANCES = "input_number.netatmo_reload_tentatives"
BACKOFF = "timer.netatmo_reload_backoff"
RELOAD = "homeassistant.reload_config_entry"


async def _chaine(banc, cas):
    b = await banc(
        automatisations=["10120000000008"],
        scripts=["resilience_integration_recover", "notification_envoyer"],
        etats={GEL: "off", RETOUR: "off", AGE: "3",
               "binary_sensor.indisponibilite_franche_netatmo": "off",
               "binary_sensor.panne_secteur_en_cours": "off",
               "binary_sensor.contexte_wan_indisponible": "off"})
    await _telephone(b, cas)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    b.entree("netatmo", b.hass.states.get("group.netatmo_capteurs").attributes["entity_id"])
    return b


async def _gel(b, **duree):
    b.etat(AGE, "200")
    await b.poser(RETOUR, "off")
    await b.poser(GEL, "on")
    await b.avancer(**duree)


async def _guerison(b):
    b.etat(AGE, "2")
    await b.poser(GEL, "off")
    await b.poser(RETOUR, "on")
    await b.avancer(minutes=1)


@pytest.mark.parametrize("cas", TOUS)
async def test_chaine_rearmee_apres_blocage(banc, cas):
    """R-RECOV-2 : le retour constaté rend un budget neuf, incident après incident."""
    b = await _chaine(banc, cas)
    for episode in (1, 2):
        await _gel(b, hours=6)
        assert (b.compte(RELOAD), float(b.lire(RELANCES))) == (5 * episode, 5)
        await _guerison(b)
        assert (float(b.lire(RELANCES)), b.lire(BACKOFF)) == (0, "idle")
    if cas == "recu":
        message = b.liste(TELEPHONE)[-1].data
        assert message["title"] == "✅ Netatmo — chaîne débloquée"
        assert "(5 tentatives)" in message["message"]


@pytest.mark.parametrize("cas", TOUS)
async def test_episode_clos_avant_blocage(banc, cas):
    """Rétablissement spontané en cours de backoff : épisode soldé."""
    b = await _chaine(banc, cas)
    await _gel(b, minutes=10)  # 1re relance constatée en échec, backoff armé
    assert (float(b.lire(RELANCES)), b.lire(BACKOFF)) == (1, "active")
    await _guerison(b)
    assert (float(b.lire(RELANCES)), b.lire(BACKOFF)) == (0, "idle")
    if cas == "recu":
        message = b.liste(TELEPHONE)[-1].data
        assert message["title"] == "✅ Netatmo — épisode clos"
        assert "après 1 tentative(s)" in message["message"]


# --- Gardien ECS post-prélèvement -------------------------------------------

CORRELATION = "input_text.boiler_req_dhw_set_setpoint"


@pytest.mark.parametrize("cas", TOUS)
async def test_correlation_ecs_liberee(banc, cas):
    """Helper resté plein : le gardien le libère même si l'alerte ne part pas."""
    b = await banc(
        automatisations=["10250000000005"],
        scripts=["ecs_appliquer_consigne_bridge", "notification_envoyer"],
        etats={"binary_sensor.boiler_commandable_dhw_setpoint": "on",
               "sensor.boiler_dhw_setpoint": "50",
               "sensor.boiler_ack_dhw_set_setpoint_status": "timeout",
               "sensor.boiler_ack_dhw_set_setpoint_request_id": "ancien"})
    await _telephone(b, cas)
    await b.appeler("input_text.set_value", {"entity_id": CORRELATION, "value": "residu"})
    b.hass.bus.async_fire("timer.finished", {"entity_id": "timer.ecs_gardien_post_prelevement"})
    await b.avancer(minutes=1)
    assert b.lire(CORRELATION) == ""
    assert b.compte("mqtt.publish") == 0
    if cas == "recu":
        assert _titres(b) == ["🚨 ECS – Consigne non appliquée"]


# --- Session d'arrosage -----------------------------------------------------

STATION = "switch.rain_bird_bat_bt_2_e9a3_station_1"
PONT = "binary_sensor.rain_bird_pont_donnees_disponibles"
VERDICT = "input_text.arrosage_session_verdict"
SOURCES_ARROSAGE = {
    STATION: "off", PONT: "on", "sensor.rain_bird_bat_bt_2_e9a3_active_station": "Idle",
    "sensor.arrosage_modulation_duree_applicable": "10",
    "binary_sensor.arrosage_rain_bird_preconditions_runtime": "on"}
NON_CONFIRME = "💧 Arrosage – Station 1 démarrage non confirmé"


def _tolerer_envoi_manque(b):
    """Une alerte détachée qui échoue laisse une erreur au journal : attendue ici."""
    boucle, suite = b.hass.loop, b.hass.loop.get_exception_handler()
    boucle.set_exception_handler(
        lambda b_, c: None if isinstance(c.get("exception"), HomeAssistantError) else suite(b_, c))


async def _arroser(banc, cas, demarrage):
    """Lance la station 1 avec le vrai arrêt supervisé ; `demarrage` : effet de la commande."""
    b = await banc(
        automatisations=["10270000000006"],
        scripts=["arrosage_rain_bird_station_1_courte_supervisee",
                 "arrosage_rain_bird_stop_supervise", "notification_envoyer"],
        etats=SOURCES_ARROSAGE)
    await _telephone(b, cas)
    if cas != "recu":
        _tolerer_envoi_manque(b)
    b.simuler("number.set_value")
    b.simuler("button.press")
    b.simuler("switch.turn_on", lambda _appel: b.etat(*demarrage))
    await b.appeler("input_number.set_value", {
        "entity_id": "input_number.arrosage_rainbird_station_1_duree_minutes", "value": 10})

    async def lancer():
        with suppress(HomeAssistantError):
            await b.hass.services.async_call(
                "script", "arrosage_rain_bird_station_1_courte_supervisee", blocking=True)

    b.hass.async_create_task(lancer())
    return b


@pytest.mark.parametrize("cas", TOUS)
@pytest.mark.parametrize("demarrage, essais, alertes", [
    ((STATION, "off"), 1, []),
    ((PONT, "off"), 0, ["💧 Arrosage – Stop Rain Bird impossible"]),
    ((STATION, "unavailable"), 3, ["💧 Arrosage – Stop Rain Bird non confirmé"]),
], ids=["arret_confirme", "pont_perdu", "arret_non_confirme"])
async def test_verdict_arrosage_pose(banc, cas, demarrage, essais, alertes):
    """Démarrage non prouvé : verdict posé, et jamais réécrit en clôture nominale."""
    b = await _arroser(banc, cas, demarrage)
    await b.avancer(minutes=1)
    assert b.compte("switch.turn_on", entity_id=STATION) == 1
    assert b.compte("button.press") == essais
    assert b.lire(VERDICT) == "demarrage_non_confirme"
    if cas == "recu":
        assert _titres(b) == [*alertes, NON_CONFIRME]
    await b.avancer(minutes=20)
    assert b.lire(VERDICT) == "demarrage_non_confirme"


@pytest.mark.parametrize("cas", TOUS)
async def test_fin_de_session_non_prouvee(banc, cas):
    """À l'échéance, un arrêt non prouvé est marqué incertain, puis retenté et soldé."""
    b = await _arroser(banc, cas, (STATION, "on"))
    await b.avancer(minutes=5)
    assert b.lire(VERDICT) == "ouverte"
    b.etat(STATION, "unavailable")
    await b.avancer(minutes=6)
    assert b.lire(VERDICT) == "stop_incertain"
    b.simuler("button.press", lambda _appel: b.etat(STATION, "off"))
    await b.avancer(minutes=6)
    assert (b.lire(STATION), b.lire(VERDICT)) == ("off", "close_watchdog")


@pytest.mark.parametrize("interruption", ["redemarrage", "erreur"])
async def test_eau_coupee_apres_un_arret_interrompu(banc, interruption):
    """Le verdict final vient après l'arrêt : interrompu, celui-ci est refait à l'échéance."""
    def en_erreur(_appel):
        b.etat(STATION, "on")  # la vanne s'ouvre en retard
        raise HomeAssistantError("pont en erreur")

    b = await _arroser(banc, "recu", (STATION, "unavailable"))
    b.simuler("button.press", en_erreur if interruption == "erreur" else None)
    await b.avancer(seconds=20)
    if interruption == "redemarrage":
        await b.redemarrer(arret=timedelta(minutes=1), etats={**SOURCES_ARROSAGE, STATION: "on"})
        b.simuler(TELEPHONE)
    assert (b.lire(STATION), b.lire(VERDICT)) == ("on", "ouverte")
    b.simuler("button.press", lambda _appel: b.etat(STATION, "off"))
    await b.avancer(minutes=20)
    assert (b.lire(STATION), b.lire(VERDICT)) == ("off", "close_nominale")


# --- Annonce détachée : box redémarrée à la main, vaisselle -------------------

async def _lancer(b, script):
    """Sans attendre la fin : l'appel d'un script absent ou bloqué ne retient pas l'essai."""
    async def appel():
        with suppress(HomeAssistantError):
            await b.hass.services.async_call("script", script, blocking=True)

    b.hass.async_create_task(appel())


@pytest.mark.parametrize("cas", ["envoi_1s", "envoi_bloque", *PANNES])
async def test_box_redemarree_a_la_main(banc, cas):
    """Le message part avant la coupure ; absent, en erreur ou bloqué, il ne l'empêche pas."""
    b = await banc(automatisations=[], etats={"switch.prise_box": "on"},
                   scripts=["redemarrer_box", "cycle_alimentation_box", "notification_envoyer"])
    faits = []

    async def envoi(_appel):
        await asyncio.sleep(1 if cas == "envoi_1s" else 600)
        faits.append("envoye")

    await _telephone(b, cas)
    if cas in PANNES:
        _tolerer_envoi_manque(b)
    else:
        b.simuler(TELEPHONE, envoi)
    b.simuler("switch.turn_off", lambda _appel: faits.append("coupee"))
    b.simuler("switch.turn_on", lambda _appel: faits.append("remise"))
    await _lancer(b, "redemarrer_box")
    for _ in range(30):
        await b.avancer(seconds=1)
    assert faits == [*(["envoye"] if cas == "envoi_1s" else []), "coupee", "remise"]


@pytest.mark.parametrize("cas", TOUS)
async def test_bouclage_apres_vaisselle(banc, cas):
    """L'annonce du départ ne conditionne pas le bouclage."""
    b = await banc(automatisations=[], etats={},
                   scripts=["lancer_vaisselle_et_bouclage", "notification_envoyer"])
    await _telephone(b, cas)
    if cas in PANNES:
        _tolerer_envoi_manque(b)
    b.simuler("script.ecs_vaisselle_lancer_via_bouton")
    b.simuler("script.bouclage_ecs_5_minutes")
    await _lancer(b, "lancer_vaisselle_et_bouclage")
    await b.avancer(hours=1)
    assert b.compte("script.ecs_vaisselle_lancer_via_bouton") == 1
    assert b.compte("script.bouclage_ecs_5_minutes") == 1
    if cas == "recu":
        assert len(_titres(b)) == 2
