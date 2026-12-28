"""Un retour bref ne referme pas l'épisode ; un vrai retour est toujours reconnu.

Les sept chaînes à axe fraîcheur, sur le YAML réel, capteurs d'état et d'âge
compris. Seuls les équipements sont simulés.
"""
from datetime import timedelta

import pytest

RELOAD = "homeassistant.reload_config_entry"
STABLE = {"entity_id": "input_boolean.systeme_stable"}
SOURCES = {"binary_sensor.panne_secteur_en_cours": "off", "binary_sensor.contexte_wan_indisponible": "off"}
# nom : automatisation, racine des entités, domaine, groupe source, capteur d'âge
CHAINES = {
    "netatmo": ("10120000000008", "netatmo", "netatmo", "netatmo_capteurs", "netatmo"),
    "overkiz": ("10120000000012", "overkiz", "overkiz", "petite_maison_cumulus", "petite_maison_cumulus"),
    "airstage": ("10120000000013", "airstage", "fujitsu_airstage", "fujitsu_capteurs", "fujitsu"),
    "station_enfants": ("10120000000019", "homekit_station_enfants", "homekit_controller",
                        "homekit_station_enfants", "homekit_station_enfants"),
    "synology": ("10120000000021", "synology", "synology_dsm", "synology_capteurs", "synology"),
    "station_salle_de_jeux": ("10120000000031", "homekit_station_salle_de_jeux", "homekit_controller",
                              "homekit_station_salle_de_jeux", "homekit_station_salle_de_jeux"),
    "switchbot_cloud": ("10120000000032", "switchbot_cloud", "switchbot_cloud",
                        "switchbot_cloud_capteurs", "switchbot_cloud"),
}
toutes = pytest.mark.parametrize("nom", CHAINES)


class Chaine:
    def __init__(self, b, nom):
        _auto, self.racine, _domaine, groupe, age = CHAINES[nom]
        self.b, self.capteur_age = b, f"sensor.{age}_age_donnees"
        self.membres = list(b.hass.states.get(f"group.{groupe}").attributes["entity_id"])

    @property
    def compteur(self):
        return self.b.lire(f"input_number.{self.racine}_reload_tentatives")

    @property
    def fermee(self):
        return (self.compteur == "0.0"
                and self.b.lire(f"timer.{self.racine}_reload_backoff") == "idle"
                and self.b.lire(f"binary_sensor.recovery_en_cours_{self.racine}") == "off")

    def poser(self, valeur, membres=None):
        for m in membres or self.membres:
            self.b.etat(m, valeur)

    async def episode(self, tentatives=1):
        """Panne franche : une tentative sans effet, ou les cinq jusqu'au blocage."""
        self.poser("unavailable")
        await self.b.avancer(**({"minutes": 9} if tentatives == 1 else {"hours": 6}))
        assert (self.compteur, self.b.compte(RELOAD)) == (f"{tentatives}.0", tentatives)

    async def bref(self, secondes, membres=None):
        self.poser("1", membres)
        await self.b.avancer(seconds=secondes)
        self.poser("unavailable")


async def _monter(banc, nom):
    b = await banc(automatisations=[CHAINES[nom][0]], scripts=["resilience_integration_recover"],
                   templates=["system/integrations/etat.yaml", "system/integrations/age_des_donnees.yaml"],
                   etats=SOURCES)
    b.simuler("script.notification_envoyer")
    c = Chaine(b, nom)
    b.entree(CHAINES[nom][2], c.membres)
    c.poser("1")
    await b.appeler("input_boolean.turn_on", STABLE)
    await b.avancer(minutes=3)
    return b, c


# -- un retour trop bref ne referme rien --------------------------------------------

@pytest.mark.parametrize("tentatives", [1, 5])
@pytest.mark.parametrize("secondes", [1, 90])
@toutes
async def test_retour_bref_ne_referme_rien(banc, nom, secondes, tentatives):
    b, c = await _monter(banc, nom)
    await c.episode(tentatives)
    avant = b.notifications()
    await c.bref(secondes)
    await b.avancer(minutes=4)
    assert int(b.lire(c.capteur_age)) < 10, "l'âge reste bas : il ne protège pas"
    assert (c.compteur, b.notifications()) == (f"{tentatives}.0", avant)


