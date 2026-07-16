"""Base entity for Ferroli Egea."""
from __future__ import annotations

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, MANUFACTURER
from .coordinator import FerroliEgeaCoordinator


class FerroliEgeaEntity(CoordinatorEntity[FerroliEgeaCoordinator]):
    """Common base: shares the coordinator and the device info."""

    _attr_has_entity_name = True

    def __init__(self, coordinator: FerroliEgeaCoordinator) -> None:
        super().__init__(coordinator)
        data = coordinator.data or {}
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, coordinator.device_id)},
            manufacturer=MANUFACTURER,
            name=f"Ferroli Egea {data.get('modelDescription', '')}".strip(),
            model=data.get("modelDescription"),
            serial_number=data.get("serialNumber"),
            sw_version=data.get("firmwareVersionMotherBoard"),
        )

    @property
    def data(self) -> dict:
        """Shortcut to the latest values."""
        return self.coordinator.data or {}
