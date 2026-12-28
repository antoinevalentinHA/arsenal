"""Deux synthèses de santé ne deviennent pas muettes quand une entrée manque.

NAS Imprimerie : fichier source absent, broker perdu ou aucune mesure reçue.
Chaudière : chaîne de lecture déclarée hors service par un service vivant.
Capteurs et automatisation réels ; seuls les messages MQTT sont simulés.
"""
from datetime import timedelta

import pytest

MESURES = "sensor.nas_imprimerie_raw"
HEARTBEAT = "sensor.nas_imprimerie_republisher_heartbeat_raw"
SYNTHESE = "sensor.nas_imprimerie_sante_synthese"
ALERTE = "binary_sensor.nas_imprimerie_alerte_active"
ENVOI = "script.notification_envoyer_avance"
HORS_LIGNE = "🖥️ NAS Imprimerie – Hors ligne"
RETABLI = "🖥️ NAS Imprimerie – Rétabli"

TELEMETRIE = "sensor.boiler_telemetry_status"
SANTE_CHAUDIERE = "sensor.boiler_bridge_sante"


def _horloge(b):
    return int(b.maintenant.timestamp())


async def _mesures(b):
    await b.poser(MESURES, _horloge(b), {
        "vpn_status": "CONNECTED", "ups_status": "ONLINE",
        "vol_free_pct": 50, "vol_free_gb": 900, "uptime_sec": 100000})


async def _heartbeat(b, mtime):
    await b.poser(HEARTBEAT, _horloge(b), {"source_file_mtime": mtime})


async def _minutes(b, nombre, *, fichier="recent", heartbeat_dabord=False):
    """Un cycle du republisher par minute. `fichier` : recent, absent, ou mtime figé."""
    for _ in range(nombre):
        mtime = {"recent": _horloge(b) - 10, "absent": None}.get(fichier, fichier)
        if fichier == "recent" and not heartbeat_dabord:
            await _mesures(b)
        await _heartbeat(b, mtime)
        if fichier == "recent" and heartbeat_dabord:
            await _mesures(b)
        await b.avancer(minutes=1)


async def _nas(banc):
    b = await banc(automatisations=["10180000000006"], scripts=[],
                   templates=["imprimerie/nas"], etats={})
    b.simuler(ENVOI)
    await _minutes(b, 5)
    assert (b.lire(SYNTHESE), b.lire(ALERTE)) == ("ok", "off")
    return b


def _titres(b):
    return [appel.data["titre"] for appel in b.liste(ENVOI)]


def _attribut(b, nom):
    return b.hass.states.get(SYNTHESE).attributes.get(nom)


async def test_nas_fichier_fige_inchange(banc):
    """Cas déjà couvert : le fichier existe mais n'est plus mis à jour."""
    b = await _nas(banc)
    fige = _horloge(b) - 10
    await _minutes(b, 6, fichier=fige)
    assert (b.lire(SYNTHESE), b.lire(ALERTE)) == ("offline", "on"), "délai inchangé"
    await _minutes(b, 14, fichier=fige)
    assert (b.lire(SYNTHESE), b.lire(ALERTE)) == ("offline", "on")
    await _minutes(b, 3)
    assert (b.lire(SYNTHESE), _titres(b)) == ("ok", [HORS_LIGNE, RETABLI])


async def test_nas_fichier_absent(banc):
    """D'abord inconnu, puis hors ligne : une seule notification, même après 24 h."""
    b = await _nas(banc)
    await _minutes(b, 1, fichier="absent")
    assert (b.lire(SYNTHESE), _attribut(b, "raison")) == ("unknown", "donnees_incompletes")
    assert _attribut(b, "axe_vpn") == "ok", "les autres axes restent lisibles"
    await _minutes(b, 10, fichier="absent")
    assert (b.lire(SYNTHESE), _attribut(b, "raison")) == ("offline", "chaine_rompue")
    assert _attribut(b, "axe_connectivite") == "critical"
    await b.avancer(hours=24)
    assert (b.lire(ALERTE), _titres(b)) == ("on", [HORS_LIGNE])


async def test_nas_alerte_tenue_si_le_fichier_disparait(banc):
    """Une alerte en cours ne retombe pas parce qu'une entrée de plus manque."""
    b = await _nas(banc)
    await _minutes(b, 20, fichier=_horloge(b) - 10)
    await _minutes(b, 5, fichier="absent")
    assert (b.lire(ALERTE), _titres(b)) == ("on", [HORS_LIGNE])


async def test_nas_absence_breve_sans_alerte(banc):
    """Un ou deux cycles sans fichier ne notifient rien."""
    b = await _nas(banc)
    for _ in range(3):
        await _minutes(b, 2, fichier="absent")
        await _minutes(b, 5)
        assert b.lire(SYNTHESE) == "ok"
    assert _titres(b) == []


@pytest.mark.parametrize("heartbeat_dabord", [True, False])
async def test_nas_retour_du_fichier(banc, heartbeat_dabord):
    """L'état redevient normal dans les deux ordres d'arrivée.

    Mesures d'abord : la synthèse passe par `unknown`, donc aucun message de
    rétablissement (notification.md §5).
    """
    b = await _nas(banc)
    await _minutes(b, 15, fichier="absent")
    await _minutes(b, 3, heartbeat_dabord=heartbeat_dabord)
    assert (b.lire(SYNTHESE), b.lire(ALERTE)) == ("ok", "off")
    assert _titres(b) == [HORS_LIGNE] + [RETABLI] * heartbeat_dabord


