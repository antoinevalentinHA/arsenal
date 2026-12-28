# CONTRAT ARSENAL — CLIMATISATION
## 07 — Exécution — Application idempotente

**Version contrat :** v1.7

---

## Rôle

- Lire exclusivement la décision canonique (`sensor.clim_target_mode`)
- Émettre les commandes nécessaires pour amener l'état réel du système climatique en conformité avec la décision canonique
- Constater le résultat via post-condition et programmer une reprise différée en cas d'échec

---

## Entrées d'exécution

| Entité | Rôle |
|---|---|
| `sensor.clim_target_mode` | Mode cible — autorité décisionnelle unique |
| `sensor.consigne_clim_appliquee` | Consigne dérivée selon présence (COOL) |
| `input_number.consigne_heat_clim` | Consigne HEAT envoyée à `climate.clim` |
| `binary_sensor.clim_silencieux_autorise` | Mode silencieux — plage horaire et présence |

Ces entrées sont lues, jamais produites par la couche Exécution.

L'application de la consigne HEAT est portée par une automation dédiée
(`automation.clim_application_consigne_heat`) qui réagit à un changement
du slider ou à l'entrée effective en mode HEAT, sans jamais forcer le
mode ni l'allumage.

---

## Helpers de résilience

| Entité | Rôle |
|---|---|
| `input_boolean.clim_execution_echec` | Matérialise un échec d'exécution en cours |
| `counter.clim_execution_retry_count` | Compte les échecs consécutifs |
| `timer.clim_retry` | Ordonne la reprise différée |

Ces helpers portent la mémoire de résilience. Ils ne prennent aucune décision thermique.

---

## Garanties

- N'embarque aucune logique métier
- N'effectue aucun arbitrage
- N'envoie aucune commande redondante au sein d'une même exécution
- Ne peut ni modifier ni requalifier la décision canonique
- Ne corrige jamais une décision
- N'effectue aucun retry immédiat ni boucle interne — toute ré-émission est strictement différée, bornée et pilotée par des mécanismes externes (timer + compteur)
- Ne conserve aucune mémoire locale interne au script — la mémoire de résilience est externalisée via des helpers dédiés
- Les scripts physiques (`clim_exec_apply_cool`, `clim_exec_apply_dry`,
  `clim_exec_apply_heat`) appliquent une garde de stabilisation après
  allumage physique avant émission d'une commande HVAC.
- Toute vérification d'état HVAC après allumage doit reposer sur une
  lecture fraîche de `climate.clim`, postérieure à la stabilisation.

---

## Conditions de non-émission

Aucune commande n'est envoyée si :
- la cible est hors contrat (`cool`, `dry`, `heat`, `off` sont les seules valeurs acceptées),
- l'état courant est déjà conforme à la cible (idempotence — chaque commande est précédée d'une vérification de l'état courant).

Si les entités d'exécution (`climate.clim`, `switch.clim_power`) sont `unknown` ou `unavailable` au moment de l'appel :
- aucune commande n'est émise,
- ce cas n'est pas une abstention neutre,
- il est qualifié comme un échec infra et déclenche la reprise différée.

---

## Résilience d'exécution

La couche Exécution est tolérante aux indisponibilités temporaires du système (ex : perte Wi-Fi du module climatisation).

En cas d'échec d'application, trois conclusions sont distinguées :

| Conclusion | Cause | Traitement |
|---|---|---|
| Abstention silencieuse | Cible hors contrat | Aucun marquage, aucune reprise |
| Échec infra | Entités indisponibles au moment de l'appel | Marquage + reprise différée |
| Échec post-condition | Commande émise mais état cible non atteint — que la commande ait été refusée à l'émission (module injoignable) ou acceptée sans effet | Marquage + reprise différée |

### Échec d'émission — non-fatalité obligatoire

