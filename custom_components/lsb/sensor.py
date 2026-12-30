# SPDX-License-Identifier: MIT
# Copyright (c) 2026 Orefie
"""État de la box et du Bluetooth."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorEntityDescription,
    SensorStateClass,
)
from homeassistant.const import (
    PERCENTAGE,
    SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
    EntityCategory,
    UnitOfInformation,
    UnitOfTemperature,
)
from homeassistant.core import HomeAssistant
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .coordinator import LsbConfigEntry
from .entity import LsbEntity

PARALLEL_UPDATES = 0


@dataclass(frozen=True, kw_only=True)
class LsbSensor(SensorEntityDescription):
    route: str = "system"
    value: Callable[[dict[str, Any]], Any]


def _title(d: dict[str, Any]) -> str | None:
    now = d.get("now") or {}
    text = " - ".join(t for t in (now.get("artist"), now.get("title")) if t)
    return text[:255] or None


SENSORS = (
    LsbSensor(
        key="temp",
        device_class=SensorDeviceClass.TEMPERATURE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfTemperature.CELSIUS,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda d: d["temp"],
    ),
    LsbSensor(
        key="memory",
        translation_key="memory",
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=PERCENTAGE,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda d: round(100 * d["mem_used"] / d["mem_total"]),
    ),
    LsbSensor(
        key="disk_free",
        translation_key="disk_free",
        device_class=SensorDeviceClass.DATA_SIZE,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=UnitOfInformation.MEBIBYTES,
        suggested_unit_of_measurement=UnitOfInformation.GIBIBYTES,
        suggested_display_precision=1,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda d: d["disk_free"],
    ),
    LsbSensor(
        key="wifi",
        translation_key="wifi",
        device_class=SensorDeviceClass.SIGNAL_STRENGTH,
        state_class=SensorStateClass.MEASUREMENT,
        native_unit_of_measurement=SIGNAL_STRENGTH_DECIBELS_MILLIWATT,
        entity_category=EntityCategory.DIAGNOSTIC,
        value=lambda d: d["wifi"],
    ),
    LsbSensor(
        key="bt_device",
        translation_key="bt_device",
        route="bt",
        value=lambda d: ", ".join(x["name"] for x in d["devices"] if x["connected"])[:255] or None,
    ),
    LsbSensor(key="bt_title", translation_key="bt_title", route="bt", value=_title),
)


async def async_setup_entry(
    hass: HomeAssistant, entry: LsbConfigEntry, async_add_entities: AddEntitiesCallback
) -> None:
    async_add_entities(Sensor(entry.runtime_data, d, d.route) for d in SENSORS)


class Sensor(LsbEntity, SensorEntity):
    entity_description: LsbSensor

    @property
    def native_value(self) -> Any:
        return self.entity_description.value(self.state_part) if self.state_part else None
