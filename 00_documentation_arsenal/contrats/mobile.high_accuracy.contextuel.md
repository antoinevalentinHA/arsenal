# CONTRAT `mobile.high_accuracy.contextuel` — v2.3

**Statut :** Normatif
**Domaine :** Infrastructure mobile / Perception
**Portée :** Pilotage contextuel de la précision de localisation via Companion App

---

## 0. Périmètre d'application

Ce contrat s'applique à toute personne disposant :

- d'une entité `person.*` exploitable dans Arsenal
- d'un helper `input_text.telephone_*_notify` correctement configuré
- d'un téléphone mobile équipé de l'application Home Assistant Companion

Sont explicitement hors périmètre : tablettes, visiteurs temporaires sans intégration mobile, appareils non Companion.

---

## 1. Objet

Ce contrat définit les règles de pilotage du mode High Accuracy des téléphones mobiles via l'application Companion Home Assistant.

Il encadre :

- l'usage des commandes Companion (`high_accuracy`, `update_sensors`)
- leur déclenchement contextuel
- leur intégration dans l'architecture Arsenal

Objectif :

> Améliorer la réactivité de détection de présence lors du retour domicile, sans dégrader la sécurité ni l'autonomie des appareils.

---

## 2. Positionnement architectural

**Couche** : Infrastructure mobile — Companion

**Rôle** : levier de qualité de perception, sans intervention dans la décision métier

**Chaîne** :

```
Automation métier (contexte)
        │
        ▼
Scripts Core Mobile (exécution)
        │
        ▼
Companion App (téléphone)
        │
        ▼
Capteurs de présence (GPS / Wi-Fi)
```

---

## 3. Principe fondamental

> Le mode High Accuracy est un amplificateur de perception contextuel.
> Il ne constitue ni une preuve, ni une décision, ni un état métier.

Conséquences :

- il améliore la qualité du signal
- il ne garantit aucun résultat
- il ne doit jamais être utilisé comme condition logique

---

## 4. Invariants

| ID  | Invariant |
|-----|-----------|
| I-1 | Aucune automation métier ne cible directement un `notify.mobile_app_*` |
| I-2 | Toute commande Companion passe exclusivement par les scripts Core Mobile |
| I-3 | Activation strictement événementielle — sur entrée dans la zone, jamais sur état statique |
| I-4 | Aucun mécanisme de retry, watchdog ou ACK n'est autorisé |
| I-5 | L'échec d'une commande mobile ne déclenche aucun contournement logique |
| I-6 | Le High Accuracy ne constitue jamais un état exploitable métier |
| I-7 | Le désarmement automatique ne consulte jamais l'état du High Accuracy ni le succès supposé d'une commande Companion |
| I-8 | Aucune duplication de calcul géographique en template |
| I-9 | Le mécanisme High Accuracy est réentrant. Toute entrée valide dans `zone.approche_securite` sous `armed_away` ouvre un cycle indépendant, sans considération d'un cycle antérieur. |

---

## 5. Scripts d'infrastructure concernés

### `script.mobile_high_accuracy_on`

- Active le mode High Accuracy sur une cible dynamique
- Pure exécution — ne décide pas du contexte
- Aucun retry, aucun ACK

### `script.mobile_high_accuracy_off`

- Désactive le mode High Accuracy sur une cible dynamique
- Pure exécution

### `script.mobile_update_sensors`

- Force une remontée immédiate des capteurs
- Best-effort uniquement
- Aucun ACK attendu, aucune garantie de résultat
- N'est pas utilisé dans le mécanisme High Accuracy contextuel v2.2
- Peut être mobilisé dans d'autres contextes d'infrastructure si justifié

### Livraison des commandes (v2.3)

Toute commande Companion émise par les scripts Core Mobile porte la priorité de
livraison haute (`priority: high` et `ttl: 0` dans le bloc `data` de la commande).
C'est la seule option documentée par Companion pour qu'un message soit remis sans
attendre l'allumage de l'écran lorsque l'appareil est immobile ou l'écran éteint
depuis longtemps. L'effet est porté par `priority: high`, que le relais de
notifications Home Assistant transmet tel quel à FCM, commandes comprises ; `ttl: 0`
est conservé comme convention documentée par Companion, sans effet propre.

