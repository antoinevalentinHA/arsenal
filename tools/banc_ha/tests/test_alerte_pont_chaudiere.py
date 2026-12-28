"""Alerte « Chaudière – Commande impossible » : un mobile et une persistante après 30 minutes.

Automatisation jouée : `10120000000036`, avec la vraie phase de stabilisation
(`10120000000018`). Les deux gardes de commande sont posées par l'essai, sauf dans
les derniers essais, qui utilisent les gabarits réels de `12_template_sensors/boiler/`.
"""

import asyncio
from datetime import timedelta

import pytest

ALERTE, STABILISATION = "10120000000036", "10120000000018"
CHAUFFAGE = "binary_sensor.boiler_commandable_heating_setpoint"
ECS = "binary_sensor.boiler_commandable_dhw_setpoint"
STABLE = "input_boolean.systeme_stable"
MOBILE = "script.notification_envoyer"
PERSISTANTE = "chaudiere_commande_impossible"
TITRE = "🔥 Chaudière – Commande impossible"
SAIN = {CHAUFFAGE: "on", ECS: "on"}
PANNE = {CHAUFFAGE: "off", ECS: "off"}


def _persistantes(b) -> dict:
    return b.hass.data.get("persistent_notification", {})


def _bilan(b) -> tuple[int, bool]:
    """(messages mobiles envoyés, persistante affichée)."""
    return b.compte(MOBILE), PERSISTANTE in _persistantes(b)


def _message(b) -> str:
    return " ".join(b.liste(MOBILE)[-1].data["message"].split())


async def _poser(b, etats: dict) -> None:
    for entite, etat in etats.items():
        b.etat(entite, etat)
    await b.stabiliser()


async def _monter(banc, etats=SAIN, **kw):
    b = await banc(automatisations=[ALERTE, STABILISATION],
                   **{"scripts": ["notification_envoyer"], "etats": etats, **kw})
    b.simuler(MOBILE)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.avancer(minutes=5)
    assert _bilan(b) == (0, False), "rien à signaler au départ"
    return b


async def _redemarrer(b, etats, arret=timedelta(minutes=2)) -> None:
    await b.redemarrer(arret=arret, etats=etats)
    b.simuler(MOBILE)
    assert b.lire(STABLE) == "off", "la stabilisation est en cours"
    assert PERSISTANTE not in _persistantes(b), "Home Assistant ne restaure pas les persistantes"


# -- durée de la panne ----------------------------------------------------
async def test_panne_de_29_minutes(banc):
    b = await _monter(banc)
    await _poser(b, PANNE)
    await b.avancer(minutes=29)
    await _poser(b, SAIN)
    await b.avancer(hours=2)
    assert _bilan(b) == (0, False)


async def test_panne_de_31_minutes(banc):
    b = await _monter(banc)
    await _poser(b, PANNE)
    await b.avancer(minutes=31)
    assert _bilan(b) == (1, True)
    assert b.notifications() == [TITRE]
    assert "chauffage et eau chaude" in _message(b)
    fiche = _persistantes(b)[PERSISTANTE]
    assert fiche["title"] == TITRE and "minute" not in fiche["message"]
    await b.avancer(hours=24)
    assert _bilan(b) == (1, True), "un seul message, quelle que soit la durée"


async def test_retour_retire_la_persistante(banc):
    b = await _monter(banc)
    await _poser(b, PANNE)
    await b.avancer(minutes=45)
    await _poser(b, {CHAUFFAGE: "on"})
    assert _bilan(b) == (1, True), "l'eau chaude manque encore"
    await _poser(b, {ECS: "on"})
    assert _bilan(b) == (1, False)
    await b.avancer(hours=2)
    assert _bilan(b) == (1, False), "aucun message de retour"


# -- états et rôles --------------------------------------------------------
@pytest.mark.parametrize("entite, nom, autre", [
    (CHAUFFAGE, "chauffage", "eau chaude"), (ECS, "eau chaude", "chauffage")])
async def test_un_seul_role_en_panne(banc, entite, nom, autre):
    b = await _monter(banc)
    await _poser(b, {entite: "off"})
    await b.avancer(minutes=31)
    assert _bilan(b) == (1, True)
    assert nom in _message(b) and autre not in _message(b)


