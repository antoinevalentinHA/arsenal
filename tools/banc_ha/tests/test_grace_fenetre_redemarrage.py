"""Fenêtre restée ouverte pendant un redémarrage de Home Assistant.

Le marqueur de grâce échue est remis à `off` au démarrage et la fenêtre déjà
ouverte ne produit aucun passage off → on. Une grâce complète doit être relancée
à la stabilisation du système, sans quoi l'ouverture n'est plus jamais qualifiée
et la climatisation peut démarrer fenêtre ouverte. Le chauffage, lui, reste réduit
par l'épisode d'aération, qui survit au redémarrage.
"""
from datetime import timedelta

import pytest

STABLE = "input_boolean.systeme_stable"
QUALIFIEE = "binary_sensor.fenetre_ouverte_maison_avec_delai"
COOL = "binary_sensor.autorisation_clim_cool"
CONTEXTE_CLIM = {
    "sensor.temperature_jardin": 30,
    "binary_sensor.clim_blocage_aeration_etage_reel": "off",
    "binary_sensor.clim_blocage_horaire_reel": "off",
    "binary_sensor.clim_veto_absence_vacances": "off",
}

SEJOUR = {
    "fenetre": "binary_sensor.contact_brut_sejour_1",
    "contact": "binary_sensor.contact_sejour",
    "timer": "timer.fenetre_sejour_ouverte_grace",
    "marqueur": "input_boolean.sejour_grace_echue",
    "delai": "input_number.delai_ouverture_sejour",
}
PARENTS = {
    "fenetre": "binary_sensor.contact_chambre_parents_gauche",
    "contact": "binary_sensor.contact_chambre_parents",
    "timer": "timer.fenetre_chambre_parents_grace",
    "marqueur": "input_boolean.chambre_parents_grace_echue",
    "delai": "input_number.delai_ouverture_chambre_parents",
}
FERMEES = {
    "binary_sensor.contact_brut_sejour_1": "off",
    "binary_sensor.contact_chambre_parents_gauche": "off",
    "binary_sensor.contact_chambre_parents_milieu": "off",
    "binary_sensor.contact_chambre_parents_droite": "off",
}
PIECES = pytest.mark.parametrize("piece", [SEJOUR, PARENTS], ids=["sejour", "chambre_parents"])


async def _maison(banc):
    b = await banc(
        automatisations=[
            "10120000000018",
            "10170000000005", "10170000000006", "10170000000011", "10170000000012",
            "10170000000007", "10170000000008", "10170000000013", "10170000000014"],
        scripts=["timer_ouverture_sejour_start", "timer_ouverture_chambre_parents_start"],
        templates=["ouvertures/capteurs_base.yaml", "ouvertures/capteurs_agreges.yaml",
                   "ouvertures/delai/sejour.yaml", "ouvertures/delai/chambre_parents.yaml",
                   "ouvertures/delai/etage.yaml", "ouvertures/delai/global.yaml",
                   "climatisation/autorisation/cool.yaml"],
        etats={**FERMEES, **CONTEXTE_CLIM})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.appeler("input_number.set_value", {
        "entity_id": "input_number.clim_seuil_temperature_exterieure_minimum", "value": 20})
    for piece in (SEJOUR, PARENTS):
        await b.appeler("input_number.set_value", {"entity_id": piece["delai"], "value": 30})
    assert b.lire(COOL) == "on"
    return b


async def _ouvrir(b, piece):
    await b.poser(piece["fenetre"], "on")
    await b.avancer(minutes=10)
    assert (b.lire(piece["marqueur"]), b.lire(QUALIFIEE), b.lire(COOL)) == ("on", "on", "off")


async def _redemarrer(b, piece, etat="on"):
    await b.redemarrer(arret=timedelta(seconds=30),
                       etats={**FERMEES, **CONTEXTE_CLIM, piece["fenetre"]: etat})


@PIECES
async def test_fenetre_restee_ouverte_de_nouveau_qualifiee(banc, piece):
    """Le refroidissement reste interdit fenêtre ouverte après un redémarrage."""
    b = await _maison(banc)
    await _ouvrir(b, piece)
    await _redemarrer(b, piece)
    await b.avancer(minutes=5)
    assert (b.lire(piece["contact"]), b.lire(piece["marqueur"])) == ("on", "on")
    assert (b.lire(QUALIFIEE), b.lire(COOL)) == ("on", "off")


@PIECES
async def test_grace_complete_apres_la_stabilisation(banc, piece):
    """`idle` ne vaut jamais fin de grâce : la qualification attend le timer."""
    b = await _maison(banc)
    await _ouvrir(b, piece)
    await _redemarrer(b, piece)
    await b.avancer(seconds=40)
    assert (b.lire(STABLE), b.lire(piece["timer"])) == ("off", "idle")
    await b.avancer(seconds=10)
    assert (b.lire(STABLE), b.lire(piece["timer"])) == ("on", "active")
    assert (b.lire(piece["marqueur"]), b.lire(QUALIFIEE)) == ("off", "off")
    await b.avancer(seconds=35)
    assert (b.lire(piece["marqueur"]), b.lire(QUALIFIEE)) == ("on", "on")