Cette priorité est une propriété de la couche d'exécution : elle ne crée ni retry, ni
ACK, ni garantie (§12). Elle ne s'applique pas aux notifications métier, qui relèvent
de `notifications.md`.

---

## 6. Référentiels géographiques Arsenal

Arsenal repose sur plusieurs zones géographiques distinctes aux rôles non interchangeables :

| Zone | Rôle | Nature |
|------|------|--------|
| `zone.home` | Confort — chauffage, présence large | Large |
| `zone.maison_securite` | Sécurité — désarmement, présence sécuritaire | Précise |
| `zone.approche_securite` | Infrastructure — déclenchement High Accuracy | Dédiée |

Le présent contrat :

- ne redéfinit pas ces zones
- ne modifie pas leur rôle
- ne suppose pas leur interchangeabilité

### Justification de zone.approche_securite

`zone.home` est trop large — elle peut inclure des zones de vie fréquentes (lieu de travail, commerces), entraînant des activations parasites.

`zone.maison_securite` peut être trop petite — elle risque d'activer le High Accuracy trop tard pour améliorer la remontée de présence.

Aucune zone métier existante ne satisfait simultanément les contraintes d'anticipation et de pertinence. `zone.approche_securite` est introduite à cet effet exclusif.

---

## 7. Conditions d'activation

Le High Accuracy est activé, **par personne**, si :

- `alarm_control_panel.alarme_maison` = `armed_away`
- ET événement d'entrée dans `zone.approche_securite`

L'activation est déclenchée sur un événement d'entrée dans `zone.approche_securite`, et jamais sur un état statique de présence dans cette zone. Une implémentation ne doit pas activer le High Accuracy au démarrage ou au rechargement sur la seule base d'un état déjà égal à `home`.

### Réentrance

Chaque événement d'entrée dans `zone.approche_securite` alors que `alarm_control_panel.alarme_maison` est `armed_away` ouvre un nouveau cycle High Accuracy indépendant.

Un cycle précédent — terminé par désarmement, expiration de `timer.high_accuracy_securite` — ne bloque jamais l'ouverture d'un cycle ultérieur.

L'activation réinitialise `timer.high_accuracy_securite` à chaque entrée valide, indépendamment de son état antérieur.

---

## 8. Conditions de désactivation

Le High Accuracy est désactivé si :

- l'alarme est désarmée
- ou `timer.high_accuracy_securite` expire

La désactivation est appliquée globalement à toutes les cibles lorsque la condition de désactivation est remplie.

> La durée de `timer.high_accuracy_securite` doit rester courte — de l'ordre de quelques minutes — et cohérente avec un temps d'approche réel du domicile. Une durée excessive constitue une mauvaise implémentation du contrat.

Chronologie nominale attendue :

```
extérieur → entrée zone.approche_securite → High Accuracy ON
        → entrée zone.maison_securite → présence détectée → désarmement → High Accuracy OFF
```

### Portée du timer

`timer.high_accuracy_securite` est un timer d'infrastructure global.

Il ne représente pas l'état d'une personne particulière mais la fenêtre temporelle maximale pendant laquelle le système autorise une phase de perception mobile renforcée.

Toute entrée valide dans `zone.approche_securite`, quelle que soit la personne concernée, réinitialise ce timer global.

### Clause fausse approche (hors périmètre v2.2)

La gestion du cas "sortie de zone.approche_securite sans retour domicile" (demi-tour, fausse approche) n'est pas traitée explicitement en v2.2. Le timeout défensif en limite les effets de consommation. Un mécanisme d'état dédié fera l'objet d'un avenant si le besoin est confirmé en production.

---

## 9. Dimensionnement de zone.approche_securite

Le rayon de `zone.approche_securite` doit être déterminé empiriquement pour garantir :

- une activation assez précoce pour améliorer la remontée de présence
- sans inclure durablement des zones de vie fréquentes non liées au retour domicile

Contraintes de dimensionnement :

- le rayon doit être supérieur à celui de `zone.maison_securite`
- le rayon doit rester strictement inférieur à celui de `zone.home` dès lors que `zone.home` inclut des zones de vie fréquentes
- un rayon inférieur à 150 m est une mauvaise implémentation du contrat

Le dimensionnement optimal ne peut pas être purement théorique. Il doit être validé par observation des activations réelles, mesure empirique des temps d'arrivée, et ajustement progressif du rayon.

---

## 10. Interdictions explicites

