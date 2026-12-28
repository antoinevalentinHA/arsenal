"""Toute la configuration du dépôt se charge : aucun bloc refusé par Home Assistant.

Une automatisation invalide n'échoue pas bruyamment : elle existe, à l'état
`unavailable`, et ne part jamais. `automation.reload` ne signale rien d'autre.
"""
import logging

from homeassistant.components.automation import DOMAIN as AUTOMATION
from homeassistant.components.script import DOMAIN as SCRIPT


def _refusees(b, domaine):
    return sorted(e.entity_id for e in b.hass.states.async_all(domaine)
                  if e.state == "unavailable")


async def test_aucun_bloc_refuse(banc, caplog):
    caplog.set_level(logging.ERROR)
    b = await banc(automatisations="*", scripts="*", templates="*")
    assert _refusees(b, AUTOMATION) == []
    assert _refusees(b, SCRIPT) == []
    assert len(b.hass.states.async_all(AUTOMATION)) == len(b.config["automation"])
    refus = [r.getMessage() for r in caplog.records
             if "nvalid config" in r.getMessage() or "failed to setup" in r.getMessage()]
    assert refus == []
