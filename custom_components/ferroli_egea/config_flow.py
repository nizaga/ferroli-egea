"""Config flow for Ferroli Egea."""
from __future__ import annotations

from collections.abc import Mapping
import logging
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import ConfigFlow, ConfigFlowResult
from homeassistant.const import CONF_PASSWORD, CONF_USERNAME
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from .api import FerroliEgeaApi, FerroliEgeaApiError, FerroliEgeaAuthError
from .const import CONF_DEVICE_ID, CONF_DEVICE_NAME, DOMAIN

_LOGGER = logging.getLogger(__name__)

STEP_USER_SCHEMA = vol.Schema(
    {vol.Required(CONF_USERNAME): str, vol.Required(CONF_PASSWORD): str}
)


class FerroliEgeaConfigFlow(ConfigFlow, domain=DOMAIN):
    """Handle a config flow for Ferroli Egea."""

    VERSION = 1

    def __init__(self) -> None:
        self._username: str | None = None
        self._password: str | None = None
        self._devices: list[dict] = []

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Handle the credentials step."""
        errors: dict[str, str] = {}
        if user_input is not None:
            api = FerroliEgeaApi(
                async_get_clientsession(self.hass),
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
            )
            try:
                await api.login()
                self._devices = await api.async_get_devices()
            except FerroliEgeaAuthError:
                errors["base"] = "invalid_auth"
            except FerroliEgeaApiError:
                errors["base"] = "cannot_connect"
            else:
                if not self._devices:
                    errors["base"] = "no_devices"
                else:
                    self._username = user_input[CONF_USERNAME]
                    self._password = user_input[CONF_PASSWORD]
                    if len(self._devices) == 1:
                        return await self._create_entry(self._devices[0])
                    return await self.async_step_device()

        return self.async_show_form(
            step_id="user", data_schema=STEP_USER_SCHEMA, errors=errors
        )

    async def async_step_device(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Let the user pick a device when the account has several."""
        if user_input is not None:
            device = next(
                d
                for d in self._devices
                if d.get("deviceId") == user_input[CONF_DEVICE_ID]
            )
            return await self._create_entry(device)

        options = {
            d["deviceId"]: d.get("modelDescription") or d.get("deviceName") or d["deviceId"]
            for d in self._devices
        }
        return self.async_show_form(
            step_id="device",
            data_schema=vol.Schema({vol.Required(CONF_DEVICE_ID): vol.In(options)}),
        )

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Handle credentials rejected by the cloud."""
        return await self.async_step_reauth_confirm()

    async def async_step_reauth_confirm(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Ask for new credentials and update the existing entry."""
        entry = self._get_reauth_entry()
        errors: dict[str, str] = {}
        if user_input is not None:
            api = FerroliEgeaApi(
                async_get_clientsession(self.hass),
                user_input[CONF_USERNAME],
                user_input[CONF_PASSWORD],
            )
            try:
                await api.login()
                devices = await api.async_get_devices()
            except FerroliEgeaAuthError:
                errors["base"] = "invalid_auth"
            except FerroliEgeaApiError:
                errors["base"] = "cannot_connect"
            else:
                if not devices:
                    errors["base"] = "no_devices"
                # The unique ID is the device ID: the account must still own it.
                elif entry.unique_id not in [d.get("deviceId") for d in devices]:
                    return self.async_abort(reason="wrong_account")
                else:
                    return self.async_update_reload_and_abort(
                        entry,
                        data_updates={
                            CONF_USERNAME: user_input[CONF_USERNAME],
                            CONF_PASSWORD: user_input[CONF_PASSWORD],
                        },
                    )

        return self.async_show_form(
            step_id="reauth_confirm",
            data_schema=self.add_suggested_values_to_schema(
                STEP_USER_SCHEMA,
                {CONF_USERNAME: (user_input or entry.data)[CONF_USERNAME]},
            ),
            errors=errors,
        )

    async def _create_entry(self, device: dict) -> ConfigFlowResult:
        device_id = device["deviceId"]
        await self.async_set_unique_id(device_id)
        self._abort_if_unique_id_configured()
        name = device.get("modelDescription") or device.get("deviceName") or "Egea"
        return self.async_create_entry(
            title=f"Ferroli Egea {name}",
            data={
                CONF_USERNAME: self._username,
                CONF_PASSWORD: self._password,
                CONF_DEVICE_ID: device_id,
                CONF_DEVICE_NAME: name,
            },
        )
