"""Timers arrivés à échéance pendant un arrêt de Home Assistant.

Un timer restauré dont l'échéance est passée publie `timer.finished` avant que
les automatisations n'écoutent : l'événement est perdu. Le drapeau associé doit
être levé à la stabilisation du système, et jamais avant l'échéance.
"""
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError

STABLE = "input_boolean.systeme_stable"
STABILISATION = "10120000000018"
NOTIFIER = "script.notification_envoyer_avance"

PANNEAU = "alarm_control_panel.alarme_maison"
PRESENCE = "binary_sensor.presence_famille_securite_confirmee_alarme"
ABSENCE = "binary_sensor.presence_famille_securite_absence_confirmee_alarme"
BLOCAGE = "input_boolean.blocage_armement_auto"
MINUTEUR = "timer.blocage_armement_auto"
INCOHERENT = "binary_sensor.blocage_armement_incoherent"

FUITE = "binary_sensor.zigbee_pluie_water_leak"
PLUVIO = "sensor.pluviometre_precipitation"
IMPULSION = "input_boolean.pluie_zigbee_virtuel"
EPISODE = "input_boolean.pluie_en_cours"

SIGNATURE = "binary_sensor.signature_thermique_poele"
MEMOIRE = "input_boolean.poele_recent"


async def _stable(b):
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})


# --------------------------------------------------------------- Alarme
def _maison(occupee, panneau="disarmed"):
    return {PANNEAU: panneau, PRESENCE: "on" if occupee else "off",
            ABSENCE: "off" if occupee else "on", "timer.delai_entree": "idle",
            "binary_sensor.delai_desarmement_en_cours": "off"}


def _executants(b, notifier=None):
    b.simuler("script.alarme_armer", lambda _a: b.etat(PANNEAU, "armed_away"))
    b.simuler("script.alarme_desarmer", lambda _a: b.etat(PANNEAU, "disarmed"))
    b.simuler(NOTIFIER, notifier)


async def _retour_maison(banc, notifier=None):
    """Alarme armée, la famille rentre : désarmement, puis blocage de 3 min."""
    b = await banc(
        automatisations=[STABILISATION, "10020000000027", "10020000000028",
                         "10020000000029", "10020000000034"],
        scripts=["alarme_decision_centrale"],
        templates=["alarme/blocage_armement_incoherent.yaml"],
        etats=_maison(False, "armed_away"))
    _executants(b, notifier)
    await b.appeler("input_select.select_option",
                    {"entity_id": "input_select.mode_alarme", "option": "Automatique"})
    await _stable(b)
    await b.poser(ABSENCE, "off")
    await b.poser(PRESENCE, "on")
    await b.avancer(seconds=20)
    assert (b.lire(PANNEAU), b.lire(BLOCAGE), b.lire(MINUTEUR)) == ("disarmed", "on", "active")
    return b


async def _arret(b, occupee, notifier=None, **duree):
    await b.redemarrer(arret=timedelta(**duree), etats=_maison(occupee))
    _executants(b, notifier)


async def _depart(b):
    await b.poser(PRESENCE, "off")
    await b.poser(ABSENCE, "on")
    await b.avancer(minutes=1)


async def _retour(b):
    await b.poser(ABSENCE, "off")
    await b.poser(PRESENCE, "on")


async def test_alarme_blocage_leve_apres_un_arret_long(banc):
    """Le blocage orphelin est levé : le départ suivant arme l'alarme."""
    b = await _retour_maison(banc)
    await _arret(b, True, minutes=5)
    assert (b.lire(BLOCAGE), b.lire(MINUTEUR), b.lire(INCOHERENT)) == ("on", "idle", "on")
    await b.avancer(minutes=2)
    assert (b.lire(BLOCAGE), b.lire(INCOHERENT)) == ("off", "off")
    assert b.compte(NOTIFIER) == 1, "anomalie notifiée une seule fois (61 § Observabilité)"
    await _depart(b)
    assert b.lire(PANNEAU) == "armed_away"


