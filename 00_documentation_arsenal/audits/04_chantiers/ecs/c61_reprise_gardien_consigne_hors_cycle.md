# Chantier ECS (C61) — Gardien de consigne hors cycle : réessayer quand l'empêchement a cessé

| Champ | Valeur |
|---|---|
| **Chantier** | Faire reprendre au gardien hors cycle (`10250000000006`) une correction restée sans effet, dès que la panne secteur est finie ou que le pont chaudière est revenu. |
| **Domaine** | ECS. Contrat propriétaire : [`07_gardiens_et_securite_active.md`](../../../contrats/ecs/07_gardiens_et_securite_active.md) §3. |
| **Statut** | **Ouvert (2026-12-28) — décisions rendues (§2), correctif et alertes de dernier recours déployés et chargés le 2026-12-28, non constatés en conditions réelles.** |
| **Priorité** | P2 — la consigne peut rester haute sans limite de durée ; il faut pour cela une consigne haute hors cycle **et** deux essais manqués. |
| **Origine** | Fenêtre **W2** de [**C59**](c59_retry_transactionnel_ecs.md) §12.1, renvoyée hors C59 par AR-10. |
| **Registre** | Ligne **C61**, ① Actifs, [`REGISTRE_CHANTIERS.md`](../../REGISTRE_CHANTIERS.md). Ce document est la source faisant foi. |

---

## 1. Constat

Le gardien partait quand l'incohérence apparaissait, ou à la stabilisation du système. Il faisait
deux essais. S'ils échouaient, l'incohérence restait présente : aucun nouveau passage à `on`, donc
**plus aucun essai**.

Reproduit en simulation, avec les automatisations et scripts réels : consigne à 55 °C à la fin d'une
panne, pont absent à ce moment et revenu 15 min plus tard. Douze heures après, la consigne est
toujours à 55 °C. Ce scénario n'a pas été observé sur l'installation.

---

## 2. Décision du propriétaire (2026-12-28)

> « Le gardien réessaie à la fin de la coupure et au retour du pont » ;
> « Même reprise, contrat inchangé sur le silence. Un échec durable reste invisible. »

C'est l'**option B : reprendre sans alerter**. L'option A, refusée, ajoutait une alerte et corrigeait le
message « Courant rétabli ».

**Révision du même jour.** Le propriétaire juge ensuite l'eau chaude critique et accepte « une seule
alerte, en dernier recours, pour l'eau chaude ». Le gardien reste silencieux ; l'échec durable est
signalé à part, quand les essais sont épuisés (contrat `07` §8) :

- `10250000000034` — chauffe terminée sans que la chaudière ait pris la consigne ;
- `10250000000035` — consigne restée haute 30 minutes hors chauffe.

Une panne donne un message mobile et une persistante. Règle CI **T18**, cas négatifs compris. Le
message « Courant rétabli » n'est pas modifié.

---

## 3. Correctif

- Deux déclencheurs de plus, chacun stable **une minute** : fin de `input_boolean.panne_secteur_active`,
  retour de `binary_sensor.boiler_commandable_dhw_setpoint`.
- La seconde tentative vérifie aussi l'absence de panne secteur. Elle ne le faisait pas : une panne
  ouverte pendant les 10 s d'attente laissait partir une commande, contre le contrat `07` §3.2.
- Dans le gardien : aucune notification, aucune entité, aucun nouvel identifiant.
- Règle CI **T17** de `check_ecs_securite.py`, cas négatifs compris.

**Pourquoi une minute.** Sans ce délai, la simulation montre une commande en trop à chaque sortie de
panne normale : la télémétrie met environ 34 s à suivre (C59 §12.1). Le délai dépasse aussi la durée
d'une exécution (40 s au plus) : un signal reçu pendant une exécution ne fait pas perdre la reprise.

---

## 4. Relation avec C59

La modification de `10250000000006` relève de **C61**, et non de C59. Le critère de clôture 4 de C59
(§10 : gardiens inchangés, diff vide) et son §7 gardent leur texte ; ils s'apprécient sur les **seules
PR de C59**. EX-G reste respectée : le rôle et les invariants du gardien sont conservés.

---

## 5. Ce qui reste ouvert

Rien de cette section n'est traité par le correctif. Chaque point demande une décision du propriétaire.

| Point | Effet |
|---|---|
| **Échec durable** | **Traité** par les alertes de dernier recours (§2, révision). Restent muets : une panne de brûleur après une consigne bien prise, une chauffe interrompue par un redémarrage de Home Assistant. |
| **Message « Courant rétabli »** | Il annonce le retour à 10 °C sans vérifier que la commande a été confirmée. Laissé tel quel sur décision. |
| **W3** — télémétrie muette ou figée | L'incohérence n'est pas vue : aucune reprise. |
| **W5** — après le watchdog | `ecs_pipeline_en_cours` reste à `on` : gardien inhibé jusqu'à la fin du script de cycle. |
| **W6** — redémarrage pendant un cycle | `ecs_pipeline_en_cours` reste à `on` : **les deux déclencheurs ne suffisent pas**. En simulation, pont revenu 3 min après un arrêt de 4 h, la consigne reste haute. La correction du verrou ECS après un arrêt long (#936) rend la reprise effective dans ce cas, mais pas si le watchdog expire entre le redémarrage et le retour du pont. |
| **Pont qui oscille** | Retours de moins d'une minute : aucun essai. Retours plus longs avec un pont muet : deux commandes à 10 °C par retour (en simulation, sur 24 h : 960 pour une alternance de 90 s, 2 579 dans le pire cas joué). |
| **Cycle lancé pendant un essai** | Le bridge est occupé par le gardien : la consigne haute du cycle est ignorée et ce cycle ne chauffe pas. Fenêtre : l'attente de la réponse du pont, 15 s au plus par essai. Antérieur au correctif, qui ajoute toutefois des essais, donc des occasions. Lié à D7 de C59. |

---

## 6. Preuves et critères de clôture

Qualification selon [`solvabilite_probatoire.md`](../../../architecture/03_doctrines/solvabilite_probatoire.md).
Aucune panne n'est provoquée pour obtenir une preuve. Propriétaire des relevés : l'opérateur.

| Preuve | Niveau | Producteur / conservation | Qualification |
|---|---|---|---|
| **P1** — CI verte, règle T17 comprise | — | CI | **Verrou actif solvable** |
| **P2** — Après rechargement, `10250000000006` est activée et sa configuration chargée porte les quatre déclencheurs | L3 | configuration de l'automatisation, lue dans Home Assistant | **Verrou actif solvable** |
| **P3** — Sept jours sans commande parasite : aucune commande à 10 °C émise par le gardien alors que la consigne est déjà à 10 °C | L3 | événements `call_service`, traces du gardien, historique de `sensor.ecs_consigne_chaudiere_securisee` (30 jours) | **Verrou actif solvable** |
| **P5** — Après rechargement, `10250000000034` et `10250000000035` sont activées ; sept jours de chauffes normales sans alerte | L3 | configuration et traces des automatisations, notifications reçues | **Verrou actif solvable** |
| **P4** — Une reprise réelle : consigne haute hors cycle, puis retour à 10 °C après la fin d'une panne ou le retour du pont | L3 | mêmes sources | **Réserve opportuniste**, non bloquante. Levée à la première occurrence, ou requalifiée à la clôture |

Le chantier se clôt quand :

1. P1, P2, P3 et P5 sont acquises ;
2. P4 est acquise ou qualifiée ;
3. chaque point du §5 a reçu une décision : accepté, ou confié à un autre chantier.

**Réévaluation** : 2027-01-31.
