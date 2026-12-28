# Campagne d'autoguérison — 2026-12-27

> **NAVIGATION — NON NORMATIF, NON DÉCISIONNEL.** Rapport de campagne. N'amende aucun contrat, n'ouvre aucun chantier, ne décide rien. Les corrections vivent dans des PR séparées, en brouillon, soumises à relecture.
> Index audits : [`../../index.md`](../../index.md) · Registre : [`../../REGISTRE_CHANTIERS.md`](../../REGISTRE_CHANTIERS.md)

| Champ | Valeur |
|---|---|
| **Objet** | Capacité d'Arsenal à détecter, réparer, vérifier et reprendre une réparation interrompue, sans intervention. |
| **Base** | `origin/main` = `94635b0b` |
| **Méthode** | Lecture contrat ↔ runtime ; tentative de réfutation ; YAML réel exécuté dans Home Assistant 2026.10.4 simulé, avant et après correction ; règle CI ajoutée quand elle est possible (pas pour #943 ni #961, couvertes par les seuls essais du banc). |
| **Preuve** | Statique et simulée. **Aucun accès à l'installation** : aucune fréquence réelle, aucun incident terrain n'est affirmé. |
| **État** | Rien n'est fusionné ni déployé. |

---

## 1. Synthèse

1. **Les réparations savent agir, mais ne savent pas toujours reprendre.** Presque tous les défauts ont la même forme : un événement unique (un passage à `on`, une fin de minuterie) arrive pendant qu'une garde est fausse ou que Home Assistant est arrêté. Il est perdu, et rien ne relit l'état ensuite.
2. **Les réparations locales suffisent.** Aucun orchestrateur, moteur commun ni nouvelle couche n'a été nécessaire. Chaque correction ajoute une relecture de l'état courant dans l'automatisation qui possède déjà le sujet, sans nouvel identifiant.
3. **La CI ne voyait pas ces défauts**, faute d'exécuter le YAML. Le banc d'essai proposé comble ce manque.
4. **Treize arbitrages comptaient plus que les autres** : ces défauts peuvent laisser la maison dégradée sans limite de durée. Le propriétaire les a tranchés le 2026-12-28 ; chacun a sa PR en brouillon (§4.1). Un quatorzième s'est révélé sans objet : seuls des textes sont corrigés (#962).
5. **La relecture croisée a servi.** Chaque correction a été relue par un agent qui ne l'avait pas écrite, avec consigne de la casser. Des défauts réels ont été trouvés dans la plupart, y compris dans des PR déjà en brouillon, puis corrigés par un commit additionnel visible dans l'historique de la PR. Les retouches finales ont été rejouées au banc, mais pas toujours relues une seconde fois. Les PR #955 à #961, écrites après la campagne, ont été relues le 2026-12-28 : aucun défaut bloquant dans #956, des textes inexacts dans #960, des défauts réels dans les cinq autres, corrigés par des commits additionnels. Ces derniers commits ont été rejoués au banc, pas relus une seconde fois.

---

## 2. Corrections proposées

Chaque PR part de `main`, en brouillon, avec ses essais et, le plus souvent, sa règle de contrôle. Les rares dépendances sont au §3. La colonne « avant → après » donne les essais simulés réussis sur `main`, puis avec la correction.

### 2.1 Réparations

| PR | Ce qui ne se réparait pas | Ce qui change | Avant → après |
|---|---|---|---|
| **#928** (C56) | Une relance d'intégration refusée pendant une coupure secteur ou Internet était perdue. | Elle est reportée et refaite au plus tard 10 min après la levée de la garde, sur les 9 chaînes communes. | 4 → 15 sur 15 |
| **#929** | Un épisode de panne secteur pouvait ne jamais se refermer : toutes les réparations restaient inhibées. | L'épisode se referme quel que soit l'ordre de retour. Nouveau checker. | 5 → 9 sur 9 |
| **#930** | SwitchBot BLE et pont des volets : le compteur d'essais ne revenait pas à zéro, la chaîne finissait bloquée. | Un retour tenu 2 min referme l'épisode ; un retour plus bref ne compte plus. | 26 → 37 sur 37 |
| **#944** | Même faux retour sur les sept autres chaînes : une intégration qui clignote recevait jusqu'à 96 relances par jour, et « épisode clos » était annoncé à tort. | Même exigence de 2 min de présence : 5 relances, puis blocage annoncé. | 54 → 89 sur 89 |
| **#932** | Un service de notification absent arrêtait la réparation qui suivait. | Huit séquences ne dépendent plus de l'envoi. Règle T7. | 14 → 40 sur 40 |
| **#936** | Arrêt de plus de 30 min pendant un cycle : verrou d'eau chaude bloqué, plus aucun cycle. | Le cycle est soldé au démarrage et marqué non valide : il ne règle aucun paramètre. | 11 → 26 sur 26 |
| **#938** | Climatisation laissée dans le mauvais état après une coupure ou un redémarrage. | La décision courante est relue 2 min après la fin de panne ou le démarrage. Les microcoupures ne rendent pas de budget de reprise. | 10 → 24 sur 24 |
| **#939** | Une minuterie finie pendant un arrêt laissait un drapeau levé : armement automatique bloqué, pluie ou poêle figés. | Les échéances perdues sont reprises au démarrage. Règle de contrôle sur toutes les minuteries. | 9 → 22 sur 22 |
| **#934** | Points de rosée indisponibles pour toujours si l'état restauré manque. | Repli sur les capteurs sources. | 1 → 5 sur 5 |
| **#940** | Durée minimale de VMC illisible, traitée comme nulle. Prise manuelle « basse » retardée de 15 min, contre le contrat. | La descente est suspendue, puis reprend pour le temps restant dès que la durée est lisible. La prise manuelle est immédiate. | 7 → 17 sur 17 |
| **#942** | Une nouvelle coupure de courant était ignorée tant que tournait le cycle d'eau chaude de secours de la précédente, jusqu'à une heure. L'alerte partait après ce cycle. | Le cycle est lancé sans être attendu : chaque coupure ouvre un épisode et l'alerte part à 1 min. | 4 → 12 sur 12 |
| **#941** | Stations Netatmo et pont de volets : redémarrage électrique perdu si deux demandes coïncident ou si la prise est injoignable ; « redémarré » annoncé à tort. | Les demandes passent l'une après l'autre, le tir est différé au lieu d'être perdu, et l'annonce suit le constat. | 5 → 17 sur 17 |
| **#943** | Petite Maison : un arrêt, ou un chauffe-eau absent, à 23:55 le jour de fin laissait le cumulus en chauffe, sans mode absence. | La fin de séjour est rattrapée au démarrage, et la demande attend le chauffe-eau. | 10 → 21 sur 21 |
| **#946** | Déshumidificateur : décision perdue si elle tombe pendant un redémarrage ou l'absence du SwitchBot. | En automatique, la décision est réévaluée au retour, sans dépasser deux commandes. En manuel, rien ne change. | 28 → 49 sur 49 |
| **#945** | Climatisation : un changement de mode demandé pendant une commande en cours pouvait être perdu, et l'unité rester dans l'ancien mode. | Le nouveau mode est appliqué dès la fin de la commande, si elle a réussi. | 28 → 35 sur 35 |

### 2.2 Détection

| PR | Ce qui restait muet | Ce qui change | Avant → après |
|---|---|---|---|
| **#931** | NAS Imprimerie et chaudière : la synthèse de santé se taisait si une entrée manquait. | L'entrée manquante est nommée et signalée. Une perte du broker MQTT n'alerte qu'après 12 min. | 5 → 17 sur 17 |
| **#937** | Une batterie faible n'était annoncée qu'une fois. | Rappel chaque jour à 08:30 tant que la pile n'est pas changée. Une seconde pile faible attend ce rappel. | 4 → 10 sur 10 |

### 2.3 Preuve et mesure

| PR | Apport |
|---|---|
| **#933** | Banc d'essai : le YAML réel s'exécute dans un Home Assistant simulé, en CI bloquante. |
| **#935** | `tools/autonomie/` : lit une copie de la base et mesure combien d'incidents se sont réparés seuls, repris ou bloqués. Une relance inhibée est classée « perte » ou « indéterminée », jamais comptée comme nulle. Une clôture prononcée alors que tout est absent est comptée à part. |

---

## 3. Ordre de fusion et de déploiement

**À fusionner dans cet ordre.** Hors contraintes indiquées, l'ordre est libre.

1. **#933**, le banc : les essais des autres PR s'exécutent alors en CI. Aucun déploiement.
2. **#928, puis #930, à déployer ensemble.** #928 seule bloquerait SwitchBot BLE et le pont de volets à la cinquième coupure à retour tardif. Même contrat (`resilience_integrations.md`). La seconde demande une résolution mécanique : garder v3.10 et les deux lignes d'historique, v3.10 au-dessus.
3. **#944**, après #930 : même contrat, garder v3.11 et toutes les lignes d'historique.
4. **#929** : conflit mécanique avec #933 dans `REGISTRE_COUVERTURE_VERIFICATION.md`. Garder 90 checkers, 9 workflows et les deux lignes d'historique.
5. **#932, #936, #938, #939, #940, #942, #943, #946** : réparations indépendantes.
6. **#945**, de préférence après #938 : conflit sur la seule ligne de version de `08_execution.md`, garder v1.7.
7. **#941, seulement après #930** : sans elle, le pont de volets peut être coupé trop tôt. Conflit mécanique dans `pont_idiamant.md` : garder v1.4 et les deux lignes d'historique.
8. **#931, #934, #937, #935**.
9. **Les PR des arbitrages**, une fois celles dont elles dépendent fusionnées :
   - **#948** après #932 ; **#952** après #940 ; **#953** après #928, #930 et #944 (garder v3.12 et toutes les lignes d'historique) ;
   - **#951** et **#949**, de préférence déployées ensemble : #949 rabaisse la consigne quand le pont ne revient qu'après la fin du cycle. #949 a besoin de #936 pour couvrir un redémarrage pendant un cycle ;
   - **#954** et **#956**, indépendantes ;
   - **#955** après #949, à déployer avec #954 ou après elle ;
   - **#957** après #941, dont elle contient le commit ;
   - **#958** après #946, dont elle contient les commits ;
   - **#959** après #948, dont elle contient les commits ;
   - **#960** après #957, dont elle contient les commits ;
   - **#961** après #943, dont elle contient les commits.
   - Cinq d'entre elles modifient les lignes C59, C60 et C61 du registre, voisines : #953, #949, #951, #952 et #955. Garder tous les ajouts ; pour C61, la version de #955. Sur la ligne C60, #953 et #952 ajoutent chacune une phrase.
10. **#950**, la règle des identifiants, **#962**, le motif de la garde du pont chaudière, et **#963**, trois textes sur l'onduleur et la sonde Zigbee2MQTT : aucun déploiement, à tout moment.

**Déployer par petits lots, un jour ou deux entre chaque**, pour savoir à quelle correction attribuer un changement.

| Lot | PR | Rechargements, dans cet ordre |
|---|---|---|
| 1 | #928, #929, #930, #944 | automatisations, scripts, modèles |
| 2 | #932, #936, #939, #942 | automatisations, scripts |
| 3 | #938, #945, #943 | scripts, automatisations |
| 4 | #940, #941, #946 | minuteries, scripts, automatisations |
| 5 | #931, #934, #937 | modèles, automatisations |
| 6 | #948, #953, #954 | automatisations |
| 7 | #951, #949 | scripts, **puis** automatisations, hors cycle ECS |
| 8 | #952 | automatisations |
| 9 | #955 | automatisations, hors cycle ECS |
| 10 | #956 | automatisations |
| 11 | #957 (ou avec #941, au lot 4) | scripts |
| 12 | #958 (ou avec #946, au lot 4) | scripts, **puis** automatisations |
| 13 | #959 (ou avec #948, au lot 6) | automatisations |
| 14 | #960 (ou avec #957, au lot 11) | automatisations |
| 15 | #961 (ou avec #943, au lot 3) | scripts, **puis** automatisations, hors séjour |

Les préconditions de chaque PR s'appliquent à son lot.

**Avant le lot 1**, lancer l'outil de #935 sur une sauvegarde récente. Ce premier bilan sert de référence ; le refaire après un mois. **Lire d'abord les clôtures à tort** : tant qu'il y en a, une même panne compte pour plusieurs, et la comparaison des autres chiffres trompe.

**Compatibilité.** Les 34 PR (#928 à #962, sauf ce rapport) ont été réunies à l'essai : 841 essais simulés sur 841 réussis, contrôles de la CI verts. Dix conflits, tous dans la documentation et résolus comme indiqué : `resilience_integrations.md` (trois fois), `REGISTRE_CHANTIERS.md` (quatre fois), `REGISTRE_COUVERTURE_VERIFICATION.md`, `pont_idiamant.md`, `08_execution.md`. #963, écrite ensuite et sans YAML, s'ajoute à ce cumul sans conflit. Ce cumul n'est pas publié.

---

## 4. Arbitrages

**Plus aucun arbitrage n'est en attente au 2026-12-28.** Les quatorze sujets du §4.1 sont tranchés et ont leur PR. Au §4.2, tout est tranché, retiré ou laissé en l'état ; seuls des textes y sont corrigés (#963). Les annexes citées sont dans [`campagne_autoguerison_20261227_annexes.md`](campagne_autoguerison_20261227_annexes.md).

### 4.1 Tranchés le 2026-12-28

Preuves simulées pour les quatorze. Rien n'est fusionné ni déployé.

| Sujet | Ce qui se passe sans correction | Décision du propriétaire | PR |
|---|---|---|---|
| **Campagne Internet** (prolonge ARB-8) | Internet tombe pendant une coupure secteur, ou l'accès est déjà `off` au démarrage : la campagne ne s'ouvre jamais. Une campagne interrompue se fige : 0 cycle en 72 h. Arrêt dans les 10 s de coupure : la prise de la box reste éteinte. | Mettre en conformité maintenant. Après une coupure de plus de 30 s, la box redémarre 10 min après le retour du courant. | **#948**, après #932 |
| **Zigbee2MQTT, pont hors ligne** (N1) | Pont déjà mort au démarrage : 0 relance, 0 alerte en 24 h. Tentative interrompue par un arrêt : jamais reprise. | Corriger N1 maintenant, par exception à l'ordre des lots de C60. | **#953**, après #928, #930 et #944 |
| **ECS, consigne haute hors cycle** (AR-10 de C59) | Pont chaudière absent au moment de rabaisser : la consigne reste à 55 ou 60 °C sans limite, sans alerte. | Réessayer à la fin de la panne et au retour du pont, **sans alerter**. L'échec durable est signalé à part (ligne suivante). Chantier **C61** ouvert. | **#949** |
| **Eau chaude, échec durable** (septième arbitrage) | Pont commandable mais sourd : la chauffe se termine ballon froid (35 °C en simulation), ou la consigne reste à 54 °C, sans aucun message. | « Une seule alerte, en dernier recours, pour l'eau chaude » : à la fin d'une chauffe sans effet, ou après 30 min de consigne haute hors chauffe. Une panne, un message. | **#955**, après #949 |
| **Fenêtre ouverte pendant un redémarrage** (huitième arbitrage) | La fenêtre n'est plus comptée ouverte : la climatisation démarre environ six minutes après le redémarrage. Le chauffage, lui, reste réduit dans le cas courant, grâce à l'épisode d'aération qui survit au redémarrage. | Relancer un délai de grâce complet à la stabilisation, sans message. Le contrat des ouvertures, « clos et figé », est amendé à cette occasion. | **#956** |
| **Prise coupée par Arsenal qui ne se rallume pas** (neuvième arbitrage) | Un seul ordre de rallumage est envoyé aux prises Zigbee des deux stations Netatmo et du pont de volets. S'il se perd, la prise reste éteinte ; pour une station, elle est ensuite lue comme une coupure volontaire et n'est plus réparée. | Répéter le seul rallumage, cinq ordres en 50 s au plus, **sans jamais recouper**. Une station trouvée éteinte n'est pas touchée ; la prise du pont de volets, elle, est rallumée, comme avant. Trois textes amendés : `homekit_diagnostic.md` §9.1, `pont_idiamant.md` R-PONT-5 et C60 §5.11.1. | **#957**, après #941 |
| **Déshumidificateur bloqué après une coupure ou un redémarrage** (dixième arbitrage) | Prise de mesure sans courant et SwitchBot, sur pile, encore joignable : deux ordres partent dans le vide, le plafond est atteint et la cave n'est plus asséchée. Besoin disparu autour d'un redémarrage : l'appareil tourne sans fin. | N'envoyer aucun ordre sans mesure lisible, puis relancer au retour, retry compris. Réévaluer la décision au démarrage. Aucun message ajouté. **Accepté** : pas de mise en marche, même manuelle, tant que la prise est muette. | **#958**, après #946 |
| **Box coupée en boucle quand seul le nom d'accès est en panne** (onzième arbitrage) | Arsenal juge Internet sur le nom d'accès externe : s'il ne répond plus, la box est coupée même si `8.8.8.8` répond, 5 fois en 24 h simulées. Le choix de ce signal est volontaire (version 3). | Garder ce signal pour ouvrir et fermer la campagne, mais ne continuer les redémarrages que si Internet lui-même ne répond plus : depuis 5 minutes pour le deuxième, durée qui couvre le démarrage de la box ; à l'échéance pour les suivants. Une première coupure perdue est refaite une fois. Aucun message ajouté. **Accepté** : une coupure inutile quand le nom est en panne ailleurs. | **#959**, après #948 |
| **Station Netatmo coupée plusieurs fois pour un seul silence** (douzième arbitrage) | Chaque passage du ping de présent à absent relance une coupure : deux pour une réparation normale, 48 en 24 h simulées si le ping vacille, avec autant de messages. Le contrat dit pourtant « coupure unique, jamais répétée ». | Une nouvelle coupure seulement quand la station a redonné des mesures pendant 2 minutes. Le rattrapage garde sa borne de 24 h. Aucun message ajouté. **Accepté** : pas de plafond journalier, une station qui tombe et revient sans cesse est coupée à chaque silence. | **#960**, après #957 |
| **Petite Maison : eau chaude au début et à la fin du séjour** (treizième arbitrage ; règle aussi ARB-5 de l'audit transverse du 2026-12-24) | Pas d'eau chaude si Home Assistant est arrêté à 00:05 le jour d'arrivée, ou si le chauffe-eau est injoignable à cet instant ; dans ce second cas, « Début séjour » part quand même. Un ordre en échec à l'arrivée ou au départ n'est ni relancé ni signalé : les scripts s'arrêtent avant leur message d'échec. Au départ, le ballon chauffe encore 48 h après. | Attendre le chauffe-eau, rattraper un début manqué, constater le résultat sur le chauffe-eau, trois essais au plus, puis le message d'échec déjà prévu. **Accepté** : une absence mise à la main pendant un séjour programmé est levée au redémarrage suivant. | **#961**, après #943 |
| **Garde du pont chaudière** (quatorzième arbitrage) | **Rien : ce défaut n'existe pas, le constat est retiré.** Le rapport affirmait qu'après une coupure MQTT le pont restait `offline` alors qu'il était revenu. Il reprenait une phrase fausse des contrats d'Arsenal, elle-même recopiée d'un commentaire périmé de Boilerack. Celui-ci republie `online` et se réabonne aux commandes à chaque reconnexion : lu dans son code, puis essayé avec un vrai courtier et une chaudière simulée (retour en 30 à 45 s). Non observé sur l'installation. | Garder la garde telle quelle. Corriger seulement les textes : quatre documents et deux commentaires YAML. | **#962** |
| **Eau chaude, commande perdue pendant un cycle** (D1, D2, D4 de C59) | Un retry existe déjà, mais il ne part pas quand la dernière réponse affichée est l'`applied` d'une commande précédente : l'armement en conclut qu'il n'y a rien à renvoyer. | Réparer ce retry par trois modifications. Les Lots 1 et 2 de C59 restent à décider. **À savoir** : un boost appliqué dont la réponse se perd est annulé par le renvoi ; le ballon finit jusqu'à 1 °C sous la cible. | **#951** |
| **Pont chaudière en panne** | Commande du chauffage et de l'ECS perdue pendant des heures : aucune notification, seule la tuile système change. | Alerter après 30 min, sur mobile et en persistante. | **#954** |
| **VMC après retour des relais** (A12 de C60) | Décision prise relais indisponibles : jamais appliquée au retour. L'alerte persistante « Non conforme » s'affiche, mais rien ne corrige. Deux relais ouverts, donc VMC arrêtée : aucune alerte. | Réappliquer au retour des relais, par exception à A12, **sans alerte nouvelle** : la VMC ne justifie pas de déroger au silence. Une VMC arrêtée, ou deux relais fermés, restent donc sans message. **Non traité** : si un seul relais n'obéit plus, watchdog et réapplication se répondent sans fin (environ 2 000 ordres par heure en simulation, déjà sur `main`) | **#952**, après #940 |

**Rectificatifs.** Cinq points de la première version de ce tableau étaient faux ou incomplets :

- **Eau chaude** : elle ne disait pas qu'un retry existe, et laissait croire qu'aucune réponse n'est rattachée à sa commande. Le script du pont vérifie bien le `request_id` ; seule la relecture dans `appliquer_consigne_confirmee.yaml` ne le fait pas (D7). D7 reste ouvert, et l'annexe H ne doit pas être livrée seule : le retry réparé dépend du comportement actuel.
- **Pont chaudière** : elle proposait d'étendre `10240000000019`. Cette automatisation ne traite que le mode Confort. L'alerte a donc la sienne.
- **VMC** : elle ne disait pas que l'alerte de non-conformité existe déjà.
- **Fenêtre ouverte** : elle annonçait un chauffage qui reprend. C'est faux dans le cas courant ; seule la climatisation n'était pas protégée. Elle disait aussi le défaut lié à l'ordre de retour des capteurs, alors qu'il se produit dans tous les cas : les contacts normalisés retrouvent leur état au démarrage.
- **Déshumidificateur** : l'essai imposait le critère d'humidité au lieu de le laisser se calculer. Si le besoin disparaît pendant l'arrêt de Home Assistant, l'appareil s'arrête déjà quand la mesure d'humidité arrive après le démarrage ; il tourne sans fin quand elle est déjà publiée, ou quand le seuil a été franchi dans les 5 minutes précédentes. À l'inverse, la coupure de courant était sous-estimée : l'appareil ne repartait plus du tout.

### 4.2 Ensuite

> **Principe rappelé par le propriétaire le 2026-12-28** : « Arsenal doit rester un système silencieux. Un majordome discret et prévenant. » Les recommandations ci-dessous qui ajoutent une alerte ont été écrites avant ce rappel : elles sont à réexaminer à sa lumière.

| Sujet | Constat | Recommandation |
|---|---|---|
| **Eau chaude, réglage faussé par un cycle interrompu** | **Recommandation retirée le 2026-12-28.** L'essai supposait que la chaudière s'arrêtait avec Home Assistant. Elle garde en fait sa consigne et finit de chauffer : le réglage bouge de 0,2 à 0,4 °C, comme après un cycle normal, et une désinfection n'est déclarée réussie que si le ballon a atteint sa cible. | Ne rien changer. Le correctif de l'annexe G ferait échouer à tort des désinfections réussies. |
| **Alarme** | Deux comportements, présentés au propriétaire hors dépôt. Leur détail n'est pas publié ici, car ce dépôt est public. | **Clos le 2026-12-28 : ne rien ajouter.** Le rejeu montre qu'Arsenal couvre déjà les cas principaux. |
| **Destinataire unique** | **Constat corrigé le 2026-12-28.** Les alertes vont à un seul téléphone, ce que `reveils.md` (INV-REV-8) et `nas_imprimerie/notification.md` écrivent pour leur domaine. « Si ce service disparaît, personne ne le sait » était faux dans le cas essayé : au premier message perdu, Home Assistant ouvre une entrée dans Réparations (simulé). Seul un réglage du téléphone laissé vide reste sans trace. | **Proposition retirée le 2026-12-28.** Un second destinataire reste un choix d'usage du propriétaire. |
| **Plafond journalier de coupures électriques** | Le cas principal, deux stations Netatmo jusqu'à 48 coupures par jour, est corrigé au §4.1. Restent les appareils qui reviennent puis se figent sans cesse : un épisode à chaque fois, jusqu'à 50 coupures par jour pour le pont de volets en simulation. | **Plafond écarté le 2026-12-28** pour les stations. Même choix proposé pour le pont, tant que le cas n'est pas observé : un plafond pourrait laisser un appareil en panne. |
| **Récidive** | 20 gels réparés en 24 h : 20 messages « relance OK » sur le téléphone. Ces messages sont déjà le signal d'usure. | **Proposition retirée le 2026-12-28** : une alerte de plus répéterait ce que les messages disent. |
| **Défauts vus par personne** | **Constat réduit le 2026-12-28.** Une automatisation invalide est déjà signalée par Home Assistant dans Réparations (vérifié en simulation), et un appareil supprimé mais encore déclaré est vu par l'audit de `ha-state-archive` (essayé sur la version publique). Restent deux oublis sans lecteur : un appareil jamais déclaré dans une relance (`couverture_entrees_resilience_incomplete`) et un appareil déclaré mais désactivé (`ancrage_chaines_resilience_non_conforme`). | **Tranché le 2026-12-28 : « Ne rien changer. »** Écart accepté avec `resilience_integrations.md` (R-COUVERTURE-4, « redevient un écart visible ») : les deux contrôles se lisent à la main. |
| **Déshumidificateur, décision réappliquée sans raison** | Chaque changement du besoin renvoie la décision en cours : deux commandes de plus à un appareil qui n'obéit pas. En manuel, un appareil arrêté à son bouton est relancé. | **Recommandation retirée le 2026-12-28.** Ne rien changer : le gain est faible, et la répétition rattrape aussi des consignes perdues. L'annexe J reste pour mémoire. |
| **Petite Maison, séjour saisi le jour même** | Un séjour enregistré le jour d'arrivée après 00:05 ne démarre pas seul : il faut demander « Mode Éco » à la main. Constaté en simulation, avec ou sans #961. Par ailleurs, le pilote Overkiz date l'absence d'un an : au-delà d'un an sans séjour, le chauffe-eau peut reprendre la chauffe (lu dans son code, non essayé). | Ne rien changer. Le contrat l'écrit : les paramètres de planification « ne déclenchent aucune action immédiate », et le bouton « Mode Éco » existe. |
| **Pont de volets, tir après le plafond** | Si sa prise revient plus de 80 min après le palier, l'épisode est clos sans redémarrage électrique (R-PONT-4). | Garder la règle. À revoir seulement si le cas est observé. |
| **Prise laissée éteinte par un arrêt** | Arrêt pendant les 8 s de coupure d'une station ou du pont de volets : la prise reste éteinte, puis passe pour une coupure volontaire. | Mémoriser la coupure en cours. Rare : à faire seulement si une mémoire de ce type est créée pour un autre besoin. |
| **Courbe de chauffe** | Correction décidée pendant que la chaudière n'est pas commandable : elle n'est pas envoyée à son retour. Rejoué le 2026-12-28 : si la maison a encore froid, l'ajustement du lendemain à 10 h envoie la valeur complète et rattrape l'écart. Un redémarrage de Home Assistant le rattrape aussi. | **Proposition retirée le 2026-12-28.** Ne rien changer : Arsenal se rattrape seul, et `retry_transactionnel.md` §2.2 exclut une réapplication automatique. |
| **Arrêt sur onduleur** (répond à ARB-3) | Fait établi par le propriétaire le 2026-12-28 : l'onduleur est relié au NAS. Si le NAS s'arrête avant les 10 dernières minutes de batterie, Home Assistant perd probablement la lecture de l'onduleur et n'est jamais arrêté proprement (simulé, mesures indisponibles) ; il est coupé net, puis devrait redémarrer seul au retour du courant. S'il s'arrête après, l'arrêt est propre, mais la machine peut rester éteinte si le courant revient avant l'épuisement de l'onduleur. Aucune automatisation du dépôt n'arrête le NAS : son délai est un réglage du NAS, non connu. | **Tranché le 2026-12-28 : ne rien changer dans Arsenal**, vérifier une case sur le NAS (§6). Écrit au contrat `ups_arret_ha.md` §6.1 par #963. Option écartée : arrêter le NAS en dernier et lui faire couper l'onduleur, qui demande un essai réel. |
| **Panne de Home Assistant lui-même** | Aucun mécanisme du dépôt ne la signale. | **Proposition retirée le 2026-12-28.** Il faudrait un système de plus, hors d'Arsenal, sur le NAS. |
| **NAS Imprimerie, ordre des états** | **Constat réduit le 2026-12-28.** `synthese_sante.md` se contredit (§7.1 contre §9), mais l'en-tête du capteur tranche : les données incomplètes priment « volontairement » sur les défauts. L'exemple de la batterie faible était théorique : la sonde n'émet pas cet état aujourd'hui (§7.4). | Garder le comportement. Au plus, aligner la phrase du §7.1. |
| **NAS Imprimerie, messages répétés** | Des coupures longues et répétées du broker notifient à chaque fois. `alerte.md` impose le retour immédiat. | Ne rien changer tant que le cas n'est pas observé. |
| **NAS de la maison** | La santé du NAS (disques, SMART, volume) ne se voit que sur la tuile système. Seule la surchauffe envoie un message. La synthèse classe `degrade` et `crashed`, les mots de Synology pour un volume dégradé ou perdu, en `unknown` et non en `critical` (essayé sur le banc) : une alerte sur `critical` seul manquerait la pire panne. Non vérifié : les mots exacts envoyés par ce NAS, et si ses propres notifications sont déjà réglées. | **Tranché le 2026-12-28 : « Ne rien ajouter, le NAS prévient lui-même. »** Reste à vérifier sur le NAS que ses notifications sont activées. |
| **Bluetti muette** | Aucune alerte. | Ne rien ajouter : Arsenal reste silencieux. |
| **Climatisation, admissibilité au démarrage** | Trois évaluations peuvent partir trop tôt : arrêt de 5 min au plus après certains redémarrages, aucun effet durable sur 279 cas simulés. Les contrats imposent la forme actuelle. | Priorité basse : ne rien changer. |
| **Climatisation, besoin éteint** | `00_admissibilite.md` prévoit l'extinction si le besoin est `off` ; la réconciliation ne le teste pas. Vu seulement à états forcés, jamais avec les vrais modèles. | Aligner le contrat ou le YAML à la prochaine évolution du domaine. |
| **Texte de C60 §5.2** | « Aucun churn » est vrai pour les états, faux pour les événements : environ 86 000 sur 30 jours, 30 Mo estimés. | **Phrase corrigée par #963 le 2026-12-28**, volume laissé tel quel. Ne jamais exclure `call_service` : c'est la source du bilan d'autonomie. |

---

## 5. Reste possible sans arbitrage

- **Cinquième tentative interrompue.** Un arrêt pendant l'attente de la 5ᵉ relance laisse la chaîne bloquée sans message, contre R-RECOV-6. Correctif prêt en annexe F, à publier après la fusion de #928, #930 et #932, dont il touche les fichiers.
- **Journal des relances inhibées.** Une ligne `issue=inhibee motif=…` donnerait le motif exact au bilan d'autonomie, qui le déduit aujourd'hui. Demande d'étendre la liste du §13.3.

---

## 6. À relever sur l'installation

| Avant ou après | À relever | Pourquoi |
|---|---|---|
| Avant | `input_boolean.panne_secteur_active` à `on` alors que le courant est présent | Épisode déjà bloqué : le remettre à `off` (#929). |
| Avant | `input_number.*_reload_tentatives` non nul alors que l'équipement répond | Chaîne déjà bloquée : remettre à 0 (#930, #932). |
| Avant | `input_boolean.ecs_cycle_en_cours` à `on` sans cycle ni watchdog actif | Verrou déjà orphelin : redémarrer Home Assistant après déploiement (#936). |
| Avant | `sensor.batteries_faibles`, attribut `faibles` | Ces piles seront rappelées dès le lendemain (#937). |
| Avant | `input_text.boiler_req_dhw_set_setpoint` non vide hors commande | Le vider (#932). |
| Après | Prochaine coupure secteur ou Internet | Chaque intégration absente doit être relancée au plus tard 10 min après la fin de l'épisode (#928, #929). |
| Après | Prochain arrêt de Home Assistant de plus de 30 min | Aucun drapeau levé avec sa minuterie `idle` (#936, #939). |
| Après | Prochain redémarrage électrique d'une station | L'historique de la prise doit montrer un seul `off`, puis `on`, et le message dire « redémarrée » (#941, #957). |
| Avant | Attributs de `water_heater.petite_maison` pendant une absence | `away_mode` vaut `on` ; sinon, ne pas déployer (#961). |
| Avant | Tableau de bord « ID Automatisations », préfixe `1012 - system` | Il doit proposer `10120000000036` ; sinon, ne pas déployer et recalculer (#954). |
| Avant | Tableau de bord « ID Automatisations », préfixe `1025 - ecs` | Il doit proposer `10250000000034` ; sinon, ne pas déployer et recalculer (#955). |
| Après | Sept jours de chauffes normales, désinfection comprise | Aucune alerte d'eau chaude (#955). |
| Après | Nombre d'alertes « Commande impossible » sur un mois | Zéro hors vraie panne (#954). Non mesurable avant : `recorder.yaml` n'enregistre pas les gardes du pont. |
| Après | Prochain redémarrage avec une fenêtre du séjour ou de la chambre parents ouverte | `binary_sensor.fenetre_ouverte_maison_avec_delai` à `on` au plus tard deux minutes après la stabilisation (#956). |
| Après | Prochaine coupure de courant de plus de 30 min avec besoin d'assécher la cave | `switch.deshumidificateur` reste-t-il joignable ? Aucun ordre tant que la prise est `unavailable`, puis reprise environ 2 min après son retour (#958). |
| Après | Prochaine panne du seul nom d'accès externe | Une seule coupure de la box, puis aucune tant que `binary_sensor.internet_disponible` est `on`. Combien de temps la box met-elle à redémarrer (moins de 8 min attendu) ? (#959) |
| Après | Prochain gel d'une station Netatmo | Une seule coupure et un seul message, puis l'automatisation revient au repos 2 à 3 min après le retour des mesures (#960). |
| Après | Page de la Petite Maison, hors séjour : « Mode Éco », puis « Absence » | `away_mode` à `off`, puis à `on`, en moins de 2 min, sans aucun message (#961). |
| Après | Dernier déclenchement de `10250000000030`, pendant sept jours | Aucun renvoi sans « ECS timeout » au journal (#951). |
| Après | Prochaine absence des relais de VMC | Bonne vitesse dans la minute qui suit leur retour, ou à la fin de la durée minimale (#952). |
| À tout moment | NAS de la maison, Panneau de configuration, rubrique Notification | Notifications activées, pannes de disque et de volume comprises : Arsenal ne les signale pas par message. |
| À tout moment | NAS de la maison, Panneau de configuration, Matériel et alimentation, Général | « Redémarrer automatiquement après une panne d'alimentation » cochée : le NAS revient seul après une longue coupure. |
| Après | Couper 15 min la remontée du NAS Imprimerie | Une notification, puis le retour à `ok` (#931). |

---

## 7. Limites et écarts de méthode

- **Fréquences inconnues.** Les défauts sont démontrés, pas leur survenue. Le bilan d'autonomie est fait pour la mesurer.
- **Le banc simule les équipements.** Il exécute le vrai YAML, les vrais helpers et les vraies minuteries, mais pas les intégrations, le superviseur ni MQTT.
- **Branches.** Une branche `claude/autoguerison-<sujet>` par PR, pour les garder indépendantes, au lieu de la seule branche désignée pour la session.
- **Lecture de Boilerack.** Pendant la campagne, un agent a cloné `antoinevalentinHA/boilerack`, dépôt public hors du périmètre de la session ; le clone a été supprimé et rien n'en a été repris. Le 2026-12-28, le dépôt a été ouvert en lecture seule, avec l'accord du propriétaire. Rien n'y a été modifié. Cette lecture a fait tomber un constat (garde du pont chaudière, §4.1).
- **Essais de C60, de l'eau chaude et du chauffage** : aucune validation terrain n'est revendiquée. Les verrous de C60 (lots 3b et 3c) et l'arbitrage sur le watchdog d'eau chaude sont respectés.
- **Essais et CI.** Tant que #933 n'est pas fusionnée, la CI d'une PR ne joue pas ses essais simulés : ils ont été joués dans la session, sur la branche et sur `main`. La fusion de #933 en premier lève cette limite pour toutes les suivantes.
- **Contrôles.** Aucun contrôle existant n'a été assoupli. Deux corrections s'accordaient d'abord une exception (un usage de `last_changed` interdit par le checker du déshumidificateur, un retry immédiat interdit par le contrat 08 de la climatisation) : les deux ont été réécrites sans elle.
