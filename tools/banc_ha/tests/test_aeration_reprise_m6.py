"""Aération : fenêtre rouverte puis refermée pendant le blocage du chauffage.

À la refermeture, M6 relance l'analyse ΔT pour un délai de stabilisation complet
et le blocage pour au moins ce délai + 1 minute, jamais moins que le temps restant
(contrat `aeration_blocage_chauffage/m6_refermeture/1_…`). Une durée plus courte
ferait refuser M3 par son garde-fou : le blocage serait levé sans mesure.

Les instants sont en minutes après M2, avec un délai de stabilisation de 16 min :
échéances à 16 (analyse) et 17 (fin de blocage). Un ΔT de 0,6 °C prolonge de 60 min.
"""
import os
import time
from datetime import timedelta, timezone

import pytest
from banc_ha import Banc
from homeassistant.core import callback

DELAI = "input_number.delai_stabilisation_capteurs"
BLOCAGE = "input_boolean.chauffage_blocage_aeration"
PIPELINE = "input_boolean.aeration_pipeline_arme"
SUSPENSION = "input_boolean.aeration_suspension_active"
STABLE = "input_boolean.systeme_stable"
FIN = "input_datetime.chauffage_fin_blocage_aeration"
ANALYSE = "input_datetime.analyse_deltat_disponible"
T_ANALYSE, T_BLOCAGE = "timer.aeration_analyse_delta_t", "timer.aeration_blocage"
M6 = "aeration_m6_fermeture_post_reouverture"

FENETRES = [f"binary_sensor.{x}" for x in (
    "fenetre_ouverte_maison", "fenetre_ouverte_maison_avec_delai",
    "contact_fenetres_maison", "ouverture_qualifiee_maison")]
PIECES = ("entree", "sejour", "chambre_enfants", "salle_de_jeux", "chambre_parents", "palier")
REGLAGES = {"delai_stabilisation_capteurs": 16,
            "aeration_m3_seuil_tiny": 0.4, "aeration_m3_seuil_medium": 0.8,
            "aeration_m3_seuil_high": 1.2, "aeration_m3_prolongation_tiny": 60}


@pytest.fixture(autouse=True)
def _processus_a_l_heure_de_paris(monkeypatch):
    """M6 et le garde-fou de M3 relisent des dates sans fuseau, que Home Assistant
    interprète à l'heure du processus. En UTC, chaque durée est fausse d'une heure."""
    monkeypatch.setenv("TZ", "Europe/Paris")
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


