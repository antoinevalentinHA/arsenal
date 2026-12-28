# ==========================================================
#  🧪 ARSENAL — BANC D'ESSAI HOME ASSISTANT SIMULÉ
# ----------------------------------------------------------
#  Charge le YAML RÉEL du dépôt (chargeur, directives !include et
#  schémas de Home Assistant) dans un cœur HA simulé : horloge pilotée,
#  services externes enregistrés, rechargement et redémarrage rejoués.
#
#  Ce que le banc prouve : le comportement du YAML versionné dans le
#  moteur HA réel. Ce qu'il ne prouve PAS : l'installation, le matériel,
#  le réseau, la valeur des réglages, ce qui est réellement déployé.
# ==========================================================
"""Banc d'essai : YAML réel d'Arsenal dans un cœur Home Assistant simulé."""

from __future__ import annotations

import asyncio
import contextlib
import copy
import functools
import os
import pathlib
import time
from collections.abc import Callable, Iterable
from datetime import datetime, timedelta
from typing import Any
from unittest.mock import patch

from homeassistant.core import Context, CoreState, HomeAssistant, ServiceCall, SupportsResponse
from homeassistant.helpers import entity_registry as er, restore_state
from homeassistant.setup import async_setup_component
from homeassistant.util import dt as dt_util
from homeassistant.util.async_ import get_scheduled_timer_handles
from homeassistant.util.yaml import loader as yaml_loader

from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    MockModule,
    async_fire_time_changed_exact,
    async_test_home_assistant,
    mock_integration,
    mock_restore_cache_with_extra_data,
)

DEPOT = pathlib.Path(
    os.environ.get("ARSENAL_DEPOT", pathlib.Path(__file__).resolve().parents[2])
)

# Ordre de chargement des sous-dossiers, voir `_configuration`.
DOSSIERS_INVERSES = os.environ.get("ARSENAL_DOSSIERS") == "inverses"

HELPERS = (
    "group", "input_number", "input_text", "input_boolean", "input_select",
    "input_datetime", "timer", "counter",
)

# Services sans implémentation dans le banc : enregistrés, jamais exécutés.
SERVICES_SIMULES = (
    "homeassistant.reload_config_entry",
    "hassio.addon_restart", "hassio.addon_start", "hassio.addon_stop",
    "hassio.host_shutdown", "hassio.host_reboot",
    "mqtt.publish", "logbook.log",
    "switch.turn_on", "switch.turn_off", "switch.toggle",
    "light.turn_on", "light.turn_off", "button.press",
    "climate.set_hvac_mode", "climate.set_temperature", "climate.set_fan_mode",
    "climate.turn_on", "climate.turn_off",
    "cover.open_cover", "cover.close_cover", "cover.stop_cover",
    "cover.set_cover_position",
)


_SOMMEIL_REEL = time.sleep  # référence prise avant tout gel de l'horloge


def _suivre_les_fils(boucle) -> set:
    """Travaux confiés à un fil et pas encore rendus à la boucle.

    Compte tenu ici, et non lu dans `ThreadPoolExecutor` : son compteur de fils
    libres en compte parfois un de trop quand la machine est chargée. Le banc
    rendait alors la main avant la fin d'un rechargement.
    """
    if not hasattr(boucle, "_arsenal_en_vol"):
        en_vol = boucle._arsenal_en_vol = set()
        confier = boucle.run_in_executor

        def _confier(executeur, fonction, *args):
            futur = confier(executeur, fonction, *args)
            en_vol.add(futur)
            futur.add_done_callback(en_vol.discard)
            return futur

        boucle.run_in_executor = _confier
    return boucle._arsenal_en_vol


class _SecretsFactices(yaml_loader.Secrets):
    """Le dépôt ne contient aucun secret : une valeur neutre suffit."""

    def get(self, requester_path: str, secret: str) -> str:
        return "0000" if "code" in secret else f"secret_{secret}"


@functools.lru_cache(maxsize=4)
def _configuration(depot: str, inverse: bool) -> dict[str, Any]:
    """Charge le dépôt en parcourant les sous-dossiers dans un ordre choisi.

    Home Assistant les parcourt dans l'ordre du disque, qui change d'une machine
    à l'autre. Il décide qui, d'un détecteur ou de sa source, revient le premier
    à un rechargement. Laissé au hasard, il rendait un essai vert ici, rouge là.
    """
    parcourir = os.walk

    def _parcourir(*args, **kw):
        for dossier, sous_dossiers, fichiers in parcourir(*args, **kw):
            sous_dossiers.sort(reverse=inverse)
            yield dossier, sous_dossiers, fichiers

    racine = pathlib.Path(depot)
    with patch.object(os, "walk", _parcourir):
        return yaml_loader.load_yaml(
            str(racine / "configuration.yaml"), _SecretsFactices(racine)
        )


