"""Un retour constaté referme l'épisode, y compris sur les chaînes sans axe fraîcheur.

Un retour trop bref n'est pas un retour : il ne referme rien et ne rend aucun budget.

Chaînes jouées sur le YAML réel, capteurs d'état compris : SwitchBot BLE et pont
iDiamant (`axe_fraicheur: false`), Synology comme témoin à axe fraîcheur.
"""
from datetime import timedelta

import pytest

RELOAD = "homeassistant.reload_config_entry"
COUPURE = "script.reboot_netatmo"
ESCALADE = "10120000000030"
STABLE = {"entity_id": "input_boolean.systeme_stable"}

CHAINES = {
    "ble": ("10120000000011", "switchbot_ble", "switchbot", "group.switchbot_ble_capteurs"),
    "pont": ("10120000000029", "homekit_prise_control", "homekit_controller", "group.homekit_prise_control"),
    "temoin": ("10120000000021", "synology", "synology_dsm", "group.synology_capteurs"),
}
SANS_FRAICHEUR = ["ble", "pont"]


class Chaine:
    """Une chaîne réelle, dont seuls les équipements sont simulés."""

    def __init__(self, b, nom, membres):
        self.b, self.racine, self.membres = b, CHAINES[nom][1], membres

    @property
    def compteur(self):
        return self.b.lire(f"input_number.{self.racine}_reload_tentatives")

    @property
    def fermee(self):
        return (self.compteur == "0.0"
                and self.b.lire(f"timer.{self.racine}_reload_backoff") == "idle"
                and self.b.lire(f"binary_sensor.recovery_en_cours_{self.racine}") == "off")

    def equipements(self, valeur):
        for m in self.membres:
            self.b.etat(m, valeur)

    async def tomber(self):
        self.equipements("unavailable")
        await self.b.avancer(minutes=5, seconds=30)
        assert self.b.lire(f"binary_sensor.indisponibilite_franche_{self.racine}") == "on"

    async def revenir(self):
        self.equipements("1")
        await self.b.avancer(minutes=4)

    async def incident(self):
        """Panne, une tentative sans effet, puis retour pendant le backoff."""
        await self.tomber()
        await self.b.avancer(minutes=4)
        await self.revenir()
        await self.b.avancer(hours=1)


def _sources(nom):
    return {"binary_sensor.panne_secteur_en_cours": "off",
            "binary_sensor.contexte_wan_indisponible": "off",
            "switch.prise_palier": "on",
            f"sensor.{CHAINES[nom][1]}_age_donnees": "1"}


def _entry_id(b, automatisation):
    """Entrée désignée par la configuration chargée, pour la chaîne qui en transmet une."""
    def _lire(n):
        if isinstance(n, dict):
            yield from (v for k, v in n.items() if k == "entry_id")
            n = list(n.values())
        if isinstance(n, list):
            for v in n:
                yield from _lire(v)
    return next(_lire([a for a in b.config["automation"] if str(a["id"]) == automatisation]), None)


async def _monter(banc, nom, *autres):
    automatisation, _racine, domaine, groupe = CHAINES[nom]
    b = await banc(automatisations=[automatisation, *autres], scripts=["resilience_integration_recover"],
                   templates=["system/integrations/etat.yaml"], etats=_sources(nom))
    b.simuler("script.notification_envoyer")
    b.simuler(COUPURE)
    c = Chaine(b, nom, list(b.hass.states.get(groupe).attributes["entity_id"]))
    entree = _entry_id(b, automatisation)
    b.entree(domaine, c.membres, **({"entry_id": entree} if entree else {}))
    c.equipements("1")
    await b.appeler("input_boolean.turn_on", STABLE)
    await b.avancer(minutes=1)
    return b, c


@pytest.mark.parametrize("nom", [*SANS_FRAICHEUR, "temoin"])
async def test_retour_apres_un_rechargement_sans_effet(banc, nom):
    """Le retour survient pendant le backoff : épisode refermé, notifié et journalisé."""
    b, c = await _monter(banc, nom)
    await c.tomber()
    await b.avancer(minutes=4)
    assert (b.compte(RELOAD), c.compteur) == (1, "1.0")
    await c.revenir()
    assert c.fermee
    assert b.notifications()[-1].endswith("épisode clos")
    assert b.journal()[-1].endswith("op=reset issue=episode_clos tentatives=1")


@pytest.mark.parametrize("nom", [*SANS_FRAICHEUR, "temoin"])
async def test_incidents_separes_ne_s_additionnent_pas(banc, nom):
    """Cinq incidents distincts et guéris ne bloquent pas la chaîne : le sixième est traité."""
    b, c = await _monter(banc, nom)
    for n in range(1, 7):
        await c.incident()
        assert (n, b.compte(RELOAD), c.fermee) == (n, n, True)
    assert not [t for t in b.notifications() if "blocage" in t]


async def test_pont_garde_son_power_cycle_a_chaque_incident(banc):
    """Le pont ne revient qu'après la coupure : deux rechargements puis une coupure, à chaque fois."""
    b, c = await _monter(banc, "pont", ESCALADE)
    for n in range(1, 4):
        await c.tomber()
        assert b.compte(COUPURE) == n - 1, "jamais de coupure dès le premier rechargement (R-PONT-3)"
        for _ in range(30):
            if b.compte(COUPURE) == n:
                break
            await b.avancer(minutes=1)
        await b.avancer(minutes=4)
        await c.revenir()
        await b.avancer(hours=1)
        assert (n, b.compte(RELOAD), b.compte(COUPURE), c.fermee) == (n, 2 * n, n, True)