Une commande peut échouer **à l'émission**, alors même que les entités d'exécution
sont connues de Home Assistant : le module Airstage est hors du réseau (perte Wi-Fi,
unité débranchée) et l'appel de service remonte une erreur. Ce cas n'est **pas** un
échec infra au sens du tableau ci-dessus : les entités n'étaient pas `unavailable`,
rien ne pouvait être anticipé avant l'appel.

**Règle opposable — la couche Exécution conclut toujours.** Aucun échec de commande
ne peut interrompre la séquence avant sa qualification. Les appels physiques des
exécutants (`clim_exec_apply_*`) et les appels d'exécutants du script d'exécution
portent `continue_on_error: true` : la séquence va à son terme, la post-condition
constate l'état cible non atteint, et la reprise différée s'arme normalement.

Ce n'est ni un retry (l'étape échouée n'est jamais ré-émise dans la même exécution),
ni une abstention (l'échec est marqué) : c'est la garantie que les étapes de
qualification et de conclusion sont **inconditionnellement atteintes**.

> **Prérequis d'intégration — la garantie est conditionnelle.**
> `continue_on_error` ne contient que les `HomeAssistantError` : Home Assistant
> traite toute autre exception comme un défaut de programmation et la laisse
> remonter. La garde ci-dessus n'opère donc que si l'intégration qui porte la
> commande traduit ses échecs de transport en `HomeAssistantError`. Sans cette
> traduction, l'exception traverse la garde et avorte le script — marquage et
> reprise compris.
>
> **Prérequis satisfait depuis le 2026-08-23.** Le fork Airstage traduit les
> échecs de transport de ses commandes d'écriture (`entity.airstage_command`,
> `antoinevalentinHA/ha_airstage#7`), et la copie vendorisée de
> `custom_components/fujitsu_airstage/` porte cette traduction depuis la
> resynchronisation `8f843fb`. La clause ci-dessus est donc opérante.
>
> **Ce qui reste non prouvé :** la chaîne complète — commande refusée, échec
> contenu, post-condition constatée, reprise armée — n'a pas encore été observée
> en conditions réelles. Le protocole est décrit au § « Vérification terrain »
> ci-dessous. Tant qu'il n'a pas été exercé, la garantie est établie par
> construction, pas par observation.

### Vérification terrain — protocole

1. Rendre le module injoignable (couper son alimentation ou son accès réseau),
   sans attendre que les entités passent `unavailable` — le cas visé est
   précisément celui où elles restent connues de Home Assistant.
2. Provoquer une exécution : changer `sensor.clim_mode_commande` ou appeler
   `script.clim_execution`.
3. Constater, dans l'ordre :
   - le journal porte une ligne d'erreur **sans pile d'appels** (et non plus une
     trace complète) ;
   - `input_boolean.clim_execution_echec` passe à `on` ;
   - `counter.clim_execution_retry_count` vaut 1 ;
   - `timer.clim_retry` est armé à 30 s.
4. Rétablir le module et vérifier que la reprise applique la cible.

L'échec de l'une de ces constatations invalide la clause de non-fatalité et non
la politique de reprise, qui lui est antérieure.

### Cause de l'échec — reconstruction structurelle, sans état durable

Les deux causes reçoivent **volontairement le même traitement initial** : marquage et
reprise différée. La distinction est **reconstruite par la topologie des reprises**, non
par un état persisté :

- la **reprise différée** est **agnostique par conception** — elle traite l'incident quel
  qu'il soit, dans sa borne ;
