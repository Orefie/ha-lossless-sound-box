# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Denon allumé ou en veille."""

from __future__ import annotations

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
    BinarySensorEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import LsbConfigEntry
from .entity import LsbEntity

PARALLEL_UPDATES = 0
AMP = BinarySensorEntityDescription(
    key="amp_on", translation_key="amp_on", device_class=BinarySensorDeviceClass.POWER
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LsbConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([Amp(entry.runtime_data, AMP, "audio")])


class Amp(LsbEntity, BinarySensorEntity):
    @property
    def is_on(self) -> bool | None:
        return self.state_part.get("amp_on")
