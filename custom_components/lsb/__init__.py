# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""LOSSLESS SOUND BOX : page de la box dans le menu, et ses entités."""

from __future__ import annotations

from pathlib import Path

from homeassistant.components import frontend, panel_custom
from homeassistant.components.http import StaticPathConfig
from homeassistant.const import CONF_HOST, CONF_TOKEN, Platform
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers import config_validation as cv
from homeassistant.helpers.typing import ConfigType

from .box import Box, BoxError
from .const import CONF_CA, DOMAIN, URL_STATIC, VERSION
from .coordinator import LsbConfigEntry, LsbCoordinator
from .echo import EchoRelay
from .proxy import ProxyView, Sessions, SessionView

CONFIG_SCHEMA = cv.config_entry_only_config_schema(DOMAIN)

PLATFORMS = [
    Platform.BINARY_SENSOR,
    Platform.BUTTON,
    Platform.NUMBER,
    Platform.SELECT,
    Platform.SENSOR,
    Platform.SWITCH,
]


async def async_setup(hass: HomeAssistant, config: ConfigType) -> bool:
    """Adresses HTTP : une seule fois, même si l'intégration est rechargée."""
    sessions = Sessions(hass)
    hass.http.register_view(SessionView(sessions))
    hass.http.register_view(ProxyView(hass, sessions))
    await hass.http.async_register_static_paths(
        [StaticPathConfig(URL_STATIC, str(Path(__file__).parent / "frontend"), True)]
    )
    return True


async def async_setup_entry(hass: HomeAssistant, entry: LsbConfigEntry) -> bool:
    try:
        box = await Box.async_create(
            hass, entry.data[CONF_HOST], entry.data[CONF_CA], entry.data[CONF_TOKEN]
        )
    except BoxError as e:
        raise ConfigEntryAuthFailed("certificat illisible") from e
    try:
        authorized = await box.async_authorized()
    except BoxError:  # endormie : continuer, pour garder le bouton « Réveiller »
        authorized = True
    if not authorized:
        await box.close()
        raise ConfigEntryAuthFailed("association retirée par la box")

    coordinator = LsbCoordinator(hass, entry, box)
    await coordinator.async_refresh()
    entry.runtime_data = coordinator
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)
    EchoRelay(hass, coordinator).async_start()
    await panel_custom.async_register_panel(
        hass,
        frontend_url_path=DOMAIN,
        webcomponent_name="lsb-panel",
        sidebar_title="LSB",
        sidebar_icon="mdi:music-box",
        module_url=f"{URL_STATIC}/lsb-panel.js?v={VERSION}",
        require_admin=False,
    )
    return True


async def async_unload_entry(hass: HomeAssistant, entry: LsbConfigEntry) -> bool:
    if not await hass.config_entries.async_unload_platforms(entry, PLATFORMS):
        return False
    frontend.async_remove_panel(hass, DOMAIN)
    await entry.runtime_data.box.close()
    return True