async def _couper(b, minutes):
    for entite in (MESURES, HEARTBEAT):
        await b.poser(entite, "unavailable")
    await b.avancer(minutes=minutes)


@pytest.mark.parametrize("heartbeat_dabord", [True, False])
async def test_nas_broker_qui_clignote(banc, heartbeat_dabord):
    """Coupé 3 min, revenu 2 min, pendant 1 h : aucun message."""
    b = await _nas(banc)
    for _ in range(12):
        await _couper(b, 3)
        assert (b.lire(SYNTHESE), _attribut(b, "raison")) == ("unknown", "donnees_incompletes")
        await _minutes(b, 2, heartbeat_dabord=heartbeat_dabord)
        assert b.lire(SYNTHESE) == "ok"
    assert _titres(b) == []


async def test_nas_coupures_longues_repetees(banc):
    """Limite assumée : chaque coupure confirmée donne une alerte et un rétablissement."""
    b = await _nas(banc)
    for _ in range(3):
        await _couper(b, 15)
        await _minutes(b, 5, heartbeat_dabord=True)
    assert _titres(b) == [HORS_LIGNE, RETABLI] * 3


@pytest.mark.parametrize("heartbeat,etat,attendu", [
    ("absent", "unknown", [HORS_LIGNE]),
    ("ancien", "offline", [HORS_LIGNE, RETABLI]),
])
async def test_nas_seules_les_mesures_reviennent(banc, heartbeat, etat, attendu):
    """Pas de « Rétabli » tant que le heartbeat n'est pas revenu lui aussi."""
    b = await _nas(banc)
    ancien = b.hass.states.get(HEARTBEAT)
    await _couper(b, 15)
    assert _titres(b) == [HORS_LIGNE]
    if heartbeat == "ancien":
        await b.poser(HEARTBEAT, ancien.state, dict(ancien.attributes))
    for _ in range(5):
        await _mesures(b)
        await b.avancer(minutes=1)
    assert (b.lire(SYNTHESE), _titres(b)) == (etat, [HORS_LIGNE])
    await _minutes(b, 3, heartbeat_dabord=True)
    assert (b.lire(SYNTHESE), _titres(b)) == ("ok", attendu)


@pytest.mark.parametrize("duree,attendu", [
    (1, []), (11, []), (15, [HORS_LIGNE, RETABLI])])
async def test_nas_broker_perdu(banc, duree, attendu):
    """Toutes les sources deviennent muettes, puis reviennent avec leur ancienne valeur."""
    b = await _nas(banc)
    avant = {e: b.hass.states.get(e) for e in (MESURES, HEARTBEAT)}
    for entite in avant:
        await b.poser(entite, "unavailable")
    await b.avancer(minutes=duree)
    for entite, etat in avant.items():
        await b.poser(entite, etat.state, dict(etat.attributes))
    await _minutes(b, 3)
    assert (b.lire(SYNTHESE), _titres(b)) == ("ok", attendu)


async def test_nas_aucune_mesure_depuis_le_demarrage(banc):
    b = await _nas(banc)
    await b.redemarrer(arret=timedelta(minutes=5),
                       etats={MESURES: "unavailable", HEARTBEAT: "unavailable"})
    b.simuler(ENVOI)
    # Avant la limite de 600 s, pas dessus : l'essai y dépendait de la seconde de départ.
    await b.avancer(minutes=9)
    assert (b.lire(SYNTHESE), _titres(b)) == ("unknown", []), "broker lent au démarrage"
    await b.avancer(minutes=2)
    assert (b.lire(SYNTHESE), _titres(b)) == ("offline", []), "rupture constatée, pas encore annoncée"
    await b.avancer(hours=6)
    assert (b.lire(SYNTHESE), b.lire(ALERTE), _titres(b)) == ("offline", "on", [HORS_LIGNE])


async def test_nas_redemarrage_sans_panne(banc):
    b = await _nas(banc)
    await b.redemarrer(arret=timedelta(minutes=10),
                       etats={MESURES: "unavailable", HEARTBEAT: "unavailable"})
    b.simuler(ENVOI)
    await b.avancer(seconds=40)
    await _minutes(b, 10)
    assert (b.lire(SYNTHESE), _titres(b)) == ("ok", [])


async def _chaudiere(b, statut):
    await b.poser(TELEMETRIE, statut, {"chain": {"status": statut, "cause": None}})
    return b.lire(SANTE_CHAUDIERE)


async def test_chaudiere_chaine_hors_service(banc):
    """`unavailable` publié par le service : panne connue, pas une absence d'information."""
    b = await banc(automatisations=[], scripts=[], templates=["boiler"],
                   etats={"binary_sensor.boiler_bridge_online": "on"})
    await b.poser("binary_sensor.boiler_bridge_degraded", "off")
    for _ in range(2):
        assert await _chaudiere(b, "ok") == "ok"
        assert await _chaudiere(b, "degraded") == "degraded"
        assert await _chaudiere(b, "unavailable") == "degraded"
    await b.poser(TELEMETRIE, "unavailable", {})
    assert b.lire(SANTE_CHAUDIERE) == "unknown", "source muette"
    assert await _chaudiere(b, "unknown") == "unknown"
    await b.poser("binary_sensor.boiler_bridge_online", "off")
    assert await _chaudiere(b, "unavailable") == "down", "le pont hors ligne reste prioritaire"
