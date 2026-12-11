"""Config flow: add Firenet with an email and password."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Any

import voluptuous as vol
from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_EMAIL, CONF_PASSWORD
from homeassistant.helpers.aiohttp_client import async_create_clientsession

from .api import FirenetAuthError, FirenetClient, FirenetConnectionError, Stove
from .const import DOMAIN

USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_EMAIL): str,
        vol.Required(CONF_PASSWORD): str,
    }
)

REAUTH_SCHEMA = vol.Schema({vol.Required(CONF_PASSWORD): str})


class FirenetConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Firenet."""

    VERSION = 1

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            await self.async_set_unique_id(user_input[CONF_EMAIL].lower())
            self._abort_if_unique_id_configured()
            stove = await self._validate(
                user_input[CONF_EMAIL], user_input[CONF_PASSWORD], errors
            )
            if stove:
                return self.async_create_entry(title=stove.name, data=user_input)

        return self.async_show_form(
            step_id="user", data_schema=USER_SCHEMA, errors=errors
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Firenet rejected the stored password: ask for a new one."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        entry = self._get_reauth_entry()
        if user_input is not None and await self._validate(
            entry.data[CONF_EMAIL], user_input[CONF_PASSWORD], errors
        ):
            return self.async_update_reload_and_abort(
                entry, data_updates={CONF_PASSWORD: user_input[CONF_PASSWORD]}
            )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=REAUTH_SCHEMA,
            errors=errors,
            description_placeholders={"email": entry.data[CONF_EMAIL]},
        )

    async def _validate(
        self, email: str, password: str, errors: dict[str, str]
    ) -> Stove | None:
        """Log in and find the stove v1 uses: the account's first.

        On failure, returns None and puts the reason in `errors`.
        """
        client = FirenetClient(async_create_clientsession(self.hass), email, password)
        try:
            await client.login()
            stoves = await client.list_stoves()
        except FirenetAuthError:
            errors["base"] = "invalid_auth"
            return None
        except FirenetConnectionError:
            errors["base"] = "cannot_connect"
            return None
        if not stoves:
            errors["base"] = "no_stoves"
            return None
        return stoves[0]
