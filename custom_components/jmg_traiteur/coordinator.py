"""Coordinateur : se connecte au site de commande et lit menus et montant dû."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
import logging

import aiohttp

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.aiohttp_client import async_create_clientsession
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import BASE_URL, CONF_INTERVALLE, DEFAULT_INTERVALLE, DOMAIN
from .parse import Accueil, Jour, hash_mot_de_passe, lundi_de_la_semaine, parse_accueil, parse_menu

_LOGGER = logging.getLogger(__name__)
TIMEOUT = aiohttp.ClientTimeout(total=30)


class AuthError(Exception):
    """Identifiant ou mot de passe refusé."""


@dataclass
class DonneesJMG:
    repas_a_payer: int
    montant_a_payer: float
    menus: dict[date, Jour] = field(default_factory=dict)
    mis_a_jour: datetime | None = None


def _host_time(maintenant: datetime) -> str:
    """Champ « host-time » envoyé par le navigateur, ex. 2026-12-20/18:30:00.000+1:00."""
    offset = maintenant.utcoffset() or timedelta()
    minutes = int(offset.total_seconds() // 60)
    signe = "+" if minutes >= 0 else "-"
    h, m = divmod(abs(minutes), 60)
    return maintenant.strftime("%Y-%m-%d/%H:%M:%S.%f")[:-3] + f"{signe}{h}:{m:02d}"


class ClientJMG:
    """Une session (cookies) par lecture complète du site."""

    def __init__(self, hass: HomeAssistant, identifiant: str, mot_de_passe: str) -> None:
        self.hass = hass
        self.identifiant = identifiant
        self.mot_de_passe = mot_de_passe

    async def _post(self, session: aiohttp.ClientSession, page: str, data: dict) -> str:
        async with session.post(f"{BASE_URL}/{page}", data=data, timeout=TIMEOUT) as resp:
            resp.raise_for_status()
            return await resp.text(errors="replace")

    async def _connexion(self, session: aiohttp.ClientSession) -> Accueil:
        html = await self._post(
            session,
            "connexion.rhtml",
            {
                "utilisateur": self.identifiant,
                "mdp": self.mot_de_passe,
                "mot_de_passe": hash_mot_de_passe(self.mot_de_passe),
            },
        )
        accueil = await self.hass.async_add_executor_job(parse_accueil, html)
        if not accueil.id_cli:
            raise AuthError
        return accueil

    def _session(self) -> aiohttp.ClientSession:
        return async_create_clientsession(
            self.hass, auto_cleanup=False, cookie_jar=aiohttp.CookieJar()
        )

    async def async_tester(self) -> None:
        """Vérifie les identifiants (assistant de configuration)."""
        session = self._session()
        try:
            await self._connexion(session)
        finally:
            session.detach()  # libère la session sans fermer la connexion partagée de HA

    async def async_lire(self) -> DonneesJMG:
        session = self._session()
        try:
            accueil = await self._connexion(session)
            donnees = DonneesJMG(accueil.repas_a_payer, accueil.montant_a_payer)
            maintenant = dt_util.now()
            for semaine in accueil.semaines:
                _LOGGER.debug("Semaine %s (%s)", semaine.numero, semaine.dates)
                await self._post(
                    session,
                    "fonction.rhtml",
                    {"menu": semaine.menu_id, "action": "selection", "id-cli": accueil.id_cli},
                )
                html = await self._post(
                    session,
                    "fonction.rhtml",
                    {
                        "id-menu": semaine.menu_id,
                        "action": "Saisir",
                        "type-qte": "premier",
                        "host-time": _host_time(maintenant),
                        "id-cli": accueil.id_cli,
                    },
                )
                try:
                    lundi = lundi_de_la_semaine(semaine, maintenant.date())
                    menus = await self.hass.async_add_executor_job(parse_menu, html, lundi)
                except ValueError as err:
                    _LOGGER.warning("Semaine %s ignorée : %s", semaine.numero, err)
                    continue
                donnees.menus.update(menus)
            donnees.menus = dict(sorted(donnees.menus.items()))
            donnees.mis_a_jour = maintenant
            return donnees
        finally:
            session.detach()  # libère la session sans fermer la connexion partagée de HA


class JMGCoordinator(DataUpdateCoordinator[DonneesJMG]):
    config_entry: ConfigEntry

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        heures = entry.options.get(CONF_INTERVALLE, DEFAULT_INTERVALLE)
        super().__init__(
            hass,
            _LOGGER,
            config_entry=entry,
            name=DOMAIN,
            update_interval=timedelta(hours=heures),
        )
        self.client = ClientJMG(hass, entry.data[CONF_USERNAME], entry.data[CONF_PASSWORD])

    async def _async_update_data(self) -> DonneesJMG:
        try:
            return await self.client.async_lire()
        except AuthError as err:
            raise ConfigEntryAuthFailed("Identifiant ou mot de passe JMG refusé") from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise UpdateFailed(f"Site JMG Traiteur injoignable : {err}") from err

    @staticmethod
    def aujourdhui() -> date:
        return dt_util.now().date()

    def jour(self, decalage: int = 0) -> tuple[date, Jour | None]:
        d = self.aujourdhui() + timedelta(days=decalage)
        return d, (self.data.menus.get(d) if self.data else None)

    def prochain_repas(self) -> tuple[date, Jour] | None:
        today = self.aujourdhui()
        for d, j in (self.data.menus.items() if self.data else []):
            if d >= today and j.commande:
                return d, j
        return None
