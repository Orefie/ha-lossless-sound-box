# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Réglages du Denon : volume maximum, veille."""

from __future__ import annotations

from homeassistant.components.number import (
    NumberDeviceClass,
    NumberEntity,
    NumberEntityDescription,
    NumberMode,
)
from homeassistant.const import EntityCategory, UnitOfTime
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import LsbConfigEntry
from .entity import LsbEntity

PARALLEL_UPDATES = 1
# mêmes limites que lsb-api
NUMBERS = (
    NumberEntityDescription(
        key="vol_max",
        translation_key="vol_max",
        entity_category=EntityCategory.CONFIG,
        native_min_value=-40,
        native_max_value=-10,
        native_step=1,
        native_unit_of_measurement="dB",
        mode=NumberMode.SLIDER,
    ),
    NumberEntityDescription(
        key="standby_min",
        translation_key="standby_min",
        entity_category=EntityCategory.CONFIG,
        device_class=NumberDeviceClass.DURATION,
        native_min_value=0,
        native_max_value=240,
        native_step=1,
        native_unit_of_measurement=UnitOfTime.MINUTES,
        mode=NumberMode.BOX,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LsbConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(Number(entry.runtime_data, d, "audio") for d in NUMBERS)


class Number(LsbEntity, NumberEntity):
    @property
    def native_value(self) -> float | None:
        return self.state_part.get(self.entity_description.key)

    async def async_set_native_value(self, value: float) -> None:
        await self.coordinator.async_send("audio", {self.entity_description.key: int(value)})
