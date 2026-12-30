# 🧠 ARSENAL — CONTRAT NORMATIF (M6) · RÉFERMETURE APRÈS RÉOUVERTURE — CADRE GÉNÉRAL

## 🎯 OBJET

Définir le comportement normatif de M6 :

- intervenir lors de la fermeture d’un ouvrant
  après une réouverture survenue pendant blocage,
- relancer les timers annulés par M5,
- garantir que l’analyse ΔT puisse avoir lieu avant la levée,
- ne jamais avancer la fin du blocage.

M6 ne mène pas l’analyse : il la réarme, M3 la mène.
M6 ne constitue pas une nouvelle décision.

---

## 🧩 AUTORITÉ

- Script exécuté : `script.aeration_m6_fermeture_post_reouverture`
- Appelé exclusivement par le pipeline maître.

Conditions imposées par le pipeline :

- `chauffage_blocage_aeration = on`
- `aeration_pipeline_arme = on`
- `binary_sensor.contact_fenetres_maison = off`
- `aeration_suspension_active = on`, posé par M5 à la réouverture

---

## 🔁 RÔLE STRUCTUREL

M6 agit comme mécanisme de reprise.

Il intervient lorsque :

- une suspension temporelle a été déclenchée par M5,
- l’enveloppe redevient fermée,
- le blocage est toujours actif.

---

## 🎯 CONDITION D’EXÉCUTION

M6 ne peut exécuter une reprise que si :

- `input_boolean.aeration_suspension_active = on`

Sinon :

- le pipeline n’appelle pas M6 ; le script, lui, ne revérifie rien.

---

## 🔧 EFFETS NORMATIFS

**C** désigne `input_number.delai_stabilisation_capteurs`,
lu au moment où M6 s’exécute.

1️⃣ Analyse ΔT — `timer.aeration_analyse_delta_t` :

- relancé pour **C, en entier**, à partir de la refermeture,
- jamais pour le temps qui restait avant
  `input_datetime.analyse_deltat_disponible`,
- même si une analyse a déjà eu lieu pendant ce blocage.

2️⃣ Fin de blocage — `timer.aeration_blocage` :

- relancé pour la **plus longue** de ces deux durées :
  - C + 1 minute,
  - temps restant avant `input_datetime.chauffage_fin_blocage_aeration`
    (0 si l’échéance est dépassée ou neutralisée).

3️⃣ Fin de suspension :

- `input_boolean.aeration_suspension_active` → OFF

À la sortie de M6, les deux timers sont actifs,
et l’analyse expire au moins une minute avant le blocage.

---

## 🧭 POURQUOI UN DÉLAI COMPLET

Le garde-fou de M3 ([`m5/2`](../m5_reouverture/2_interaction_avec_m3.md))
refuse une analyse lancée moins de C après la dernière réouverture.
Il ne la diffère pas : l’événement `timer.finished` est consommé
et rien ne le rejoue.

**Reprendre le temps restant ne donnerait aucune mesure valable.**
L’analyse a été programmée par M2 à M2 + C, et la réouverture suit M2.

- Refermeture avant M2 + C : le timer expirerait à M2 + C,
  moins de C après la réouverture. M3 serait refusé, et le blocage levé
  sans aucune mesure.
- Refermeture après M2 + C : il ne resterait rien, le timer expirerait
  aussitôt. M3 serait refusé si la réouverture date de moins de C.
  Sinon, il mesurerait à l’instant de la refermeture,
  sans stabilisation des capteurs.

**Repartir pour C donne une mesure valable.** La refermeture suit la réouverture :
C après la refermeture, le garde-fou est satisfait,
et les capteurs ont eu un délai complet fenêtres fermées.

**La minute supplémentaire du blocage** préserve l’ordre analyse puis levée.
Si le blocage expirait le premier, M4 serait refusé
parce que l’analyse court encore, et le blocage deviendrait orphelin.

Limites connues : l’analyse réarmée par M6 peut encore ne pas avoir lieu.

- **C augmenté avant la fin de l’analyse** : le garde-fou lit la nouvelle
  valeur et peut refuser M3.
- **Fenêtre ouverte, mais pas encore qualifiée, quand le timer expire** :
  M3 est refusé et rien ne le rejoue. C’est un des cas d’ARB-2 (hors périmètre).
- **Home Assistant arrêté quand le timer expire** : l’expiration échappe
  au pipeline, et rien ne la rejoue.
- **Fuseau du processus différent de celui de Home Assistant** : M6 et le
  garde-fou relisent des dates sans fuseau, à l’heure du processus.
  Leurs durées seraient décalées d’autant.
- **Échéance illisible** : M6 s’interrompt avant de relancer les timers.
  Un `input_datetime` chargé est toujours lisible.

---

## 📌 CONSÉQUENCES ASSUMÉES

- **Fin effective du blocage** : la plus tardive de l’échéance enregistrée
  et de « refermeture + C + 1 minute ». Jamais plus tôt que l’échéance.
- **Échéance enregistrée dépassée** : M6 ne la déplace pas. Le blocage peut
  donc courir encore après l’heure qu’elle indique.
- **Redémarrage pendant ce dépassement** : la
  [sécurité démarrage](../socle_transversal/06_securite_demarrage.md)
  lève le blocage, sans l’analyse réarmée.
- **C réduit entre M2 et la refermeture** : l’analyse peut avoir lieu avant
  `analyse_deltat_disponible`. Cette date est une trace ;
  la monotonicité protège la fin du blocage, pas la date de l’analyse.

---

## 🧊 PROPRIÉTÉ STRUCTURELLE

M6 :

- ne modifie jamais les échéances datetime,
- n’avance jamais la fin du blocage,
- ne modifie jamais les snapshots T_REF,
- ne déclenche jamais M3 ou M4 directement.

---

## 🚫 HORS PÉRIMÈTRE

Ce contrat fixe ce que M6 fait **lorsqu’il s’exécute**.

Il ne tranche aucun des trois cas où un blocage peut rester actif sans fin :
ouverture en grâce pendant la fin du blocage, front de refermeture manqué,
interrupteur maître coupé. Ils relèvent de l’arbitrage ARB-2, non rendu, de
l’[audit transverse](../../../audits/01_rapports/transverses/audit_transverse_domaines_20261224.md) §4.1.

---

## 🛑 INTERDITS

M6 ne doit jamais :

- lever `chauffage_blocage_aeration`,
- désarmer `aeration_pipeline_arme`,
- créer ou déplacer une échéance,
- relancer l’analyse pour une durée autre que C,
- relancer le blocage pour moins de C + 1 minute,
  ou pour moins que le temps restant avant l’échéance,
- coder l’une de ces durées en dur,
- initier une action thermique.

---

## 🧠 POSITION DANS LE CYCLE

Cycle canon :

    M1 → M2 → (M5 / M6 éventuels) → M3 → M4

M6 ne crée pas un nouveau cycle.
Il reprend le cycle en cours.

# ==========================================================
