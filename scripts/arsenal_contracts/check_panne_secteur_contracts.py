#!/usr/bin/env python3
"""
Arsenal — Validation contractuelle : cycle de vie de la panne secteur

Contrats (sources normatives), sous `00_documentation_arsenal/contrats/pannes/secteur/` :
  10_socle.md · 11_temporalite.md · 30_cycle_vie_et_signalisation.md

Tant que `input_boolean.panne_secteur_active` est `on`, toutes les remédiations
automatiques sont inhibées. Un épisode qui ne se referme pas les neutralise donc
sans limite de durée : ce checker verrouille la sortie.

  PS-1  Sortie déclenchée par `coupure_secteur` → `off` tenu 5 min, SANS condition
        sur l'état précédent (`from`/`not_from`) : le témoin peut devenir muet
        pendant la coupure (on → unavailable → off).
  PS-2  Réconciliation à `systeme_stable` → `on`.
  PS-3  Sortie conditionnée à un épisode ouvert ET à `coupure_secteur` = `off`.
  PS-4  Aucune condition ne lit l'état de départ du déclencheur : après un
        redémarrage ou un `template.reload`, c'est un `unavailable` restauré.
  PS-5  L'épisode est clos par la première action, avant tout appel de script.
  PS-6  Entrée confirmée 30 s ; épisode ouvert par la première action.

Usage : check_panne_secteur_contracts.py [--selftest]
Exit  : 0 conforme · 1 écart
"""

import copy
import re
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DOSSIER = ROOT / "11_automations/panne/secteur"
F_ENTREE = DOSSIER / "activation_mode_panne.yaml"
F_SORTIE = DOSSIER / "desactivation_mode_panne.yaml"
ID_ENTREE, ID_SORTIE = "10040000000001", "10040000000002"

COUPURE = "binary_sensor.coupure_secteur"
EPISODE = "input_boolean.panne_secteur_active"
STABLE = "input_boolean.systeme_stable"


def _liste(valeur):
    return valeur if isinstance(valeur, list) else [] if valeur is None else [valeur]


def _duree(valeur):
    """Durée HA en secondes (`"HH:MM:SS"` ou dictionnaire), None si illisible."""
    if isinstance(valeur, dict):
        try:
            return sum(int(valeur.get(k, 0)) * f for k, f in
                       (("hours", 3600), ("minutes", 60), ("seconds", 1)))
        except (TypeError, ValueError):
            return None
    m = re.fullmatch(r"(\d+):(\d{2}):(\d{2})", str(valeur or ""))
    return int(m[1]) * 3600 + int(m[2]) * 60 + int(m[3]) if m else None


def _declencheurs(auto, entite, vers):
    return [t for t in _liste(auto.get("trigger") or auto.get("triggers"))
            if isinstance(t, dict) and entite in _liste(t.get("entity_id"))
            and vers in [str(v) for v in _liste(t.get("to"))]]


def _exige_etat(auto, entite, etat):
    """Condition de premier niveau (donc en ET) `entite == etat`."""
    return any(isinstance(c, dict) and c.get("condition") == "state"
               and _liste(c.get("entity_id")) == [entite] and str(c.get("state")) == etat
               for c in _liste(auto.get("condition") or auto.get("conditions")))


def _premiere_action(auto):
    """(service, cibles) de la première action."""
    actions = _liste(auto.get("action") or auto.get("actions"))
    premiere = actions[0] if actions and isinstance(actions[0], dict) else {}
    cible = premiere.get("target") if isinstance(premiere.get("target"), dict) else {}
    return premiere.get("service") or premiere.get("action"), _liste(cible.get("entity_id"))


def verifier_sortie(auto):
    ecarts = []
    retours = _declencheurs(auto, COUPURE, "off")
    if not retours:
        ecarts.append(f"PS-1 : aucun déclencheur {COUPURE} → off")
    for t in retours:
        if _duree(t.get("for")) != 300:
            ecarts.append("PS-1 : retour non confirmé 5 min (11_temporalite.md)")
        filtres = [k for k in ("from", "not_from") if k in t]
        if filtres:
            ecarts.append(f"PS-1 : `{filtres[0]}` exclut un retour passant par `unavailable`")
    if not _declencheurs(auto, STABLE, "on"):
        ecarts.append(f"PS-2 : réconciliation {STABLE} → on absente")
    if not _exige_etat(auto, EPISODE, "on"):
        ecarts.append(f"PS-3 : condition {EPISODE} = on absente")
    if not _exige_etat(auto, COUPURE, "off"):
        ecarts.append(f"PS-3 : condition {COUPURE} = off absente")
    if "from_state" in str(auto.get("condition") or auto.get("conditions")):
        ecarts.append("PS-4 : une condition lit `trigger.from_state`")
    if _premiere_action(auto) != ("input_boolean.turn_off", [EPISODE]):
        ecarts.append("PS-5 : la clôture de l'épisode n'est pas la première action")
    return ecarts


