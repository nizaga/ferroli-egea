"""Water heater platform for Ferroli Egea (temperature + operation modes)."""
from __future__ import annotations

from typing import Any

from homeassistant.components.water_heater import (
    STATE_ECO,
    STATE_ELECTRIC,
    STATE_HEAT_PUMP,
    STATE_HIGH_DEMAND,
    WaterHeaterEntity,
    WaterHeaterEntityFeature,
)
from homeassistant.const import ATTR_TEMPERATURE, PRECISION_WHOLE, UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FerroliEgeaConfigEntry
from .api import FerroliEgeaApiError
from .entity import FerroliEgeaEntity

# Ferroli operationModeKey -> Home Assistant water_heater operation state.
API_KEY_TO_HA = {
    "eco": STATE_ECO,
    "auto": STATE_HEAT_PUMP,
    "booster": STATE_HIGH_DEMAND,
    "electric": STATE_ELECTRIC,
    "electric_heating": STATE_ELECTRIC,
}


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FerroliEgeaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the water heater platform."""
    async_add_entities([FerroliEgeaWaterHeater(entry.runtime_data)])


class FerroliEgeaWaterHeater(FerroliEgeaEntity, WaterHeaterEntity):
    """The Egea as a water heater: target temperature and operation modes."""

    _attr_name = None
    _attr_temperature_unit = UnitOfTemperature.CELSIUS
    _attr_precision = PRECISION_WHOLE
    _attr_target_temperature_step = 1
    _attr_supported_features = (
        WaterHeaterEntityFeature.TARGET_TEMPERATURE
        | WaterHeaterEntityFeature.OPERATION_MODE
    )

    def __init__(self, coordinator) -> None:
        super().__init__(coordinator)
        self._attr_unique_id = coordinator.device_id
        # ha_state -> operationModeId, from the modes advertised by the account.
        self._ha_mode_to_id: dict[str, str] = {}
        for key, mode_id in coordinator.operation_modes.items():
            ha = API_KEY_TO_HA.get(key)
            if ha and ha not in self._ha_mode_to_id:
                self._ha_mode_to_id[ha] = mode_id
        self._attr_operation_list = list(self._ha_mode_to_id) or [STATE_ECO]

    @property
    def current_temperature(self) -> float | None:
        return self.data.get("h2OTemperature")

    @property
    def target_temperature(self) -> float | None:
        return self.data.get("userSetPointTemperature")

    @property
    def min_temp(self) -> float:
        return (self.data.get("userOperationMode") or {}).get("setPointMinValue", 38)

    @property
    def max_temp(self) -> float:
        return (self.data.get("userOperationMode") or {}).get("setPointMaxValue", 75)

    @property
    def current_operation(self) -> str | None:
        mode = self.data.get("userOperationMode") or {}
        key = (mode.get("operationModeKey") or "").lower()
        return API_KEY_TO_HA.get(key)

    async def async_set_temperature(self, **kwargs: Any) -> None:
        """Set a new target temperature, preserving the current mode."""
        temperature = kwargs.get(ATTR_TEMPERATURE)
        if temperature is None:
            return
        mode = self.data.get("userOperationMode") or {}
        mode_id = mode.get("id")
        if not mode_id:
            raise HomeAssistantError("Current operation mode is unknown")
        await self._push(int(temperature), mode_id)

    async def async_set_operation_mode(self, operation_mode: str) -> None:
        """Change the operation mode, keeping the current setpoint."""
        mode_id = self._ha_mode_to_id.get(operation_mode)
        if not mode_id:
            raise HomeAssistantError(f"Unsupported operation mode: {operation_mode}")
        temperature = self.data.get("userSetPointTemperature") or self.min_temp
        await self._push(int(temperature), mode_id)

    async def _push(self, temperature: int, mode_id: str) -> None:
        try:
            await self.coordinator.api.async_set_configuration(
                self.coordinator.device_id,
                set_point_temperature=temperature,
                operation_mode_id=mode_id,
                silent=bool(self.data.get("userSilentModeEnabled")),
            )
        except FerroliEgeaApiError as err:
            raise HomeAssistantError(f"Failed to update the Egea: {err}") from err
        await self.coordinator.async_request_refresh()