async def test_alarme_aucun_armement_en_presence(banc):
    b = await _retour_maison(banc)
    await _arret(b, True, minutes=5)
    await b.avancer(hours=12)
    assert b.lire(BLOCAGE) == "off"
    assert b.compte("script.alarme_armer") == 0
    assert b.lire("input_text.alarme_decision") == "PRESENCE"


async def test_alarme_aucun_armement_avant_stabilisation(banc):
    """Maison vide au redémarrage : l'armement attend `systeme_stable`."""
    b = await _retour_maison(banc)
    await _arret(b, False, minutes=5)
    await b.avancer(seconds=40)
    assert (b.lire(STABLE), b.lire(BLOCAGE)) == ("off", "on")
    assert b.compte("script.alarme_armer") == 0
    await b.avancer(seconds=10)
    assert (b.lire(STABLE), b.lire(BLOCAGE), b.lire(PANNEAU)) == ("on", "off", "armed_away")
    assert b.compte("script.alarme_armer") == 1


async def test_alarme_cycle_normal_inchange(banc):
    """Sans redémarrage : levée à 3 min par le timer, watchdog muet."""
    b = await _retour_maison(banc)
    await _depart(b)
    assert b.lire(BLOCAGE) == "on" and b.compte("script.alarme_armer") == 0
    await b.avancer(minutes=2)
    assert (b.lire(BLOCAGE), b.lire(PANNEAU)) == ("off", "armed_away")
    assert b.compte("script.alarme_armer") == 1
    assert b.compte(NOTIFIER) == 0


async def test_alarme_arret_court_le_timer_garde_la_main(banc):
    """Timer encore actif à la stabilisation : rien n'est levé par avance."""
    b = await _retour_maison(banc)
    await _arret(b, False, seconds=30)
    await b.avancer(seconds=60)
    assert (b.lire(STABLE), b.lire(BLOCAGE), b.lire(MINUTEUR)) == ("on", "on", "active")
    await b.avancer(minutes=2)
    assert (b.lire(BLOCAGE), b.lire(PANNEAU)) == ("off", "armed_away")
    assert b.compte(NOTIFIER) == 0


async def test_alarme_panneau_absent_au_demarrage(banc):
    """Panneau indisponible : le blocage est levé sans commande d'armement."""
    b = await _retour_maison(banc)
    await b.redemarrer(arret=timedelta(minutes=5), etats=_maison(True, "unavailable"))
    _executants(b)
    await b.avancer(minutes=2)
    assert b.lire(BLOCAGE) == "off" and b.compte("script.alarme_armer") == 0
    await b.poser(PANNEAU, "disarmed")
    await _depart(b)
    assert b.lire(PANNEAU) == "armed_away"


async def test_alarme_notification_en_echec(banc):
    def echec(_appel):
        raise HomeAssistantError("téléphone")

    b = await _retour_maison(banc)
    await _arret(b, True, echec, minutes=5)
    await b.avancer(minutes=2)
    assert b.lire(BLOCAGE) == "off"


async def test_alarme_deux_incidents_de_suite(banc):
    b = await _retour_maison(banc)
    for tour in (1, 2):
        await _arret(b, True, minutes=5)
        await b.avancer(minutes=2)
        assert b.lire(BLOCAGE) == "off", tour
        await _depart(b)
        assert b.lire(PANNEAU) == "armed_away", tour
        await _retour(b)
        await b.avancer(seconds=20)
        assert b.lire(BLOCAGE) == "on", tour


async def test_alarme_correction_en_marche_inchangee(banc):
    """Watchdog hors redémarrage : les deux anomalies sont toujours corrigées."""
    b = await _retour_maison(banc)
    await b.avancer(minutes=4)
    await b.appeler("input_boolean.turn_on", {"entity_id": BLOCAGE})
    await b.avancer(seconds=2)
    assert (b.lire(BLOCAGE), b.compte(NOTIFIER)) == ("off", 1)
    await b.appeler("timer.start", {"entity_id": MINUTEUR})
    await b.avancer(seconds=2)
    assert (b.lire(MINUTEUR), b.compte(NOTIFIER)) == ("idle", 2)