- le **réarmement après récupération** distingue **déjà** le cas infrastructure, par ses
  **déclencheurs** (fronts qui n'existent que si les entités étaient indisponibles) et par
  ses **conditions live** au moment de la récupération.

> **Aucun helper, attribut ou état durable de cause n'est requis, et aucun n'est créé.**
> Persister la cause qualifiée à l'instant de l'échec créerait une **seconde source de
> vérité figée**, potentiellement périmée : un échec post-condition suivi d'une chute
> réelle de l'intégration serait étiqueté `postcondition` alors que le réarmement est la
> réponse correcte — que la topologie actuelle produit déjà.

**La politique de reprise est inchangée** : deux reprises différées après la tentative
initiale, paliers +30 s puis +90 s.

La ré-émission en cas d'échec :
- est différée (pas de retry immédiat) : +30 s au premier échec, +90 s au deuxième
- est strictement bornée à deux reprises après la tentative initiale
- s'arrête en cas d'échec persistant avec émission d'une notification persistante
  (mécanisme : voir « Notification d'échec persistant » ci-dessous)

La couche Exécution reste pure : elle applique, constate et délègue la reprise. Elle ne décide pas de la stratégie thermique.

Les post-conditions ne sont pas évaluées immédiatement après émission
des commandes physiques (voir « Stabilisation post-allumage » ci-dessous).

---

## Stabilisation post-allumage

Après un allumage physique — et **uniquement dans ce cas** — la couche
Exécution observe un **délai de stabilisation** avant de relire l'état HVAC et
de qualifier le résultat.

### Ce que la stabilisation protège

- La **lecture fraîche** de `climate.clim` sur laquelle reposent la **garde
  d'idempotence** (ne pas ré-émettre une commande déjà satisfaite) et la
  **qualification de la post-condition** (succès / échec / reprise).
- L'absorption de la **latence de propagation** de l'intégration
  climatisation : ses états dérivés ne sont garantis ni simultanés ni immédiats
  pendant une transition (cf. [`09_securite.md`](09_securite.md), « phase
  normale d'allumage »).

### Ce que la stabilisation ne fait pas

- Elle **n'existe pas pour allumer l'unité**. L'allumage n'en dépend pas :
  l'intégration climatisation **rallume automatiquement** l'unité éteinte
  lorsqu'un mode lui est demandé. La temporisation est **postérieure** à
  l'allumage, jamais sa condition.
- Elle **n'est ni une reprise (retry) ni une correction de décision** : elle ne
  ré-émet rien et ne requalifie jamais `sensor.clim_target_mode`.
- Elle **ne garantit pas la cinétique interne** de l'unité (délai réel de
  bascule du mode) ; elle borne seulement la fenêtre d'observation avant
  qualification.

> Le **principe** de stabilisation est contractuel. Son **dimensionnement** est
> **empirique** et révisable : il n'est adossé à aucune mesure instrumentée à ce
> jour. Origine, historique et limites sont consignés dans l'investigation
> [`investigation_temporisation_allumage_hvac.md`](../../audits/01_rapports/climatisation/investigation_temporisation_allumage_hvac.md).

### Phénomène transitoire d'allumage (connu, non-bug)

La séquence d'allumage — mise sous tension puis application du mode demandé —
combinée à la propagation des états peut faire apparaître **brièvement** le mode
précédemment retenu par l'unité avant le mode demandé :

```text
off → (mise sous tension) → mode retenu momentané (ex. dry) → mode demandé (ex. cool)
```

Ce passage est **transitoire** et relève de la **phase normale d'allumage** : il
provient de la séquence d'allumage et de la propagation des états, **non** d'une
incohérence décisionnelle Arsenal — `sensor.clim_target_mode` ne prend jamais
cette valeur intermédiaire. La cohérence **persistante** (au-delà du transitoire)
reste couverte par le Watchdog (cf. [`09_securite.md`](09_securite.md)).

---

## Automation de reprise

| Entité | Rôle |
|---|---|
| `automation.clim_reprise_apres_erreur` | Relance `script.clim_execution` à l'expiration de `timer.clim_retry` |

Conditions de relance :
- `input_boolean.clim_execution_echec` est `on`
- `sensor.clim_target_mode` est dans `['cool', 'dry', 'heat', 'off']`
- `counter.clim_execution_retry_count` ≤ 2

---

## Décision changée pendant une exécution

Une exécution lit la décision une seule fois, à son départ. `script.clim_execution`
est en `mode: single` : un appel reçu pendant qu'il s'exécute est ignoré. Sans relais,
la nouvelle décision est perdue : l'exécution conclut au succès sur l'ancienne cible.
Si l'incohérence était déjà active, le watchdog ne voit aucun front.

| Entité | Rôle |
|---|---|
| `automation.clim_application_automatique` | Relaie tout changement de `sensor.clim_mode_commande` vers `script.clim_execution` |

Règles (v1.7) :

- Le relais **attend la fin** de l'exécution en cours. Si elle a **réussi**, il relance
  le script, qui relit la décision courante. Hors exécution, la relance est immédiate.
- Si elle a **échoué** (`input_boolean.clim_execution_echec` à `on`), il ne relance
  **rien** : ce serait un retry immédiat. La reprise différée déjà armée relit elle
  aussi la décision et garde son rythme.
- L'exécution en cours n'est **jamais interrompue** : le relais l'appelle par
  `script.turn_on`, et non directement. Son `mode: restart` ne coupe que l'attente.
- Plusieurs changements pendant une même exécution donnent **une seule** relance. La
  dernière décision l'emporte.
- Pendant une exécution, un changement d'attribut sans changement de décision est
  ignoré. Il entraînerait une seconde exécution inutile.
- Le Guard ([`09_securite.md`](09_securite.md)) ne passe pas par ce relais : quand la
  décision devient `off`, il coupe toujours aussitôt.
- L'attente est bornée à 5 min. Au-delà, l'appel est ignoré par le script, comme avant.

**Perte assumée** : si la décision change pendant la dernière tentative et que celle-ci
échoue, plus aucune reprise n'est armée. La nouvelle décision attend le prochain
changement ou le réarmement après récupération. L'échec reste marqué et notifié.

Limite connue : si Home Assistant s'arrête avant cette relance, moins d'une minute
après le changement, l'incohérence n'est pas encore établie. Au redémarrage, elle ne
l'est pas non plus si l'unité a répondu avant la fin du démarrage. L'ancien mode reste
alors en place jusqu'au prochain changement.

---

## Réarmement après récupération

La reprise différée est **volontairement bornée** (au plus deux reprises après
la tentative initiale). Une fois la borne atteinte pendant une indisponibilité
prolongée de l'infrastructure, plus aucun filet ne relance l'exécution : la
reprise est neutralisée (`counter > 2`), le watchdog ne se déclenche que sur le
**front** d'incohérence (déjà consommé), et le transit attend un **changement**
de décision. L'exécution peut alors rester en état « échec latché » alors même
que l'infrastructure Airstage a récupéré et que la décision réclame toujours
une action.

Une automation de réarmement lève cet angle mort :

| Entité | Rôle |
|---|---|
| `automation.clim_rearmement_apres_recuperation` | Réarme le budget de reprise et relance `script.clim_execution` sur un **front de récupération** de l'infrastructure |

Déclenchement — **fronts de récupération uniquement** (jamais en continu) :
- retour de disponibilité d'une entité d'exécution (`climate.clim` ou
  `switch.clim_power` quittant `unavailable`/`unknown`, stabilisé 15 s), ou
- `binary_sensor.retour_ok_airstage` passe `on` (reload Airstage abouti), ou
- `binary_sensor.panne_secteur_en_cours` est passé de `on` à `off` depuis 2 min
  (v1.6). L'épisode se clôt 5 min après le retour du courant : l'unité peut
  répondre avant, et son propre front est alors refusé par la garde secteur. La fin
  de l'épisode le remplace. Le délai de 2 min sert au redémarrage : si le courant
  est revenu pendant l'arrêt, l'épisode se clôt dès la stabilité, avant que la
  réconciliation d'admissibilité ait révisé la décision restaurée.

Conditions de réarmement :
- en fin de panne, le signal est resté `on` **au moins 30 s** : une coupure plus
  courte n'ouvre pas d'épisode
  ([`11_temporalite.md`](../pannes/secteur/11_temporalite.md)) et ne rend pas de budget
- `input_boolean.clim_execution_echec` est `on`
- `sensor.clim_target_mode` est dans `['cool', 'dry', 'heat', 'off']`
- `input_boolean.systeme_stable` est `on` et `binary_sensor.panne_secteur_en_cours` est `off`
- `climate.clim` et `switch.clim_power` sont réellement disponibles

Action : `counter.reset` puis relance unique de `script.clim_execution`. La
post-condition du script re-borne aussitôt la reprise. Le réarmement reste donc
**strictement borné** (au plus trois tentatives par front de récupération),
sans polling ni matraquage de l'actionneur.

Le script choisit la reprise d'après le compteur **relu à sa conclusion**, après
incrément. Si le réarmement rend le budget pendant une exécution déjà lancée, sa
relance est ignorée (`mode: single`), mais la reprise suivante s'arme quand même.

Garantie de non-régression : un device **disponible mais qui refuse
durablement** la commande (échec post-condition sans indisponibilité) ne
produit aucun front de récupération — il **n'est pas** réarmé, et la borne
d'origine tient. Seule une récupération d'infrastructure (retour de l'unité, de
l'intégration ou du courant après un épisode) ré-ouvre un budget. Une série de
microcoupures n'en ré-ouvre aucun.

Limite connue : une coupure de moins de 30 s survenue pendant les 2 min qui suivent la
fin de l'épisode annule cette relance. L'échec reste alors latché et notifié.

---

## Notification d'échec persistant

L'échec persistant est **matérialisé pour l'opérateur** par une notification
persistante, portée par une couche d'observabilité dédiée — jamais par le
script d'exécution lui-même, qui se contente de constater l'état.

| Entité | Rôle |
|---|---|
| `automation.clim_notification_echec_execution` | Projection UI strictement observable de l'échec d'exécution persistant |

Doctrine :

- **Source de vérité unique** : `input_boolean.clim_execution_echec`.
  L'automation de notification **ne l'écrit jamais** ; seule la conclusion du
  script d'exécution le pilote.
- **Création** : échec latché **et** budget de reprise épuisé
  (`counter.clim_execution_retry_count` > 2 — même sémantique de borne que le
  réarmement après récupération). Un échec transitoire encore couvert par la
  reprise différée reste silencieux.
- **Maintien** : la notification demeure tant que l'échec reste latché — y
  compris pendant un réarmement après récupération (compteur remis à zéro,
  booléen inchangé) : l'échec n'a pas disparu, la notification non plus.
- **Suppression** : la disparition de l'échec (booléen `off`, quelle qu'en
  soit la cause — exécution validée ou purge) retire la notification.
- **Reconstruction** : entièrement recalculable depuis le seul état courant ;
  ré-évaluée au démarrage sur `input_boolean.systeme_stable`.
- **Isolement** : `notification_id` dédié (`clim_execution_echec`), distinct
  de la notification de mode actif (`clim_mode_actif`) ; aucune commande
  matérielle, aucune décision, aucun accès aux entités d'exécution.
- **Message neutre** : le message **ne présuppose aucune récupération future de
  l'intégration** et **ne qualifie ni `infra` ni `postcondition`**. Il indique
  seulement que l'exécution a échoué durablement et que le budget de reprise
  différée est épuisé. **La cause n'est pas reconstruite depuis les états live au
  moment de la notification** : ceux-ci ont pu évoluer depuis la qualification
  initiale et ne constituent pas une preuve rétrospective du type d'échec.
  Formulation fonctionnelle cible — « L'exécution de la climatisation a échoué de
  manière persistante et le budget de reprise différée est épuisé. Aucune nouvelle
  reprise automatique n'est programmée dans l'état courant. Vérifier l'état de
  l'intégration et de l'équipement avant une nouvelle tentative. » La cible
  (`sensor.clim_target_mode`) peut être rappelée. **Les conditions de création et
  de retrait sont inchangées.**

---

## Script d'exécution

| Entité | Rôle |
|---|---|
| `script.clim_execution` | Exécuteur principal — tentative unique, post-condition, conclusion |
