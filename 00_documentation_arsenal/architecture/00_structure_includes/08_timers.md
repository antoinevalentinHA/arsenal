# Structure — 08_timers

## Rôle

Déclaration de temporisateurs persistants Home Assistant.

Les `timer` servent à représenter :
- des fenêtres temporelles,
- des délais d’attente,
- des bornes de fonctionnement,
- des échéances de pipeline,
- des cadres temporels transitoires,
- des temporisations de protection,
- des contextes temporels d’orchestration.

Un `timer` ne prend aucune décision.

---

## Doctrine Arsenal

Les `timer` constituent une couche de contexte temporel transitoire.

Un `timer` définit une fenêtre temporelle, pas une action.

Ils ne doivent contenir :
- ni logique métier,
- ni comportement autonome,
- ni pilotage matériel,
- ni décision locale.

La signification métier de l’état temporel est définie ailleurs :
automatisations, scripts, templates ou contrats.

---

## Include

```yaml
timer: !include_dir_merge_named 08_timers/
```

---

## Structure

```yaml
<nom_timer>:
  name: <nom_lisible>
  duration: "HH:MM:SS"
  restore: <true|false>
```

---

## Clés courantes

- name
- duration
- restore
- icon

---

## Typologies Arsenal

Un `timer` peut représenter :

- une fenêtre temporelle,
- un délai de protection,
- une échéance de pipeline,
- une borne de fonctionnement,
- une temporisation anti-rebond,
- une orchestration temporelle,
- une fenêtre d’autorisation,
- un contexte temporel transitoire.

Le type réel doit être explicité dans l’en-tête du fichier.

---

## Invariants

- Pas de logique métier
- Pas de décision locale
- Pas d’action directe sur un équipement
- L’expiration d’un timer ne constitue pas à elle seule une autorité décisionnelle
- Toute action déclenchée à expiration doit être explicitement portée ailleurs
- Toute utilisation de `restore` doit être justifiée
- Toute durée dynamique doit être explicitement documentée

---

## Échéance tombée pendant un arrêt

Un timer dont l'échéance passe pendant un arrêt de Home Assistant est `idle` au
démarrage. Avec `restore: true`, `timer.finished` est publié avant que les
automatisations n'écoutent. Sans restauration, il n'est jamais publié. Dans les
deux cas, l'événement est perdu.

Toute automatisation qui consomme `timer.finished` doit donc avoir une reprise :

- elle s'éveille elle-même au démarrage ;
- ou une autre automatisation s'éveille au démarrage, relit ce timer, et commande
  soit ce timer, soit une entité que le consommateur commande aussi. Lire le timer
  comme simple garde d'une autre fonction n'est pas une reprise.

Forme de référence : déclencheur `input_boolean.systeme_stable` → `on`, puis
conditions « timer `idle` » et « drapeau encore levé ». La reprise solde l'état
resté en suspens. Elle ne rejoue pas une commande passée.

[`check_timers_contracts.py`](../../../scripts/arsenal_contracts/check_timers_contracts.py)
vérifie la présence de cette reprise, pas son efficacité. Une absence assumée y
est déclarée dans `EXEMPTIONS_REPRISE`, avec son motif. Une exemption devenue
inutile est signalée sans faire échouer le contrôle.

---

## Modèle d’en-tête recommandé

```yaml
# ==========================================================
# 🧠 ARSENAL — TIMER
#     <Domaine> — <Fonction>
# ----------------------------------------------------------
# 🎯 RÔLE
#   Représenter une fenêtre temporelle utilisée par
#   le système Arsenal.
#
# 🧩 PÉRIMÈTRE
#   - Contexte temporel transitoire uniquement
#   - Aucune logique métier locale
#   - Aucun comportement autonome
#   - Aucune action directe sur un équipement
#
# 🔖 NATURE
#   <Fenêtre temporelle | Délai de protection | Échéance de pipeline
#    | Borne de fonctionnement | Anti-rebond | Orchestration temporelle
#    | Fenêtre d'autorisation | Contexte transitoire>
#
# 📋 PARAMÈTRES
#   duration : <HH:MM:SS | dynamique : à documenter>
#   restore  : <true|false> — <justification si true>
#
# 📣 EXPIRATION
#   Consommateur : <automation | script qui réagit à timer.finished>
#
# 🚫 INTERDITS
#   - Confondre temporalité et décision
#   - Constituer à lui seul une autorité décisionnelle
#   - Déclencher directement une action à expiration
#   - Laisser une durée dynamique sans documentation
#   - Utiliser restore sans justification explicite
#
# 🏷️ STATUT
#   Socle — Arsenal v14.x
# ==========================================================
```