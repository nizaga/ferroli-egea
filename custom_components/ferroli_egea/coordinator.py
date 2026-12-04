"""DataUpdateCoordinator for Ferroli Egea."""
from __future__ import annotations

import logging

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, ConfigEntryNotReady
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .api import FerroliEgeaApi, FerroliEgeaApiError, FerroliEgeaAuthError
from .const import DEFAULT_SCAN_INTERVAL, DOMAIN

_LOGGER = logging.getLogger(__name__)


class FerroliEgeaCoordinator(DataUpdateCoordinator[dict]):
    """Polls the live values of a single Egea device."""

    def __init__(
        self,
        hass: HomeAssistant,
        entry: ConfigEntry,
        api: FerroliEgeaApi,
        device_id: str,
    ) -> None:
        super().__init__(
            hass,
            _LOGGER,
            name=f"{DOMAIN}_{device_id}",
            update_interval=DEFAULT_SCAN_INTERVAL,
            config_entry=entry,
        )
        self.api = api
        self.device_id = device_id
        # Full ordered list of modes: {name, key, id, has_setpoint}.
        self.modes: list[dict] = []
        # name (lowercase) / operationModeKey -> operationModeId.
        self.operation_modes: dict[str, str] = {}

    async def async_load_operation_modes(self) -> None:
        """Fetch the available operation modes once and cache their GUIDs.

        Called during setup: without the modes there is no way to control the
        device, so a failed request aborts the setup (retry or reauth). A
        successful but empty or unexpected response is not treated as a failure.
        """
        try:
            modes = await self.api.async_get_operation_modes()
        except FerroliEgeaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FerroliEgeaApiError as err:
            raise ConfigEntryNotReady(f"Could not load operation modes: {err}") from err
        for mode in modes:
            mode_id = mode.get("id")
            name = mode.get("name")
            if not mode_id or not name:
                continue
            key = mode.get("operationModeKey") or ""
            self.modes.append(
                {
                    "name": name,
                    "key": key,
                    "id": mode_id,
                    "has_setpoint": bool(mode.get("hasSetPoint")),
                }
            )
            self.operation_modes[name.lower()] = mode_id
            if key:
                self.operation_modes[key.lower()] = mode_id

    def mode_id_for(self, key_or_name: str) -> str | None:
        """Return the operationModeId for a mode key or name (case-insensitive)."""
        return self.operation_modes.get(key_or_name.lower())

    async def _async_update_data(self) -> dict:
        try:
            values = await self.api.async_get_values(self.device_id)
        except FerroliEgeaAuthError as err:
            raise ConfigEntryAuthFailed(str(err)) from err
        except FerroliEgeaApiError as err:
            raise UpdateFailed(str(err)) from err
        if not values:
            raise UpdateFailed("Empty response from device")
        return values
