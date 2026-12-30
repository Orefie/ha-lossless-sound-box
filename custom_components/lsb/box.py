# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Échanges avec la box : HTTPS vérifié par l'autorité de la box."""

from __future__ import annotations

import ssl
from typing import Any

import aiohttp

from homeassistant.core import HomeAssistant
from homeassistant.helpers.aiohttp_client import async_get_clientsession

SETUP_PORT = 9080
TIMEOUT = aiohttp.ClientTimeout(total=30, connect=5)


class BoxError(Exception):
    """Box injoignable ou réponse inattendue."""


class BoxDenied(BoxError):
    """Jeton refusé : association retirée."""


class BoxRefused(BoxError):
    """La box a répondu, mais refuse ou ne peut pas."""


class BoxBusy(BoxError):
    """Une autre demande d'association est en cours."""


def _ssl_context(ca: str) -> ssl.SSLContext:
    ctx = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    ctx.load_verify_locations(cadata=ca)
    return ctx


async def async_fetch_ca(hass: HomeAssistant, host: str) -> str:
    """Autorité de la box, prise une fois, à l'association."""
    try:
        async with async_get_clientsession(hass).get(
            f"http://{host}:{SETUP_PORT}/lsb-ca.crt", timeout=TIMEOUT
        ) as r:
            r.raise_for_status()
            ca = await r.text()
    except (aiohttp.ClientError, TimeoutError, ValueError) as e:
        raise BoxError(str(e)) from e
    if "BEGIN CERTIFICATE" not in ca:
        raise BoxError("certificat absent")
    return ca


class Box:
    """Une box, avec sa propre session (elle ferme les connexions après 5 s)."""

    def __init__(self, host: str, session: aiohttp.ClientSession, token: str = "") -> None:
        self.host = host
        self.token = token
        self.session = session

    @classmethod
    async def async_create(
        cls, hass: HomeAssistant, host: str, ca: str, token: str = ""
    ) -> Box:
        try:
            ctx = await hass.async_add_executor_job(_ssl_context, ca)
        except ssl.SSLError as e:
            raise BoxError(str(e)) from e
        session = aiohttp.ClientSession(
            connector=aiohttp.TCPConnector(ssl=ctx, keepalive_timeout=3, limit=12),
            cookie_jar=aiohttp.DummyCookieJar(),
            timeout=TIMEOUT,
        )
        return cls(host, session, token)

    async def close(self) -> None:
        await self.session.close()

    @property
    def headers(self) -> dict[str, str]:
        return {"X-LSB-Token": self.token} if self.token else {}

    async def _json(self, method: str, path: str, **kw) -> tuple[int, dict]:
        try:
            async with self.session.request(
                method, f"https://{self.host}{path}", headers=self.headers, **kw
            ) as r:
                return r.status, await r.json()
        except (aiohttp.ClientError, TimeoutError, ValueError) as e:
            raise BoxError(str(e)) from e

    async def _api(self, method: str, route: str, **kw) -> dict:
        status, d = await self._json(method, f"/{route}", **kw)
        if status == 403:
            raise BoxDenied
        if status != 200:
            raise BoxRefused(d.get("error", f"réponse {status}"))
        return d

    async def async_get(self, route: str) -> dict:
        return await self._api("GET", route)

    async def async_post(self, route: str, body: dict) -> dict:
        return await self._api("POST", route, json=body)

    async def async_lms(self, player: str, *command: Any) -> dict:
        body = {"id": 1, "method": "slim.request", "params": [player, list(command)]}
        return await self._api("POST", "lms/jsonrpc.js", json=body)

    async def async_authorized(self) -> bool:
        """Jeton toujours accepté par la box ?"""
        status, _ = await self._json("GET", "/bt")
        if status in (200, 500):  # 500 : Bluetooth en panne, mais jeton accepté
            return True
        if status == 403:
            return False
        raise BoxError(f"réponse {status}")

    async def async_pair(self, name: str) -> dict:
        """Demande d'association : {"id", "code", "left"}."""
        status, d = await self._json("POST", "/pair", json={"name": name})
        if status == 409:
            raise BoxBusy
        if status != 200:
            raise BoxError(f"réponse {status}")
        return d

    async def async_pair_state(self, rid: str) -> dict:
        _, d = await self._json("GET", "/pair", params={"id": rid})
        return d
