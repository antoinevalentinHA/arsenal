# 📜 Arsenal — Contrat Normatif

**Objet** : Notification d'alerte et de rétablissement NAS Imprimerie
**Version** : 1.0
**Date** : 23 décembre 2026
**Statut** : normatif
**Portée** : couche de notification consommant la décision d'alerte du NAS Imprimerie

---

## 1. Position dans l'architecture Arsenal

Ce contrat est le « contrat séparé » annoncé par la décision d'alerte
([`alerte.md`](alerte.md) §9). Il couvre la couche **Notification** de la chaîne :

| Couche | Responsabilité | Référence |
|---|---|---|
| Synthèse | classifier l'état global | [`synthese_sante.md`](synthese_sante.md) |
| Décision d'alerte | décider si une alerte est active | [`alerte.md`](alerte.md) |
| **Notification** | **informer Parent 1 de l'entrée en alerte et du rétablissement** | **ce contrat** |
| UI | afficher l'état courant | Lovelace |

Il applique le contrat transverse [`contrats/notifications.md`](../../contrats/notifications.md)
et la couche d'envoi décrite dans
[`architecture/notifications_mobiles.md`](../../architecture/notifications_mobiles.md).
En cas de divergence, ces deux documents priment.

Implémentation : automatisation `10180000000006`,
[`11_automations/imprimerie/alerte_nas.yaml`](../../../11_automations/imprimerie/alerte_nas.yaml).

---

## 2. Nature et canal

L'entrée en alerte et le rétablissement sont des **événements** : ils se notifient
sur le **canal mobile éphémère** (`notifications.md`, § « Événements opérationnels
→ canal mobile »). L'état courant du NAS n'est pas projeté en notification
persistante : il reste porté par le dashboard.

---

## 3. Destinataire

Le destinataire est une **personne** : **Parent 1**.

Il est atteint par le chemin canonique de la couche d'envoi :
`script.notification_envoyer_avance` avec `cible: input_text.telephone_parent_1_notify`.

Interdictions :

- nommer un appareil, un modèle de téléphone ou un service `notify.*` ;
- appeler un service `notify.*` directement.

Un changement de téléphone ne modifie ni ce contrat ni son implémentation.

---

## 4. Lectures autorisées

| Entité | Lecture | Usage |
|---|---|---|
| `binary_sensor.nas_imprimerie_alerte_active` | transitions d'état | déclencheurs |
| `sensor.nas_imprimerie_sante_synthese` | `state` | titre de l'alerte, garde et corps du rétablissement |
| `sensor.nas_imprimerie_sante_synthese` | attribut `raison` | cause affichée (traduite, §7) |

Aucune autre lecture. En particulier, `priorite_active`, `defauts_actifs` et les
attributs `axe_*` ne sont pas lus : le rang de priorité n'a pas de sens pour
l'opérateur, et la raison dominante suffit.

---

## 5. Déclencheurs

| Événement | Transition de la décision | Condition supplémentaire |
|---|---|---|
| **Alerte** | `off → on` | aucune |
| **Rétablissement** | `on → off` | synthèse `ok` ou `degraded` au moment de la transition |

Une décision qui retombe alors que la synthèse vaut `unknown` ou est indisponible
**ne notifie rien** : le NAS n'est pas établi comme rétabli, on ne sait plus le
qualifier. Le dashboard reste la vue de l'état courant.

Les deux déclencheurs exigent un état antérieur **exact** (`off` ou `on`) : une
transition depuis ou vers `unknown` / `unavailable` (rechargement, redémarrage)
ne notifie pas.

---

## 6. Messages

Même tag Android (`nas_imprimerie_alerte`) pour les deux messages : le
rétablissement **remplace** l'alerte sur le téléphone au lieu de s'empiler.

### 6.1 Alerte

| Champ | Valeur |
|---|---|
| Titre | `🖥️ NAS Imprimerie – Hors ligne` si la synthèse vaut `offline`, `🖥️ NAS Imprimerie – État critique` sinon |
| Corps | `Cause : <libellé de la raison>.` |

