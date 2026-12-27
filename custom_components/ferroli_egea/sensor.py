"""Sensor platform for Ferroli Egea."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.util import dt as dt_util

from . import FerroliEgeaConfigEntry
from .entity import FerroliEgeaEntity


@dataclass(frozen=True, kw_only=True)
class FerroliEgeaSensorDescription(SensorEntityDescription):
    """Describes a Ferroli Egea sensor."""

    value_fn: Callable[[dict], object]


def _mode_name(data: dict, key: str) -> str | None:
    mode = data.get(key) or {}
    return mode.get("name")


def _timestamp(data: dict, key: str):
    # A TIMESTAMP sensor needs a timezone-aware datetime: the cloud sends text,
    # and Home Assistant rejects the state when it is passed through as is.
    value = data.get(key)
    if not isinstance(value, str):
        return None
    parsed = dt_util.parse_datetime(value)
    if parsed is None:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=dt_util.UTC)


# The cloud reports a probe the model does not fit as int16 minimum (seen on a 260 HT).
NO_PROBE = -32768


def _probe(data: dict, field: str) -> float | None:
    # During a cloud outage h2OTemperature is null but the probes read 0 °C;
    # report unknown, like water_temperature, so drops are not invented.
    if data.get("h2OTemperature") is None:
        return None
    value = data.get(field)
    return None if value == NO_PROBE else value


SENSORS: tuple[FerroliEgeaSensorDescription, ...] = (
    FerroliEgeaSensorDescription(
        key="water_temperature",
        translation_key="water_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda d: d.get("h2OTemperature"),
    ),
    FerroliEgeaSensorDescription(
        key="external_temperature",
        translation_key="external_temperature",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        state_class=SensorStateClass.MEASUREMENT,
        suggested_display_precision=0,
        value_fn=lambda d: d.get("externalTemperature"),
    ),
    FerroliEgeaSensorDescription(
        key="user_setpoint",
        translation_key="user_setpoint",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=0,
        value_fn=lambda d: d.get("userSetPointTemperature"),
    ),
    FerroliEgeaSensorDescription(
        key="real_setpoint",
        translation_key="real_setpoint",
        device_class=SensorDeviceClass.TEMPERATURE,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        suggested_display_precision=0,
        value_fn=lambda d: d.get("realSetPointTemperature"),
    ),
    FerroliEgeaSensorDescription(
        key="user_mode",
        translation_key="user_mode",
        value_fn=lambda d: _mode_name(d, "userOperationMode"),
    ),
    FerroliEgeaSensorDescription(
        key="current_mode",
        translation_key="current_mode",
        value_fn=lambda d: _mode_name(d, "currentOperationMode"),
    ),
    FerroliEgeaSensorDescription(
        key="waterfall_level",
        translation_key="waterfall_level",
        entity_registry_enabled_default=False,
        value_fn=lambda d: (d.get("waterfallUseLevel") or {}).get("description"),
    ),
    FerroliEgeaSensorDescription(
        key="last_communication",
        translation_key="last_communication",
        device_class=SensorDeviceClass.TIMESTAMP,
        entity_registry_enabled_default=False,
        value_fn=lambda d: _timestamp(d, "lastCommunicationDate"),
    ),
    *(
        FerroliEgeaSensorDescription(
            key=key,
            translation_key=key,
            device_class=SensorDeviceClass.TEMPERATURE,
            native_unit_of_measurement=UnitOfTemperature.CELSIUS,
            state_class=SensorStateClass.MEASUREMENT,
            suggested_display_precision=0,  # the cloud reports whole degrees
            entity_registry_enabled_default=enabled,
            value_fn=lambda d, field=field: _probe(d, field),
        )
        # The last three read NO_PROBE on a 260 HT, so they start disabled.
        for key, field, enabled in (
            ("tank_bottom_temperature", "tankBottomProbeTemperature", True),
            ("tank_upper_temperature", "tankUpperProbeTemperature", True),
            ("defrost_temperature", "defrostProbeTemperature", True),
            ("evaporator_inlet_temperature", "evaporatorInletProbeTemperature", False),
            ("evaporator_outlet_temperature", "evaporatorOutletProbeTemperature", False),
            ("compressor_delivery_temperature", "compressorDeliveryTemperature", False),
        )
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FerroliEgeaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the sensor platform."""
    coordinator = entry.runtime_data
    async_add_entities(
        FerroliEgeaSensor(coordinator, description) for description in SENSORS
    )


class FerroliEgeaSensor(FerroliEgeaEntity, SensorEntity):
    """A single Egea sensor."""

    entity_description: FerroliEgeaSensorDescription

    def __init__(self, coordinator, description: FerroliEgeaSensorDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.device_id}_{description.key}"

    @property
    def native_value(self):
        return self.entity_description.value_fn(self.data)
