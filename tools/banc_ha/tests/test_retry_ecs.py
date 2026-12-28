"""Retry de la consigne ECS : une commande du cycle se perd entre Arsenal et la chaudière.

Cycle, boost, watchdog, gardiens et retry réels ; seuls la chaudière, son pont et
l'envoi mobile sont simulés. Consigne haute 49 °C (60 en désinfection), boost 54 °C.
"""
import json
from datetime import timedelta

import pytest
from homeassistant.auth.const import GROUP_ID_USER
from homeassistant.core import Context, callback
from homeassistant.exceptions import Unauthorized
from homeassistant.helpers.event import async_call_later

AUTOS = ["10250000000005", "10250000000006", "10250000000008", "10250000000022",
         "10250000000025", "10250000000028", "10250000000029", "10250000000030",
         "10250000000031"]
STABLE = "input_boolean.systeme_stable"
CYCLE = "input_boolean.ecs_cycle_en_cours"
ATTENDU = "input_boolean.ecs_retry_pending"
COMPTEUR = "input_number.ecs_retry_count"
PONT = "binary_sensor.boiler_commandable_dhw_setpoint"
CONSIGNE = "sensor.boiler_dhw_setpoint"
SECURISEE = "sensor.ecs_consigne_chaudiere_securisee"
BALLON = "sensor.ecs_temperature_ballon_securisee"
BRULEUR = "sensor.mode_bruleur_chaudiere"
ACK = "sensor.boiler_ack_dhw_set_setpoint"
ENVOIS = ("script.notification_envoyer", "script.notification_envoyer_avance")
WATCHDOG = 1800

# Sort d'une commande : jamais reçue ; appliquée sans accusé ; ou seulement
# « accepted » dans les 15 s, puis appliquée N secondes après l'envoi.
PERDUE, SANS_ACCUSE = "perdue", "sans accusé"


def _sources(consigne=10, ballon=35, dernier_ack="applied"):
    return {PONT: "on", "binary_sensor.boiler_bridge_online": "on", "binary_sensor.panne": "off",
            CONSIGNE: consigne, SECURISEE: consigne, BRULEUR: "Arrêt",
            BALLON: (ballon, {"provenance": "mesure"}),
            f"{ACK}_request_id": "ancienne", f"{ACK}_status": dernier_ack, f"{ACK}_reason": ""}


