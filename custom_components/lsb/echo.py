# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Morceau en cours d'un Echo qui joue sur la box en Bluetooth.

L'Echo n'annonce ni titre ni pochette par le Bluetooth. L'intégration « Alexa
Devices » de Home Assistant les connaît : ils sont transmis à la box, qui les
montre sur son écran et sa page. Sans elle, rien ne change."""

from __future__ import annotations

import logging
import time
from typing import Any

from homeassistant.components.media_player import DOMAIN as MEDIA_PLAYER
from homeassistant.const import EVENT_STATE_CHANGED
from homeassistant.core import Event, HomeAssistant, callback
from homeassistant.helpers import device_registry as dr, entity_registry as er
from homeassistant.util import dt as dt_util

from .box import BoxError, BoxRefused
from .coordinator import LsbCoordinator

_LOGGER = logging.getLogger(__name__)
ALEXA = "alexa_devices"
REPEAT_SECS = 60  # la box oublie au bout de 3 min sans nouvelles
REFUSED_SECS = 600  # box trop ancienne : inutile d'insister
STATES = ("playing", "paused")
TEXT_MAX = 150  # une demande à la box tient en 4 Ko


class EchoRelay:
    def __init__(self, hass: HomeAssistant, coordinator: LsbCoordinator) -> None:
        self.hass = hass
        self.coordinator = coordinator
        self.entity_id: str | None = None
        self._sent: tuple | None = None  # dernier envoi, None : rien sur la box
        self._next = 0.0  # prochain envoi même sans changement
        self._wait = 0.0
        self._busy = self._again = False

    @callback
    def async_start(self) -> None:
        entry = self.coordinator.config_entry
        entry.async_on_unload(self.coordinator.async_add_listener(self._changed))
        entry.async_on_unload(
            self.hass.bus.async_listen(EVENT_STATE_CHANGED, self._state_changed)
        )
        self._changed()

    @callback
    def _state_changed(self, event: Event) -> None:
        if self.entity_id and event.data["entity_id"] == self.entity_id:
            self._changed()

    @callback
    def _changed(self) -> None:
        """Un envoi à la fois ; un changement pendant l'envoi en demande un autre."""
        self._again = True
        if not self._busy:
            self._busy = True
            self.coordinator.config_entry.async_create_background_task(
                self.hass, self._run(), "lsb_echo"
            )

    async def _run(self) -> None:
        try:
            while self._again:
                self._again = False
                await self._update()
        finally:
            self._busy = False

    async def _update(self) -> None:
        if not self.coordinator.last_update_success or time.monotonic() < self._wait:
            return
        bt = (self.coordinator.data or {}).get("bt") or {}
        device = next((d for d in bt.get("devices", []) if d["connected"]), None)
        if device is None or bt.get("source") != "bt":
            self.entity_id = self._sent = None
            return
        self.entity_id = self._find(device["name"])
        media = self._media()
        if media is None:
            if self._sent is None:
                return
            sent, body = None, {"title": ""}
        else:
            sent, body = media
            if sent == self._sent and time.monotonic() < self._next:
                return
        try:
            await self.coordinator.box.async_post(
                "bt", {"action": "media", "mac": device["mac"], **body}
            )
        except BoxRefused as e:
            _LOGGER.debug("morceau refusé par la box : %s", e)
            self._sent = None
            if "action inconnue" in str(e):
                self._wait = time.monotonic() + REFUSED_SECS
        except BoxError as e:  # endormie, ou association retirée : vu par le coordinateur
            _LOGGER.debug("morceau non transmis : %s", e)
            self._sent = None
        else:
            self._sent = sent
            self._next = time.monotonic() + REPEAT_SECS

    def _find(self, name: str) -> str | None:
        """Lecteur Alexa de cet appareil Bluetooth.

        Un Echo s'y nomme « Echo Show 8-XXX », avec la fin de son numéro de série.
        Renommé ou sans ce suffixe : le seul Echo en lecture, puis le même qu'avant."""
        devices = dr.async_get(self.hass)
        players = {
            e.entity_id: devices.async_get(e.device_id) if e.device_id else None
            for e in er.async_get(self.hass).entities.values()
            if e.domain == MEDIA_PLAYER and e.platform == ALEXA and not e.disabled_by
        }
        tail = name.rpartition("-")[2].strip().upper() if "-" in name else ""
        if len(tail) >= 3:
            found = [
                p for p, d in players.items()
                if d and (d.serial_number or "").upper().endswith(tail)
            ]
            if len(found) == 1:
                return found[0]
        if not name.lower().startswith("echo"):
            return None
        playing = [p for p in players if (s := self.hass.states.get(p)) and s.state == "playing"]
        if len(playing) == 1:
            return playing[0]
        return self.entity_id if self.entity_id in players else None

    def _media(self) -> tuple[tuple, dict[str, Any]] | None:
        """(de quoi voir un changement, corps à envoyer) ; None si l'Echo ne joue rien."""
        state = self.hass.states.get(self.entity_id) if self.entity_id else None
        component = self.hass.data.get(MEDIA_PLAYER)
        player = component.get_entity(self.entity_id) if state and component else None
        if player is None or state.state not in STATES or not player.media_title:
            return None
        image = player.media_image_url or ""  # adresse d'origine, pas celle relayée par HA
        if not image.startswith(("http://", "https://")) or len(image) > 1000:
            image = ""
        position, at = player.media_position or 0, player.media_position_updated_at
        body = {
            "title": player.media_title[:TEXT_MAX],
            "artist": (player.media_artist or "")[:TEXT_MAX],
            "album": (player.media_album_name or "")[:TEXT_MAX],
            "image": image,
            "state": state.state,
            "duration": max(0, player.media_duration or 0),
        }
        sent = (*body.values(), position, at)
        if at and state.state == "playing":
            position += (dt_util.utcnow() - at).total_seconds()
        return sent, {**body, "position": max(0, round(position))}
