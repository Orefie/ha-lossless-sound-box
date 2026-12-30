# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Base des entités : une seule box, un seul appareil."""

from __future__ import annotations

from typing import Any

from homeassistant.helpers.device_registry import DeviceInfo
from homeassistant.helpers.entity import EntityDescription
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from .const import DOMAIN
from .coordinator import LsbCoordinator


def bt_playing(bt: dict[str, Any]) -> bool:
    return any(d["playing"] for d in bt.get("devices", []))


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