class Maison:
    """Un épisode d'aération mené jusqu'à M2, prêt pour une réouverture."""

    def __init__(self, b, deltat):
        self.b = b
        self.deltat = deltat
        self.etapes = []

    @classmethod
    async def apres_m2(cls, banc, deltat=0.6):
        m = cls(None, deltat)
        m.b = b = await banc(
            automatisations=["10010000000022", "10010000000023", "10010000000024", "10010000000029",
                             "10120000000018"],  # la dernière : stabilisation après démarrage
            templates=["ouvertures/fermeture_fenetres_stable.yaml", "aeration/coherence.yaml"],
            etats=m.etats("off"))
        for nom, valeur in REGLAGES.items():
            await b.appeler("input_number.set_value",
                            {"entity_id": f"input_number.{nom}", "value": valeur})
        await m.basculer("on", "input_boolean.blocage_chauffage_aeration_active", STABLE)
        await m.fenetres("on")
        await m.basculer("on", "input_boolean.aeration_confirmee")
        await b.avancer(minutes=10)
        await m.fenetres("off")
        assert (b.lire(BLOCAGE), b.lire(T_ANALYSE), b.lire(T_BLOCAGE)) == ("on", "active", "active")
        m.m2 = m.instant
        m.ecouter()
        return m

    def etats(self, fenetres):
        return {f: fenetres for f in FENETRES} | {f"sensor.deltat_{p}": self.deltat for p in PIECES}

    def ecouter(self):
        """Note l'instant de chaque M0, M3 et M4 lancé."""
        @callback  # sans lui, Home Assistant note depuis un autre fil, dans le désordre
        def noter(evenement):
            nom = evenement.data["service"].removeprefix("aeration_")
            if evenement.data["domain"] == "script" and nom in (
                    "m0_recover", "m3_analyse_deltat", "m4_fin_blocage_horaire"):
                self.etapes.append((nom[:2], self.minute))
        self.b.hass.bus.async_listen("call_service", noter)

    @property
    def instant(self):
        """En UTC : un changement d'heure ne fausse aucune durée."""
        return self.b.maintenant.astimezone(timezone.utc)

    @property
    def minute(self):
        return round((self.instant - self.m2).total_seconds() / 60)

    async def basculer(self, etat, *entites):
        for entite in entites:
            await self.b.appeler(f"input_boolean.turn_{etat}", {"entity_id": entite})

    async def fenetres(self, etat):
        for f in FENETRES:
            await self.b.poser(f, etat)
        if etat == "off":
            await self.b.avancer(seconds=2.02)  # fermeture stable : 2 s

    async def jusqu_a(self, minute):
        await self.b.avancer(self.m2 + timedelta(minutes=minute) - self.instant)

    async def rouvrir(self, ouverture, refermeture=None, delai=None):
        """Réouverture ; refermeture éventuelle ; `delai` : réglage changé entre les deux."""
        await self.jusqu_a(ouverture)
        fin = self.b.lire(FIN), self.b.lire(ANALYSE)
        await self.fenetres("on")
        assert (self.b.lire(SUSPENSION), self.b.lire(T_ANALYSE), self.b.lire(T_BLOCAGE)) == (
            "on", "idle", "idle"), "M5 suspend les deux timers"
        if delai:
            await self.b.appeler("input_number.set_value", {"entity_id": DELAI, "value": delai})
        if refermeture is None:
            return
        await self.jusqu_a(refermeture)
        await self.fenetres("off")
        assert (self.b.lire(SUSPENSION), self.b.lire(T_ANALYSE), self.b.lire(T_BLOCAGE)) == (
            "off", "active", "active"), "M6 relance les deux timers"
        assert (self.b.lire(FIN), self.b.lire(ANALYSE)) == fin, "M6 ne déplace aucune échéance"

    async def redemarrer(self, minute, fenetres="off"):
        await self.jusqu_a(minute)
        assert self.b.lire(BLOCAGE) == "on"
        await self.b.redemarrer(arret=timedelta(minutes=1), etats=self.etats(fenetres))
        self.ecouter()
        assert (self.b.lire(STABLE), self.b.lire(BLOCAGE)) == ("off", "on")
        await self.b.avancer(seconds=46)  # stabilisation : 45 s
        assert self.b.lire(STABLE) == "on"


# -- durées de reprise -------------------------------------------------

@pytest.mark.parametrize("deltat, reouvertures, etapes", [
    pytest.param(0.6, [(4, 7)], [("m3", 23), ("m4", 83)], id="echeances_a_venir"),
    pytest.param(0.1, [(4, 7)], [("m3", 23), ("m4", 24)], id="echeances_a_venir_sans_prolongation"),
    pytest.param(0.6, [(4, 30)], [("m3", 46), ("m4", 106)], id="echeances_depassees"),
    pytest.param(0.6, [(20, 25)], [("m3", 16), ("m3", 41), ("m4", 101)], id="blocage_encore_long"),
    pytest.param(0.1, [(4, 7), (12, 15)], [("m3", 31), ("m4", 32)], id="deux_reouvertures"),
    pytest.param(0.6, [(60, 70)], [("m3", 16), ("m3", 86), ("m4", 146)],
                 id="analyse_deja_faite_blocage_bientot_fini"),
])
async def test_reprise_apres_refermeture(banc, deltat, reouvertures, etapes):
    """L'analyse a lieu un délai complet après la refermeture, puis M4 lève le blocage."""
    m = await Maison.apres_m2(banc, deltat)
    for ouverture, refermeture in reouvertures:
        await m.rouvrir(ouverture, refermeture)
    await m.b.avancer(hours=4)
    assert m.etapes == etapes
    assert (m.b.lire(BLOCAGE), m.b.lire(PIPELINE)) == ("off", "off")


async def test_temps_restant_du_blocage_conserve(banc):
    """Blocage prolongé, ΔT faible à la seconde analyse : l'échéance d'origine tient."""
    m = await Maison.apres_m2(banc, 0.6)
    await m.jusqu_a(17)
    assert m.etapes == [("m3", 16)]
    for piece in PIECES:
        await m.b.poser(f"sensor.deltat_{piece}", 0.1)
    await m.rouvrir(20, 25)
    await m.b.avancer(hours=4)
    assert m.etapes == [("m3", 16), ("m3", 41), ("m4", 76)]


async def test_delai_relu_a_la_refermeture(banc):
    """Délai réduit pendant la réouverture : M6 applique la nouvelle valeur."""
    m = await Maison.apres_m2(banc, 0.6)
    await m.rouvrir(4, 7, delai=6)
    await m.b.avancer(hours=4)
    assert m.etapes == [("m3", 13), ("m4", 73)]


# -- essais négatifs : ce que perdrait une autre durée ------------------

