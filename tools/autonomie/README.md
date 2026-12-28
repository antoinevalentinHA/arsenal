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
- **Relances inhibées** (secteur, Internet) restées sans reprise : voir la
  définition plus bas.
- **Clôtures à tort** : épisodes refermés alors que l'équipement était absent.
  Voir la définition plus bas.
- **Retours constatés** qui n'ont pas remis le compteur à zéro.
- **Pannes sans aucune tentative**, pour les chaînes dont des entités sont
  enregistrées. Si un de ces témoins n'a aucune donnée dans la base, le bilan
  écrit « non mesurées », pas zéro.
- **Reprises transactionnelles** ECS et chauffage ; pertes de communication
  Zigbee2MQTT.
- **Interventions** faites depuis un compte Home Assistant.

## Relance inhibée : perdue ou indéterminée

Une relance arrêtée par une garde est comptée **sans reprise** si l'incident est
encore présent plus de 15 minutes après la levée de la garde, sans aucune
tentative. Deux levées séparées par moins de 15 minutes comptent pour une seule.

Elle est **indéterminée** si la base ne permet pas de le dire : incident ou garde
non observables, ou base finie avant ces 15 minutes. Exemple : au démarrage,
chaque chaîne appelle sa reprise, en panne ou non.

L'incident est tenu pour présent après un appel `attempt`, ou dans un épisode
ouvert, jusqu'au prochain retour constaté. Pour un appel `reprise` sans épisode,
seuls des témoins tous indisponibles le prouvent.

La définition ne dépend pas de la façon dont le script traite une relance
inhibée. Deux bases d'époques différentes se comparent donc avec la même règle.
Lire toujours les deux chiffres : une baisse des pertes avec une hausse des
indéterminées ne prouve rien.

## Clôture à tort

Épisode refermé par la chaîne alors que tous ses témoins enregistrés étaient
indisponibles (`unavailable`) à cet instant. Dans le JSON : `clotures_a_tort`.

Elle n'est comptée ni comme un retour, ni dans « clos sans intervention visible »,
ni dans les durées. Une remise à zéro faite par un compte n'en est pas une.

Elle est **non mesurable**, et non nulle, si aucun témoin ne dit si l'équipement
répondait. C'est toujours le cas de Synology, du pont des volets (HomeKit Prise
Control) et de Zigbee2MQTT, qui n'ont pas de témoin. Dans le JSON : `null`, et le
nombre de clôtures concernées dans `clotures_non_mesurables`. Ces clôtures restent
dans « clos sans intervention visible ».

Les témoins ne sont qu'une partie des équipements d'une chaîne. Si seul un
équipement non enregistré est revenu, une clôture justifiée est comptée à tort.
Les campagnes réseau et climatisation ne sont pas contrôlées.

**Comparer avant et après.** Sans cette rubrique, une correction ressemblerait à
une régression : une chaîne qui referme à tort 48 fois par jour affiche plus
d'épisodes clos qu'une chaîne corrigée, qui n'en a qu'un. Lire donc ce chiffre en
premier. S'il n'est pas nul, une même panne est découpée en plusieurs épisodes :
le nombre d'épisodes, les récidives et les durées ne se comparent pas.

## Aux bords de la base

- Un épisode commencé avant la base est signalé et exclu des durées. S'il n'en
  reste que la clôture, il est signalé sans être compté.
- Une chaîne déjà bloquée avant la base, et jamais revenue depuis, ne se voit pas.
- Une transaction armée moins d'une heure avant la fin est dite « en cours ».
  Au-delà, sans verdict, elle est dite abandonnée.

Les lignes de synthèse ne s'additionnent pas : un même incident peut figurer dans
les épisodes et dans les relances inhibées. Une panne franche déjà vue par une
relance inhibée est retirée du total des pannes sans tentative.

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
journal non vide à côté), même désignée par un lien.

**Sans sauvegarde** : arrêter Home Assistant avant de copier la base, ou copier
aussi le fichier `-wal`. Une base copiée seule pendant que Home Assistant tourne
est acceptée, mais ses dernières écritures manquent et rien ne permet de le
détecter. Pour intégrer un `-wal` à la **copie** :

```bash
python3 -c "import sqlite3, sys; c = sqlite3.connect(sys.argv[1]); c.execute('PRAGMA wal_checkpoint(TRUNCATE)'); c.close()" copie.db
```

## Confidentialité

La sortie ne contient ni date, ni compte, ni identifiant d'entrée, ni texte de
notification. `--episodes` ajoute la liste **datée**, à l'heure du poste et avec
son décalage UTC : elle révèle des horaires, elle reste sur le poste et ne se
versionne pas.

## Entretien

Les chaînes suivies sont recopiées en tête du script. Les essais comparent cette
liste au registre de résilience, aux automatisations et à `recorder.yaml` : une
chaîne ajoutée ou un témoin retiré les fait échouer.

```bash
python3 -m pytest tools/autonomie/tests/ -q
```

Les jeux d'essai sont des bases fictives, produites dans Home Assistant simulé.
