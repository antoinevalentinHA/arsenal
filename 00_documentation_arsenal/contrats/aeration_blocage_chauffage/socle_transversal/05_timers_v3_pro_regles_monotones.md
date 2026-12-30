# 🧠 ARSENAL — CONTRAT NORMATIF (SOCLE TRANSVERSAL) · TIMERS V3 PRO — RÈGLES MONOTONES & ANTI FANTÔMES

## 🎯 OBJET

Définir les règles opposables concernant :

- timer.aeration_blocage
- timer.aeration_analyse_delta_t

Ces timers sont des cadres temporels,
jamais des décideurs.

---

# ⏱️ 1️⃣ PRINCIPE FONDAMENTAL

> Le timer définit le temps.  
> L’interprétation est externe.

Les timers :

- ne déclenchent aucune action métier automatique
- servent uniquement de déclencheur événementiel

---

# 📈 2️⃣ RÈGLE DE MONOTONICITÉ

Un timer actif :

- ne peut jamais être raccourci
- peut uniquement être maintenu ou prolongé

Implémentation :

- comparaison sur remaining
- ou comparaison sur datetime cible

Applicable à :

- M2 (programmation initiale)
- M3_prolonger (extension)
- M6 (reprise du blocage, sur datetime cible : voir §9)

---

# 🛑 3️⃣ INTERDICTION DE RÉDUCTION

Il est strictement interdit :

- de démarrer un timer avec une durée inférieure à son remaining actuel
- de réduire une échéance datetime déjà valide

---

# 🔄 4️⃣ ANNULATION EXPLICITE OBLIGATOIRE

Les timers doivent être explicitement annulés :

- en M4 (clôture totale)
- en mini-guard anti-zombie
- en sécurité démarrage (si incohérence)

Aucun timer ne doit survivre en état résiduel après clôture.

---

# 👻 5️⃣ ANTI TRIGGERS FANTÔMES

Les cas couverts :

- reboot
- pipeline zombie
- blocage orphelin

Stratégie :

- timer.cancel systématique dans les gardes
- jamais de dépendance implicite au state restauré

---

# 🔁 6️⃣ TIMER.FINISHED N’EST PAS UNE VÉRITÉ MÉTIER

L’événement `timer.finished` :

- n’est qu’un déclencheur technique
- ne prouve rien
- doit être validé par des conditions strictes (pipeline armé, blocage actif, etc.)

C’est le pipeline maître qui décide si l’étape est autorisée.

# 🔒 VALIDATION STRUCTURELLE OBLIGATOIRE

Un événement `timer.finished` ne peut être interprété
que si l’enveloppe est fermée :

- binary_sensor.contact_fenetres_maison = off

Un timer atteint alors que l’enveloppe est ouverte
ne doit jamais entraîner une levée ou une analyse.

---

# 🧱 7️⃣ LIEN AVEC LES DATETIMES

Les timers et les input_datetime doivent rester cohérents :

- un blocage actif implique :
  - timer actif OU datetime valide
- un blocage levé implique :
  - timers annulés
  - datetimes neutralisés

---

# 🧊 8️⃣ SUSPENSION TEMPORAIRE AUTORISÉE (M5)

Un timer peut être suspendu temporairement
lors d’une réouverture pendant blocage (M5).

Suspension signifie :

- M5 annule systématiquement les timers. Aucun redémarrage en M5.
La reprise est exclusivement réalisée par M6.
- aucune modification des échéances datetime cibles,
- aucune levée implicite du blocage.

La suspension :

- ne constitue pas une réduction,
- ne constitue pas une clôture,
- ne modifie pas la monotonicité normative définie en M2/M3.

La reprise relève exclusivement de M6.

---

# 🔁 9️⃣ REPRISE CONTRÔLÉE (M6)

Lors de la refermeture après suspension, M6 relance les deux timers :

- **analyse ΔT** : toujours pour un délai de stabilisation complet,
  jamais pour le temps qui restait,
- **blocage** : pour le temps restant avant l’échéance enregistrée,
  avec un minimum d’un délai de stabilisation + 1 minute.

Durées exactes, justification et conséquences :
[`m6/1`](../m6_refermeture/1_refermeture_apres_reouverture.md),
qui fait foi sur ce point.

La reprise :

- ne modifie aucune échéance datetime,
- ne peut jamais avancer la fin du blocage,
- peut la retarder au-delà de l’échéance enregistrée,
  uniquement pour laisser l’analyse se faire avant la levée,
- ne peut jamais lever le blocage.

---

# 🛑 INTERDITS ABSOLUS

- Déclencher une reprise chauffage sur timer.finished.
- Considérer un timer actif comme preuve métier.
- Laisser un timer actif après M4.

# ==========================================================