### 6.2 Rétablissement

| Champ | Valeur |
|---|---|
| Titre | `🖥️ NAS Imprimerie – Rétabli` |
| Corps si synthèse `ok` | `État : normal.` |
| Corps si synthèse `degraded` | `État : dégradé. Cause : <libellé de la raison>.` |

Le rétablissement vers `degraded` conserve la cause : un défaut non critique
persiste, l'opérateur doit le savoir (`notifications.md`, § « Bornes de la
simplification »).

---

## 7. Traduction des raisons

Les codes de `raison` ([`synthese_sante.md`](synthese_sante.md) §8, liste fermée)
ne sont **jamais** affichés tels quels (`notifications.md`, § « Frontière opérateur
/ mécanique interne »). Ils sont traduits :

| Code canonique | Libellé affiché |
|---|---|
| `chaine_degradee` | remontée des mesures ralentie |
| `chaine_rompue` | plus aucune mesure reçue du NAS |
| `vpn_down` | VPN déconnecté |
| `vpn_error` | VPN en erreur |
| `ups_on_battery` | onduleur sur batterie (coupure secteur) |
| `ups_low_battery` | batterie de l'onduleur faible |
| `ups_off` | onduleur hors service |
| `stockage_bas` | espace disque bas |
| `stockage_critique` | espace disque critique |
| `reboot_detecte` | redémarrage du NAS détecté |
| `donnees_incompletes` | données de supervision incomplètes |
| toute autre valeur, absente ou vide | non communiquée |

`nominal` n'a pas de libellé : il n'accompagne que `ok`, dont le corps n'affiche
pas de cause.

Toute évolution de la liste fermée de `synthese_sante.md` §8 impose une révision
de cette table **dans le même commit**.

---

## 8. Invariants

- **I-NOTIF-NAS-01 — Destinataire personne.** Le destinataire est Parent 1 par le
  chemin canonique (§3) ; aucun appareil n'est nommé.
- **I-NOTIF-NAS-02 — Événements seulement.** Seules l'entrée en alerte et le
  rétablissement établi notifient ; aucun rappel, aucune escalade.
- **I-NOTIF-NAS-03 — Aucun code interne affiché.** Toute cause est un libellé de la
  table §7.
- **I-NOTIF-NAS-04 — Rétablissement établi.** Pas de rétablissement notifié sans
  synthèse `ok` ou `degraded`.
- **I-NOTIF-NAS-05 — Remplacement.** Alerte et rétablissement partagent le même tag.

---

## 9. Démarrage — réserve

Les déclencheurs exigent un état antérieur exact. Le comportement de la décision
d'alerte au démarrage dépend de l'état initial que Home Assistant publie pour un
capteur à `delay_on` ([`alerte.md`](alerte.md) §6.3), **non instrumenté** à ce jour :

- si la décision part de `unknown` puis passe à `on`, une alerte déjà constituée
  **n'est pas** renotifiée ;
- si elle part de `off` puis passe à `on` après les 2 minutes de confirmation,
  elle **est** notifiée une fois.

Les deux issues sont acceptables (une alerte au plus, jamais de rafale). La
réserve sera levée par observation d'un redémarrage pendant une alerte.

---

## 10. Hors scope v1.0

- Rappel périodique, acquittement, escalade.
- Silence horaire.
- Notification de l'entrée en `degraded` sans passage par l'alerte.
- Second destinataire.

---

## 11. Versioning

| Version | Date | Modification |
|---|---|---|
| 1.0 | 2026-12-23 | Création (C47). Destinataire Parent 1 par le chemin canonique, alerte `off → on`, rétablissement `on → off` sur synthèse `ok`/`degraded`, raisons traduites, tag commun. Remplace une notification sans contrat qui exposait des codes internes et dont le tag n'était pas transmis. |