@PIECES
async def test_fermeture_pendant_la_grace_reprise(banc, piece):
    b = await _maison(banc)
    await _ouvrir(b, piece)
    await _redemarrer(b, piece)
    await b.avancer(seconds=55)
    assert b.lire(piece["timer"]) == "active"
    await b.poser(piece["fenetre"], "off")
    await b.avancer(minutes=5)
    assert (b.lire(piece["timer"]), b.lire(piece["marqueur"])) == ("idle", "off")
    assert (b.lire(QUALIFIEE), b.lire(COOL)) == ("off", "on")


@pytest.mark.parametrize("retour", ["on", "off"])
@PIECES
async def test_contact_absent_au_demarrage(banc, piece, retour):
    """Contact revenu après la stabilisation : son état réel décide."""
    b = await _maison(banc)
    await _ouvrir(b, piece)
    await _redemarrer(b, piece, "unavailable")
    await b.avancer(minutes=2)
    await b.poser(piece["fenetre"], retour)
    await b.avancer(minutes=2)
    assert (b.lire(piece["marqueur"]), b.lire(QUALIFIEE)) == (retour, retour)


@PIECES
async def test_deux_redemarrages_de_suite(banc, piece):
    b = await _maison(banc)
    await _ouvrir(b, piece)
    for tour in (1, 2):
        await _redemarrer(b, piece)
        await b.avancer(minutes=5)
        assert b.lire(QUALIFIEE) == "on", tour


@PIECES
async def test_fenetre_fermee_aucune_grace_au_demarrage(banc, piece):
    b = await _maison(banc)
    await _redemarrer(b, piece, "off")
    for _ in range(12):
        await b.avancer(seconds=10)
        assert (b.lire(piece["timer"]), b.lire(piece["marqueur"])) == ("idle", "off")
    assert (b.lire(QUALIFIEE), b.lire(COOL)) == ("off", "on")


@PIECES
async def test_stabilisation_hors_redemarrage_sans_effet(banc, piece):
    """Marqueur déjà levé : `systeme_stable` ne relance pas la grâce."""
    b = await _maison(banc)
    await _ouvrir(b, piece)
    await b.appeler("input_boolean.turn_off", {"entity_id": STABLE})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    await b.avancer(seconds=5)
    assert (b.lire(piece["timer"]), b.lire(QUALIFIEE)) == ("idle", "on")


@PIECES
async def test_ouverture_normale_inchangee(banc, piece):
    """Grâce de 30 s, puis qualification ; une ouverture brève n'est pas qualifiée."""
    b = await _maison(banc)
    await b.poser(piece["fenetre"], "on")
    await b.avancer(seconds=25)
    assert (b.lire(piece["timer"]), b.lire(QUALIFIEE)) == ("active", "off")
    await b.poser(piece["fenetre"], "off")
    await b.avancer(minutes=2)
    assert b.lire(QUALIFIEE) == "off"
    await _ouvrir(b, piece)
    await b.poser(piece["fenetre"], "off")
    await b.avancer(seconds=5)
    assert (b.lire(piece["marqueur"]), b.lire(QUALIFIEE), b.lire(COOL)) == ("off", "off", "on")


# -- chaîne complète : capteurs Zigbee redondants, aération, chauffage, climatisation --

CLIM = "climate.clim"
CHAUFFAGE = "sensor.chauffage_mode_calcule"
# Pièce : capteurs matériels de la fenêtre ouverte (deux quand ils sont redondants).
OUVRANTS = {
    "sejour": ["binary_sensor.contact_brut_sejour_1"],
    "sejour_redondant": [f"binary_sensor.contact_sejour_3_{n}" for n in (1, 2)],
    "chambre_parents": [f"binary_sensor.contact_chambre_parents_gauche_{n}" for n in (1, 2)],
}
MATERIELS_FERMES = {f"binary_sensor.contact_brut_sejour_{n}": "off" for n in (1, 2, 4)} | {
    f"binary_sensor.contact_{ouvrant}_{n}": "off" for n in (1, 2)
    for ouvrant in ("sejour_3", "chambre_parents_gauche", "chambre_parents_milieu",
                    "chambre_parents_droite")}
CONTEXTE = {
    **{e: v for e, v in CONTEXTE_CLIM.items() if "aeration_etage" not in e},
    "binary_sensor.besoin_clim_cool": "on",
    "binary_sensor.clim_seuil_extinction_cool_atteint": "off",
    "binary_sensor.presence_famille_unifiee": "on", "binary_sensor.vacances_actives": "off",
    "binary_sensor.coupure_secteur": "off", "sensor.chauffage_autorisation_cible": "comfort",
}


