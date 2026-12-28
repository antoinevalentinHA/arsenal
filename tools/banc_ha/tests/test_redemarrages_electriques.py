"""Redémarrages électriques : aucun appel ni aucun tir perdu, aucun succès annoncé à tort.

Le script partagé, les deux automatisations de station, l'escalade du pont de
volets et sa chaîne de relance sont ceux du dépôt. Seules les prises (ordres et
états) et les preuves de panne sont simulées.
"""
from datetime import timedelta

import pytest
from homeassistant.exceptions import HomeAssistantError

ENFANTS, JEUX, PALIER = ("switch.prise_chambre_enfants", "switch.prise_salle_de_jeux",
                         "switch.prise_palier")
DIAG = {ENFANTS: "sensor.diagnostic_netatmo_enfants",
        JEUX: "sensor.diagnostic_netatmo_salle_de_jeux"}
SECTEUR = "binary_sensor.panne_secteur_en_cours"
STABLE = "input_boolean.systeme_stable"
INDISPO = "binary_sensor.indisponibilite_franche_homekit_prise_control"
ECHEC = "binary_sensor.echec_configuration_homekit_prise_control"
COMPTEUR = "input_number.homekit_prise_control_reload_tentatives"
TITRE = {ENFANTS: ("🔧 Netatmo – Redémarrage", "🔧 Netatmo – Redémarrage non confirmé"),
         PALIER: ("🔌 Pont iDiamant — power-cycle", "🔌 Pont iDiamant — power-cycle non confirmé")}


def _prises(b, *, perdu=None, fois=99):
    """Prises qui obéissent, sauf aux `fois` premiers ordres `perdu` (`"on"` ou `"off"`)."""
    ordres = []

    def _ordre(valeur):
        def _effet(appel):
            prise = appel.data["entity_id"]
            prise = prise if isinstance(prise, str) else prise[0]
            ordres.append((prise, valeur))
            if valeur != perdu or ordres.count((prise, valeur)) > fois:
                b.etat(prise, valeur)
        return _effet

    b.simuler("switch.turn_on", _ordre("on"))
    b.simuler("switch.turn_off", _ordre("off"))
    b.simuler("script.notification_envoyer")
    b.simuler("system_log.write")
    return ordres


async def _stations(banc, **prises):
    b = await banc(automatisations=["10160000000007", "10160000000008"], scripts=["reboot_netatmo"],
                   etats={SECTEUR: "off", "binary_sensor.acces_externe": "on",
                          ENFANTS: "on", JEUX: "on", **dict.fromkeys(DIAG.values(), "ok")})
    ordres = _prises(b, **prises)
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.avancer(minutes=5)
    return b, ordres


async def _pont(banc, *, chaine=False, etats=None, **prises):
    """Escalade au bord du palier (1 tentative), ou avec sa vraie chaîne de relance."""
    b = await banc(automatisations=["10120000000030"] + ["10120000000029"] * chaine,
                   scripts=["reboot_netatmo", "resilience_integration_recover"],
                   etats={SECTEUR: "off", PALIER: "on", INDISPO: "off", ECHEC: "off",
                          "binary_sensor.retour_ok_homekit_prise_control": "off",
                          "sensor.homekit_prise_control_age_donnees": "3", **(etats or {})})
    ordres = _prises(b, **prises)
    await b.avancer(minutes=11)  # prise en service depuis plus de 10 min
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    if not chaine:
        await b.poser(INDISPO, "on")
        await _tentatives(b, 1)
    return b, ordres


async def _tentatives(b, *valeurs):
    for v in valeurs:
        await b.appeler("input_number.set_value", {"entity_id": COMPTEUR, "value": v})
        await b.avancer(minutes=20)


def _coupures(ordres, prise):
    return ordres.count((prise, "off"))


# --- File d'attente ---------------------------------------------------------