async def test_roles_en_panne_a_tour_de_role(banc):
    """Le relais entre les deux rôles ne remet pas le décompte à zéro."""
    b = await _monter(banc)
    await _poser(b, {CHAUFFAGE: "off"})
    await b.avancer(minutes=20)
    await _poser(b, {ECS: "off"})
    await _poser(b, {CHAUFFAGE: "on"})
    await b.avancer(minutes=11)
    assert _bilan(b) == (1, True)


@pytest.mark.parametrize("etat", ["unknown", "unavailable"])
async def test_garde_muette_vaut_panne(banc, etat):
    b = await _monter(banc)
    await _poser(b, {CHAUFFAGE: etat, ECS: etat})
    await b.avancer(minutes=15)
    await _poser(b, PANNE)
    await b.avancer(minutes=16)
    assert _bilan(b) == (1, True), "le passage de muet à `off` ne relance pas le décompte"


# -- envoi mobile ----------------------------------------------------------
async def test_persistante_posee_avant_le_mobile(banc):
    b = await _monter(banc)
    vues = []
    b.simuler(MOBILE, lambda appel: vues.append(PERSISTANTE in _persistantes(b)))
    await _poser(b, PANNE)
    await b.avancer(minutes=31)
    assert vues == [True]


async def test_mobile_en_erreur(banc):
    """Service `notify` absent : la persistante reste, puis disparaît au retour."""
    b = await banc(automatisations=[ALERTE, STABILISATION], scripts=["notification_envoyer"], etats=SAIN)
    await b.appeler("input_text.set_value",
                    {"entity_id": "input_text.telephone_parent_1_notify", "value": "notify.telephone_absent"})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await _poser(b, PANNE)
    await b.avancer(minutes=31)
    assert PERSISTANTE in _persistantes(b)
    await _poser(b, SAIN)
    assert PERSISTANTE not in _persistantes(b)


async def test_envoi_bloque_n_empeche_pas_le_retour(banc):
    b = await _monter(banc)
    b.simuler(MOBILE, lambda appel: asyncio.sleep(7200))
    await _poser(b, PANNE)
    await b.avancer(minutes=31)
    assert _bilan(b) == (1, True)
    await _poser(b, SAIN)
    assert _bilan(b) == (1, False)


# -- pont qui oscille -------------------------------------------------------
async def test_oscillation_rapide(banc):
    """Limite connue : des pannes de 20 minutes séparées par un retour ne sont jamais signalées."""
    b = await _monter(banc)
    for _ in range(12):
        await _poser(b, PANNE)
        await b.avancer(minutes=20)
        await _poser(b, SAIN)
        await b.avancer(minutes=1)
    assert _bilan(b) == (0, False)


async def test_oscillation_lente(banc):
    """Limite connue : chaque panne de plus de 30 minutes donne son message, même après un retour bref."""
    b = await _monter(banc)
    for tour in range(1, 4):
        await _poser(b, PANNE)
        await b.avancer(minutes=35)
        assert _bilan(b) == (tour, True)
        await _poser(b, SAIN)
        await b.avancer(minutes=1)
        assert _bilan(b) == (tour, False)


# -- redémarrage de Home Assistant ------------------------------------------
async def test_redemarrage_avant_les_30_minutes(banc):
    b = await _monter(banc)
    await _poser(b, PANNE)
    await b.avancer(minutes=20)
    await _redemarrer(b, PANNE)
    await b.avancer(minutes=29)
    assert _bilan(b) == (0, False), "les 30 minutes repartent de zéro"
    await b.avancer(minutes=2)
    assert _bilan(b) == (1, True)


async def test_redemarrage_apres_l_alerte(banc):
    """Conséquence des 30 minutes reparties de zéro : un second message pour la même panne."""
    b = await _monter(banc)
    await _poser(b, PANNE)
    await b.avancer(minutes=31)
    assert _bilan(b) == (1, True)
    await _redemarrer(b, PANNE)
    await b.avancer(minutes=31)
    assert _bilan(b) == (2, True)


async def test_retour_pendant_l_arret(banc):
    b = await _monter(banc)
    await _poser(b, PANNE)
    await b.avancer(minutes=31)
    await _redemarrer(b, SAIN)
    await b.avancer(hours=2)
    assert _bilan(b) == (1, False)


@pytest.mark.parametrize("etat", ["unknown", "off"])
async def test_garde_pas_encore_connue_au_demarrage(banc, etat):
    b = await _monter(banc)
    await _redemarrer(b, {CHAUFFAGE: etat, ECS: etat})
    await b.avancer(minutes=3)
    await _poser(b, SAIN)
    await b.avancer(hours=2)
    assert _bilan(b) == (0, False), "un démarrage normal ne signale rien"