def _climatiseur(b, unite):
    def regler(mode):
        unite["mode"] = mode
        b.etat(CLIM, mode, {"temperature": 25})
        b.etat("switch.clim_power", "off" if mode == "off" else "on")
    b.simuler("switch.turn_on", lambda a: b.etat("switch.clim_power", "on"))
    b.simuler("switch.turn_off", lambda a: regler("off"))
    b.simuler("climate.set_hvac_mode", lambda a: regler(a.data["hvac_mode"]))
    b.simuler("climate.turn_off", lambda a: regler("off"))
    b.simuler("script.notification_envoyer")
    b.simuler("script.notification_envoyer_avance")


@pytest.mark.parametrize("retard", [0, 30, 300], ids=lambda s: f"capteurs_{s}s")
@pytest.mark.parametrize("piece", OUVRANTS)
async def test_climatisation_arretee_et_chauffage_reduit(banc, piece, retard):
    """Fenêtre ouverte avant l'arrêt ; les capteurs reviennent `retard` s après le démarrage."""
    unite = {"mode": "off"}
    machine = lambda: {CLIM: (unite["mode"], {"temperature": 25}),  # noqa: E731
                       "switch.clim_power": "off" if unite["mode"] == "off" else "on"}
    b = await banc(
        automatisations=[
            "10120000000018", "10170000000015", "10170000000009",
            "10170000000005", "10170000000006", "10170000000011", "10170000000012",
            "10170000000007", "10170000000008", "10170000000013", "10170000000014",
            "10010000000022", "10010000000023", "10010000000024", "10010000000030",  # aération
            "10030000000101", "10030000000105", "10030000000106", "10030000000108",
            "10030000000111", "10030000000114", "10030000000116"],  # climatisation
        scripts="*",
        templates=[f"ouvertures/{f}.yaml" for f in (
            "capteurs_base", "capteurs_redondants", "capteurs_agreges", "delai/sejour",
            "delai/chambre_parents", "delai/etage", "delai/global", "global/fenetres",
            "ouverture_qualifiee_maison", "fermeture_fenetres_stable")]
        + [f"climatisation/{f}.yaml" for f in (
            "autorisation/cool", "blocages/blocage_aeration_etage_reel", "decision/mode",
            "decision/mode_commande", "decision/mode_target", "coherence/incoherence_decision",
            "besoin/cool_admissible", "besoin/dry_admissible", "besoin/heat_admissible")]
        + ["chauffage/diagnostic/mode.yaml", "system/panne_secteur_en_cours.yaml"],
        etats={**MATERIELS_FERMES, **CONTEXTE, **machine()})
    _climatiseur(b, unite)
    await b.appeler("input_boolean.turn_on", {
        "entity_id": [STABLE, "input_boolean.blocage_chauffage_aeration_active"]})
    await b.appeler("input_select.select_option", {
        "entity_id": "input_select.clim_titulaire_autorite", "option": "automatique"})
    for nom, valeur in (("clim_seuil_temperature_exterieure_minimum", 20),
                        ("delai_ouverture_sejour", 90), ("delai_ouverture_chambre_parents", 90)):
        await b.appeler("input_number.set_value",
                        {"entity_id": f"input_number.{nom}", "value": valeur})
    for capteur in OUVRANTS[piece]:
        await b.poser(capteur, "on")
        await b.avancer(seconds=1)
    await b.avancer(minutes=10)
    assert (b.lire(QUALIFIEE), b.lire(CHAUFFAGE), unite["mode"]) == ("on", "Eco", "off")

    ouverts = {**MATERIELS_FERMES, **{c: "on" for c in OUVRANTS[piece]}}
    absents = dict.fromkeys(ouverts, "unavailable")
    commandes = b.compte("climate.set_hvac_mode")
    await b.redemarrer(arret=timedelta(minutes=2), etats={
        **CONTEXTE, **machine(), **(absents if retard else ouverts)})
    _climatiseur(b, unite)
    if retard:
        await b.avancer(seconds=retard)
        for capteur, etat in ouverts.items():
            await b.poser(capteur, etat)
    for _ in range(30):
        await b.avancer(minutes=1)
        assert (b.lire(CHAUFFAGE), unite["mode"]) == ("Eco", "off")
    assert b.compte("climate.set_hvac_mode") == commandes
    assert b.lire(QUALIFIEE) == "on"
    assert b.notifications() == []

    for capteur in OUVRANTS[piece]:
        await b.poser(capteur, "off")
    await b.avancer(minutes=10)
    assert unite["mode"] == "cool", "la fermeture rend la main à la climatisation"
