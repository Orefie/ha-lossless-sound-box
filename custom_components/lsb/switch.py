# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Réglages marche/arrêt, et commandes vocales.

Alexa, par Matter, ne connaît ni les listes ni les nombres : la box, chaque
sortie et le Bluetooth ont donc aussi leur interrupteur."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.switch import SwitchEntity, SwitchEntityDescription
from homeassistant.const import EntityCategory
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.entity_platform import AddEntitiesCallback
from homeassistant.helpers.event import async_call_later

from .const import OUTPUTS
from .coordinator import LsbConfigEntry, LsbCoordinator
from .entity import LsbEntity, bt_playing, output_name, output_players

PARALLEL_UPDATES = 1
CHECK_SECS = 5  # la box répond environ 3 s après un réveil
GOAL_SECS = 30


@dataclass(frozen=True, kw_only=True)
class LsbSwitch(SwitchEntityDescription):
    route: str
    value: Callable[[dict[str, Any]], bool]
    body: Callable[[bool], dict[str, Any]]


SWITCHES = (
    LsbSwitch(
        key="amp_wake",
        translation_key="amp_wake",
        entity_category=EntityCategory.CONFIG,
        route="audio",
        value=lambda d: d["wake"],
        body=lambda on: {"wake": on},
    ),
    LsbSwitch(
        key="pairing",
        translation_key="pairing",
        route="bt",
        value=lambda d: d["pairing"] > 0,
        body=lambda on: {"action": "pair" if on else "pair_stop"},
    ),
    LsbSwitch(
        key="bluetooth",
        translation_key="bluetooth",
        route="bt",
        value=lambda d: d["switch"] == "bt" if d["switch"] else bt_playing(d),
        body=lambda on: {"action": "use_bt" if on else "use_lms"},
    ),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LsbConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    box = entry.runtime_data
    async_add_entities(
        [
            Power(box),
            *(Output(box, name) for name in OUTPUTS.values()),
            *(Switch(box, d, d.route) for d in SWITCHES),
        ]
    )


class Switch(LsbEntity, SwitchEntity):
    entity_description: LsbSwitch

    @property
    def is_on(self) -> bool | None:
        return self.entity_description.value(self.state_part) if self.state_part else None

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_send(self.route, self.entity_description.body(True))

    async def async_turn_off(self, **kwargs: Any) -> None:
        await self.coordinator.async_send(self.route, self.entity_description.body(False))


class Output(LsbEntity, SwitchEntity):
    """Allumé : la musique passe sur cette sortie. Éteint : elle s'y arrête."""

    def __init__(self, coordinator: LsbCoordinator, name: str) -> None:
        super().__init__(
            coordinator,
            SwitchEntityDescription(key=f"output_{name}", translation_key=f"output_{name}"),
            "output",
        )
        self.output = name

    @property
    def available(self) -> bool:
        """USB sans rien de branché : éteint, pas en panne (les autres sorties répondent)."""
        there = output_players(self.state_part)
        return super().available and (self.output in there or (self.output == "usb" and bool(there)))

    @property
    def is_on(self) -> bool:
        """La box garde l'USB en mémoire après un débranchement : présent, aussi."""
        return (
            output_name(self.state_part.get("player")) == self.output
            and self.output in output_players(self.state_part)
        )

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.async_use_output(self.output)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.is_on:
            await self.coordinator.async_stop(self.state_part["player"])


class Power(LsbEntity, SwitchEntity):
    """La box elle-même : réveillée ou endormie."""

    _attr_name = None  # porte le nom de l'appareil
    _goal: bool | None = None  # demandé, pas encore constaté

    def __init__(self, coordinator: LsbCoordinator) -> None:
        super().__init__(coordinator, SwitchEntityDescription(key="power"), "system")
        self._timers: list[Callable[[], None]] = []

    @property
    def available(self) -> bool:
        """Disponible box endormie, sinon rien ne pourrait la réveiller."""
        return bool(self.coordinator.macs)

    @property
    def is_on(self) -> bool:
        return self.coordinator.last_update_success if self._goal is None else self._goal

    @callback
    def _handle_coordinator_update(self) -> None:
        if self.coordinator.last_update_success == self._goal:
            self._goal = None
        super()._handle_coordinator_update()

    @callback
    def _cancel_timers(self) -> None:
        for cancel in self._timers:
            cancel()
        self._timers = []

    def _expect(self, goal: bool) -> None:
        """Affiche l'état demandé, le temps que la box s'endorme ou se réveille."""

        async def check(_: Any) -> None:
            await self.coordinator.async_request_refresh()

        @callback
        def give_up(_: Any) -> None:
            self._goal = None
            self.async_write_ha_state()

        self._cancel_timers()
        self._goal = goal
        self._timers = [
            async_call_later(self.hass, CHECK_SECS, check),
            async_call_later(self.hass, GOAL_SECS, give_up),
        ]
        self.async_write_ha_state()

    async def async_added_to_hass(self) -> None:
        await super().async_added_to_hass()
        self.async_on_remove(self._cancel_timers)

    async def async_turn_on(self, **kwargs: Any) -> None:
        await self.coordinator.async_wake()
        self._expect(True)

    async def async_turn_off(self, **kwargs: Any) -> None:
        if self.coordinator.last_update_success:
            await self.coordinator.async_send("system", {"action": "sleep"})
            self._expect(False)