async def test_garde_jamais_connue_apres_le_demarrage(banc):
    b = await _monter(banc)
    await _redemarrer(b, {})
    await b.avancer(minutes=32)
    assert _bilan(b) == (1, True)


# -- rechargement des automatisations ----------------------------------------
async def test_rechargement_sans_changement_garde_le_decompte(banc):
    b = await _monter(banc)
    await _poser(b, PANNE)
    await b.avancer(minutes=20)
    await b.recharger("automation")
    await b.avancer(minutes=11)
    assert _bilan(b) == (1, True)
    await b.recharger("automation")
    await b.avancer(hours=2)
    assert _bilan(b) == (1, True), "un rechargement n'envoie pas de second message"
    await _poser(b, SAIN)
    assert _bilan(b) == (1, False)


@pytest.mark.parametrize("duree, messages", [(20, 0), (45, 1)])
async def test_rechargement_du_bloc_modifie_pendant_une_panne(banc, duree, messages):
    """Le décompte est perdu : la persistante est posée 30 minutes plus tard, sans message mobile."""
    b = await _monter(banc)
    await _poser(b, PANNE)
    await b.avancer(minutes=duree)
    await b.recharger("automation", modifies=[ALERTE])
    _persistantes(b).pop(PERSISTANTE, None)
    await b.avancer(minutes=29)
    assert _bilan(b) == (messages, False)
    await b.avancer(minutes=2)
    assert _bilan(b) == (messages, True)
    await _poser(b, SAIN)
    assert _bilan(b) == (messages, False)


async def test_retour_pendant_l_attente_d_un_rechargement(banc):
    b = await _monter(banc)
    await _poser(b, PANNE)
    await b.avancer(minutes=10)
    await b.recharger("automation", modifies=[ALERTE])
    await b.avancer(minutes=10)
    await _poser(b, SAIN)
    await b.avancer(hours=2)
    assert _bilan(b) == (0, False)


async def test_rechargement_retire_une_persistante_perimee(banc):
    b = await _monter(banc)
    await b.appeler("persistent_notification.create",
                    {"notification_id": PERSISTANTE, "title": TITRE, "message": "Reste d'une panne finie."})
    await b.recharger("automation")
    assert _bilan(b) == (0, False)


# -- gabarits réels des gardes ------------------------------------------------
TELEMETRIE = "sensor.boiler_telemetry_status"
PONT = "binary_sensor.boiler_bridge_online"
ROLES = ("heating_setpoint", "dhw_setpoint")


def _instantane(b, roles=ROLES, statut="ok"):
    mesures = {role: {"fresh": True} for role in roles}
    b.etat(TELEMETRIE, statut, {"ts": b.maintenant.isoformat(), "measurements": mesures,
                                "chain": {"status": statut, "cause": None}})


async def _publier(b, minutes: int, **kw) -> None:
    """Le pont publie un instantané par minute."""
    for _ in range(minutes):
        _instantane(b, **kw)
        await b.stabiliser()
        await b.avancer(minutes=1)


async def _monter_gabarits(banc):
    b = await banc(automatisations=[ALERTE, STABILISATION], scripts=["notification_envoyer"],
                   templates=["boiler/telemetry_status.yaml"], etats={PONT: "on"})
    b.simuler(MOBILE)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await _publier(b, 5)
    assert (b.lire(CHAUFFAGE), b.lire(ECS)) == ("on", "on")
    return b


async def test_pont_muet_avec_les_gabarits_reels(banc):
    """Le pont cesse de publier sans se déclarer hors ligne."""
    b = await _monter_gabarits(banc)
    await b.avancer(minutes=30)
    assert _bilan(b) == (0, False), "la garde tombe après 90 s, pas tout de suite"
    await b.avancer(minutes=4)
    assert _bilan(b) == (1, True)
    await _publier(b, 2)
    assert _bilan(b) == (1, False)


async def test_role_absent_de_la_telemetrie(banc):
    """Limite connue : un rôle retiré de la télémétrie laisse la persistante affichée."""
    b = await _monter_gabarits(banc)
    await _publier(b, 120, roles=("dhw_setpoint",))
    assert (b.lire(CHAUFFAGE), b.lire(ECS)) == ("off", "on")
    assert _bilan(b) == (1, True), "un seul message, la persistante reste"