@pytest.mark.parametrize("nom", SANS_FRAICHEUR)
async def test_reliquat_resorbe_au_redemarrage(banc, nom):
    """Un compteur laissé ouvert par l'ancien défaut se referme à la reprise après démarrage."""
    b, c = await _monter(banc, nom)
    await b.appeler("input_number.set_value", {
        "entity_id": f"input_number.{c.racine}_reload_tentatives", "value": 3})
    await b.redemarrer(arret=timedelta(minutes=3), etats={**_sources(nom), **dict.fromkeys(c.membres, "1")})
    b.simuler("script.notification_envoyer")
    await b.appeler("input_boolean.turn_off", STABLE)
    await b.avancer(minutes=5)
    assert c.compteur == "3.0"
    await b.appeler("input_boolean.turn_on", STABLE)
    assert c.fermee and b.compte(RELOAD) == 0


@pytest.mark.parametrize("nom", SANS_FRAICHEUR)
async def test_panne_continue_bloque_toujours_au_plafond(banc, nom):
    """Sans retour, rien ne change : cinq tentatives, un blocage notifié, puis levée au retour."""
    b, c = await _monter(banc, nom)
    await c.tomber()
    await b.avancer(hours=6)
    assert (b.compte(RELOAD), c.compteur) == (5, "5.0")
    assert len([t for t in b.notifications() if "blocage" in t]) == 1
    await c.revenir()
    assert c.fermee and b.notifications()[-1].endswith("chaîne débloquée")


@pytest.mark.parametrize("nom", SANS_FRAICHEUR)
async def test_retour_dans_le_delai_d_attente_inchange(banc, nom):
    """Cas déjà correct : le retour suit l'action de moins de 3 minutes."""
    b, c = await _monter(banc, nom)
    await c.tomber()
    await b.avancer(minutes=1)
    await c.revenir()
    assert c.fermee and b.compte(RELOAD) == 1
    assert [t for t in b.notifications() if "OK" in t] and not [t for t in b.notifications() if "échec" in t]


# -- un retour trop bref n'est pas un retour --------------------------------------

async def _bref(c, secondes, membres=None):
    """Des équipements répondent `secondes`, puis tous disparaissent de nouveau."""
    for m in membres or c.membres:
        c.b.etat(m, "1")
    await c.b.avancer(seconds=secondes)
    c.equipements("unavailable")


async def _clignoter(c):
    """Une seconde sur deux pendant 5 min."""
    for _ in range(150):
        await _bref(c, 1)
        await c.b.avancer(seconds=1)


RETOURS_BREFS = {
    "1_s": lambda c: _bref(c, 1),
    "90_s": lambda c: _bref(c, 90),
    "119_s": lambda c: _bref(c, 119),
    "un_seul_membre": lambda c: _bref(c, 1, c.membres[:1]),
    "une_seconde_sur_deux": _clignoter,
}


@pytest.mark.parametrize("tentatives", [1, 5])
@pytest.mark.parametrize("retour", RETOURS_BREFS)
@pytest.mark.parametrize("nom", SANS_FRAICHEUR)
async def test_retour_trop_bref_ne_referme_rien(banc, nom, retour, tentatives):
    """L'équipement n'a pas répondu 2 min d'affilée : compteur gardé, aucune clôture notifiée."""
    b, c = await _monter(banc, nom)
    await c.tomber()
    await b.avancer(hours=6) if tentatives == 5 else await b.avancer(minutes=4)
    avant = b.notifications()
    await RETOURS_BREFS[retour](c)
    assert c.compteur == f"{tentatives}.0"
    await b.avancer(minutes=4)
    assert (c.compteur, b.notifications()) == (f"{tentatives}.0", avant)


@pytest.mark.parametrize("nom", SANS_FRAICHEUR)
async def test_retour_tenu_deux_minutes_referme(banc, nom):
    b, c = await _monter(banc, nom)
    await c.tomber()
    await b.avancer(minutes=4)
    await _bref(c, 60)
    await b.avancer(seconds=1)
    c.equipements("1")
    await b.avancer(seconds=118)
    assert c.compteur == "1.0", "la temporisation repart à chaque disparition"
    await b.avancer(seconds=4)
    assert c.fermee


@pytest.mark.parametrize("nom", SANS_FRAICHEUR)
async def test_clignotement_ne_rend_pas_de_budget(banc, nom):
    """24 h d'absence, une seconde de retour toutes les 30 min : un seul épisode, borné."""
    b, c = await _monter(banc, nom, *([ESCALADE] if nom == "pont" else []))
    for _ in range(48):
        c.equipements("unavailable")
        await b.avancer(minutes=30)
        await _bref(c, 1)
    assert (b.compte(RELOAD), c.compteur) == (5, "5.0")
    assert b.compte(COUPURE) == (1 if nom == "pont" else 0)
    assert len([t for t in b.notifications() if "blocage" in t]) == 1