# ---------------------------------------------------------------- Pluie
async def _averse(banc):
    b = await banc(
        automatisations=[STABILISATION, "10160000000002", "10160000000003",
                         "10160000000005", "10160000000006"], scripts=[],
        templates=["meteo/pluie/evidence_active.yaml"], etats={FUITE: "off", PLUVIO: 0})
    await _stable(b)
    await _goutte(b)
    assert (b.lire(IMPULSION), b.lire(EPISODE)) == ("on", "on")
    return b


async def _goutte(b):
    await b.poser(FUITE, "on")
    await b.avancer(seconds=5)


async def _fin_averse(b):
    await b.poser(FUITE, "off")
    await b.avancer(minutes=12)


@pytest.mark.parametrize("retour", ["off", "unavailable"])
async def test_pluie_impulsion_levee_apres_un_arret_long(banc, retour):
    """L'épisode se referme et l'averse suivante est de nouveau détectée."""
    b = await _averse(banc)
    await b.redemarrer(arret=timedelta(minutes=5), etats={FUITE: retour, PLUVIO: 0})
    await b.avancer(minutes=10)
    assert (b.lire(IMPULSION), b.lire(EPISODE)) == ("off", "off")
    await b.poser(FUITE, "off")
    await _goutte(b)
    assert (b.lire(IMPULSION), b.lire(EPISODE)) == ("on", "on")


async def test_pluie_arret_court_le_timer_garde_la_main(banc):
    b = await _averse(banc)
    await b.redemarrer(arret=timedelta(seconds=30), etats={FUITE: "off", PLUVIO: 0})
    await b.avancer(seconds=60)
    assert (b.lire(STABLE), b.lire(IMPULSION)) == ("on", "on")
    await b.avancer(minutes=1)
    assert b.lire(IMPULSION) == "off"


async def test_pluie_persistante_maintenue_au_redemarrage(banc):
    """Il pleut encore, Netatmo le mesure : l'épisode n'est pas refermé."""
    b = await _averse(banc)
    await b.redemarrer(arret=timedelta(minutes=5), etats={FUITE: "on", PLUVIO: 1.2})
    await b.avancer(minutes=30)
    assert (b.lire(IMPULSION), b.lire(EPISODE)) == ("off", "on")


async def test_pluie_cycle_normal_inchange(banc):
    b = await _averse(banc)
    await b.avancer(seconds=90)
    assert b.lire(IMPULSION) == "on"
    await _fin_averse(b)
    assert (b.lire(IMPULSION), b.lire(EPISODE)) == ("off", "off")


# ---------------------------------------------------------------- Poêle
async def _feu(banc):
    b = await banc(automatisations=[STABILISATION, "10100000000001", "10100000000002"],
                   scripts=[], etats={SIGNATURE: "off"})
    await _stable(b)
    await b.poser(SIGNATURE, "on")
    await b.poser(SIGNATURE, "off")
    assert (b.lire(MEMOIRE), b.lire("timer.poele_24h")) == ("on", "active")
    return b


async def test_poele_memoire_levee_apres_un_arret_long(banc):
    b = await _feu(banc)
    await b.avancer(hours=23)
    await b.redemarrer(arret=timedelta(hours=2), etats={SIGNATURE: "off"})
    await b.avancer(seconds=40)
    assert b.lire(MEMOIRE) == "on", "rien avant la stabilisation"
    await b.avancer(minutes=1)
    assert b.lire(MEMOIRE) == "off"


