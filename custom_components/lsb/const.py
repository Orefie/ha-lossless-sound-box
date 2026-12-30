# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Constantes."""

DOMAIN = "lsb"
VERSION = "1.1.2"
CONF_CA = "ca"
CONF_MACS = "macs"

URL_UI = "/api/lsb/ui"
URL_SESSION = "/api/lsb/session"
URL_STATIC = "/lsb_static"
COOKIE = "lsb_session"

# lecteurs LMS de la box : une sortie chacun
OUTPUTS = {
    "02:4c:53:42:00:01": "hdmi",
    "02:4c:53:42:00:02": "usb",
    "02:4c:53:42:00:03": "jack",
    "02:4c:53:42:00:04": "optical",
}
PLAYERS = {name: mac for mac, name in OUTPUTS.items()}
