# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Ajout de la box : adresse, puis code à accepter sur son écran."""

from __future__ import annotations

import asyncio
from collections.abc import Mapping
import ipaddress
from typing import Any

import voluptuous as vol

from homeassistant.config_entries import (
    SOURCE_REAUTH,
    SOURCE_RECONFIGURE,
    ConfigFlow,
    ConfigFlowResult,
)
from homeassistant.const import CONF_HOST, CONF_TOKEN
from homeassistant.core import callback

from .box import Box, BoxBusy, BoxError, async_fetch_ca
from .const import CONF_CA, DOMAIN

POLL_SECS = 1.5


class LsbConfigFlow(ConfigFlow, domain=DOMAIN):
    VERSION = 1

    _host: str = ""
    _ca: str = ""
    _box: Box | None = None
    _request: dict[str, Any]
    _task: asyncio.Task[str | None] | None = None
    _token: str = ""
    _error: str = ""

    async def async_step_user(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._host = user_input[CONF_HOST].strip()
            if error := await self._start_pairing():
                errors["base"] = error
            else:
                return await self.async_step_pair()
        elif self._error:
            errors["base"] = self._error
            self._error = ""
        return self.async_show_form(
            step_id="user",
            data_schema=vol.Schema(
                {vol.Required(CONF_HOST, default=self._host or vol.UNDEFINED): str}
            ),
            errors=errors,
        )

    async def async_step_reconfigure(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        """Box changée d'adresse."""
        self._host = self._get_reconfigure_entry().data[CONF_HOST]
        return await self.async_step_user()

    async def async_step_reauth(
        self, entry_data: Mapping[str, Any]
    ) -> ConfigFlowResult:
        """Association retirée sur l'écran de la box."""
        self._host = entry_data[CONF_HOST]
        return await self.async_step_user()

    async def _start_pairing(self) -> str | None:
        """Demande un code à la box ; renvoie une erreur ou None."""
        try:
            ipaddress.IPv4Address(self._host)
        except ValueError:
            return "invalid_host"  # le certificat de la box est fait pour son IP
        await self._close()
        try:
            self._ca = await async_fetch_ca(self.hass, self._host)
            self._box = await Box.async_create(self.hass, self._host, self._ca)
            self._request = await self._box.async_pair("Home Assistant")
        except BoxBusy:
            await self._close()
            return "busy"
        except BoxError:
            await self._close()
            return "cannot_connect"
        return None

    async def _wait_answer(self) -> str | None:
        """Jeton si le code est accepté ; sinon None, avec la raison."""
        failures = 0
        while True:
            await asyncio.sleep(POLL_SECS)
            try:
                d = await self._box.async_pair_state(self._request["id"])
                failures = 0
            except BoxError:
                failures += 1
                if failures > 10:
                    self._error = "cannot_connect"
                    return None
                continue
            if d.get("state") == "pending":
                continue
            if d.get("state") == "accepted" and d.get("token"):
                return d["token"]
            self._error = "refused" if d.get("state") == "refused" else "expired"
            return None

    async def async_step_pair(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        if self._task is None:
            self._task = self.hass.async_create_task(self._wait_answer())
        if not self._task.done():
            code = self._request["code"]
            return self.async_show_progress(
                step_id="pair",
                progress_action="pair",
                description_placeholders={"code": f"{code[:3]} {code[3:]}"},
                progress_task=self._task,
            )
        self._token = self._task.result() or ""
        self._task = None
        await self._close()
        return self.async_show_progress_done(
            next_step_id="finish" if self._token else "user"
        )

    async def async_step_finish(
        self, user_input: dict[str, Any] | None = None
    ) -> ConfigFlowResult:
        data = {CONF_HOST: self._host, CONF_CA: self._ca, CONF_TOKEN: self._token}
        if self.source == SOURCE_REAUTH:
            return self.async_update_reload_and_abort(
                self._get_reauth_entry(), data=data
            )
        if self.source == SOURCE_RECONFIGURE:
            return self.async_update_reload_and_abort(
                self._get_reconfigure_entry(), data=data
            )
        return self.async_create_entry(title="LOSSLESS SOUND BOX", data=data)

    async def _close(self) -> None:
        if self._box:
            await self._box.close()
            self._box = None

    @callback
    def async_remove(self) -> None:
        """Fenêtre fermée avant la fin."""
        if self._task:
            self._task.cancel()
        if self._box:
            self.hass.async_create_task(self._close())