def _duree_alteree(monkeypatch, durees):
    """Remplace la durée donnée par M6 à certains timers."""
    composer = Banc._composer

    def composer_altere(self):
        cfg = composer(self)
        restants = dict(durees)
        for etape in cfg["script"][M6]["sequence"]:
            if etape.get("action") == "timer.start":
                timer = etape["target"]["entity_id"]
                etape["data"]["duration"] = restants.pop(timer, etape["data"]["duration"])
        assert not restants, "M6 ne démarre plus ce timer : essai négatif sans objet"
        return cfg

    monkeypatch.setattr(Banc, "_composer", composer_altere)


def _temps_restant(echeance, marge):
    """Formule de l'ancien contrat : temps restant, ou le minimum si l'échéance est passée."""
    return (f"{{% set r = (as_timestamp(states('{echeance}')) - as_timestamp(now())) | int %}}"
            f"{{{{ r if r > 0 else (states('{DELAI}') | int + {marge}) * 60 }}}}")


RESTE_ANALYSE = {T_ANALYSE: _temps_restant(ANALYSE, 0)}
RESTE_BLOCAGE = {T_BLOCAGE: _temps_restant(FIN, 1)}


@pytest.mark.parametrize("durees, reouverture, etapes", [
    pytest.param({T_ANALYSE: "00:00:01", T_BLOCAGE: "00:00:01"}, (4, 7), [("m4", 7)],
                 id="deux_timers_a_une_seconde"),
    pytest.param({T_ANALYSE: "00:00:01"}, (4, 7), [("m4", 24)], id="analyse_a_une_seconde"),
    pytest.param({T_BLOCAGE: "00:00:01"}, (4, 7), [("m0", 8), ("m4", 8)],
                 id="blocage_a_une_seconde"),
    pytest.param(RESTE_ANALYSE, (4, 7), [("m4", 24)], id="analyse_sur_le_temps_restant"),
    pytest.param(RESTE_ANALYSE | RESTE_BLOCAGE, (4, 7), [("m4", 17)],
                 id="ancienne_formule_du_contrat"),
    pytest.param(RESTE_BLOCAGE, (60, 70), [("m3", 16), ("m0", 76), ("m4", 76)],
                 id="blocage_sans_minimum"),
])
async def test_une_duree_plus_courte_perd_l_analyse(banc, monkeypatch, durees, reouverture, etapes):
    """Aucune analyse ne suit la refermeture : c'est ce que la règle de M6 évite."""
    _duree_alteree(monkeypatch, durees)
    m = await Maison.apres_m2(banc, 0.6)
    await m.rouvrir(*reouverture)
    await m.b.avancer(hours=4)
    assert m.etapes == etapes
    assert not [e for e in m.etapes if e[0] == "m3" and e[1] >= reouverture[1]]


# -- seule levée hors M4 : la sécurité au redémarrage --------------------

async def test_redemarrage_echeance_depassee_leve_le_blocage(banc):
    """Blocage repris au-delà de son échéance (17) : un redémarrage à 18 le lève, sans analyse."""
    m = await Maison.apres_m2(banc)
    await m.rouvrir(4, 7)
    await m.redemarrer(18)
    assert (m.b.lire(BLOCAGE), m.b.lire(PIPELINE)) == ("off", "off")
    assert (m.b.lire(T_ANALYSE), m.b.lire(T_BLOCAGE)) == ("idle", "idle")
    assert all(m.b.lire(e).endswith("00:00:00") for e in (FIN, ANALYSE))
    await m.b.avancer(hours=4)
    assert m.etapes == []


async def test_redemarrage_avant_l_echeance_reprend_le_blocage(banc):
    """Rien n'est levé au retour : l'analyse et la levée ont lieu aux instants prévus."""
    m = await Maison.apres_m2(banc)
    await m.rouvrir(4, 7)
    await m.redemarrer(10)
    assert (m.b.lire(BLOCAGE), m.b.lire(PIPELINE)) == ("on", "on")
    await m.b.avancer(hours=4)
    assert m.etapes == [("m3", 23), ("m4", 83)]
    assert (m.b.lire(BLOCAGE), m.b.lire(PIPELINE)) == ("off", "off")


async def test_redemarrage_fenetre_ouverte_ne_leve_rien(banc):
    """Échéance dépassée, mais fenêtre encore ouverte au retour."""
    m = await Maison.apres_m2(banc)
    await m.rouvrir(4)
    await m.redemarrer(30, fenetres="on")
    assert (m.b.lire(BLOCAGE), m.b.lire(PIPELINE)) == ("on", "on")
