# Banc d'essai Home Assistant simulé

Charge le YAML réel du dépôt dans un cœur Home Assistant (moteur, chargeur et schémas d'origine), puis rejoue des pannes, des redémarrages et des rechargements. L'horloge est pilotée : 72 heures passent en quelques secondes.

## Ce que le banc prouve, et ce qu'il ne prouve pas

- **Il prouve** le comportement du YAML versionné dans le moteur Home Assistant épinglé par `requirements.txt`.
- **Il ne prouve pas** ce qui est déployé, ni le matériel, le réseau ou les intégrations. Les services externes (`mqtt.publish`, `switch.turn_on`, rechargement d'intégration…) sont enregistrés, jamais exécutés. Leur effet est à simuler dans l'essai.

Un essai vert est une preuve **simulée**. Il ne remplace pas la validation terrain d'un chantier ([`solvabilite_probatoire.md`](../../00_documentation_arsenal/architecture/03_doctrines/solvabilite_probatoire.md)).

## Lancer

```bash
python3.14 -m venv /tmp/banc && /tmp/banc/bin/pip install -r tools/banc_ha/requirements.txt
/tmp/banc/bin/python -m pytest -n auto -c tools/banc_ha/pytest.ini tools/banc_ha/tests
```

`ARSENAL_DEPOT=/chemin/vers/un/autre/clone` rejoue les mêmes essais sur un autre YAML. C'est la preuve négative d'un correctif : l'essai doit échouer sur `main` et réussir sur la branche.

`ARSENAL_DOSSIERS=inverses` charge les sous-dossiers de Z à A au lieu de A à Z. Home Assistant suit l'ordre du disque, propre à chaque machine : un essai qui recharge ou redémarre doit réussir dans les deux sens, ou choisir le sien avec `dossiers_inverses`.

`ARSENAL_DEPART=2026-07-15T03:10:59` change l'instant de départ (UTC). Il est fixe par défaut, pour qu'un même essai donne toujours le même résultat. Un essai ne doit pas juger à la limite exacte d'un délai.

`ARSENAL_PART=2/3` ne joue que la deuxième part sur trois. La CI joue les trois en parallèle, sur trois machines.

## Écrire un essai

```python
async def test_exemple(banc):
    b = await banc(automatisations=["10040000000002"],          # identifiants, ou "*"
                   scripts=[], templates=["system/coupure_secteur.yaml"],
                   etats={"sensor.ups_code_d_etat": "OL"})      # sources externes
    b.simuler("script.notification_envoyer_avance")             # enregistré, pas exécuté
    await b.poser("sensor.ups_code_d_etat", "OB DISCHRG")
    await b.avancer(minutes=10)
    await b.redemarrer(etats={"sensor.ups_code_d_etat": "OL"})
    assert b.lire("input_boolean.panne_secteur_active") == "off"
```

Pièges connus :

- Une automatisation part dès le premier changement d'état. Poser d'abord les valeurs qu'elle relit, le déclencheur en dernier.
- `recharger("automation")` conserve les blocs inchangés, comme Home Assistant. `modifies=["<id>"]` simule un bloc réellement édité.
- Après `redemarrer()`, un script simulé avec `simuler()` est à simuler de nouveau.
- Créer une entrée d'intégration (`entree`) avant de poser les états de ses entités.

## Entretien

- Relever la version de `requirements.txt` quand l'installation change de version de Home Assistant. Un échec du seul `test_configuration_complete.py` signale alors une syntaxe retirée, avant la mise à jour réelle.
- `tests/test_banc.py` contrôle le banc lui-même.
