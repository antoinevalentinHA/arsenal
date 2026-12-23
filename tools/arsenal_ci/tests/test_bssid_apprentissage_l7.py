"""Apprentissage BSSID et cohérence des téléphones — C58 L7 (bssid.md §8.1, §8.7, §11.2).

Statut épistémique : RENDU JINJA BORNÉ. Ce test charge les VRAIS templates
`12_template_sensors/system/bssid/nouveau.yaml` (état et attributs de
`binary_sensor.wifi_nouveau_bssid`) et
`12_template_sensors/system/bssid/telephones_coherence.yaml`
(`binary_sensor.telephone_incoherent_parent_*`), et les rend avec un
environnement Jinja minimal qui émule les seules fonctions HA utilisées
(`states` appelable et par attribut, `is_state`, `state_attr`, `expand`,
`device_id`, `now`, `timedelta`, filtre `regex_match`). Il ne simule ni
l'ordonnancement HA ni le registre réel.

Aucun BSSID réel : les valeurs sont fictives.

Ce qu'il PROUVE :
  - un BSSID inconnu, apparu après l'entrée dans la zone et stable 2 min,
    est candidat ;
  - un BSSID figé, antérieur à l'entrée dans la zone (incident de 2026-12),
    n'est jamais candidat ;
  - un BSSID instable (< 2 min), un redémarrage (horodatages égaux), une
    personne hors zone, un BSSID déjà connu ne sont pas candidats ;
  - la source n'est éligible que si le diagnostic de cohérence vaut off
    (on, indisponible ou absent : inéligible) ;
  - le diagnostic détecte les configurations de l'incident et donne un motif.
"""
from __future__ import annotations

import re
from datetime import datetime, timedelta, timezone
from pathlib import Path

import jinja2
import yaml

ROOT = Path(__file__).resolve().parents[3]
NOUVEAU = ROOT / "12_template_sensors" / "system" / "bssid" / "nouveau.yaml"
COHERENCE = ROOT / "12_template_sensors" / "system" / "bssid" / "telephones_coherence.yaml"

REF = "a1b2c3d4e5f6, 0f1e2d3c4b5a"         # référentiel canonique (fictif)
NOUVEAU_BSSID = "11:22:33:44:55:66"          # BSSID inconnu (fictif)
T0 = datetime(2026, 1, 1, 12, 0, tzinfo=timezone.utc)


class _Loader(yaml.SafeLoader):
    pass


_Loader.add_constructor(None, lambda loader, node: None)


class _State:
    def __init__(self, entity_id, state, last_changed, attributes=None):
        self.entity_id = entity_id
        self.state = state
        self.last_changed = last_changed
        self.last_updated = last_changed
        self.attributes = attributes or {}


class _Domain:
    def __init__(self, objs, domain):
        self._objs, self._domain = objs, domain

    def __getattr__(self, name):
        return self._objs.get(f"{self._domain}.{name}")


class _States:
    def __init__(self, objs):
        self._objs = objs

    def __call__(self, eid):
        return self._objs[eid].state if eid in self._objs else "unknown"

    def __getattr__(self, domain):
        return _Domain(self._objs, domain)


def _env(objs, now, devices=None):
    env = jinja2.Environment(extensions=["jinja2.ext.loopcontrols"])
    devices = devices or {}
    env.globals["states"] = _States(objs)
    env.globals["is_state"] = lambda eid, st: eid in objs and objs[eid].state == st
    env.globals["state_attr"] = lambda eid, a: objs[eid].attributes.get(a) if eid in objs else None
    env.globals["expand"] = lambda eid: [objs[eid]] if eid in objs else []
    env.globals["device_id"] = lambda eid: devices.get(eid)
    env.globals["now"] = lambda: now
    env.globals["timedelta"] = timedelta
    env.filters["regex_match"] = lambda value, pattern: re.match(pattern, str(value)) is not None
    return env


def _objs(states):
    return {k: _State(k, *v) for k, v in states.items()}


# ------------------------------------------------------------ wifi_nouveau_bssid

def _nouveau():
    return yaml.load(NOUVEAU.read_text(encoding="utf-8"), Loader=_Loader)[0]["binary_sensor"][0]


def _monde(bssid1=NOUVEAU_BSSID, t_bssid1=T0 + timedelta(minutes=1), zone1="Maison securite",
           t_zone1=T0, diag1="off", bssid2="<not connected>", diag2="off", zone2="not_home"):
    return {
        "input_text.bssid_maison": (REF, T0),
        "input_text.telephone_parent_1_wifi_bssid": ("sensor.tel1_wi_fi_bssid", T0),
        "input_text.telephone_parent_2_wifi_bssid": ("sensor.tel2_wi_fi_bssid", T0),
        "sensor.tel1_wi_fi_bssid": (bssid1, t_bssid1),
        "sensor.tel2_wi_fi_bssid": (bssid2, T0),
        "sensor.telephone_parent_1_bssid_dynamic": (bssid1, t_bssid1),
        "sensor.telephone_parent_2_bssid_dynamic": (bssid2, T0),
        "person.parent_1": (zone1, t_zone1),
        "person.parent_2": (zone2, T0),
        "binary_sensor.telephone_incoherent_parent_1": (diag1, T0),
        "binary_sensor.telephone_incoherent_parent_2": (diag2, T0),
    }


