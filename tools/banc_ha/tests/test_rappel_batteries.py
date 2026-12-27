"""Batterie faible : une notification par jour tant que la pile n'est pas changée.

Capteurs, automatisations et script réels ; seuls le niveau d'une pile et
l'envoi mobile sont simulés.
"""
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError
from homeassistant.util import dt as dt_util

PILE = "sensor.contact_garage_1_battery"
COMPTEUR = "sensor.batteries_faibles"
VERROU = "input_boolean.batteries_notifiees"
ENVOI = "script.notification_envoyer"


async def _jusqua(b, heure, minute=0):
    """Avance jusqu'à la prochaine heure locale donnée."""
    local = dt_util.as_local(b.maintenant)
    cible = local.replace(hour=heure, minute=minute, second=0, microsecond=0)
    if cible <= local:
        cible += timedelta(days=1)
    await b.avancer(cible - local, pas_max=600)


async def _maison(banc, niveau="80", envoi=None):
    b = await banc(automatisations=["10120000000001", "10120000000002"],
                   scripts=["notification_batteries_faibles"],
                   templates=["system/batteries"], etats={PILE: niveau})
    b.simuler(ENVOI, envoi)
    await _jusqua(b, 12)
    return b


async def _releves(b, nombre):
    """Notifications parties entre deux relevés, faits chaque jour à 23:59."""
    comptes = []
    for _ in range(nombre):
        avant = b.compte(ENVOI)
        await _jusqua(b, 23, 59)
        comptes.append(b.compte(ENVOI) - avant)
    return comptes


async def _par_jour(b, jours):
    """Notifications de chacun des jours suivants, le jour en cours exclu."""
    await _jusqua(b, 23, 59)
    return await _releves(b, jours)


async def test_detection_immediate_inchangee(banc):
    b = await _maison(banc)
    await b.poser(PILE, "9")
    assert (b.lire(COMPTEUR), b.lire(VERROU), b.compte(ENVOI)) == ("1", "on", 1)
    await _jusqua(b, 23, 59)
    assert b.compte(ENVOI) == 1


async def test_pile_faible_constante(banc):
    b = await _maison(banc)
    await b.poser(PILE, "9")
    assert await _par_jour(b, 7) == [1] * 7


async def test_rappel_a_heure_fixe_et_arret_apres_remplacement(banc):
    b = await _maison(banc)
    await b.poser(PILE, "9")
    await _jusqua(b, 8, 29)
    assert b.compte(ENVOI) == 1, "aucun rappel la nuit"
    await _jusqua(b, 8, 31)
    assert b.compte(ENVOI) == 2
    await b.poser(PILE, "100")
    assert await _par_jour(b, 3) == [0, 0, 0]


async def test_niveau_fluctuant_une_seule_fois_par_jour(banc):
    """Le compteur varie de jour comme de nuit : le rappel ne double jamais l'envoi."""
    b = await _maison(banc)
    await _jusqua(b, 23, 59)
    for _ in range(3):
        avant = b.compte(ENVOI)
        for heure in (3, 7, 10, 15, 23):
            await _jusqua(b, heure)
            await b.poser(PILE, "80" if b.lire(COMPTEUR) == "1" else "9")
        assert b.compte(ENVOI) - avant == 1


async def test_aucune_pile_faible(banc):
    b = await _maison(banc)
    assert await _par_jour(b, 3) == [0, 0, 0]


async def test_pile_muette(banc):
    """Un niveau indisponible n'est pas une batterie critique (contrat)."""
    b = await _maison(banc)
    await b.poser(PILE, "9")
    await b.poser(PILE, "unavailable")
    assert await _par_jour(b, 2) == [0, 0]


async def test_envoi_en_erreur_repris_le_lendemain(banc):
    pannes = [True]

    def envoi(_appel):
        if pannes:
            pannes.pop()
            raise HomeAssistantError("service mobile indisponible")

    b = await _maison(banc, envoi=envoi)
    await b.poser(PILE, "9")
    assert b.lire(VERROU) == "off", "un envoi manqué ne pose pas le verrou"
    assert await _par_jour(b, 2) == [1, 1]


@pytest.mark.parametrize("heure,attendu", [
    ((3, 0), [1, 1]),     # redémarrage la nuit : aucun rappel perdu
    ((8, 25), [0, 1]),    # arrêté à l'heure du rappel : repris le lendemain
    ((23, 55), [0, 1]),   # arrêté à minuit : verrou levé la nuit suivante
])
async def test_redemarrage(banc, heure, attendu):
    b = await _maison(banc)
    await b.poser(PILE, "9")
    await _jusqua(b, *heure)
    await b.redemarrer(arret=timedelta(minutes=10), etats={PILE: "9"})
    b.simuler(ENVOI)
    assert b.compte(ENVOI) == 1, "le redémarrage ne notifie rien par lui-même"
    assert await _releves(b, 2) == attendu
