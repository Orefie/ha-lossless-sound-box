# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Sortie audio, et source LMS ou Bluetooth."""

from __future__ import annotations

from homeassistant.components.select import SelectEntity, SelectEntityDescription
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import OUTPUTS
from .coordinator import LsbConfigEntry, LsbCoordinator
from .entity import LsbEntity, bt_playing, output_name, output_players

PARALLEL_UPDATES = 1
SOURCES = ["lms", "bt"]


async def async_setup_entry(
    hass: HomeAssistant, entry: LsbConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities([OutputSelect(entry.runtime_data), SourceSelect(entry.runtime_data)])


class OutputSelect(LsbEntity, SelectEntity):
    def __init__(self, coordinator: LsbCoordinator) -> None:
        super().__init__(
            coordinator, SelectEntityDescription(key="output", translation_key="output"), "output"
        )

    @property
    def options(self) -> list[str]:
        """Sorties présentes, plus celle en service (DAC USB tout juste débranché)."""
        there = {*output_players(self.state_part), self.current_option}
        return [name for name in OUTPUTS.values() if name in there]

    @property
    def current_option(self) -> str | None:
        return output_name(self.state_part.get("player"))

    async def async_select_option(self, option: str) -> None:
        await self.async_use_output(option)


class SourceSelect(LsbEntity, SelectEntity):
    _attr_options = SOURCES

    def __init__(self, coordinator: LsbCoordinator) -> None:
        super().__init__(
            coordinator, SelectEntityDescription(key="source", translation_key="source"), "bt"
        )

    @property
    def current_option(self) -> str:
        """Bascule en cours : la source demandée. Sinon, celle qui joue vraiment."""
        if going := self.state_part.get("switch"):
            return going
        return "bt" if bt_playing(self.state_part) else "lms"

    async def async_select_option(self, option: str) -> None:
        await self.coordinator.async_send("bt", {"action": f"use_{option}"})
