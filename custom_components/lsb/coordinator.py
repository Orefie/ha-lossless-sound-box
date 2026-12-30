# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""État de la box, relu régulièrement."""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable
from datetime import timedelta
import logging
import socket
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed, HomeAssistantError
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed

from .box import Box, BoxDenied, BoxError, BoxRefused
from .const import CONF_MACS, DOMAIN

_LOGGER = logging.getLogger(__name__)
ROUTES = ("system", "output", "audio", "bt")
PERIOD = timedelta(seconds=10)
PERIOD_BUSY = timedelta(seconds=2)  # bascule ou appairage en cours

type LsbConfigEntry = ConfigEntry[LsbCoordinator]


def send_magic(macs: list[str]) -> None:
    """Paquet magique sur le réseau local, pour chaque carte de la box."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        s.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        for mac in macs:
            packet = b"\xff" * 6 + bytes.fromhex(mac.replace(":", "")) * 16
            s.sendto(packet, ("255.255.255.255", 9))


class LsbCoordinator(DataUpdateCoordinator[dict[str, dict[str, Any]]]):
    """{"system": ..., "output": ..., "audio": ..., "bt": ...}, routes de lsb-api."""

    config_entry: LsbConfigEntry

    def __init__(self, hass: HomeAssistant, entry: LsbConfigEntry, box: Box) -> None:
        super().__init__(
            hass, _LOGGER, config_entry=entry, name=DOMAIN, update_interval=PERIOD
        )
        self.box = box

    async def _async_update_data(self) -> dict[str, dict[str, Any]]:
        answers = await asyncio.gather(
            *(self.box.async_get(r) for r in ROUTES), return_exceptions=True
        )
        data: dict[str, dict[str, Any]] = {}
        for route, answer in zip(ROUTES, answers, strict=True):
            if isinstance(answer, BoxDenied):
                raise ConfigEntryAuthFailed("association retirée par la box")
            if isinstance(answer, BoxRefused):  # un service arrêté, pas toute la box
                data[route] = {}
            elif isinstance(answer, BoxError):
                raise UpdateFailed("box injoignable")
            elif isinstance(answer, BaseException):
                raise answer
            else:
                data[route] = answer
        busy = data["bt"].get("switch") or data["bt"].get("pairing")
        self.update_interval = PERIOD_BUSY if busy else PERIOD
        # gardées : le bouton « Réveiller » sert justement quand la box ne répond pas
        macs = data["system"].get("wake_macs")
        if macs and macs != self.config_entry.data.get(CONF_MACS):
            self.hass.config_entries.async_update_entry(
                self.config_entry, data={**self.config_entry.data, CONF_MACS: macs}
            )
        return data

    @property
    def macs(self) -> list[str]:
        return self.config_entry.data.get(CONF_MACS, [])

    async def async_wake(self) -> None:
        try:
            await self.hass.async_add_executor_job(send_magic, self.macs)
        except OSError as e:
            raise HomeAssistantError("Réveil non envoyé") from e

    async def async_send(self, route: str, body: dict[str, Any]) -> None:
        """Envoie un ordre, puis relit l'état."""
        await self._async_order(self.box.async_post(route, body))

    async def async_stop(self, player: str) -> None:
        """Arrête la musique de LMS sur cette sortie."""
        await self._async_order(self.box.async_lms(player, "stop"))

    async def _async_order(self, order: Awaitable[Any]) -> None:
        try:
            await order
        except BoxDenied as e:
            self.config_entry.async_start_reauth(self.hass)
            raise HomeAssistantError("Association retirée par la box") from e
        except BoxRefused as e:
            raise HomeAssistantError(f"Refusé par la box : {e}") from e
        except BoxError as e:
            raise HomeAssistantError("Box injoignable") from e
        await self.async_refresh()
