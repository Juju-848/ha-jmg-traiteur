"""Assistant de configuration JMG Traiteur : identifiants saisis à l'installation."""

from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import aiohttp
import voluptuous as vol

from homeassistant.config_entries import ConfigEntry, ConfigFlow, ConfigFlowResult, OptionsFlow
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.selector import (
    NumberSelector,
    NumberSelectorConfig,
    NumberSelectorMode,
    TextSelector,
    TextSelectorConfig,
    TextSelectorType,
)

from .const import CONF_INTERVALLE, DEFAULT_INTERVALLE, DOMAIN, NOM
from .coordinator import AuthError, ClientJMG

_LOGGER = logging.getLogger(__name__)

CHAMP_MDP = TextSelector(TextSelectorConfig(type=TextSelectorType.PASSWORD, autocomplete="current-password"))


async def _tester(hass: HomeAssistant, identifiant: str, mot_de_passe: str) -> str | None:
    try:
        await ClientJMG(hass, identifiant, mot_de_passe).async_tester()
    except AuthError:
        return "invalid_auth"
    except (aiohttp.ClientError, TimeoutError):
        return "cannot_connect"
    except Exception:  # noqa: BLE001
        _LOGGER.exception("Erreur inattendue pendant la connexion à JMG Traiteur")
        return "unknown"
    return None


class JMGConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    async def async_step_user(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            identifiant = user_input[CONF_USERNAME].strip()
            await self.async_set_unique_id(identifiant.lower())
            self._abort_if_unique_id_configured()
            if (erreur := await _tester(self.hass, identifiant, user_input[CONF_PASSWORD])) is None:
                return self.async_create_entry(
                    title=f"{NOM} ({identifiant})",
                    data={CONF_USERNAME: identifiant, CONF_PASSWORD: user_input[CONF_PASSWORD]},
                )
            errors["base"] = erreur

        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {
                    vol.Required(
                        CONF_USERNAME, default=(user_input or {}).get(CONF_USERNAME, "")
                    ): TextSelector(TextSelectorConfig(autocomplete="username")),
                    vol.Required(CONF_PASSWORD): CHAMP_MDP,
                }
            ),
            errors=errors,
        )

    async def async_step_reauth(self, entry_data: Mapping[str, Any]) -> ConfigFlowResult:
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        """Mot de passe changé sur le site : on demande le nouveau."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            identifiant = entry.data[CONF_USERNAME]
            if (erreur := await _tester(self.hass, identifiant, user_input[CONF_PASSWORD])) is None:
                return self.async_update_reload_and_abort(
                    entry, data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]}
                )
            errors["base"] = erreur
        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=vol.Schema({vol.Required(CONF_PASSWORD): CHAMP_MDP}),
            description_placeholders={"identifiant": entry.data[CONF_USERNAME]},
            errors=errors,
        )

    @staticmethod
    @callback
    def async_get_options_flow(config_entry: ConfigEntry) -> OptionsFlow:
        return JMGOptionsFlow()


class JMGOptionsFlow(OptionsFlow):
    async def async_step_init(self, user_input: dict[str, Any] | None = None) -> ConfigFlowResult:
        if user_input is not None:
            return self.async_create_entry(data={CONF_INTERVALLE: int(user_input[CONF_INTERVALLE])})
        actuel = self.config_entry.options.get(CONF_INTERVALLE, DEFAULT_INTERVALLE)
        return self.async_show_form(
            step_id="init",
            data_schema=vol.Schema(
                {
                    vol.Required(CONF_INTERVALLE, default=actuel): NumberSelector(
                        NumberSelectorConfig(min=1, max=24, step=1, unit_of_measurement="h",
                                             mode=NumberSelectorMode.BOX)
                    )
                }
            ),
        )
