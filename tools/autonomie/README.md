# Bilan d'autonomie

Outil hors ligne. Il lit une **copie** de la base du recorder et résume, par
chaîne de réparation, ce qu'Arsenal a traité seul. Il ne se connecte à rien et
ne modifie rien : Python 3.11 ou plus, sans dépendance.

```bash
python3 tools/autonomie/bilan_autonomie.py copie.db
python3 tools/autonomie/bilan_autonomie.py copie.db --json bilan.json
```

Codes retour : `0` bilan produit, `2` base illisible ou refusée.

## Ce qu'il mesure

- **Épisodes** des dix chaînes à compteur, de la remédiation réseau et de
  l'exécution climatisation : nombre, durée, récidives sous 24 h, encore ouverts.
- **Tentatives** : suivies d'un retour, en échec, interrompues par un arrêt.
- **Blocages**, dont ceux qui n'ont jamais été notifiés.
- **Relances inhibées** (secteur, Internet) restées sans reprise.
- **Retours constatés** qui n'ont pas remis le compteur à zéro.
- **Pannes sans aucune tentative**, pour les chaînes dont des entités sont
  enregistrées.
- **Reprises transactionnelles** ECS et chauffage ; pertes de communication
  Zigbee2MQTT.
- **Interventions** faites depuis un compte Home Assistant.

## Ce qu'il ne peut pas dire

- **Qu'une action a réparé.** Un retour après une action est une coïncidence
  dans le temps, pas une cause.
- **Quand la panne a commencé**, sauf entités enregistrées. Un épisode débute à
  la première tentative.
- **Que personne n'est intervenu.** Un rechargement depuis la page Intégrations,
  un redémarrage d'add-on depuis le superviseur ou un geste physique ne laissent
  aucune trace.
- **Qu'une valeur était figée** alors que l'entité restait disponible.
- **Pourquoi une relance a été inhibée** : le motif est déduit des états voisins,
  sauf s'il figure au journal. Le bilan indique combien sont déduits.
- **Ce qui précède la base.** Il ne couvre que la rétention du recorder.

Une absence dans le bilan n'est donc pas une preuve d'absence.

## Produire la copie

Ne jamais viser la base en service.

1. Dans Home Assistant, télécharger une sauvegarde **qui inclut la base de
   données**. Si elle est protégée par un mot de passe, la télécharger déchiffrée.
2. En extraire la base :

```bash
tar -xf sauvegarde.tar ./homeassistant.tar.gz
tar -xzf homeassistant.tar.gz --wildcards 'data/home-assistant_v2.db*'
```

   Si un nom diffère, `tar -tf` liste le contenu de l'archive.

3. Lancer l'outil sur `data/home-assistant_v2.db`, puis supprimer les fichiers
   extraits : ils contiennent des données personnelles.

L'outil refuse une base encore ouverte ou une copie incomplète (fichier `-shm`,
journal non vide à côté).

## Confidentialité

La sortie ne contient ni date, ni compte, ni identifiant d'entrée, ni texte de
notification. `--episodes` ajoute la liste **datée** : elle révèle des horaires,
elle reste sur le poste et ne se versionne pas.

## Entretien

Les chaînes suivies sont recopiées en tête du script. Les essais comparent cette
liste au registre de résilience, aux automatisations et à `recorder.yaml` : une
chaîne ajoutée ou un témoin retiré les fait échouer.

```bash
python3 -m pytest tools/autonomie/tests/ -q
```

Les jeux d'essai sont des bases fictives, produites dans Home Assistant simulé.