@pytest.mark.parametrize("depart", ["transition", "rattrapage"])
async def test_deux_stations_muettes_au_meme_instant(banc, depart):
    b, ordres = await _stations(banc)
    if depart == "transition":
        for diag in DIAG.values():
            b.etat(diag, "muet_ping_ko")
    else:  # les deux silences sont nés pendant une campagne réseau, levée ensuite
        await b.appeler("input_boolean.turn_on", {"entity_id": "input_boolean.reboot_box_en_cours"})
        for diag in DIAG.values():
            await b.poser(diag, "muet_ping_ko")
        await b.avancer(hours=1)
        assert ordres == []
        await b.appeler("input_boolean.turn_off", {"entity_id": "input_boolean.reboot_box_en_cours"})
    await b.avancer(minutes=40)
    premiere, seconde = ordres[0][0], ordres[-1][0]
    assert {premiere, seconde} == {ENFANTS, JEUX}
    assert ordres == [(premiere, "off"), (premiere, "on"), (seconde, "off"), (seconde, "on")]
    assert b.notifications() == [TITRE[ENFANTS][0]] * 2


async def test_station_seule_inchangee(banc):
    """Une coupure, un rallumage, un seul message ; aucune relance ensuite."""
    b, ordres = await _stations(banc)
    await b.poser(DIAG[ENFANTS], "muet_ping_ko")
    await b.avancer(hours=20)
    assert ordres == [(ENFANTS, "off"), (ENFANTS, "on")]
    assert b.notifications() == [TITRE[ENFANTS][0]]
    message = b.liste("script.notification_envoyer")[0].data["message"]
    assert " ".join(message.split()) == ("Station Netatmo chambre Enfants redémarrée après "
                                         "détection d'une station muette sans ping.")


# --- Message selon le cycle constaté ----------------------------------------

@pytest.mark.parametrize("perdu,etat,rallumages", [("on", "off", 5), ("off", "on", 1)])
async def test_ordre_perdu_signale(banc, perdu, etat, rallumages):
    """Cinq rallumages ou une coupure sans effet : plus aucun ordre, message exact."""
    b, ordres = await _stations(banc, perdu=perdu)
    await b.poser(DIAG[ENFANTS], "muet_ping_ko")
    await b.avancer(hours=30)
    assert ordres == [(ENFANTS, "off")] + [(ENFANTS, "on")] * rallumages
    assert b.lire(ENFANTS) == etat
    assert b.notifications() == [TITRE[ENFANTS][1]]
    message = b.liste("script.notification_envoyer")[0].data["message"]
    assert f"redémarrage non confirmé, prise à vérifier (état : {etat})" in " ".join(message.split())


# --- Rallumage réaffirmé ----------------------------------------------------

@pytest.mark.parametrize("fois", [1, 4])
async def test_rallumage_perdu_repare_en_silence(banc, fois):
    """La prise finit rallumée ; un seul message, celui d'un redémarrage normal."""
    b, ordres = await _stations(banc, perdu="on", fois=fois)
    await b.poser(DIAG[ENFANTS], "muet_ping_ko")
    await b.avancer(minutes=2)
    attendus = [(ENFANTS, "off")] + [(ENFANTS, "on")] * (fois + 1)
    assert (b.lire(ENFANTS), ordres) == ("on", attendus)
    await b.avancer(hours=30)
    assert (b.lire(ENFANTS), ordres) == ("on", attendus)
    assert b.notifications() == [TITRE[ENFANTS][0]]
    assert b.compte("system_log.write") == 0


async def test_rallumage_en_erreur_repare(banc):
    """Un service en erreur (courtier injoignable) ne laisse pas la prise éteinte."""
    b, ordres = await _stations(banc)

    def _erreur_puis_ordre(appel):
        ordres.append((ENFANTS, "on"))
        if len(ordres) < 4:
            raise HomeAssistantError("courtier MQTT injoignable")
        b.etat(ENFANTS, "on")

    b.simuler("switch.turn_on", _erreur_puis_ordre)
    await b.poser(DIAG[ENFANTS], "muet_ping_ko")
    await b.avancer(minutes=2)
    assert ordres == [(ENFANTS, "off")] + [(ENFANTS, "on")] * 3
    assert (b.lire(ENFANTS), b.notifications()) == ("on", [TITRE[ENFANTS][0]])


async def test_deux_stations_et_rallumage_perdu(banc):
    """La file attend la fin des rallumages de la première prise."""
    b, ordres = await _stations(banc, perdu="on", fois=2)
    for diag in DIAG.values():
        b.etat(diag, "muet_ping_ko")
    await b.avancer(minutes=5)
    premiere, seconde = ordres[0][0], ordres[-1][0]
    assert {premiere, seconde} == {ENFANTS, JEUX}
    assert ordres == [(p, v) for p in (premiere, seconde) for v in ("off", "on", "on", "on")]
    assert b.notifications() == [TITRE[ENFANTS][0]] * 2


