"""Toute commande Companion part en priorité FCM haute.

Sans `priority: high` et `ttl: 0`, Android peut différer la remise d'un message
jusqu'à l'allumage de l'écran (documentation Companion, notifications critiques) :
la haute précision demandée à l'approche arrive alors après la porte. Le YAML réel
des scripts Core Mobile est chargé ; les services de notification sont simulés.
"""
import pytest

HELPERS = {
    "input_text.telephone_parent_1_notify": "notify.mobile_app_telephone_un",
    "input_text.telephone_parent_2_notify": "notify.mobile_app_telephone_deux",
}
SCRIPTS = ["mobile_high_accuracy_on", "mobile_high_accuracy_off", "mobile_update_sensors"]
COMMANDES = [
    ("mobile_high_accuracy_on", "command_high_accuracy_mode", "turn_on"),
    ("mobile_high_accuracy_off", "command_high_accuracy_mode", "turn_off"),
    ("mobile_update_sensors", "command_update_sensors", None),
]


async def _monter(banc):
    b = await banc(scripts=SCRIPTS, etats=HELPERS)
    for svc in HELPERS.values():
        b.simuler(svc)
    return b


@pytest.mark.parametrize("script,message,commande", COMMANDES)
@pytest.mark.parametrize("cible,svc", list(HELPERS.items()))
async def test_commande_prioritaire(banc, script, message, commande, cible, svc):
    b = await _monter(banc)
    await b.appeler(f"script.{script}", {"cible": cible})
    appels = b.liste(svc)
    assert len(appels) == 1, "une commande, vers le seul téléphone ciblé"
    assert appels[0].data["message"] == message
    donnees = appels[0].data["data"]
    assert (donnees.get("priority"), donnees.get("ttl")) == ("high", 0)
    if commande:
        assert donnees["command"] == commande
    autres = [s for s in HELPERS.values() if s != svc]
    assert all(b.compte(s) == 0 for s in autres), "l'autre téléphone n'est pas sollicité"


@pytest.mark.parametrize("script", SCRIPTS)
async def test_cible_invalide_n_envoie_rien(banc, script):
    """Un helper vide ou sans service notify ne produit aucune commande (garde-fou conservé)."""
    b = await _monter(banc)
    b.etat("input_text.telephone_parent_2_notify", "")
    await b.appeler(f"script.{script}", {"cible": "input_text.telephone_parent_2_notify"})
    assert all(b.compte(s) == 0 for s in HELPERS.values())