| Interdit | Justification |
|----------|---------------|
| Cibler directement `notify.mobile_app_*` | violation I-1 |
| Contourner les scripts Core Mobile | violation I-2 |
| Activer sur état statique ou au boot/reload | violation I-3 |
| Activer en continu tant que l'alarme est armée | violation I-3 |
| Utiliser `zone.home` comme déclencheur du High Accuracy | détournement de rôle métier, activation parasite probable |
| Utiliser `zone.maison_securite` comme déclencheur du High Accuracy | détournement de rôle métier, activation trop tardive probable |
| Utiliser `zone.approche_securite` dans une logique métier de chauffage, climatisation, sécurité ou présence canonique | contamination infrastructure → métier |
| Ajouter retry / watchdog | violation I-4 |
| Conditionner un désarmement au succès supposé d'une commande Companion | violation I-7 |
| Configurer une durée maximale excessive | dérive batterie, mauvaise implémentation |
| Dupliquer la logique géographique en template | violation I-8 |
| Utiliser `script.mobile_update_sensors` pour influencer le désarmement | inefficace — aucun effet sur la décision |
| Conditionner l'activation à l'absence d'un cycle High Accuracy en cours | violation I-9 — bloque la réentrance |
| Implémenter l'automation d'activation en `mode: single` ou `mode: queued` | incompatible avec la réactivité et la réentrance immédiate attendues |

---

## 11. Effet attendu

- Activation anticipée mais pertinente
- Réduction drastique des activations inutiles
- Amélioration du taux de désarmement automatique
- Impact batterie maîtrisé, borné par durée maximale
- Zones métier existantes intactes dans leur rôle et leur périmètre
- Comportement multi-approche déterministe et réentrant

---

## 12. Clause de non-garantie

> Le mode High Accuracy est un mécanisme probabiliste d'amélioration de perception.
> Il ne garantit ni la détection, ni le délai de remontée des capteurs.

En conséquence :

- le délai d'entrée reste le seul filet de sécurité temporel du domaine alarme
- la décision centrale reste l'unique autorité de désarmement automatique
- aucune logique de compensation ne peut être introduite sur la base d'un échec présumé de ce mécanisme

---

## 13. Relations avec les autres contrats

| Contrat | Relation |
|---------|----------|
| `presence.security.individual` | Consommateur aval — ce contrat améliore la qualité des signaux exploités |
| `alarme.decision_centrale` | Non altéré — le désarmement reste gouverné exclusivement par la décision centrale |
| `CONTRAT_ZONES.md` | Dépendance amont — référentiel des zones géographiques exploitées |
| Architecture mobile Companion | Dépendance d'exécution — scripts Core Mobile uniquement |

Ce contrat n'altère aucun des contrats listés.

---

## 14. Classification

| Attribut | Valeur |
|----------|--------|
| Type | Contrat d'infrastructure contextuelle |
| Niveau | Intermédiaire (entre perception et métier) |
| Stabilité attendue | Élevée |
| Fréquence d'évolution | Faible |
| Version | 2.3 |

---

## Annexe — Note d'implémentation

> Cette annexe est descriptive. Elle ne fait pas partie du corps normatif du contrat.

L'automation d'activation doit être configurée en `mode: restart`. Cette configuration garantit qu'une nouvelle entrée valide interrompt toute exécution antérieure et relance le cycle, conformément à I-9.

`timer.start` étant idempotent en Home Assistant, il réinitialise systématiquement la durée résiduelle, ce qui satisfait directement la clause de réentrance et la portée globale du timer.

Aucune condition `not is_active(timer)` ou équivalent ne doit être ajoutée à l'automation d'activation. Une telle condition violerait I-9 en bloquant les cycles successifs au sein d'une même fenêtre temporelle.

---

## Historique des versions

| Version | Date       | Modification |
|---------|------------|--------------|
| 2.1     | —          | Définition initiale du High Accuracy contextuel — cycle nominal linéaire |
| 2.2     | 2026-05-06 | Ajout I-9 (réentrance) — clause de portée globale du timer — interdictions explicites `mode: single` / `mode: queued` / condition « déjà actif » — annexe d'implémentation `mode: restart` |
| 2.3     | 2026-12-28 | §5 « Livraison des commandes » : priorité FCM haute (`priority: high`, `ttl: 0`) sur toute commande Core Mobile (C58, D5) — contrôle T12 |