class Chaudiere:
    """Chaudière et ballon ; `sorts` associe un sort au rang d'une commande, ou à « basse N »."""

    def __init__(self, b, sorts, pente):
        self.b, self.sorts, self.pente, self.debut = b, sorts, pente, b.maintenant
        self.recues, self.ballon, self.fin, self.haute_hors_cycle = [], 35.0, None, 0

    @property
    def temps(self):
        return round((self.b.maintenant - self.debut).total_seconds())

    @property
    def valeurs(self):
        return [valeur for _, valeur in self.recues]

    def ecart(self, rang):
        """Secondes entre la commande `rang` et la précédente."""
        return self.recues[rang - 1][0] - self.recues[rang - 2][0]

    async def recevoir(self, appel):
        auteur = appel.context.user_id
        if auteur and not (await self.b.hass.auth.async_get_user(auteur)).is_admin:
            raise Unauthorized(context=appel.context)
        charge = appel.data["payload"]
        charge = json.loads(charge) if isinstance(charge, str) else charge
        valeur, ident = int(charge["value"]), charge["request_id"]
        self.recues.append((self.temps, valeur))
        sort = self.sorts.get(len(self.recues))
        if valeur == 10:
            sort = self.sorts.get(f"basse {self.valeurs.count(10)}", sort)
        if sort == PERDUE:
            return
        if sort == SANS_ACCUSE:
            self._appliquer(valeur)
        elif sort is None:
            self._appliquer(valeur, ident)
        else:
            self._accuser(ident, "accepted")
            async_call_later(self.b.hass, sort,
                             callback(lambda _quand: self._appliquer(valeur, ident)))

    def _accuser(self, ident, statut):
        self.b.etat(f"{ACK}_request_id", ident)
        self.b.etat(f"{ACK}_status", statut)

    def _appliquer(self, valeur, ident=None):
        self.b.etat(CONSIGNE, valeur)
        self.b.etat(SECURISEE, valeur)
        self._bruler()
        if ident:
            self._accuser(ident, "applied")

    def _bruler(self):
        chauffe = self.ballon < float(self.b.lire(CONSIGNE))
        self.b.etat(BRULEUR, "ECS" if chauffe else "Arrêt")

    async def passer(self, secondes, pas=10):
        for _ in range(secondes // pas):
            await self.b.avancer(seconds=pas)
            consigne = float(self.b.lire(CONSIGNE))
            if self.ballon < consigne:
                self.ballon = min(consigne, self.ballon + self.pente * pas / 60)
            await self.b.poser(BALLON, round(self.ballon, 1), {"provenance": "mesure"})
            self._bruler()
            if self.b.lire(CYCLE) == "off":
                self.fin = self.fin or self.temps
                self.haute_hors_cycle += pas * (consigne > 10)

    async def jusqu_a(self, nombre):
        """Avance jusqu'à la `nombre`-ième commande."""
        while len(self.recues) < nombre:
            assert self.temps < 7200, self.recues
            await self.passer(5, 5)


async def _cycle(banc, sorts=None, *, mode="ponctuel", pente=1.0, dernier_ack="applied",
                 compte=None):
    b = await banc(automatisations=AUTOS, scripts="*", etats=_sources(dernier_ack=dernier_ack),
                   templates=["ecs/consigne_incoherente.yaml", "ecs/signature_thermique_chauffe.yaml"])
    for envoi in (*ENVOIS, "system_log.write"):
        b.simuler(envoi, lambda _appel: None)  # avec un effet : conservé au redémarrage
    for reglage, valeur in (("ecs_consigne_temperature", 50), ("ecs_temperature_desinfection", 60)):
        await b.appeler("input_number.set_value",
                        {"entity_id": f"input_number.{reglage}", "value": valeur})
    await b.appeler("input_boolean.turn_on", {"entity_id": STABLE})
    c = Chaudiere(b, sorts or {}, pente)
    b.simuler("mqtt.publish", c.recevoir)
    contexte = None
    if compte:
        await b.hass.auth.async_create_user("propriétaire")  # le premier compte est administrateur
        auteur = await b.hass.auth.async_create_user(compte, group_ids=[GROUP_ID_USER])
        contexte = Context(user_id=auteur.id)
    await b.appeler("script.turn_on", {"entity_id": "script.chauffage_ecs_cycle",
                                       "variables": {"mode": mode}}, contexte=contexte)
    return b, c


# -- ce qui est réparé -------------------------------------------------------

@pytest.mark.parametrize(("mode", "haute", "atteint"),
                         [("ponctuel", 49, 49.5), ("desinfection", 60, 59.5)])
async def test_consigne_haute_perdue(banc, mode, haute, atteint):
    """Renvoyée 30 s après l'échec : le cycle chauffe et finit avant le watchdog."""
    b, c = await _cycle(banc, {1: PERDUE}, mode=mode, pente=1.5)
    await c.passer(3000)
    assert c.valeurs[:2] == [haute, haute] and 40 <= c.ecart(2) <= 50
    assert c.fin < WATCHDOG and c.ballon >= atteint
    assert (b.lire(CONSIGNE), b.lire(ATTENDU)) == ("10", "off")


@pytest.mark.parametrize("mode", ["ponctuel", "desinfection"])
async def test_retour_perdu(banc, mode):
    """10 °C renvoyé 30 s après l'échec, avant la fin du cycle, jamais la consigne haute."""
    b, c = await _cycle(banc, {"basse 1": PERDUE}, mode=mode)
    await c.passer(3000)
    assert c.valeurs[-2:] == [10, 10] and c.valeurs.count(10) == 2
    assert 40 <= c.ecart(len(c.recues)) <= 50
    assert (c.haute_hors_cycle, b.lire(CONSIGNE)) == (0, "10")


async def test_retour_perdu_deux_fois(banc):
    """Un seul renvoi ; le cycle se ferme, puis le gardien hors cycle prend la suite."""
    b, c = await _cycle(banc, {"basse 1": PERDUE, "basse 2": PERDUE})
    await c.passer(3000)
    assert c.valeurs == [49, 54, 10, 10, 10]
    assert 40 <= c.ecart(4) <= 50 and c.recues[4][0] > c.fin
    assert (c.haute_hors_cycle <= 40, b.lire(CONSIGNE)) == (True, "10")


@pytest.mark.parametrize("sort", [PERDUE, SANS_ACCUSE, 25])
async def test_retour_du_watchdog(banc, sort):
    """Le watchdog a libéré le verrou : la consigne haute de la session ne repart pas."""
    b, c = await _cycle(banc, {"basse 1": sort}, mode="desinfection", pente=0.2)
    await c.passer(WATCHDOG + 300)
    assert (c.valeurs, b.lire(CYCLE)) == ([60, 10], "off")
    assert b.lire(CONSIGNE) == ("60" if sort == PERDUE else "10")


async def test_publication_refusee_au_compte(banc):
    """Cycle lancé par un compte non administrateur : MQTT refuse, le renvoi passe, lui."""
    b, c = await _cycle(banc, compte="famille")
    await c.passer(60)
    assert c.valeurs == [49] and 40 <= c.recues[0][0] <= 50
    await c.passer(3000)
    assert (c.valeurs[-1], b.lire(CONSIGNE), c.ballon >= 48.5) == (10, "10", True)


async def test_pont_absent_puis_revenu_pendant_le_cycle(banc):
    """Pont perdu après l'envoi : rien tant qu'il manque, un renvoi 30 s après son retour."""
    b, c = await _cycle(banc, {1: PERDUE})
    await b.poser(PONT, "off")
    await c.passer(120)
    assert (c.valeurs, b.lire(ATTENDU)) == ([49], "on")
    await b.poser(PONT, "on")
    await c.passer(40)
    assert (c.valeurs, c.recues[1][0] >= 149) == ([49, 49], True)
    await c.passer(2400)
    assert (c.valeurs, c.fin < WATCHDOG) == ([49, 49, 54, 10], True)


@pytest.mark.parametrize("perdue", ["haute", "basse"])
async def test_redemarrage_pendant_l_attente(banc, perdue):
    """L'attente de 30 s survit au redémarrage ; le watchdog borne le cycle interrompu."""
    b, c = await _cycle(banc, {1 if perdue == "haute" else "basse 1": PERDUE})
    await c.jusqu_a(1 if perdue == "haute" else 3)
    await c.passer(20)
    await b.redemarrer(arret=timedelta(seconds=5),
                       etats=_sources(b.lire(CONSIGNE), round(c.ballon, 1)))
    await c.passer(60)
    assert c.valeurs == ([49, 49] if perdue == "haute" else [49, 54, 10, 10])
    await c.passer(2400)
    assert (b.lire(CONSIGNE), b.lire(CYCLE), c.haute_hors_cycle) == ("10", "off", 0)


# -- ce qui ne change pas ----------------------------------------------------

async def test_sans_perte(banc):
    """Aucune perte : trois commandes, aucun renvoi."""
    b, c = await _cycle(banc)
    await c.passer(3000)
    assert (c.valeurs, c.fin < WATCHDOG) == ([49, 54, 10], True)
    assert b.compte("system_log.write") == 0


async def test_retour_du_pont_apres_le_cycle(banc):
    """Pont revenu une fois le cycle fermé : le retry ne renvoie rien."""
    b, c = await _cycle(banc, {1: PERDUE})
    await b.poser(PONT, "off")
    await c.passer(WATCHDOG + 1200)
    await b.poser(PONT, "on")
    await c.passer(600)
    assert (b.lire(CYCLE), c.valeurs) == ("off", [49])


@pytest.mark.parametrize(("sort", "dernier_ack", "valeurs"),
                         [(PERDUE, "timeout", [49]), (52, "applied", [49, 10])])
async def test_cycle_ferme_avant_le_renvoi(banc, sort, dernier_ack, valeurs):
    """Limite connue : l'accusé affiché ferme le cycle avant les 30 s, rien n'est renvoyé."""
    b, c = await _cycle(banc, {1: sort}, dernier_ack=dernier_ack)
    await c.passer(1200)
    assert c.fin <= 20
    assert (c.valeurs, b.lire(CONSIGNE)) == (valeurs, "10")
    assert c.haute_hors_cycle <= 40


async def test_boost_perdu(banc):
    """Limite connue : le renvoi porte 49 °C, déjà en place, et non le boost."""
    b, c = await _cycle(banc, {2: PERDUE}, pente=0.75)
    await c.jusqu_a(2)
    await c.passer(60)
    assert (c.valeurs, b.lire(CONSIGNE)) == ([49, 54], "49")
    await c.passer(3000)
    assert (b.lire(CONSIGNE), b.lire(COMPTEUR)) == ("10", "0.0")


# -- ce qui peut être moins bon ----------------------------------------------

async def test_boost_applique_sans_accuse(banc):
    """Limite connue : le boost était passé, le renvoi le ramène à la consigne haute."""
    b, c = await _cycle(banc, {2: SANS_ACCUSE}, pente=0.75)
    await c.jusqu_a(2)
    await c.passer(60)
    assert (c.valeurs, b.lire(CONSIGNE)) == ([49, 54, 49], "49")
    await c.passer(3000)
    assert (c.valeurs, b.lire(CYCLE)) == ([49, 54, 49, 10], "off")


async def test_retour_pendant_un_renvoi(banc):
    """Le pont ne traite qu'une commande à la fois : le retour écarté, le gardien le refait."""
    b, c = await _cycle(banc, {2: SANS_ACCUSE, 3: PERDUE}, pente=0.75)
    await c.jusqu_a(3)
    c.ballon = 50.0
    await c.passer(600)
    assert (c.valeurs, b.lire(CONSIGNE)) == ([49, 54, 49, 10], "10")
    assert c.haute_hors_cycle <= 40


async def test_pont_muet(banc):
    """Pont qui ne répond à rien : un renvoi au plus par commande, consigne inchangée."""
    b, c = await _cycle(banc, dict.fromkeys(range(1, 50), PERDUE))
    await c.passer(3000)
    assert c.valeurs == [49, 49, 54, 49]
    assert (b.lire(CONSIGNE), b.lire(CYCLE), b.lire(COMPTEUR)) == ("10", "off", "0.0")
