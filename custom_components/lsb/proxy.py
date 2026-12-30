# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Relais de la page de la box.

Un cadre (iframe) n'envoie pas le jeton de Home Assistant : le panneau, lui
connecté, demande donc une session (SessionView), gardée dans un cookie limité
à cette page. Sans session valable d'un utilisateur actif, rien n'est relayé.
"""

from __future__ import annotations

from http import HTTPStatus
import logging
import secrets
import time

import aiohttp
from aiohttp import web
from yarl import URL

from homeassistant.components.http import HomeAssistantView
from homeassistant.config_entries import ConfigEntryState
from homeassistant.core import HomeAssistant

from .const import COOKIE, DOMAIN, URL_SESSION, URL_UI

_LOGGER = logging.getLogger(__name__)

SESSION_SECS = 3600  # le panneau la renouvelle toutes les 10 min
BODY_MAX = 64 * 1024
# association et gestion des téléphones : jamais par ici
BLOCKED = ("pair", "clients", "sw.js")
KEEP_HEADERS = ("Content-Type", "Cache-Control")


class Sessions:
    """Sessions ouvertes, en mémoire : {jeton: (utilisateur, fin)}."""

    def __init__(self, hass: HomeAssistant) -> None:
        self.hass = hass
        self.items: dict[str, tuple[str, float]] = {}

    def create(self, user_id: str) -> str:
        now = time.monotonic()
        self.items = {k: v for k, v in self.items.items() if v[1] > now}
        token = secrets.token_urlsafe(32)
        self.items[token] = (user_id, now + SESSION_SECS)
        return token

    async def valid(self, token: str | None) -> bool:
        item = self.items.get(token) if token else None
        if item is None or item[1] <= time.monotonic():
            return False
        user = await self.hass.auth.async_get_user(item[0])
        return user is not None and user.is_active


class SessionView(HomeAssistantView):
    """Ouvre une session pour l'utilisateur connecté."""

    url = URL_SESSION
    name = "api:lsb:session"

    def __init__(self, sessions: Sessions) -> None:
        self.sessions = sessions

    async def post(self, request: web.Request) -> web.Response:
        resp = self.json({"ok": True})
        resp.set_cookie(
            COOKIE,
            self.sessions.create(request["hass_user"].id),
            max_age=SESSION_SECS,
            path=URL_UI,
            httponly=True,
            samesite="Strict",
            secure=request.secure,
        )
        return resp


class ProxyView(HomeAssistantView):
    """Page, API et LMS de la box."""

    url = URL_UI + "/{path:.*}"
    name = "api:lsb:ui"
    requires_auth = False  # remplacé par la session

    def __init__(self, hass: HomeAssistant, sessions: Sessions) -> None:
        self.hass = hass
        self.sessions = sessions

    async def get(self, request: web.Request, path: str) -> web.Response:
        return await self._relay(request, path)

    async def post(self, request: web.Request, path: str) -> web.Response:
        return await self._relay(request, path)

    async def _relay(self, request: web.Request, path: str) -> web.Response:
        if not await self.sessions.valid(request.cookies.get(COOKIE)):
            return self.json_message("session absente", HTTPStatus.UNAUTHORIZED)
        parts = path.split("/")
        if parts[0] in BLOCKED or ".." in parts:
            return self.json_message("inconnu", HTTPStatus.NOT_FOUND)
        entries = self.hass.config_entries.async_entries(DOMAIN)
        if not entries or entries[0].state is not ConfigEntryState.LOADED:
            return self.json_message("box non prête", HTTPStatus.SERVICE_UNAVAILABLE)
        entry = entries[0]
        box = entry.runtime_data.box

        headers = box.headers
        data = None
        if request.method == "POST":
            if (request.content_length or 0) > BODY_MAX:
                return self.json_message(
                    "requête trop grande", HTTPStatus.REQUEST_ENTITY_TOO_LARGE
                )
            data = await request.read()
            headers["Content-Type"] = "application/json"
        # adresse transmise telle quelle, sans la réencoder
        url = f"https://{box.host}{request.rel_url.raw_path[len(URL_UI):]}"
        if query := request.rel_url.raw_query_string:
            url += "?" + query
        try:
            async with box.session.request(
                request.method, URL(url, encoded=True), headers=headers, data=data,
                allow_redirects=False,
            ) as r:
                body = await r.read()
                if r.status == HTTPStatus.FORBIDDEN:
                    entry.async_start_reauth(self.hass)
                return web.Response(
                    status=r.status,
                    body=body,
                    headers={k: r.headers[k] for k in KEEP_HEADERS if k in r.headers},
                )
        except (aiohttp.ClientError, TimeoutError) as e:
            _LOGGER.debug("box injoignable : %s", e)
            return self.json_message("box injoignable", HTTPStatus.BAD_GATEWAY)
