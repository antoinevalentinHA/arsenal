# 🧠 ARSENAL — ECS  
# Temps, timers et watchdogs

Chemin : `/homeassistant/00_documentation_arsenal/contrats/ecs/06_temps_timers_watchdogs.md`  
Statut : **STRUCTURANT — OPPOSABLE**  
Périmètre : Gestion du temps ECS

---

## 1. Objet

Ce document encadre l'utilisation du temps,
des timers et des watchdogs dans l'ECS.

Il empêche toute dérive temporelle
et tout cycle non borné.

---

## 2. Doctrine temporelle

Le temps dans l'ECS est :

- encapsulé
- borné
- vérifié
- jamais consommé directement

Aucune automation ne dépend
directement de `now()`.

---

## 3. Timers de stabilisation

### 3.1 Nature

Timers `restore: false`

Usages :

- post-prélèvement
- attente post-action
- suspension temporaire du diagnostic

---

### 3.2 Règles

- aucun diagnostic pendant stabilisation
- aucune décision prématurée
- expiration non critique

---

## 4. Watchdog de cycle

### 4.1 Nature

Timers `restore: true`

Ils définissent :

- une durée maximale absolue de la **session de cycle** (verrou `input_boolean.ecs_cycle_en_cours`)
- une limite infranchissable pour ce **verrou**, au terme de laquelle sa libération est garantie

> Précision doctrinale (arbitrage rendu — voir
> `00_documentation_arsenal/audits/02_arbitrages/ecs/arbitrage_watchdog_ecs.md`) :
> la « durée maximale » et la « limite infranchissable » portent sur le **verrou de
> cycle**, non sur l'exécution interne du script orchestrateur.

---

### 4.2 Invariants

- aucun **verrou** de cycle ne survit à son watchdog : à expiration, le rabaissement de la consigne et la libération unilatérale du verrou sont garantis (cf. `07` §6 — Watchdog terminal)
- expiration = événement critique
- déclenchement de procédures de sûreté

> Le watchdog **borne le verrou**. Il **n'interrompt pas** le séquencement interne de
> l'orchestrateur (`script.chauffage_ecs_cycle`) et ne l'empêche pas de poursuivre. La
> doctrine « watchdog souverain sur le processus complet » est **rejetée** (arbitrage rendu) ;
> le comportement runtime est la référence.

---

### 4.3 Échéance passée pendant un arrêt de Home Assistant

Si le watchdog arrive à échéance pendant que Home Assistant est arrêté, son
événement `timer.finished` est perdu : au redémarrage, le timer est `idle`, le
verrou est restauré à `on` et la procédure terminale ne part pas.

L'invariant du §4.2 reste dû. Il est honoré à la stabilisation du système, par
l'automation `10250000000022` (`11_automations/ecs/reset_verrou_cycle.yaml`) :

- **conditions** : verrou `on` et non déjà levé par la condition thermique de
  cette automation, watchdog `idle` depuis au moins 30 s, et
  `script.chauffage_ecs_cycle` à `off` ;
- **panne secteur qui s'ouvre au démarrage** : si `binary_sensor.coupure_secteur`
  est `on`, le filet n'agit que si `input_boolean.panne_secteur_active` est `on`
  depuis au moins 30 s. Sinon, le cycle de secours de l'entrée en panne garde la
  main sur la consigne, et sa fin libère le verrou. Limite : si ce cycle de
  secours est refusé (Bluetti indisponible ou critique), le verrou reste à `on`
  jusqu'au redémarrage suivant ;
- **ordre** : retour à 10 °C demandé au bridge, cycle marqué non valide, **puis**
  fermeture de session (`ecs_cycle_session_close`) ;
- **invalidation** : le champ `valide` de `input_text.ecs_dernier_cycle_resume`
  passe à `non`, quelle que soit sa valeur. Le gel conserve ce `non` : le cycle
  interrompu ne règle aucun offset (`11`) et ne vaut jamais `reussite` (`05` §3.3) ;
- **échec du rabaissement** : il ne retient pas le verrou, comme à l'expiration
  normale. Le gardien hors cycle (`07` §3) reprend alors la consigne, sauf pendant
  une panne secteur, où il est inhibé. Ses essais sont bornés : une chaudière
  injoignable au-delà garde sa consigne haute jusqu'au cycle suivant ;