async def test_poele_memoire_conservee_dans_les_24_heures(banc):
    b = await _feu(banc)
    await b.redemarrer(arret=timedelta(hours=2), etats={SIGNATURE: "off"})
    await b.avancer(hours=21)
    assert b.lire(MEMOIRE) == "on"
    await b.avancer(hours=2)
    assert b.lire(MEMOIRE) == "off"


async def test_poele_nouveau_feu_au_demarrage(banc):
    """Un feu détecté avant la stabilisation relance la mémoire, qui est gardée."""
    b = await _feu(banc)
    await b.avancer(hours=23)
    await b.redemarrer(arret=timedelta(hours=2), etats={SIGNATURE: "off"})
    await b.avancer(seconds=20)
    await b.poser(SIGNATURE, "on")
    await b.avancer(hours=2)
    assert (b.lire(STABLE), b.lire(MEMOIRE)) == ("on", "on")


async def test_poele_deja_allume_au_demarrage(banc):
    """Le poêle chauffe déjà : la mémoire est gardée, puis s'éteint 24 h après."""
    b = await _feu(banc)
    await b.avancer(hours=23)
    await b.redemarrer(arret=timedelta(hours=2), etats={SIGNATURE: "on"})
    await b.avancer(minutes=3)
    assert (b.lire(MEMOIRE), b.lire("timer.poele_24h")) == ("on", "active")
    await b.avancer(hours=2)
    await b.poser(SIGNATURE, "off")
    await b.avancer(hours=21)
    assert b.lire(MEMOIRE) == "on"
    await b.avancer(hours=2)
    assert b.lire(MEMOIRE) == "off", "la mémoire ne doit pas rester levée sans échéance"


async def test_poele_allume_pendant_l_arret(banc):
    """Aucune mémoire avant l'arrêt : le feu vu au démarrage en ouvre une."""
    b = await _feu(banc)
    await b.avancer(hours=25)
    assert b.lire(MEMOIRE) == "off"
    await b.redemarrer(arret=timedelta(hours=2), etats={SIGNATURE: "on"})
    await b.avancer(minutes=3)
    assert (b.lire(MEMOIRE), b.lire("timer.poele_24h")) == ("on", "active")


async def test_poele_allume_et_timer_encore_actif(banc):
    """Le redémarrage ne prolonge pas une mémoire dont le timer court encore."""
    b = await _feu(banc)
    await b.redemarrer(arret=timedelta(hours=2), etats={SIGNATURE: "on"})
    await b.avancer(hours=21)
    assert b.lire(MEMOIRE) == "on"
    await b.avancer(hours=2)
    assert b.lire(MEMOIRE) == "off"


async def test_poele_signature_restauree_par_le_vrai_capteur(banc):
    """Capteur réel : `on` est restauré, puis retombe 5 min plus tard sans nouveau front."""
    chaud = {"sensor.sejour_delta_30min": 0.5, "sensor.sejour_delta_60min": 0.6}
    inconnu = dict.fromkeys(chaud, "unknown")
    b = await banc(automatisations=[STABILISATION, "10100000000001", "10100000000002"],
                   scripts=[], templates=["poele/detection.yaml"], etats=inconnu)
    await _stable(b)
    for capteur, valeur in chaud.items():
        await b.poser(capteur, valeur)
    assert (b.lire(SIGNATURE), b.lire(MEMOIRE)) == ("on", "on")
    await b.avancer(hours=1)
    await b.redemarrer(arret=timedelta(hours=24), etats=inconnu)
    await b.avancer(minutes=2)
    assert (b.lire(SIGNATURE), b.lire(MEMOIRE)) == ("on", "on")
    await b.avancer(minutes=5)
    assert b.lire(SIGNATURE) == "off"
    await b.avancer(hours=24)
    assert b.lire(MEMOIRE) == "off"


async def test_poele_cycle_normal_inchange(banc):
    b = await _feu(banc)
    await b.avancer(hours=23, minutes=58)
    assert b.lire(MEMOIRE) == "on"
    await b.avancer(minutes=3)
    assert b.lire(MEMOIRE) == "off"
