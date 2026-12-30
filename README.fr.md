# Arsenal

> 🇬🇧 **English version: [README.md](README.md)**

[![License: MIT](https://img.shields.io/github/license/antoinevalentinHA/arsenal?color=blue)](./LICENSE)
[![Home Assistant](https://img.shields.io/badge/Home_Assistant-system-41BDF5?logo=home-assistant&logoColor=white)](https://www.home-assistant.io/)

> Une maison pilotée par Home Assistant — et tenue aux standards d'un logiciel sérieux.

Arsenal est une configuration Home Assistant **utilisée en production dans une maison familiale**. Elle couvre le chauffage, l'eau chaude, la climatisation, l'aération, l'arrosage, l'énergie, la sécurité, la présence, l'aspirateur, les mesures intérieures et extérieures, les dashboards et l'observabilité d'infrastructure.

C'est un système complet, observable fichier par fichier — et gouverné comme un logiciel.

Tout repose sur deux notions. Un **contrat** est un document qui dit ce qu'un domaine (chauffage, alarme…) doit faire, et ce qu'il ne doit jamais faire. Un **checker** est un script qui vérifie, dans les fichiers, une partie de ces règles.

*Au 29 décembre 2026 : 35 domaines, 301 fichiers de contrat, 91 checkers, environ 80 000 lignes de YAML hors vides et commentaires ([ce que ces nombres comptent](#ordres-de-grandeur)).*

![Vue d'accueil Arsenal — modes, confort thermique, températures, ouvertures et lumières](00_documentation_arsenal/ui/captures/accueil.png)<br>
*Tableau de bord d'accueil : l'état courant de la maison. Le menu, en haut, mène aux autres domaines.*

---

## Pourquoi

Home Assistant est puissant, et c'est précisément ce qui le rend facile à laisser dériver : automatisations qui en déclenchent d'autres, logique éparpillée entre UI, scripts et helpers, entités dont plus personne ne sait si elles servent. La dette s'accumule, invisible, jusqu'à la rupture. Arsenal répond à une seule question : **comment construire une installation HA qui reste maintenable, observable et cohérente sur plusieurs années ?**

---

## Ce qu'Arsenal fait concrètement

Quelques comportements du système, tels qu'ils tournent aujourd'hui :

- **Le chauffage est piloté par une décision centrale unique** : un seul script évalue l'aération, les fenêtres ouvertes, l'absence, le poêle, la présence et le besoin thermique, puis conclut : confort, réduit, ou ne rien changer. Tout changement est consigné avec sa raison. Un exécutant distinct porte cette conclusion à la chaudière ; il ne la rediscute pas.
- **Manuel ou automatique, au choix.** Pour la VMC, la climatisation, le chauffage et le déshumidificateur de la cave, une carte dit qui commande : Arsenal ou vous. En automatique, elle montre la décision et ses raisons ; en manuel, vous choisissez directement (VMC basse ou haute, chauffage confort ou réduit…). Dans les deux cas, une seule **décision exécutoire** — celle qui est réellement appliquée. Le passage de l'un à l'autre est toujours explicite, et les protections impératives restent actives. Doctrine : [`autorite_de_domaine.md`](00_documentation_arsenal/architecture/03_doctrines/autorite_de_domaine.md).
- **L'aération suspend le chauffage via une machine d'état explicite** : chaque épisode suit un cycle de vie normé, conçu pour survivre aux réouvertures et aux redémarrages. [Le détail plus bas](#second-exemple--laération-de-m0-à-m6).
- **L'eau chaude sanitaire est supervisée par un watchdog**, avec un sous-domaine bouclage (recirculation) audité, et une désinfection au retour de vacances.
- **Les commandes à la chaudière sont transactionnelles** : un service dédié sur Raspberry Pi, [Boilerack](https://github.com/antoinevalentinHA/boilerack), en est le seul écrivain. Chaque ordre porte un identifiant et attend son acquittement ; sans acquittement « appliqué », pas de succès déclaré. Le déshumidificateur de la cave, l'actionneur SwitchBot et les demandes envoyées au NAS suivent aussi un protocole transactionnel ; l'arrosage et la climatisation, non.
- **Une alimentation tampon locale (Bluetti AC180)** assure la continuité électrique de la chaîne thermique en cas de panne secteur, et les pannes internet / secteur ont leurs propres contrats, avec remédiation et signalisation.
- **L'arrosage coexiste avec un contrôleur Rain Bird** via un pont ESP32 : besoin sol → intention → exécution supervisée, aujourd'hui sur une seule zone d'arrosage. Si Home Assistant disparaît, Rain Bird reprend seul son programme de secours, une fois expiré le délai qu'Arsenal renouvelle.
- **L'aspirateur est piloté sans rien présumer** : une mission incohérente est refusée avec son motif, et le silence du robot n'est jamais compté comme une réussite.
- **Les températures et humidités intérieures traversent un pipeline de mesure** — capteurs bruts → consolidation → stabilisation — avant toute décision : la mesure est un domaine en soi, séparé de la décision.

Chacun de ces comportements est adossé à un contrat écrit, visible dans le dépôt.

---

## Domaines couverts

La [carte des domaines](00_documentation_arsenal/navigation/carte_domaines.md) les recense tous. Les 22 principaux ont chacun leur page d'orientation ; les voici, regroupés en familles pour la lecture :

| Famille de lecture | Domaines |
|---|---|
| Confort thermique & air | [`chauffage`](00_documentation_arsenal/navigation/domaines/chauffage.md) · [`climatisation`](00_documentation_arsenal/navigation/domaines/climatisation.md) · [`aeration_blocage_chauffage`](00_documentation_arsenal/navigation/domaines/aeration_blocage_chauffage.md) · [`deshumidificateur`](00_documentation_arsenal/navigation/domaines/deshumidificateur.md) |
| Eau chaude & chaîne chaudière | [`ecs`](00_documentation_arsenal/navigation/domaines/ecs.md) · [`boiler`](00_documentation_arsenal/navigation/domaines/boiler.md) · [`energie_chaudiere`](00_documentation_arsenal/navigation/domaines/energie_chaudiere.md) |
| Mesure intérieure | [`temperature_interieure`](00_documentation_arsenal/navigation/domaines/temperature_interieure.md) · [`humidite_relative_interieure`](00_documentation_arsenal/navigation/domaines/humidite_relative_interieure.md) |
| Énergie & résilience | [`energie`](00_documentation_arsenal/navigation/domaines/energie.md) · [`pannes`](00_documentation_arsenal/navigation/domaines/pannes.md) |
| Sécurité & présence | [`alarme`](00_documentation_arsenal/navigation/domaines/alarme.md) · [`presence`](00_documentation_arsenal/navigation/domaines/presence.md) · [`ouvertures`](00_documentation_arsenal/navigation/domaines/ouvertures.md) |
| Extérieur & jardin | [`meteo`](00_documentation_arsenal/navigation/domaines/meteo.md) · [`arrosage`](00_documentation_arsenal/navigation/domaines/arrosage.md) |
| Modes de vie & maison | [`eclairage`](00_documentation_arsenal/navigation/domaines/eclairage.md) · [`vacances`](00_documentation_arsenal/navigation/domaines/vacances.md) |
| Suivi spécialisé | [`sante`](00_documentation_arsenal/navigation/domaines/sante.md) · [`voiture`](00_documentation_arsenal/navigation/domaines/voiture.md) · [`imprimerie`](00_documentation_arsenal/navigation/domaines/imprimerie.md) |
| Interface | [`ui_lovelace`](00_documentation_arsenal/navigation/domaines/ui_lovelace.md) |

Treize autres, plus petits, tiennent en un seul contrat : `vmc`, `visite`, [`volets_pluie`](00_documentation_arsenal/contrats/volets_pluie.md)… L'aspirateur a déjà [son contrat](00_documentation_arsenal/contrats/aspirateur/README.md) et ses écrans, mais n'est pas encore inscrit sur la carte.

### Ordres de grandeur

Relevé du 29 décembre 2026. Ce sont des volumes, pas une mesure de qualité.

| Mesure | Valeur | Ce qu'elle compte |
|---|---:|---|
| Domaines métier | 35 | Ceux que recense la carte |
| Périmètres sous contrat | 51 | Les sujets couverts par un contrat, y compris transverses (notifications, résilience…) : ce n'est pas un nombre de domaines |
| Fichiers de contrat | 301 | Un grand domaine en compte plusieurs dizaines |
| Checkers | 91 | Les scripts qui confrontent le dépôt à ses règles, tous lancés en CI |
| YAML de configuration | ≈ 168 000 lignes | ≈ 80 500 sans les vides ni les commentaires |
| Python | ≈ 84 000 lignes | Checkers, outils et banc d'essai ; intégrations tierces exclues |
| Documentation | ≈ 202 000 lignes | Le corpus Markdown |

Définitions, valeurs exactes et script pour recompter : [rapport de révision](00_documentation_arsenal/audits/01_rapports/documentation/revision_readme_2026_12.md).

---

## L'architecture, en une minute

```
┌─────────────────────────────────────────────┐
│  Capteurs physiques · Intégrations · MQTT   │  PERCEPTION
└───────────────────────┬─────────────────────┘
                        │ états bruts
                        ▼
┌─────────────────────────────────────────────┐
│  Template sensors · Helpers · Admissibilité │  DÉCISION
└───────────────────────┬─────────────────────┘
                        │ décision exécutoire — tenue par Arsenal (auto) ou vous (manuel)
                        ▼
┌─────────────────────────────────────────────┐
│  Automatisations · Exécutants bornés        │  EXÉCUTION
└───────────────────────┬─────────────────────┘
                        │ commandes
                        ▼
                     Matériel
```

*La couche **décision** produit une **décision exécutoire** unique par domaine ; son titulaire est unique mais révocable — Arsenal en régime automatique, vous en manuel (voir [`autorite_de_domaine.md`](00_documentation_arsenal/architecture/03_doctrines/autorite_de_domaine.md)). L'**admissibilité** détermine si une décision peut être appliquée ; un **exécutant borné** la porte au matériel, sans jamais décider.*

La perception mesure, la décision conclut, l'exécution applique. L'UI n'apparaît pas dans ce flux : elle l'observe et, en régime manuel, y dépose la demande de l'utilisateur. Le détail des couches et des doctrines vit dans [`architecture/index.md`](00_documentation_arsenal/architecture/index.md).

Trois principes non négociables structurent le tout :

**Le backend décide. L'UI observe. Jamais l'inverse.** Transmettre une commande humaine n'est pas décider.

**Contrat avant YAML.** Chaque domaine a un contrat écrit *avant* d'avoir du code — si l'implémentation contredit le contrat, c'est l'implémentation qui est fausse. C'est la règle pour tout ce qui est nouveau ; quelques domaines plus anciens ont été contractualisés après coup.

**L'exposition est une décision, pas un accident.** Ce qui sort vers l'extérieur (API, MQTT, notifications) est explicitement gouverné.

---

## Comment c'est gouverné

[![Arsenal Contracts](https://github.com/antoinevalentinHA/arsenal/actions/workflows/contracts_all.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/contracts_all.yml)
[![Arsenal Banc HA](https://github.com/antoinevalentinHA/arsenal/actions/workflows/banc_ha.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/banc_ha.yml)
[![Arsenal Validation](https://github.com/antoinevalentinHA/arsenal/actions/workflows/validation.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/validation.yml)
[![Arsenal Doctrine](https://github.com/antoinevalentinHA/arsenal/actions/workflows/doctrine.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/doctrine.yml)
[![Arsenal Docs](https://github.com/antoinevalentinHA/arsenal/actions/workflows/docs.yml/badge.svg)](https://github.com/antoinevalentinHA/arsenal/actions/workflows/docs.yml)

La chaîne visée est la même partout : **contrat → implémentation → vérification CI → audit → clôture.** Tous les domaines ne l'ont pas encore parcourue en entier.

Les contrats ne sont pas des commentaires : ce sont des documents de référence confrontés au code, adossés à une bibliothèque de doctrines (nommage, séparation décision/action, gestion du temps, causalité métier). Une partie de cette discipline est **exécutée par la machine**. Une partie seulement : le [registre de couverture](00_documentation_arsenal/audits/REGISTRE_COUVERTURE_VERIFICATION.md) dit ce qui est vérifié, et ce qui ne l'est pas.

La CI est une borne, pas un oracle : **CI rouge = interdit. CI verte = admissible à jugement humain.**

« Interdit » n'a pas toujours la même force :

| Nature | Exemples | En cas d'écart |
|---|---|---|
| Contrôle bloquant | checkers de contrat, banc d'essai, contrôles de la documentation | le workflow échoue |
| Contrôle informatif | analyseurs du chauffage, style YAML | l'écart est affiché, le workflow reste vert |
| Doctrine seule | contrat avant YAML, qualité des preuves invoquées | seul un humain peut le voir |

Rien, côté GitHub, n'empêche techniquement une fusion en CI rouge : c'est une règle, pas un verrou.

### Premier exemple : le chauffage

Le [contrat](00_documentation_arsenal/contrats/chauffage/README.md) dit ce que le domaine doit faire ; un [script unique](10_scripts/chauffage/decision_centrale.yaml) décide. Quand un fichier concerné change, une [série d'analyseurs](.github/workflows/arsenal-ci-chauffage.yml) confronte l'implémentation à certaines règles du contrat.

L'**audit** voit ce que la CI ne voit pas. En juin 2026, il a relevé que l'ajustement automatique de la courbe de chauffe calculait bien si les conditions étaient représentatives… mais ne lisait jamais le résultat avant d'agir. Une trace réelle l'a confirmé : le 16 juin, un réglage avait été appliqué en conditions non représentatives. Depuis, l'automatisation s'abstient dans ce cas. La [clôture](00_documentation_arsenal/audits/05_clotures/chauffage/cloture_verrou_representativite_courbe.md) consigne l'écart, la correction et sa preuve, rejouée hors de la maison ; elle dit aussi ce qui reste ouvert, la qualité du signal mesuré.

### Second exemple : l'aération, de M0 à M6

Le chauffage illustre une décision : quel régime, maintenant ? L'aération illustre l'autre difficulté de la domotique, **le temps**. On ouvre une fenêtre, on la referme, on la rouvre, Home Assistant redémarre au milieu.

Tant que la fenêtre est ouverte, c'est la décision centrale qui met le chauffage en réduit. Le pipeline gère l'après, en l'y maintenant un temps : ne pas relancer la chauffe dans l'air froid qui vient d'entrer, sans pour autant rester bloqué pour toujours. Plutôt qu'une poignée d'automatisations qui se croisent, des étapes nommées :

```
  repos
    │  une aération est confirmée
    ▼
   M1  ouvre l'épisode, relève les températures de référence
    │  fenêtres refermées, état stable
    ▼
   M2  pose le blocage du chauffage et fixe ses échéances
    │
    ▼
  blocage actif ◄───────────────────────────────────────┐
    ├─ analyse due ──► M3  maintient ou prolonge ───────┤
    ├─ réouverture ──► M5  suspend les timers ──► M6 ───┘
    │  échéance atteinte, fenêtres fermées
    ▼
   M4  lève le blocage ──► repos

   M0  hors du flux : répare un état incohérent, une remédiation à la fois
```

À la refermeture, M6 relance l'analyse pour un délai de stabilisation complet : une mesure trop proche d'une réouverture serait refusée. Le blocage reprend jusqu'à son échéance, ou un peu au-delà, le temps que l'analyse ait lieu. L'analyse mesure de combien les pièces ont refroidi : plus la baisse est forte, plus le blocage est prolongé.

Ce qui rend ce pipeline lisible, ce sont ses invariants plus que son dessin :

- **Une seule étape pose le blocage, une seule le lève.** M3 peut prolonger, jamais libérer. Seule exception, prévue au contrat : au redémarrage, un garde-fou coupe un blocage déjà périmé.
- **L'échéance ne peut qu'être repoussée.** Un blocage peut être prolongé, jamais raccourci.
- **Aucune attente en cours d'exécution.** Tout est événement, timer ou date enregistrée, pour qu'un redémarrage ne fasse pas perdre l'épisode. C'est une intention de conception, éprouvée en partie : sur un mois de [données réelles](00_documentation_arsenal/audits/01_rapports/aeration/audit_cloture_episode_bloquee_front_fugitif.md), six redémarrages en plein épisode ont tous été suivis de sa clôture. La reprise d'un blocage déjà posé est vérifiée au banc d'essai, pas encore sur le terrain.
- **Aucun ordre au chauffage.** L'aération publie un fait — « blocage actif » — et la décision centrale en tient compte.

Chaque étape a son checker : il lit le YAML hors de Home Assistant, et ne contrôle que les règles qu'il encode. Le banc d'essai, lui, déroule des épisodes complets, avec une fenêtre rouverte puis refermée pendant le blocage.

À lire : le [contrat](00_documentation_arsenal/contrats/aeration_blocage_chauffage/README.md), le [schéma complet](00_documentation_arsenal/schemas_ascii/pipeline_aeration.md), le [pipeline](11_automations/aeration/blocage_chauffage/pipeline.yaml).

### La documentation aussi

Rapports, arbitrages, plans d'action, chantiers et clôtures sont des documents datés et traçables. La CI vérifie leur forme et leur indexation — aucun rapport orphelin, par exemple. La justesse d'un texte reste une affaire de relecture.

C'est ce qui distingue Arsenal d'une configuration soignée : la rigueur n'y repose pas sur la seule discipline d'un humain un soir donné.

---

## Ce qui est prouvé, et jusqu'où

« Ça marche » peut vouloir dire quatre choses. Arsenal les distingue, parce qu'aucune ne remplace la suivante :

| Étage | Ce qu'il établit | Ce qu'il n'établit pas |
|---|---|---|
| **Analyse statique** — des scripts lisent le dépôt | Les invariants effectivement contrôlés, et eux seuls, sont respectés dans les fichiers | Les règles qu'aucun checker ne contrôle : avoir un checker ne veut pas dire que tout le contrat est couvert. Ni le comportement : sauf certains gabarits évalués isolément, rien n'est exécuté |
| **Exécution simulée** — le banc d'essai Home Assistant | Le YAML versionné réagit comme prévu, dans un vrai moteur, pour les scénarios écrits | Le matériel, le réseau, les intégrations, les écrans, les scénarios absents, ni ce qui est réellement déployé |
| **Validation terrain** — l'observation de la maison | Ce qui s'est produit, avec la version chargée, dans les conditions du jour | Ce qui ne s'est pas encore produit. Et la trace s'efface : le Recorder garde 30 jours d'historique |
| **Audit et clôture** — un jugement humain, écrit | L'écart, la décision, les preuves retenues et les réserves | Rien de plus que ses preuves : une clôture n'en crée aucune, et peut être rétractée |

Ces 30 jours sont ceux de l'historique courant des états. Le NAS conserve autre chose, le patrimoine : les versions successives de la configuration et de la documentation, sans la base du Recorder. Un état plus ancien ne se retrouve que dans une sauvegarde complète de Home Assistant, s'il était enregistré et si une sauvegarde couvre la période.

La dernière ligne du tableau n'est pas théorique. Un chantier sur la désinfection de l'eau chaude au retour de vacances a été clos, puis [rouvert](00_documentation_arsenal/audits/04_chantiers/ecs/chantier_desinfection_hebdo_et_retour.md) : la preuve terrain invoquée était impossible. La clôture suivait de 18 minutes la dernière modification, alors que cette désinfection ne se déclenche qu'après six jours d'absence.

### Le banc d'essai Home Assistant

Le [banc d'essai](tools/banc_ha/README.md) charge les automatisations, scripts, templates et helpers réels du dépôt dans un cœur Home Assistant à version fixée, puis rejoue des pannes, des redémarrages et des rechargements. L'horloge est pilotée : 72 heures passent en quelques secondes.

- **Quand** : à chaque modification de YAML, en PR comme sur `main`. Un test qui échoue met le workflow au rouge.
- **Quoi** : d'abord que tous se chargent — une automatisation invalide n'échoue pas bruyamment, elle ne part simplement jamais. Ensuite, des scénarios de panne et de reprise, sur une partie des domaines : 892 tests au 29 décembre 2026.
- **Limite** : MQTT, panneau d'alarme et écrans n'y sont pas chargés ; les commandes au matériel sont enregistrées, jamais exécutées. Un test vert est une preuve simulée, pas une validation terrain.

### Fusionné n'est pas déployé

Quatre états restent distincts : fusionné sur `main`, présent sur la machine, chargé dans Home Assistant, validé en conditions réelles. Un badge vert ne parle que du dépôt, jamais de la maison.

---

## Dashboards & observabilité

Les dashboards vivent dans [`18_lovelace/dashboards/`](18_lovelace/dashboards/), organisés par domaine. Le motif récurrent est un triplet par domaine — visible par exemple sur le chauffage ([`principal.yaml`](18_lovelace/dashboards/chauffage/principal.yaml) · [`diagnostic.yaml`](18_lovelace/dashboards/chauffage/diagnostic.yaml) · [`reglages.yaml`](18_lovelace/dashboards/chauffage/reglages.yaml)) :

- **principal** — l'état du domaine, pour vivre avec ;
- **diagnostic** — la chaîne interne, pour comprendre ;
- **réglages** — les paramètres exposés, pour ajuster sans toucher au YAML.

Aucune logique métier dans les dashboards : les cartes affichent des états, elles ne les calculent pas. Observer n'interdit pas de commander. Une carte d'action transmet une demande humaine explicite, avec confirmation ; elle ne porte aucune condition métier. Pour un domaine gouverné, la demande arrive au backend, qui l'admet ou la refuse, puis la fait exécuter. L'UI est alors un guichet, pas un décideur. Une simple lampe, elle, peut être commandée directement.

Côté historisation, le [`recorder.yaml`](recorder.yaml) fonctionne en **allowlist** : rien n'est enregistré par défaut. Chaque entité y est inscrite par choix, le plus souvent avec sa justification (rôle, utilité, cardinalité, fréquence).

### Aperçu de l'interface

Quelques vues réelles, prises en juillet et en décembre 2026 ; plusieurs écrans de juillet ont évolué depuis. Elles sont **denses par conception**.

<details>
<summary>Voir les captures</summary>

![VMC — autorité en régime automatique](00_documentation_arsenal/ui/captures/vmc-autorite-auto.png)<br>
*VMC — régime automatique : Arsenal tient l'autorité et affiche non seulement son verdict (« Non requise ») mais les conditions qui le motivent — humidité des salles de bain, CO₂ du séjour. L'écart d'humidité avec l'extérieur est affiché pour information ; la pollution extérieure, elle, peut suspendre la haute vitesse.*

![VMC — reprise en main manuelle](00_documentation_arsenal/ui/captures/vmc-autorite-manuel.png)<br>
*VMC — reprise en main : l'autorité est rendue à l'utilisateur ; le domaine se commande directement (Basse / Haute) et la carte nomme la décision exécutoire. Même carte, deux titulaires.*

![Chauffage — reprise en main manuelle](00_documentation_arsenal/ui/captures/chauffage-autorite.png)<br>
*Chauffage — reprise en main : même modèle d'autorité, contrôles propres au domaine (Confort / Réduit) ; ici « Réduit commandé ».*

![Aération — diagnostic du blocage du chauffage](00_documentation_arsenal/ui/captures/aeration-diagnostic.png)<br>
*Aération — diagnostic, ici au repos : le pipeline décrit plus haut, vu de l'écran. Blocage du chauffage, analyse de la chute thermique, synthèse.*

![Palmarès météo — top 10 persistant des records climatiques](00_documentation_arsenal/ui/captures/meteo-palmares.png)<br>
*Palmarès météo : pas la météo du jour mais la mémoire climatique de la maison — un top 10 persistant (chaleur, froid, nuits chaudes, pluie), classé et daté côté backend, restitué en lecture seule. Les dates FR `DD/MM/YYYY` sont dérivées côté backend ; la carte n'applique aucun formatage. Le sélecteur est un pur contexte d'interface — il ne pilote rien.*

![Vue Climatisation — principal : état, décision et verdict](00_documentation_arsenal/ui/captures/climatisation-principal.png)<br>
*Climatisation — principal (régime automatique) : autorité tenue par Arsenal ; le backend décide et affiche son verdict (ici « à l'arrêt ») ; l'UI observe.*

![Vue Climatisation — diagnostic : décision, seuils, ventilation et blocages](00_documentation_arsenal/ui/captures/climatisation-diagnostic.png)<br>
*Climatisation — diagnostic : décision, seuils et besoins, ventilation, blocages. Même domaine, deux profondeurs de lecture.*

![Vue Eau chaude sanitaire — température et historique](00_documentation_arsenal/ui/captures/ecs-principal.png)<br>
*Eau chaude sanitaire : température, historique et état du bouclage.*

![Vue Aspirateur — raccourcis, lancement et composition d'une mission](00_documentation_arsenal/ui/captures/aspirateur-principal.png)<br>
*Aspirateur : l'écran compose une mission et transmet la demande ; le backend l'admet ou la refuse, et le dernier motif s'affiche en clair.*

![Vue Système — observabilité de l'infrastructure](00_documentation_arsenal/ui/captures/systeme.png)<br>
*Système : observabilité de l'infra — Raspberry Pi, systèmes critiques, connectivité, intégrations. Capture non mise en scène : l'audit est nominal, mais le NAS, le Bluetooth et la RF sont dégradés, et le suivi des batteries signale un niveau faible. C'est précisément ce qu'on attend d'une vue dont le métier est de voir — une page d'observabilité qui n'a jamais rien détecté ne prouve rien.*

![Pont chaudière de juillet 2026 — combustion, transactions et supervision](00_documentation_arsenal/ui/captures/systeme-boiler-bridge.png)<br>
*Pont chaudière, juillet 2026 : une vue de l'ancien pont, remplacé en septembre par Boilerack. La section « Transactions » n'existe plus à l'écran ; l'acquittement, lui, reste la règle ([`contrats/boiler/`](00_documentation_arsenal/contrats/boiler/README.md)).*

![Menu de navigation Arsenal — accès aux domaines et aux outils système](00_documentation_arsenal/ui/captures/navigation.png)<br>
*Un point d'entrée unique vers les domaines et les outils système. L'aspirateur y a été ajouté depuis.*

</details>

---

## Ce que vous pouvez emporter

Plusieurs patterns se picorent indépendamment du reste :

- **Séparation décision / action bornée** — une autorité décisionnelle unique par domaine produit des états lisibles ; des exécutants bornés les appliquent. Doctrine dans [`architecture/index.md`](00_documentation_arsenal/architecture/index.md), démonstration dans [`contrats/chauffage/`](00_documentation_arsenal/contrats/chauffage/README.md).
- **Commandes physiques fiabilisées par ACK transactionnel** — une commande n'est jamais supposée exécutée ; mécanisme détaillé dans [`contrats/boiler/`](00_documentation_arsenal/contrats/boiler/README.md) et [`contrats/switchbot_transactionnel.md`](00_documentation_arsenal/contrats/switchbot_transactionnel.md).
- **Machine d'état explicite** plutôt qu'un enchevêtrement d'automatisations : [`contrats/aeration_blocage_chauffage/`](00_documentation_arsenal/contrats/aeration_blocage_chauffage/README.md) et son [schéma](00_documentation_arsenal/schemas_ascii/pipeline_aeration.md).
- **Banc d'essai de configuration** — charger son vrai YAML dans un vrai moteur Home Assistant et y rejouer des pannes : [`tools/banc_ha/`](tools/banc_ha/README.md).
- **Triplet de dashboards principal / diagnostic / réglages** par domaine : [`18_lovelace/dashboards/chauffage/`](18_lovelace/dashboards/chauffage/).
- **Palmarès persistant restitué en lecture seule** — un pipeline backend clôture chaque journée civile et la classe dans un top 10 ; les cartes Lovelace se contentent de lire. Le *pattern* est réutilisable, le YAML ne l'est pas.
- **Recorder en allowlist**, entité par entité : [`recorder.yaml`](recorder.yaml).

Certains patterns ont même été extraits en dépôts autonomes : voir [l'écosystème logiciel](#lécosystème-logiciel).

---

## L'écosystème logiciel

Arsenal ne vit pas seul. Le principe est constant : **Arsenal décide ; les satellites transportent, mesurent ou exécutent.** Tous n'ont pas le même rôle.

**Dépendances effectives** — elles tournent réellement ; sans elles, un domaine perd des données ou des commandes. Les forks portent des correctifs que l'amont n'a pas publiés ; ils lui sont proposés chaque fois qu'il peut les prendre.

| Rôle | Ce qui tourne | Origine |
|---|---|---|
| Climatisation | fork [`ha_airstage`](https://github.com/antoinevalentinHA/ha_airstage) | [`danielkaldheim/ha_airstage`](https://github.com/danielkaldheim/ha_airstage) |
| Batterie tampon | fork [`hassio-bluetti-bt`](https://github.com/antoinevalentinHA/hassio-bluetti-bt), avec la bibliothèque amont publiée sur PyPI | [`Patrick762/hassio-bluetti-bt`](https://github.com/Patrick762/hassio-bluetti-bt) · [`Patrick762/bluetti-bt-lib`](https://github.com/Patrick762/bluetti-bt-lib) |
| Qualité de l'air | fork [`atmofrance`](https://github.com/antoinevalentinHA/atmofrance) | [`sebcaps/atmofrance`](https://github.com/sebcaps/atmofrance) |
| Comptage électrique | fork [`ha-linky`](https://github.com/antoinevalentinHA/ha-linky), un add-on à côté de Home Assistant | [`bokub/ha-linky`](https://github.com/bokub/ha-linky) |
| Voiture | version officielle, sans fork | [`audiconnect/audi_connect_ha`](https://github.com/audiconnect/audi_connect_ha) |

**Ponts matériels** — ils parlent aux appareils et ne décident rien.

- [`boilerack`](https://github.com/antoinevalentinHA/boilerack) — chaudière Viessmann, sur Raspberry Pi, avec acquittement de chaque commande. L'ancien pont, `boiler-bridge` (dépôt privé), n'écrit plus rien ; sa surveillance externe reste en service.
- [`rainbird-esp32-elegoo`](https://github.com/antoinevalentinHA/rainbird-esp32-elegoo) — firmware ESP32 vers le contrôleur Rain Bird, dérivé de [`rainbird-esp32`](https://github.com/antoinevalentinHA/rainbird-esp32), lui-même issu de [`maillme/rainbird-esp32`](https://github.com/maillme/rainbird-esp32).
- Quatre passerelles Bluetooth ESP32, dont la configuration ESPHome vit [dans ce dépôt](esphome/).

**Infrastructure** — une chaîne sur NAS extrait la configuration des sauvegardes de Home Assistant, en historise les versions et les compare. Son dépôt est privé ; son contrat et sa documentation sont ici : [`outils_externes/`](00_documentation_arsenal/outils_externes/README.md).

**Forks de contribution** — ils servent à proposer des correctifs en amont ; Arsenal ne les exécute pas : [`bluetti-bt-lib`](https://github.com/antoinevalentinHA/bluetti-bt-lib) et [`audi_connect_ha`](https://github.com/antoinevalentinHA/audi_connect_ha).

**Extractions réutilisables** — des patterns sortis d'Arsenal, utilisables sans rien en connaître :

- [`ha-self-parametrized-template-sensors`](https://github.com/antoinevalentinHA/ha-self-parametrized-template-sensors) — template sensors auto-paramétrés par `this.entity_id` : écrire la logique une fois, la réutiliser sur de nombreuses entités sans duplication.
- [`ha-state-archive`](https://github.com/antoinevalentinHA/ha-state-archive) — pipeline d'archivage, d'audit et de versionnement d'états Home Assistant, côté infrastructure.
- [`ha-archive-search`](https://github.com/antoinevalentinHA/ha-archive-search) — moteur de recherche sur les versions archivées, côté infrastructure.

Ce sont des extractions ponctuelles : Arsenal reste un système, pas une bibliothèque.

La référence sur les composants gouvernés et leurs frontières est [`ecosysteme_depots_satellites.md`](00_documentation_arsenal/architecture/ecosysteme_depots_satellites.md).

---

## Maintenu avec assistance IA

Arsenal n'est pas un projet « codé par IA ». C'est un projet **gouverné par un humain non-développeur**, qui utilise l'IA comme force d'exécution sous contraintes strictes.

Concrètement, le cadre de travail impose :

- **aucun ID inventé** : les entités manipulées existent dans le registre, ou la modification est refusée ;
- **pas de renommage d'entités à la légère** : un renommage est une décision d'architecture, pas une retouche cosmétique ;
- **pas de snippets partiels hors contexte** : on travaille sur des fichiers entiers, dans leur arborescence réelle ;
- **les contrats bornent les dérives** : une proposition qui contredit un contrat est fausse par définition, aussi élégante soit-elle ;
- **la CI ne remplace pas le jugement** : elle interdit le rouge, elle n'absout pas le vert ;
- **l'humain tranche** — toujours.

L'IA accélère l'exécution. Les contrats, la CI et le cycle d'audit existent précisément pour que cette accélération ne se paie pas en dérive silencieuse.

---

## Ce qu'Arsenal n'est pas

**Pas une installation à copier.** Les entités, IPs, topics MQTT, devices et choix métier sont spécifiques à une maison précise. Ce qui est réutilisable, ce sont les patterns, les invariants et la méthode. Les couches mesure et observabilité se transposent à bas coût — instanciées par lieu via un suffixe d'identifiant — mais les domaines décisionnels sont câblés à la topologie thermique, aux équipements et au plan de cette maison. Les porter sur une autre maison est une réécriture bornée, pas une copie.

**Pas une vitrine.** Arsenal n'est pas optimisé pour le screenshot. Il est optimisé pour rester maintenable et gouvernable des années après sa construction.

**Pas une documentation Home Assistant.** La doc officielle reste la référence pour les intégrations et Lovelace. Arsenal porte sur l'architecture du système : séparation décision/exécution, contractualisation, robustesse runtime et gouvernance.

**Pas un système uniformément abouti.** Des chantiers sont clos, d'autres en cours, certains domaines n'ont jamais été audités — et c'est écrit noir sur blanc dans la carte des domaines et le registre des chantiers.

---

## Documentation & navigation

La documentation est la référence de vérité du système. Points d'entrée :

- [`00_documentation_arsenal/README.md`](00_documentation_arsenal/README.md) — accueil et autorité du corpus.
- [`navigation/carte_domaines.md`](00_documentation_arsenal/navigation/carte_domaines.md) — la carte des domaines et ses hubs.
- [`contrats/index.md`](00_documentation_arsenal/contrats/index.md) — l'index des contrats fonctionnels.
- [`architecture/index.md`](00_documentation_arsenal/architecture/index.md) — couches, topologie, doctrines.
- [`audits/index.md`](00_documentation_arsenal/audits/index.md) — le cycle d'audit, des rapports aux clôtures.
- [`audits/REGISTRE_CHANTIERS.md`](00_documentation_arsenal/audits/REGISTRE_CHANTIERS.md) — le **cockpit de pilotage** : ce qui est réellement ouvert aujourd'hui.
- [`changelog/index.md`](00_documentation_arsenal/changelog/index.md) — l'historique versionné (canon).

---

## Discussion

Présentation et échanges d'architecture sur le forum Home Assistant : [Arsenal — a contract-driven architecture for Home Assistant](https://community.home-assistant.io/t/arsenal-a-contract-driven-architecture-for-home-assistant/1011597).

---

## Licence

MIT — les patterns sont libres de réutilisation.

Arsenal est publié pour partager une façon d'architecturer Home Assistant, pas une maison. Le but n'est pas d'être reproduit. Le but est d'être étudié.