- **notification** : le rabaissement n'est annoncé que s'il est confirmé par
  l'ACK de cette commande.

Ce filet ne dépend d'aucune température. Un watchdog encore actif, ou qui vient
d'expirer, garde la main : le filet ne fait rien. L'automation du watchdog
(`10250000000008`) n'est pas modifiée.

---

## 5. Timer de bouclage ECS

### 5.1 Rôle

- borne strictement la durée
- garantit l'auto-arrêt post-reboot
- neutralise toute dérive manuelle

---

### 5.2 Garanties

- pas de dépassement possible
- pas de contournement
- pas de désactivation implicite

---

## 6. Timer d'inertie post-cycle ECS

### 6.1 Nature

Timer `restore: true`

`timer.fenetre_inertie_chauffe_ecs`

Durée : 15 minutes

---

### 6.2 Rôle

- représente la fenêtre de stabilisation thermique
  post-cycle ECS
- décale le gel des données diagnostiques
  jusqu'à expiration
- définit l'instant d'émission du signal canonique `ecs_fin_cycle_signal`
- permet la capture de l'inertie thermique réelle
  du ballon après arrêt du brûleur

---

### 6.3 Règles

- armé à la fin du cycle (`ecs_cycle_en_cours: on → off`)
- annulé si un nouveau cycle démarre avant échéance
- le gel final n'intervient qu'à l'échéance
- aucune décision thermique pendant la fenêtre
- aucune émission du signal `ecs_fin_cycle_signal` avant expiration du timer

---

### 6.4 Garanties

- persistant au redémarrage HA (`restore: true`)
- non critique : l'annulation ne compromet pas la sûreté
- subordonné au watchdog de cycle en cas de conflit

---

### 6.5 Rôle événementiel (canonique)

Le timer d'inertie post-cycle ECS ne se limite pas
à une fonction de stabilisation thermique.

Il définit l'instant canonique de fin de cycle exploitable.

À son échéance :

- les données diagnostiques sont considérées comme stabilisées
- le gel final est exécuté (automation 10250000000026)
- le signal canonique `ecs_fin_cycle_signal` est émis

Ce signal représente :

> la fin exploitable d'un cycle ECS

La fin de cycle ECS ne doit jamais être considérée
avant l'expiration de ce timer.

Il constitue l'unique événement canonique
de fin de cycle ECS.

---

### 6.6 Dépendances

Le timer d'inertie est utilisé par :

- automation `10250000000027` — armement / annulation
- automation `10250000000026` — gel final + émission du signal

Il constitue la référence temporelle unique
pour la fin exploitable d'un cycle ECS.

---

## 7. Timer de désinfection vacances longues

### 7.1 Rôle

`timer.vacances_longues_ecs` (`duration: 144:00:00`, `restore: true`) mesure la
durée d'une absence Vacances. Il est démarré à l'entrée Vacances et annulé au
retour, par « Modes - Vacances - Gestion ECS désinfection »
(`11_automations/modes/vacances/start_timer_ecs_desinfection.yaml`), écrivain
unique du timer.

### 7.2 Sémantique observée (runtime)

À l'état `idle`, l'attribut `remaining` vaut `None` — après annulation comme
après expiration naturelle. L'état `idle` ne distingue pas une complétion
naturelle d'une annulation.

### 7.3 Source de vérité de la complétion

Le seul signal fiable de complétion naturelle est l'événement `timer.finished`.
Il n'est pas émis sur `timer.cancel`. Toute logique de complétion s'appuie sur
cet événement.

### 7.4 Règle

Aucune décision ECS ne doit dépendre de l'attribut `remaining` de ce timer.

---

## 8. Hiérarchie temporelle

En cas de conflit :

```
Watchdog > Timer bouclage > Timer inertie post-cycle > Timer stabilisation
```

La hiérarchie est absolue.

---

## 9. Anti-patterns

Sont interdits :

- temporisation infinie
- polling temporel
- dépendance directe à `now()`
- délais arbitraires
- horodatage implicite
- fonder une autorisation ou une décision sur l'attribut `remaining` d'un timer à l'état `idle` (notamment `remaining == '0:00:00'`)

Toute dérive est critique.