@pytest.mark.parametrize("secondes", [1, 5, 12, 25, 45])
async def test_prise_eteinte_a_la_main_dans_la_file(banc, secondes):
    """La première prise peine à se rallumer ; la seconde, éteinte entre-temps, le reste."""
    b, ordres = await _stations(banc, perdu="on")
    for diag in (DIAG[ENFANTS], DIAG[JEUX]):
        await b.poser(diag, "muet_ping_ko")
    await b.avancer(seconds=secondes)
    await b.poser(JEUX, "off")
    await b.avancer(hours=30)
    assert (b.lire(JEUX), [o for o in ordres if o[0] == JEUX]) == ("off", [])


async def test_pont_prise_deja_eteinte(banc):
    """Comportement du pont inchangé : une prise trouvée éteinte est rallumée."""
    b, ordres = await _pont(banc, etats={PALIER: "off"})
    await _tentatives(b, 2, 3)
    assert (b.lire(PALIER), _coupures(ordres, PALIER)) == ("on", 1)


async def test_prise_eteinte_a_la_main_ensuite(banc):
    """Une fois la prise vue allumée, Arsenal ne la rallume plus."""
    b, ordres = await _stations(banc, perdu="on", fois=1)
    await b.poser(DIAG[ENFANTS], "muet_ping_ko")
    await b.avancer(minutes=1)
    assert b.lire(ENFANTS) == "on"
    avant = list(ordres)
    await b.poser(ENFANTS, "off")
    await b.avancer(hours=30)
    assert (b.lire(ENFANTS), ordres) == ("off", avant)


async def test_pont_rallumage_perdu(banc):
    """Pont de volets : rallumé au troisième ordre, un seul tir dans l'épisode."""
    b, ordres = await _pont(banc, perdu="on", fois=2)
    await _tentatives(b, 2, 3, 4, 5)
    assert ordres == [(PALIER, "off")] + [(PALIER, "on")] * 3
    assert (b.lire(PALIER), b.notifications()) == ("on", [TITRE[PALIER][0]])


# --- Escalade du pont de volets ---------------------------------------------

async def test_escalade_nominale_inchangee(banc):
    """Vraie chaîne : coupure à la 2e relance, aucune autre jusqu'au plafond."""
    b, ordres = await _pont(banc, chaine=True)
    await b.poser(INDISPO, "on")
    await b.avancer(minutes=5)
    assert (b.lire(COMPTEUR), ordres) == ("1.0", [])
    await b.avancer(minutes=15)
    assert (b.lire(COMPTEUR), ordres) == ("2.0", [(PALIER, "off"), (PALIER, "on")])
    await b.avancer(hours=30)
    assert (b.lire(COMPTEUR), _coupures(ordres, PALIER)) == ("5.0", 1)
    assert b.notifications().count(TITRE[PALIER][0]) == 1


@pytest.mark.parametrize("garde,faux,vrai", [
    (PALIER, "unavailable", "on"), (SECTEUR, "unavailable", "off")])
async def test_garde_fausse_au_palier(banc, garde, faux, vrai):
    """Vraie chaîne : garde levée après deux autres tentatives, un seul tir."""
    b, ordres = await _pont(banc, chaine=True, etats={garde: faux})
    await b.poser(INDISPO, "on")
    await b.avancer(minutes=75)
    assert (b.lire(COMPTEUR), ordres) == ("4.0", [])
    assert TITRE[PALIER][0] not in b.notifications(), "aucun redémarrage n'a eu lieu"
    await b.poser(garde, vrai)
    await b.avancer(hours=30)
    assert ordres == [(PALIER, "off"), (PALIER, "on")]
    assert b.notifications().count(TITRE[PALIER][0]) == 1


async def test_garde_intermittente_un_seul_tir(banc):
    b, ordres = await _pont(banc, etats={SECTEUR: "on"})
    await _tentatives(b, 2)
    for etat in ("off", "on", "off", "on", "off"):
        await b.poser(SECTEUR, etat)
        await b.avancer(minutes=10)
    await _tentatives(b, 3, 4, 5)
    assert _coupures(ordres, PALIER) == 1


