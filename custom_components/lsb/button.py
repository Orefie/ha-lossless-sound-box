# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Endormir, réveiller, redémarrer, éteindre."""

from __future__ import annotations

from homeassistant.components.button import (
    ButtonDeviceClass,
    ButtonEntity,
    ButtonEntityDescription,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import LsbConfigEntry
from .entity import LsbEntity

PARALLEL_UPDATES = 1
ACTIONS = (
    ButtonEntityDescription(key="sleep", translation_key="sleep"),
    ButtonEntityDescription(key="reboot", device_class=ButtonDeviceClass.RESTART),
    ButtonEntityDescription(key="poweroff", translation_key="poweroff"),
)
WAKE = ButtonEntityDescription(key="wake", translation_key="wake")


async def async_setup_entry(
    hass: HomeAssistant, entry: LsbConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    box = entry.runtime_data
    async_add_entities([*(Action(box, d, "system") for d in ACTIONS), Wake(box, WAKE, "system")])


class Action(LsbEntity, ButtonEntity):
    async def async_press(self) -> None:
        await self.coordinator.async_send("system", {"action": self.entity_description.key})


class Wake(LsbEntity, ButtonEntity):
    @property
    def available(self) -> bool:
        """Utile quand la box ne répond pas : ne dépend que des adresses connues."""
        return bool(self.coordinator.macs)

    async def async_press(self) -> None:
        await self.coordinator.async_wake()
