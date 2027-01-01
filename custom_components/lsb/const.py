# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""Constantes."""

DOMAIN = "lsb"
VERSION = "1.1.4"
CONF_CA = "ca"
CONF_MACS = "macs"

URL_UI = "/api/lsb/ui"
URL_SESSION = "/api/lsb/session"
URL_STATIC = "/lsb_static"
COOKIE = "lsb_session"

# lecteurs LMS de la box, une sortie chacun : fin de leur adresse
# (le début change d'une box à l'autre : lu dans ses réponses)
OUTPUTS = {"01": "hdmi", "02": "usb", "03": "jack", "04": "optical"}