@toutes
async def test_clignotement_ne_rend_pas_de_budget(banc, nom):
    """24 h d'absence, une seconde de retour toutes les 30 min : un seul épisode, borné."""
    b, c = await _monter(banc, nom)
    c.poser("unavailable")
    for _ in range(48):
        await b.avancer(minutes=30)
        await c.bref(1)
    assert (b.compte(RELOAD), c.compteur) == (5, "5.0")
    assert len([t for t in b.notifications() if "blocage" in t]) == 1


# -- un vrai retour reste reconnu ----------------------------------------------------

@pytest.mark.parametrize("tentatives", [1, 5])
@toutes
async def test_retour_tenu_referme(banc, nom, tentatives):
    b, c = await _monter(banc, nom)
    await c.episode(tentatives)
    c.poser("1")
    await b.avancer(minutes=1, seconds=50)
    assert c.compteur == f"{tentatives}.0"
    await b.avancer(seconds=15)
    assert c.fermee
    assert b.notifications()[-1].endswith("épisode clos" if tentatives == 1 else "chaîne débloquée")


@pytest.mark.parametrize("autres", ["unavailable", "unknown"])
@toutes
async def test_un_seul_membre_revenu_suffit(banc, nom, autres):
    b, c = await _monter(banc, nom)
    await c.episode()
    c.poser(autres)
    c.poser("1", c.membres[-1:])
    await b.avancer(minutes=2, seconds=5)
    assert c.fermee


async def test_membres_qui_se_relaient(banc):
    """Jamais deux présents ensemble longtemps, mais toujours au moins un : c'est un retour."""
    b, c = await _monter(banc, "station_enfants")
    await c.episode()
    c.poser("1", c.membres[:1])
    for i in range(5):
        await b.avancer(seconds=25)
        c.poser("1", [c.membres[i + 1]])
        c.poser("unavailable", [c.membres[i]])
    assert c.fermee


@pytest.mark.parametrize("nom", ["airstage", "overkiz"])
async def test_appareil_eteint_est_present(banc, nom):
    """Éteint n'est pas absent : la climatisation ou le cumulus à l'arrêt revient normalement."""
    b, c = await _monter(banc, nom)
    await c.episode()
    c.poser("off")
    await b.avancer(minutes=2, seconds=5)
    assert c.fermee


@pytest.mark.parametrize("present", [True, False])
@toutes
async def test_redemarrage(banc, nom, present):
    """Équipement revenu pendant l'arrêt : épisode refermé. Toujours absent : compteur gardé."""
    b, c = await _monter(banc, nom)
    await c.episode()
    await b.redemarrer(arret=timedelta(minutes=3),
                       etats={**SOURCES, **dict.fromkeys(c.membres, "1" if present else "unavailable")})
    b.simuler("script.notification_envoyer")
    await b.appeler("input_boolean.turn_off", STABLE)
    await b.avancer(seconds=45)
    await b.appeler("input_boolean.turn_on", STABLE)
    await b.avancer(minutes=2, seconds=5)
    assert c.fermee is present


@pytest.mark.parametrize("nom", ["synology", "netatmo"])
async def test_rechargement_des_modeles_pendant_la_confirmation(banc, nom):
    """Les 2 min repartent de zéro, puis le retour est reconnu."""
    b, c = await _monter(banc, nom)
    await c.episode()
    c.poser("1")
    await b.avancer(minutes=1)
    await b.recharger("template")
    await b.avancer(minutes=2, seconds=5)
    assert c.fermee


@toutes
async def test_retour_dans_le_delai_d_attente_inchange(banc, nom):
    """Le retour suit le rechargement de moins de 3 minutes : succès de la tentative."""
    b, c = await _monter(banc, nom)
    c.poser("unavailable")
    await b.avancer(minutes=6)
    assert c.compteur == "1.0"
    c.poser("1")
    await b.avancer(minutes=4)
    assert c.fermee and b.compte(RELOAD) == 1
    assert b.notifications()[-1].endswith("relance OK")
