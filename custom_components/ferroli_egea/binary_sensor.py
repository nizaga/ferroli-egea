"""Binary sensor platform for Ferroli Egea."""
from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback

from . import FerroliEgeaConfigEntry
from .entity import FerroliEgeaEntity


@dataclass(frozen=True, kw_only=True)
class FerroliEgeaBinaryDescription(BinarySensorEntityDescription):
    """Describes a Ferroli Egea binary sensor."""

    value_fn: Callable[[dict], bool]


BINARY_SENSORS: tuple[FerroliEgeaBinaryDescription, ...] = (
    FerroliEgeaBinaryDescription(
        key="alarm",
        translation_key="alarm",
        device_class=BinarySensorDeviceClass.PROBLEM,
        value_fn=lambda d: d.get("alarm") is not None,
    ),
    FerroliEgeaBinaryDescription(
        key="antilegionella",
        translation_key="antilegionella",
        device_class=BinarySensorDeviceClass.RUNNING,
        value_fn=lambda d: bool(d.get("isAntilegionellaRunning")),
    ),
    FerroliEgeaBinaryDescription(
        key="silent_mode",
        translation_key="silent_mode",
        entity_registry_enabled_default=False,
        value_fn=lambda d: bool(d.get("currentSilentModeEnabled")),
    ),
    FerroliEgeaBinaryDescription(
        key="scheduling",
        translation_key="scheduling",
        entity_registry_enabled_default=False,
        value_fn=lambda d: bool(d.get("isSchedulingEnabled")),
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: FerroliEgeaConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    """Set up the binary sensor platform."""
    coordinator = entry.runtime_data
    async_add_entities(
        FerroliEgeaBinarySensor(coordinator, description)
        for description in BINARY_SENSORS
    )


class FerroliEgeaBinarySensor(FerroliEgeaEntity, BinarySensorEntity):
    """A single Egea binary sensor."""

    entity_description: FerroliEgeaBinaryDescription

    def __init__(self, coordinator, description: FerroliEgeaBinaryDescription) -> None:
        super().__init__(coordinator)
        self.entity_description = description
        self._attr_unique_id = f"{coordinator.device_id}_{description.key}"

    @property
    def is_on(self) -> bool:
        return self.entity_description.value_fn(self.data)
