# 🧠 ARSENAL — ECS  
# Gardiens et sécurité active

Chemin : `/homeassistant/00_documentation_arsenal/contrats/ecs/07_gardiens_et_securite_active.md`  
Statut : **CRITIQUE — OPPOSABLE**  
Périmètre : Sécurité ECS

---

## 1. Objet

Ce document définit les mécanismes de sécurité active
du sous-système ECS.

Il constitue le dernier rempart
contre toute dérive dangereuse.

---

## 2. Doctrine de sécurité

La sécurité ECS repose sur :

- correction locale prioritaire
- idempotence défensive
- indépendance cloud
- vérification systématique
- synchronisation avec les événements canoniques

Toute anomalie doit être corrigée
ou signalée.

---

## 3. Gardien permanent hors cycle

### 3.1 Rôle

- garantit la consigne ECS nominale hors cycle
- applique une correction silencieuse uniquement en régime nominal
- reste inhibé pendant tout épisode de panne secteur actif
- fonctionne sans dépendance externe

---

### 3.2 Invariants

- correction idempotente
- aucune notification parasite
- aucune correction si `input_boolean.panne_secteur_active == on`
- aucune opposition à un régime dérogatoire explicitement autorisé
- priorité absolue uniquement en régime nominal hors cycle

---

### 3.3 Reprise après un empêchement

Une correction peut échouer : pont chaudière absent, commande sans réponse.
L'incohérence reste alors présente, sans nouveau passage à `on`
pour relancer le gardien.

Le gardien réessaie donc quand l'empêchement cesse :

