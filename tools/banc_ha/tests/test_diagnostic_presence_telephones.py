"""Les capteurs de diagnostic par téléphone suivent l'indirection du helper maître.

`binary_sensor.haute_precision_parent_N` reflète `binary_sensor.<tel>_high_accuracy_mode`
du téléphone désigné par `input_text.telephone_parent_N`, et devient indisponible quand
ce capteur n'existe pas ; `binary_sensor.zone_securite_parent_N` projette l'état
« Maison securite » de `person.parent_N`. Aucun consommateur : mesure seule (C58, L9).
"""
import pytest

TEMPLATES = ["system/telephones/diagnostic_presence_telephones.yaml"]
parents = pytest.mark.parametrize("n", ["1", "2"])


@parents
async def test_haute_precision_suit_le_telephone_designe(banc, n):
    b = await banc(templates=TEMPLATES,
                   etats={f"input_text.telephone_parent_{n}": f"telephone_{n}",
                          f"binary_sensor.telephone_{n}_high_accuracy_mode": "off"})
    assert b.lire(f"binary_sensor.haute_precision_parent_{n}") == "off"
    await b.poser(f"binary_sensor.telephone_{n}_high_accuracy_mode", "on")
    assert b.lire(f"binary_sensor.haute_precision_parent_{n}") == "on"
    await b.poser(f"binary_sensor.telephone_{n}_high_accuracy_mode", "off")
    assert b.lire(f"binary_sensor.haute_precision_parent_{n}") == "off"


@parents
async def test_haute_precision_indisponible_sans_capteur(banc, n):
    """Helper vide, ou téléphone dont le capteur n'existe pas : indisponible, jamais `off`."""
    b = await banc(templates=TEMPLATES, etats={f"input_text.telephone_parent_{n}": ""})
    assert b.lire(f"binary_sensor.haute_precision_parent_{n}") == "unavailable"
    await b.poser(f"input_text.telephone_parent_{n}", "telephone_absent")
    assert b.lire(f"binary_sensor.haute_precision_parent_{n}") == "unavailable"


@parents
async def test_changement_de_telephone_suit_le_helper(banc, n):
    b = await banc(templates=TEMPLATES,
                   etats={f"input_text.telephone_parent_{n}": "ancien",
                          "binary_sensor.ancien_high_accuracy_mode": "on",
                          "binary_sensor.nouveau_high_accuracy_mode": "off"})
    assert b.lire(f"binary_sensor.haute_precision_parent_{n}") == "on"
    await b.poser(f"input_text.telephone_parent_{n}", "nouveau")
    assert b.lire(f"binary_sensor.haute_precision_parent_{n}") == "off"


@parents
@pytest.mark.parametrize("etat,attendu", [("Maison securite", "on"), ("home", "off"),
                                          ("Zone approche securite", "off"), ("not_home", "off"),
                                          ("unknown", "unavailable")])
async def test_zone_securite_projette_person(banc, n, etat, attendu):
    b = await banc(templates=TEMPLATES, etats={f"person.parent_{n}": etat})
    assert b.lire(f"binary_sensor.zone_securite_parent_{n}") == attendu