def verifier_entree(auto):
    ecarts = []
    coupures = _declencheurs(auto, COUPURE, "on")
    if not coupures or any(_duree(t.get("for")) != 30 for t in coupures):
        ecarts.append("PS-6 : entrée non confirmée 30 s (11_temporalite.md)")
    if _premiere_action(auto) != ("input_boolean.turn_on", [EPISODE]):
        ecarts.append("PS-6 : l'ouverture de l'épisode n'est pas la première action")
    return ecarts


def charger(fichier, identifiant):
    for auto in yaml.safe_load(fichier.read_text(encoding="utf-8")) or []:
        if str(auto.get("id")) == identifiant:
            return auto
    raise LookupError(f"{identifiant} introuvable dans {fichier.relative_to(ROOT)}")


def main():
    ecarts = (verifier_entree(charger(F_ENTREE, ID_ENTREE))
              + verifier_sortie(charger(F_SORTIE, ID_SORTIE)))
    for e in ecarts:
        print(f"  ✗ {e}")
    if ecarts:
        print(f"\n❌ PANNE SECTEUR : {len(ecarts)} écart(s)")
        return 1
    print("✅ PANNE SECTEUR : entrée et sortie conformes (PS-1 à PS-6)")
    return 0


def selftest():
    sortie, entree = charger(F_SORTIE, ID_SORTIE), charger(F_ENTREE, ID_ENTREE)

    def mut(reference, geste):
        copie = copy.deepcopy(reference)
        geste(copie)
        return copie

    def retour(auto):
        return _declencheurs(auto, COUPURE, "off")[0]

    mutations = [
        ("PS-1", "from: 'on' réintroduit", mut(sortie, lambda a: retour(a).update({"from": "on"}))),
        ("PS-1", "not_from", mut(sortie, lambda a: retour(a).update({"not_from": ["unavailable"]}))),
        ("PS-1", "confirmation raccourcie", mut(sortie, lambda a: retour(a).update({"for": "00:01:00"}))),
        ("PS-1", "confirmation retirée", mut(sortie, lambda a: retour(a).pop("for"))),
        ("PS-1", "déclencheur retiré", mut(sortie, lambda a: a["trigger"].remove(retour(a)))),
        ("PS-2", "réconciliation retirée", mut(sortie, lambda a: a["trigger"].remove(
            _declencheurs(a, STABLE, "on")[0]))),
        ("PS-3", "garde d'épisode retirée", mut(sortie, lambda a: a["condition"].pop(0))),
        ("PS-3", "secteur non vérifié", mut(sortie, lambda a: a["condition"].pop(1))),
        ("PS-4", "état de départ relu", mut(sortie, lambda a: a["condition"].append(
            {"condition": "template",
             "value_template": "{{ not trigger.from_state.attributes.get('restored', false) }}"}))),
        ("PS-5", "script avant la clôture", mut(sortie, lambda a: a["action"].insert(
            0, {"service": "script.ecs_appliquer_consigne_confirmee"}))),
    ]
    ko = [f"faux positif sur la référence : {e}"
          for e in verifier_sortie(sortie) + verifier_entree(entree)]
    ko += [f"mutation non détectée — {nom}" for regle, nom, auto in mutations
           if not any(e.startswith(regle) for e in verifier_sortie(auto))]
    for nom, geste in (("entrée non confirmée", lambda a: a["trigger"][0].pop("for")),
                       ("script avant l'ouverture", lambda a: a["action"].reverse())):
        if not verifier_entree(mut(entree, geste)):
            ko.append(f"mutation non détectée — {nom}")
    for e in ko:
        print(f"  ✗ {e}")
    if ko:
        print(f"\n❌ SELFTEST PANNE SECTEUR : {len(ko)} défaut(s)")
        return 1
    print(f"✅ SELFTEST PANNE SECTEUR : {len(mutations) + 2} mutations refusées, référence acceptée")
    return 0


if __name__ == "__main__":
    sys.exit(selftest() if "--selftest" in sys.argv[1:] else main())
