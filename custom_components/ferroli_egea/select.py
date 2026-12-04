"""Select platform: full operation-mode control (incl. Off / Standby / Fan)."""
from __future__ import annotations

from homeassistant.components.select import SelectEntity
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FerroliEgeaConfigEntry
from .api import FerroliEgeaApiError, FerroliEgeaAuthError
from .entity import FerroliEgeaEntity


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FerroliEgeaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the operation-mode select."""
    coordinator = entry.runtime_data
    if coordinator.modes:
        async_add_entities([FerroliEgeaModeSelect(coordinator)])


class FerroliEgeaModeSelect(FerroliEgeaEntity, SelectEntity):
    """Selector exposing every operation mode the device advertises."""

    _attr_translation_key = "operation_mode"
    _attr_icon = "mdi:water-boiler"

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = f"{coordinator.device_id}_operation_mode"
        # Options are the raw mode names (Off, Standby, Eco, Auto, ...).
        self._attr_options = [m["name"] for m in coordinator.modes]

    @property
    def current_option(self) -> str | None:
        return (self.data.get("userOperationMode") or {}).get("name")

    async def async_select_option(self, option: str) -> None:
        mode_id = self.coordinator.mode_id_for(option)
        if not mode_id:
            raise HomeAssistantError(f"Unknown operation mode: {option}")
        # SetManualConfiguration always carries a setpoint; the device ignores it
        # for modes without a setpoint (Off / Standby / Fan).
        setpoint = self.data.get("userSetPointTemperature") or 50
        try:
            await self.coordinator.api.async_set_configuration(
                self.coordinator.device_id,
                set_point_temperature=int(setpoint),
                operation_mode_id=mode_id,
                silent=bool(self.data.get("userSilentModeEnabled")),
            )
        except (FerroliEgeaApiError, FerroliEgeaAuthError) as err:
            raise HomeAssistantError(f"Failed to set mode: {err}") from err
        await self.coordinator.async_request_refresh()