def _rend(states, now, champ="state"):
    b = _nouveau()
    tpl = b["state"] if champ == "state" else b["attributes"][champ]
    return _env(_objs(states), now).from_string(tpl).render().strip()


MAINTENANT = T0 + timedelta(minutes=4)


def test_nouveau_bssid_frais_et_stable_candidat():
    s = _monde()
    assert _rend(s, MAINTENANT) == "True"
    assert _rend(s, MAINTENANT, "candidats_parent_1") == "112233445566"
    assert _rend(s, MAINTENANT, "candidats") == "112233445566"


def test_incident_bssid_fige_anterieur_a_l_entree_jamais_appris():
    # BSSID figé depuis la veille (ancien téléphone muet), personne entrée à T0
    s = _monde(t_bssid1=T0 - timedelta(days=1))
    assert _rend(s, MAINTENANT) == "False"
    assert _rend(s, MAINTENANT, "candidats_parent_1") == ""


def test_bssid_instable_moins_de_2_min_non_candidat():
    s = _monde(t_bssid1=T0 + timedelta(minutes=3))
    assert _rend(s, MAINTENANT) == "False"
    assert _rend(s, T0 + timedelta(minutes=5)) == "True"


def test_redemarrage_horodatages_egaux_non_candidat():
    s = _monde(t_bssid1=T0, t_zone1=T0)
    assert _rend(s, MAINTENANT) == "False"


def test_personne_hors_zone_non_candidat():
    s = _monde(zone1="home")
    assert _rend(s, MAINTENANT) == "False"


def test_bssid_deja_connu_non_candidat():
    s = _monde(bssid1="A1:B2:C3:D4:E5:F6")
    assert _rend(s, MAINTENANT) == "False"


def test_source_incoherente_ou_diagnostic_indisponible_ineligible():
    for diag in ("on", "unavailable", "unknown"):
        s = _monde(diag1=diag)
        assert _rend(s, MAINTENANT) == "False", diag
        assert _rend(s, MAINTENANT, "sources_eligibles") == "", diag
        assert _rend(s, MAINTENANT, "sources_inertes") == "parent_1, parent_2", diag


def test_source_coherente_en_zone_eligible():
    s = _monde()
    assert _rend(s, MAINTENANT, "sources_eligibles") == "parent_1"
    assert _rend(s, MAINTENANT, "sources_inertes") == "parent_2"


# ------------------------------------------------------------ telephone_incoherent_parent_*

def _coherence(n="1"):
    docs = yaml.load(COHERENCE.read_text(encoding="utf-8"), Loader=_Loader)
    return next(b for b in docs[0]["binary_sensor"] if b["unique_id"] == f"telephone_incoherent_parent_{n}")


NEUF = "device_neuf"
ANCIEN = "device_ancien"


def _diag(w, t, trackers, source, devices):
    states = {
        "input_text.telephone_parent_1_wifi_bssid": (w, T0),
        "input_text.telephone_parent_1_tracker": (t, T0),
        "person.parent_1": ("not_home", T0, {"device_trackers": trackers, "source": source}),
    }
    b = _coherence()
    env = _env(_objs(states), T0, devices)
    return (env.from_string(b["state"]).render().strip(),
            " ".join(env.from_string(b["attributes"]["motif"]).render().split()))


DEVICES = {
    "sensor.neuf_wi_fi_bssid": NEUF, "device_tracker.neuf": NEUF,
    "sensor.ancien_wi_fi_bssid": ANCIEN, "device_tracker.ancien": ANCIEN,
}


def test_diagnostic_nominal_coherent():
    etat, motif = _diag("sensor.neuf_wi_fi_bssid", "device_tracker.neuf",
                        ["device_tracker.neuf"], "device_tracker.neuf", DEVICES)
    assert (etat, motif) == ("False", "aucun")


def test_diagnostic_incident_helpers_sur_l_ancien_telephone():
    # la personne suit les deux appareils et est localisée par le nouveau
    etat, motif = _diag("sensor.ancien_wi_fi_bssid", "device_tracker.ancien",
                        ["device_tracker.ancien", "device_tracker.neuf"], "device_tracker.neuf", DEVICES)
    assert etat == "True"
    assert "autre appareil" in motif


def test_diagnostic_incident_capteur_renomme_introuvable():
    etat, motif = _diag("sensor.neuf_wi_fi_bssid_2", "device_tracker.neuf",
                        ["device_tracker.neuf"], "device_tracker.neuf", DEVICES)
    assert etat == "True"
    assert "capteur Wi-Fi" in motif


def test_diagnostic_capteur_et_tracker_de_deux_appareils():
    etat, motif = _diag("sensor.ancien_wi_fi_bssid", "device_tracker.neuf",
                        ["device_tracker.neuf"], "device_tracker.neuf", DEVICES)
    assert etat == "True"
    assert "deux appareils" in motif


def test_diagnostic_tracker_non_suivi_par_la_personne():
    # incident : la personne suivait une entité morte après renommage
    etat, motif = _diag("sensor.neuf_wi_fi_bssid", "device_tracker.neuf",
                        ["device_tracker.neuf_2"], None, DEVICES)
    assert etat == "True"
    assert "pas suivi" in motif


def test_diagnostic_sans_source_publiee_reste_coherent():
    etat, _ = _diag("sensor.neuf_wi_fi_bssid", "device_tracker.neuf",
                    ["device_tracker.neuf"], None, DEVICES)
    assert etat == "False"