- fin de la panne secteur (`input_boolean.panne_secteur_active` passe à `off`)
- retour du pont (`binary_sensor.boiler_commandable_dhw_setpoint` passe à `on`,
  quel que soit l'état précédent)

Règles :

- le nouvel état doit tenir **une minute** : la sortie de panne a fini d'écrire,
  la télémétrie a suivi, et un pont qui oscille plus vite ne déclenche rien
- ce délai dépasse la durée d'une exécution du gardien (40 s au plus)
- les conditions et les deux tentatives sont les mêmes ; **chaque** tentative vérifie
  l'incohérence et l'absence de panne secteur
- aucune commande passée n'est rejouée : le gardien relit l'écart présent
- les invariants du §3.2 sont inchangés : le gardien n'alerte jamais lui-même ;
  un échec durable est signalé par l'alerte de dernier recours (§8)

---

## 4. Gardien post-prélèvement

### 4.1 Rôle

- réapplication vérifiée de la consigne basse
- double tentative
- fallback matériel

---

### 4.2 Procédure d'échec

En cas d'échec répété :

- activation du fallback
- alerte utilisateur
- journalisation critique

---

## 5. Gardien post-cycle

### 5.1 Rôle

- vérification différée du rabaissement après la fin exploitable du cycle ECS
- déclenché uniquement après l'émission du signal canonique `ecs_fin_cycle_signal`
- tolérance aux échecs d'application de la consigne
- neutralité pendant cycle

---

### 5.2 Invariants

- jamais actif pendant un cycle
- jamais bloquant
- toujours traçable

---

### 5.3 Dépendance temporelle

Le gardien post-cycle ne s'appuie pas sur la fin thermique brute du cycle.

Il dépend exclusivement de la fin exploitable du cycle ECS,
définie par :

- l'expiration du timer d'inertie post-cycle
- l'émission du signal canonique `ecs_fin_cycle_signal`

Aucune vérification de sécurité post-cycle ne doit intervenir
avant cet événement.

---

## 6. Watchdog terminal

### 6.1 Nature

Dernier rempart de sûreté.

Il assure :

- rabaissement forcé
- libération unilatérale du verrou
- restauration nominale
- indépendance totale des mécanismes temporels secondaires

---

### 6.2 Conditions d'activation

- watchdog expiré
- désynchronisation critique
- perte d'autorité

---

## 7. Anti-patterns

Sont interdits :

- neutralisation d'un gardien
- bypass manuel
- désactivation silencieuse
- dépendance cloud

Toute violation est critique.

---

## 8. Alertes de dernier recours

> Ajoutées le 2026-12-28, sur décision du propriétaire : Arsenal reste un système
> silencieux, mais l'eau chaude est critique. Observation seule : aucune commande,
> aucune relance.

### 8.1 Règle

Arsenal prévient quand il a **épuisé ses essais**, jamais avant. Une panne donne
**un** message mobile et **une** notification persistante, retirée au rétablissement
sans autre message.

| Alerte | Elle part quand | Elle prend fin quand |
|---|---|---|
| **Chauffe sans effet** (`10250000000034`) | une chauffe se termine sans que la chaudière ait gardé 2 minutes une consigne supérieure à 10 °C | la chaudière garde 2 minutes une consigne haute |
| **Consigne restée haute** (`10250000000035`) | la consigne n'est pas revenue à 10 °C depuis 30 minutes, hors chauffe | la consigne est relue à 10 °C |

- **Fin de chauffe** : verrou `ecs_cycle_en_cours` levé **et** script de cycle arrêté.
  Après le watchdog, le script tourne encore et son boost peut réussir.
- **Deux minutes** : une consigne prise après la fermeture du cycle est rabaissée par le
  gardien dans la minute, sans rien chauffer (incident C59 du 2026-11-04). Une chauffe
  normale la garde au moins 4 minutes, le temps de la signature thermique.
- Une chauffe refusée avant toute commande (ballon illisible) compte aussi : l'eau
  chaude n'a pas été refaite.
- Les chauffes suivantes de la **même** panne n'ajoutent aucun message.
- `ecs_pipeline_en_cours` n'est pas lu : resté à `on`, il inhibe le gardien (§3), et
  c'est là que l'alerte est utile.

### 8.2 Silences voulus

| Situation | Conduite |
|---|---|
| Panne secteur en cours | aucune alerte |
| Chaudière non commandable depuis 30 minutes, comptées depuis la perte du pont | aucune alerte ici : l'alerte « commande impossible » (`10120000000036`) prévient. Le suivi s'arrête dès la 29ᵉ minute |
| Pont revenu pendant une autre chauffe | on juge à la fin de cette chauffe |
| Ballon déjà à la consigne de confort | aucune alerte « chauffe sans effet » : l'eau chaude est là |
| Pont ou consigne revenus | la consigne haute n'est signalée que si elle dure encore 5 minutes après : le gardien réessaie au bout d'une minute (§3.3) |
| Consigne illisible | consigne haute : aucune conclusion tant qu'elle n'est pas relue ; fin de chauffe : aucune conclusion pour cette chauffe |
| Chauffe en cours | aucune alerte |

### 8.3 Notifications

La persistante est posée **avant** l'envoi mobile. L'envoi est **détaché** : un
téléphone absent ou bloqué n'interrompt pas le suivi.

### 8.4 Limites connues

- Redémarrage de Home Assistant pendant une panne déjà signalée : le suivi est perdu.
  Une consigne toujours haute est signalée de nouveau, 30 minutes après la
  stabilisation ; une chauffe sans effet l'est à la prochaine chauffe manquée.
- Redémarrage pendant une chauffe : cette chauffe n'est pas évaluée.
- Automatisation modifiée puis rechargée pendant une panne : le suivi est perdu et la
  persistante reste affichée jusqu'au prochain redémarrage ou retrait manuel.
- Une consigne gardée 2 minutes compte comme une chauffe : une panne de brûleur
  n'est pas signalée ici.
- Désinfection manquée sur un ballon déjà chaud : elle n'est pas signalée ici.
- Pont absent entre 29 et 30 minutes : ni cette alerte, ni celle du pont. La chauffe
  suivante est évaluée normalement.
- Consigne montée hors chauffe : « Chauffe non demandée détectée » (`10250000000018`)
  part tout de suite. « Consigne restée haute » ne la suit que si le gardien échoue
  pendant 30 minutes.
- Verrou de cycle resté à `on` après un redémarrage : les deux alertes se taisent tant
  qu'il n'est pas levé. C'est #936 qui le lève.

Contrôle : `check_ecs_securite.py`, règle T18.
