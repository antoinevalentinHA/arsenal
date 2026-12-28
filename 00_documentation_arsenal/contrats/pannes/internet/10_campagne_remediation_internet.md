# 🧠 ARSENAL — CONTRAT MÉTIER · Campagne de remédiation Internet

## 📌 Définition

Une **campagne de remédiation** est l'unité logique qui encapsule
l'ensemble des tentatives de remédiation d'un incident Internet.

Elle s'ouvre à l'entrée en état dégradé,
reste active tant que la panne persiste,
et se referme uniquement au retour de l'état nominal.

Elle se base exclusivement sur l'état du capteur canonique
de disponibilité Internet défini par le système :
l'accès externe (`binary_sensor.acces_externe`).
La poursuite des cycles consulte en plus Internet lui-même
(voir « Nom d'accès seul en panne »).

---

## 🔧 Action corrective physique

Une action corrective physique désigne toute action
ayant un effet direct sur l'infrastructure réseau, notamment :

- cycle d'alimentation électrique,
- redémarrage matériel,
- commande directe d'un équipement réseau.

Les actions purement logicielles ou de diagnostic
ne sont pas considérées comme des actions physiques
au sens de ce contrat.

---

## 🧭 Cycle de vie

| Phase        | Déclencheur                          | Responsable  |
|--------------|--------------------------------------|--------------|
| Ouverture    | Accès Internet indisponible > seuil  | Automation A |
| Remédiation  | Expiration timer entre tentatives    | Automation C |
| Reprise      | Campagne active sans cadence, ou prise de la box restée coupée | Automation C |
| Fermeture    | Retour de l'état nominal             | Automation B |

---

## 🔒 Invariants

- Une seule campagne peut être active à tout instant.
- Toute campagne ouverte se referme au retour de l'état nominal.
- Aucune action physique n'est autorisée hors campagne active.
- Une campagne active implique l'existence d'un mécanisme actif
  de remédiation conforme à la cadence définie par contrat,
  sauf tant qu'Internet répond (voir « Nom d'accès seul en panne »).

La cadence de remédiation est définie exclusivement
par le contrat [`20_execution_remediation_internet.md`](20_execution_remediation_internet.md).

---

## 🚪 Ouverture sur l'état

La campagne s'ouvre parce que l'accès **est** indisponible,
et non parce qu'on l'a vu tomber.

- Une panne commencée pendant une coupure secteur, ou déjà présente
  au démarrage de Home Assistant, ouvre aussi une campagne.
- Le seuil est alors compté à partir du moment où le système est stabilisé
  et où aucune panne secteur n'est en cours.
- Un accès inconnu ou illisible n'est pas une panne :
  seul un accès explicitement indisponible compte.
- Une prise de la box trouvée coupée sans campagne active
  est tenue pour une coupure volontaire :
  l'ouverture sur l'état ne s'applique pas.

Limite : si l'accès tombe alors que Home Assistant fonctionne,
la campagne s'ouvre au seuil même si la prise a été coupée à la main,
et le premier cycle la rallume.

---

## 🌐 Nom d'accès seul en panne

*Décision du propriétaire du 2026-12-28.*

L'accès externe peut ne plus répondre alors qu'Internet fonctionne
(`binary_sensor.internet_disponible = on`) : service de nom en panne,
adresse pas encore mise à jour, ou résolution de noms bloquée dans la box.
Seul ce dernier cas se répare par un redémarrage.

- La campagne s'ouvre et exécute le cycle 1, comme pour toute panne.
- Elle attend ensuite, sans cadence, le retour du nom :
  ni nouveau cycle, ni message.
- Si la coupure du cycle 1 n'a pas eu lieu (ordre perdu ou en erreur),
  elle est refaite une fois, qu'Internet réponde ou non.
- Le cycle 2 exige qu'Internet lui-même ne réponde plus
  depuis 5 minutes, durée égale au seuil d'ouverture.
  Le démarrage de la box après le cycle 1 n'est donc pas pris
  pour une panne d'Internet.
- Les cycles suivants exigent qu'Internet ne réponde pas à l'échéance.
- Si Internet tombe pendant l'attente, la campagne est reprise.
- Un signal Internet inconnu, illisible ou absent ne prouve pas
  qu'Internet répond : la cadence s'applique.

Limite : la règle vaut par campagne. Un nom qui revient, puis retombe
au-delà du seuil, ouvre une nouvelle campagne et un nouveau cycle 1.

---

## 🔁 Reprise d'une campagne

Un arrêt de Home Assistant ou une panne secteur peut faire perdre
la cadence d'une campagne active. La campagne est alors **reprise** :
elle n'est ni refermée, ni rouverte, ni comptée une seconde fois.

- La reprise n'a lieu que si la panne persiste,
  hors panne secteur et système stabilisé.
- La cadence n'est réarmée que si Internet lui-même est perdu.
  Le rallumage d'une prise restée coupée n'attend pas cette condition.
- La reprise ne coupe jamais la box.
- Pendant une campagne active, une prise de la box restée coupée
  est rallumée : elle est tenue pour coupée par la remédiation.

Les règles de comptage et de délai de la reprise relèvent
du contrat [`20_execution_remediation_internet.md`](20_execution_remediation_internet.md).

---

## 🔚 Fermeture de campagne

La fermeture d'une campagne implique :

- l'arrêt de toute cadence de remédiation associée,
- l'extinction du contexte publié de campagne.

Une campagne est considérée fermée uniquement
lorsque ces deux conditions sont simultanément satisfaites.

---

## 🔗 Effet système

Une campagne de remédiation active constitue un contexte système
susceptible de perturber volontairement les observations réseau.

Pendant une campagne active :

- les dégradations réseau observées sont considérées comme non fiables,
- aucune remédiation secondaire ne peut être déclenchée
  sur la base de ces observations.

→ Les invariants et interdictions associés sont définis dans
[`30_contexte_remediation_reseau.md`](30_contexte_remediation_reseau.md).

---

## 🚫 Interdictions

- Ouvrir une campagne si une campagne est déjà active.
- Maintenir une campagne active en état nominal.
- Déclencher une action corrective physique hors campagne active.
- Laisser subsister une cadence active après fermeture de campagne.

---

## 🧱 Implémentation

La campagne est matérialisée par un **contexte publié explicite**.

Le contexte de campagne est unique et constitue
la seule source de vérité de l'état de remédiation.

Le choix du helper, de son nom ou de sa forme
relève de l'implémentation et ne constitue pas le contrat lui-même.

---

## 🏗 Contrainte d'implémentation

L'automation d'ouverture doit vérifier explicitement
l'absence de campagne active avant toute action.

Cette garde est une **contrainte métier**,
indépendante du mécanisme de protection moteur.