async def test_pont_revenu_pendant_l_attente(banc):
    """Aucune coupure d'un pont sain ; un épisode ouvert aussitôt après a son tir."""
    b, ordres = await _pont(banc, etats={PALIER: "unavailable"})
    await _tentatives(b, 2)
    await b.poser(INDISPO, "off")
    await b.poser(PALIER, "on")
    await b.avancer(hours=1)
    assert ordres == []
    for valeur in (0, 1):  # retour constaté, puis nouvel incident sans délai
        await b.appeler("input_number.set_value", {"entity_id": COMPTEUR, "value": valeur})
    await b.poser(INDISPO, "on")
    assert ordres == []
    await _tentatives(b, 2, 3)
    assert ordres == [(PALIER, "off"), (PALIER, "on")]


@pytest.mark.parametrize("fin", ["plafond", "24 h"])
async def test_attente_bornee(banc, fin):
    """Plafond atteint (épisode terminé, R-PONT-4) ou 24 h écoulées : plus de tir."""
    b, ordres = await _pont(banc, etats={PALIER: "unavailable"})
    await _tentatives(b, 2)
    if fin == "plafond":
        await _tentatives(b, 3, 4, 5)
    else:
        await b.avancer(hours=24)
    await b.poser(PALIER, "on")
    await b.avancer(hours=2)
    assert (ordres, b.notifications()) == ([], [])


async def test_prise_revenue_avec_le_pont(banc):
    """Prise privée de courant : le pont redémarre avec elle, il n'est pas coupé."""
    b, ordres = await _pont(banc, etats={PALIER: "unavailable"})
    await _tentatives(b, 2)
    await b.poser(PALIER, "on")
    await b.avancer(minutes=6)  # une minute de redémarrage, 5 min d'observation
    await b.poser(INDISPO, "off")
    await b.avancer(hours=2)
    assert ordres == []


async def test_prise_revenue_pont_toujours_fige(banc):
    """10 min après le retour de la prise, l'incident dure : un tir, un seul."""
    b, ordres = await _pont(banc, etats={PALIER: "unavailable"})
    await _tentatives(b, 2)
    await b.poser(PALIER, "on")
    await b.avancer(minutes=9)
    assert ordres == []
    await b.avancer(hours=2)
    assert ordres == [(PALIER, "off"), (PALIER, "on")]
    assert b.notifications() == [TITRE[PALIER][0]]


async def test_coupure_perdue_prise_revenue(banc):
    """L'ordre `off` se perd et la prise repasse d'`unavailable` à `on` : non confirmé."""
    b, ordres = await _pont(banc, etats={PALIER: "unavailable"})
    await _tentatives(b, 2)

    def _off_perdu(_appel):
        ordres.append((PALIER, "off"))
        b.etat(PALIER, "unavailable")

    b.simuler("switch.turn_off", _off_perdu)
    await b.poser(PALIER, "on")
    await b.avancer(minutes=30)
    assert ordres == [(PALIER, "off"), (PALIER, "on")]
    assert b.lire(PALIER) == "on"
    assert b.notifications() == [TITRE[PALIER][1]]


async def test_attente_et_rechargement(banc):
    """Un rechargement qui ne modifie pas ce bloc conserve l'attente."""
    b, ordres = await _pont(banc, etats={PALIER: "unavailable"})
    await _tentatives(b, 2)
    await b.recharger("automation")
    await b.poser(PALIER, "on")
    await b.avancer(minutes=15)
    assert _coupures(ordres, PALIER) == 1


async def test_redemarrage_pendant_l_attente(banc):
    """Limite connue : l'attente ne survit pas à un arrêt ; aucun tir en double."""
    b, ordres = await _pont(banc, etats={PALIER: "unavailable"})
    await _tentatives(b, 2)
    await b.redemarrer(arret=timedelta(minutes=2),
                       etats={SECTEUR: "off", PALIER: "on", INDISPO: "on", ECHEC: "off"})
    await _tentatives(b, 3, 4, 5)
    assert _coupures(ordres, PALIER) == 0
