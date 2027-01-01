# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Base des entités : une seule box, un seul appareil."""

from __future__ import annotations

from typing import Any

from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN, OUTPUTS
from .coordinator import LsbCoordinator


def bt_playing(bt: dict[str, Any]) -> bool:
    return any(d["playing"] for d in bt.get("devices", []))


def output_name(mac: str | None) -> str | None:
    """Sortie d'un lecteur, d'après la fin de son adresse."""
    return OUTPUTS.get((mac or "").rpartition(":")[2])


def output_players(output: dict[str, Any]) -> dict[str, str]:
    """Sorties présentes : {"hdmi": adresse du lecteur, ...}, telles que la box les donne."""
    return {name: mac for mac in output.get("available", []) if (name := output_name(mac))}


class LsbEntity(CoordinatorEntity[LsbCoordinator]):
    _attr_has_entity_name = True
    route: str  # partie de l'état dont dépend l'entité

    def __init__(
        self, coordinator: LsbCoordinator, description: EntityDescription, route: str
    ) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self.route = route
        self._attr_unique_id = f"{entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name="LSB",
            manufacturer="LOSSLESS SOUND BOX",
        )

    @property
    def state_part(self) -> dict[str, Any]:
        return (self.coordinator.data or {}).get(self.route) or {}

    @property
    def available(self) -> bool:
        return super().available and bool(self.state_part)

    async def async_use_output(self, name: str) -> None:
        """Fait passer la musique sur cette sortie."""
        if not (mac := output_players(self.state_part).get(name)):
            raise HomeAssistantError("USB : rien de branché" if name == "usb" else "Sortie absente")
        await self.coordinator.async_send("output", {"player": mac})