def _chemin(p: Any) -> str:
    """Chemin comparable : le chargeur HA mêle les séparateurs sous Windows."""
    return os.path.normcase(os.path.normpath(str(p)))


def _origine(bloc: Any) -> str:
    """Fichier d'origine d'un bloc YAML (annotation du chargeur HA)."""
    return _chemin(getattr(bloc, "__config_file__", ""))


class Banc:
    """Installation Arsenal simulée, réduite aux blocs demandés."""

    def __init__(self, hass: HomeAssistant, freezer, *, automatisations, scripts,
                 templates, depot: pathlib.Path, dossiers_inverses: bool) -> None:
        self.hass = hass
        self.freezer = freezer
        self.depot = depot
        self.dossiers_inverses = dossiers_inverses
        self._selection = (automatisations, scripts, templates)
        self.appels: list[ServiceCall] = []
        self._effets: dict[str, Callable] = {}
        self._pile = contextlib.AsyncExitStack()
        self.config = self._composer()
        self._en_vol = _suivre_les_fils(hass.loop)

    # -- montage ---------------------------------------------------------
    @classmethod
    async def monter(cls, hass, freezer, *, automatisations: Iterable[str] | str = (),
                     scripts: Iterable[str] | str = "*",
                     templates: Iterable[str] | str = (),
                     etats: dict[str, Any] | None = None,
                     depot: pathlib.Path | None = None,
                     dossiers_inverses: bool = DOSSIERS_INVERSES) -> "Banc":
        """Monte le banc.

        automatisations : identifiants (`"10120000000008"`) ou "*".
        scripts         : clés de script ou "*".
        templates       : chemins relatifs au dépôt (fichier ou dossier) ou "*".
        etats           : états posés AVANT le montage (sources externes).
        dossiers_inverses : charge les sous-dossiers de Z à A au lieu de A à Z.
        """
        banc = cls(hass, freezer, automatisations=automatisations, scripts=scripts,
                   templates=templates, depot=pathlib.Path(depot or DEPOT),
                   dossiers_inverses=dossiers_inverses)
        for entite, etat in (etats or {}).items():
            banc.etat(entite, etat)
        await banc._installer()
        await banc.stabiliser()
        return banc

    def _composer(self) -> dict[str, Any]:
        source = _configuration(str(self.depot), self.dossiers_inverses)
        autos, scripts, templates = self._selection
        cfg = {d: copy.deepcopy(source[d]) for d in HELPERS}
        if autos == "*":
            cfg["automation"] = copy.deepcopy(source["automation"])
        else:
            voulues = {str(a) for a in autos}
            retenues = [a for a in source["automation"] if str(a.get("id")) in voulues]
            manque = voulues - {str(a.get("id")) for a in retenues}
            if manque:
                raise LookupError(f"automatisation(s) absente(s) du dépôt : {sorted(manque)}")
            cfg["automation"] = copy.deepcopy(retenues)
        if scripts == "*":
            cfg["script"] = copy.deepcopy(source["script"])
        else:
            cfg["script"] = {k: copy.deepcopy(source["script"][k]) for k in scripts}
        if templates == "*":
            cfg["template"] = copy.deepcopy(source["template"])
        else:
            racines = [_chemin(self.depot / "12_template_sensors" / t) if not str(t).startswith("12_")
                       else _chemin(self.depot / t) for t in templates]
            for r in racines:
                if not pathlib.Path(r).exists():
                    raise LookupError(f"template absent du dépôt : {r}")
            cfg["template"] = [copy.deepcopy(b) for b in source["template"]
                               if any(_origine(b) == r or _origine(b).startswith(r + os.sep)
                                      for r in racines)]
        return cfg

    async def _installer(self) -> None:
        hass = self.hass
        hass.config.recovery_mode = False
        await async_setup_component(hass, "homeassistant", {})
        await async_setup_component(hass, "persistent_notification", {})
        for service in SERVICES_SIMULES:
            self.simuler(service)
        # HA migre la configuration en place : lui donner une copie, sinon un
        # rechargement comparerait le YAML d'origine à sa version migrée et
        # recréerait des blocs que l'installation réelle conserve.
        config = copy.deepcopy(self.config)
        for domaine in (*HELPERS, "script", "template", "automation"):
            assert await async_setup_component(hass, domaine, config), domaine

    # -- services --------------------------------------------------------
    def simuler(self, service: str, effet: Callable | None = None) -> None:
        """Enregistre (sans exécuter) les appels à `service` ; `effet` optionnel."""
        domaine, nom = service.split(".", 1)
        if effet is not None:
            self._effets[service] = effet

        instance = self.hass

        async def _capture(appel: ServiceCall):
            if instance is not self.hass:
                return None  # instance arrêtée : son appel n'a plus d'existence
            self.appels.append(appel)
            action = self._effets.get(service)
            if action is not None:
                resultat = action(appel)
                if hasattr(resultat, "__await__"):
                    resultat = await resultat
                return resultat
            return None

        self.hass.services.async_register(
            domaine, nom, _capture, supports_response=SupportsResponse.OPTIONAL
        )

    def compte(self, service: str, **donnees: Any) -> int:
        return len(self.liste(service, **donnees))

    def liste(self, service: str, **donnees: Any) -> list[ServiceCall]:
        domaine, nom = service.split(".", 1)

        def _egal(appel: ServiceCall, cle: str, attendu: Any) -> bool:
            valeur = appel.data.get(cle)
            if isinstance(valeur, list) and not isinstance(attendu, list):
                return attendu in valeur
            return valeur == attendu

        return [a for a in self.appels
                if a.domain == domaine and a.service == nom
                and all(_egal(a, k, v) for k, v in donnees.items())]

    def notifications(self) -> list[str]:
        """Titres remis à `script.notification_envoyer` quand il est simulé."""
        return [a.data.get("titre", "") for a in self.liste("script.notification_envoyer")]

    def journal(self) -> list[str]:
        return [" ".join(a.data.get("message", "").split()) for a in self.liste("logbook.log")]

    # -- états -----------------------------------------------------------
    def etat(self, entite: str, valeur: Any, attributs: dict | None = None) -> None:
        if isinstance(valeur, tuple):
            valeur, attributs = valeur
        ancien = self.hass.states.get(entite)
        if attributs is None and ancien is not None:
            attributs = dict(ancien.attributes)
        self.hass.states.async_set(entite, str(valeur), attributs or {})

    def lire(self, entite: str) -> str | None:
        etat = self.hass.states.get(entite)
        return None if etat is None else etat.state

    async def poser(self, entite: str, valeur: Any, attributs: dict | None = None) -> None:
        """Pose un état et laisse HA traiter les conséquences immédiates."""
        self.etat(entite, valeur, attributs)
        await self.stabiliser()

    async def appeler(self, service: str, donnees: dict | None = None, *,
                      attendre: bool = True, contexte: Context | None = None) -> None:
        domaine, nom = service.split(".", 1)
        tache = self.hass.async_create_task(self.hass.services.async_call(
            domaine, nom, donnees or {}, blocking=attendre, context=contexte))
        await self.stabiliser()
        if tache.done():
            tache.result()  # propage une erreur de service

    def entree(self, domaine: str, entites: Iterable[str], *, etat=None, **attributs) -> str:
        """Crée une entrée de configuration portant `entites` ; rend son entry_id."""
        from homeassistant.config_entries import ConfigEntryState
        async def _accepter(*_a):
            return True

        # Module factice : l'intégration réelle n'est ni importée ni installée.
        mock_integration(self.hass, MockModule(domaine, async_setup_entry=_accepter,
                                               async_unload_entry=_accepter))
        fiche = MockConfigEntry(domain=domaine, state=etat or ConfigEntryState.LOADED, **attributs)
        fiche.add_to_hass(self.hass)
        registre = er.async_get(self.hass)
        for entite in entites:
            plateforme, objet = entite.split(".", 1)
            cree = registre.async_get_or_create(
                plateforme, domaine, f"uid_{objet}", suggested_object_id=objet,
                config_entry=fiche)
            # Un état déjà posé fait renommer l'entité (`_2`) : l'essai porterait
            # sur une entrée que rien ne désigne.
            if cree.entity_id != entite:
                raise ValueError(f"créer l'entrée avant de poser l'état de {entite}")
        return fiche.entry_id

    # -- temps -----------------------------------------------------------
    async def stabiliser(self) -> None:
        """Rend la main jusqu'à quiescence : plus rien de prêt, aucun fil occupé.

        `async_block_till_done` est inutilisable ici : il attend la fin des
        exécutions, donc bloque sur tout script en attente d'une échéance.
        """
        boucle = self.hass.loop
        calmes = 0
        for _ in range(20000):
            await asyncio.sleep(0)
            if boucle._ready:
                calmes = 0
                continue
            if self._en_vol:
                _SOMMEIL_REEL(0.0005)
                calmes = 0
                continue
            calmes += 1
            if calmes >= 3:
                return
        raise RuntimeError("le banc ne se stabilise pas (boucle d'automatisations ?)")

    @property
    def maintenant(self) -> datetime:
        return dt_util.now()

    async def avancer(self, duree: timedelta | None = None, *, pas_max: float = 60.0, **kw) -> None:
        """Avance l'horloge d'échéance en échéance (aucune expiration sautée)."""
        # Instant visé, et non durée restante : des pas flottants cumulés
        # s'arrêteraient parfois une microseconde trop tôt.
        fin = self.maintenant + (duree or timedelta(**kw))
        while (reste := (fin - self.maintenant).total_seconds()) > 0:
            prochain = min(
                (h.when() - self.hass.loop.time()
                 for h in get_scheduled_timer_handles(self.hass.loop) if not h.cancelled()),
                default=pas_max)
            pas = min(pas_max, reste)
            if prochain <= pas + 1e-3:
                # 10 ms APRÈS l'échéance : à l'égalité parfaite, impossible en
                # réel, une condition `for: X` évaluée sur un déclencheur
                # `for: X` serait fausse (HA compare strictement).
                pas = max(0.5, prochain + 0.01)
            self.freezer.tick(timedelta(seconds=pas))
            # Variante exacte : l'autre fait partir les échéances 0,5 s en avance.
            async_fire_time_changed_exact(self.hass)
            await self.stabiliser()

    # -- incidents de plateforme ------------------------------------------
    async def recharger(self, domaine: str, *, modifies: Iterable[str] | str = ()) -> None:
        """Rejoue `<domaine>.reload` (automation, script, template, timer…).

        HA conserve, avec leurs attentes et leurs `for:` en cours, les
        automatisations et les scripts dont le YAML n'a pas changé. `modifies`
        (identifiants, clés de script ou "*") simule leur édition : ceux-là
        sont arrêtés et recréés.
        """
        if modifies and domaine not in ("automation", "script"):
            raise ValueError("`modifies` ne concerne que automation et script")
        blocs = (self.config["script"] if domaine == "script" else
                 {str(a.get("id")): a for a in self.config["automation"]})
        for cle in (blocs if modifies == "*" else modifies):
            blocs[cle]["description"] = f"{blocs[cle].get('description', '')} (modifié)"
        with patch("homeassistant.config.load_yaml_config_file",
                   side_effect=lambda *a, **k: copy.deepcopy(self.config)):
            await self.appeler(f"{domaine}.reload")

    async def redemarrer(self, *, arret: timedelta = timedelta(minutes=2),
                         etats: dict[str, Any] | None = None) -> None:
        """Arrête HA, laisse passer `arret`, redémarre sur le cache restauré.

        Les états externes ne survivent pas : `etats` pose ceux qui existent au
        démarrage. Les appels déjà enregistrés sont conservés.
        """
        magasin = restore_state.async_get(self.hass)
        gardes = [(s.state, (s.extra_data.as_dict() if s.extra_data else {}))
                  for s in magasin.async_get_stored_states()]
        entrees = [(e.domain, [r.entity_id for r in er.async_entries_for_config_entry(
            er.async_get(self.hass), e.entry_id)], e.state, e.entry_id)
            for e in self.hass.config_entries.async_entries()]
        fuseau = self.hass.config.time_zone
        ancien = self.hass
        await ancien.async_stop(force=True)
        # L'instance arrêtée partage la boucle : ses échéances et ses tâches
        # survivantes agiraient à la place de la nouvelle. On les éteint toutes.
        for echeance in get_scheduled_timer_handles(ancien.loop):
            echeance.cancel()
        for tache in (*ancien._tasks, *ancien._background_tasks):
            tache.cancel()
        self.freezer.tick(arret)
        hass = await self._pile.enter_async_context(async_test_home_assistant())
        await hass.config.async_set_time_zone(fuseau)
        self.hass = hass
        hass.set_state(CoreState.not_running)
        mock_restore_cache_with_extra_data(hass, gardes)
        for dom, ents, etat, eid in entrees:
            self.entree(dom, ents, etat=etat, entry_id=eid)
        for entite, etat in (etats or {}).items():
            self.etat(entite, etat)
        effets = dict(self._effets)
        await self._installer()
        # HA n'émet `start` qu'une fois toutes les entités ajoutées (fin de bootstrap).
        await self.stabiliser()
        for service, effet in effets.items():
            if service not in SERVICES_SIMULES:
                self.simuler(service, effet)
        await hass.async_start()
        await self.stabiliser()

    async def fermer(self) -> None:
        if self.hass.state is not CoreState.stopped and self._pile._exit_callbacks:
            await self.hass.async_stop(force=True)
        await self._pile.aclose()
