"""Capteurs JMG Traiteur : menus, repas du jour et de demain, montant dû."""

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
from homeassistant.core import HomeAssistant
from homeassistant.helpers.device_registry import DeviceEntryType, DeviceInfo
from homeassistant.helpers.entity_platform import AddConfigEntryEntitiesCallback
from homeassistant.helpers.update_coordinator import CoordinatorEntity

from . import JMGConfigEntry
from .const import ATTRIBUTION, BASE_URL, DOMAIN, NOM
from .coordinator import JMGCoordinator
from .parse import date_fr

PAS_DE_REPAS = "Pas de repas commandé"


def _etat_repas(c: JMGCoordinator, decalage: int) -> str:
    _, jour = c.jour(decalage)
    if not jour or not jour.commande:
        return PAS_DE_REPAS
    texte = ", ".join(jour.plats)
    return texte if len(texte) <= 255 else texte[:254] + "…"


def _attr_repas(c: JMGCoordinator, decalage: int) -> dict[str, Any]:
    d, jour = c.jour(decalage)
    if jour:
        return jour.as_dict(d)
    return {"date": date_fr(d), "commande": False, "plats": [], "calories": 0}


def _attr_menus(c: JMGCoordinator) -> dict[str, Any]:
    # Une clé par date (AAAA-MM-JJ), comme l'ancien sensor.jmg_menus d'AppDaemon.
    attrs: dict[str, Any] = {d.isoformat(): j.as_dict(d) for d, j in c.data.menus.items()}
    if prochain := c.prochain_repas():
        attrs["prochain_repas"] = prochain[0].isoformat()
    return attrs


@dataclass(frozen=True, kw_only=True)
class JMGSensorDescription(SensorEntityDescription):
    value_fn: Callable[[JMGCoordinator], Any]
    attrs_fn: Callable[[JMGCoordinator], dict[str, Any]] | None = None


SENSORS: tuple[JMGSensorDescription, ...] = (
    JMGSensorDescription(
        key="menus",
        name="Menus",
        icon="mdi:food-variant",
        device_class=SensorDeviceClass.TIMESTAMP,
        value_fn=lambda c: c.data.mis_a_jour,
        attrs_fn=_attr_menus,
    ),
    JMGSensorDescription(
        key="repas_du_jour",
        name="Repas du jour",
        icon="mdi:silverware-fork-knife",
        value_fn=lambda c: _etat_repas(c, 0),
        attrs_fn=lambda c: _attr_repas(c, 0),
    ),
    JMGSensorDescription(
        key="repas_de_demain",
        name="Repas de demain",
        icon="mdi:calendar-arrow-right",
        value_fn=lambda c: _etat_repas(c, 1),
        attrs_fn=lambda c: _attr_repas(c, 1),
    ),
    JMGSensorDescription(
        key="calories_du_jour",
        name="Calories du jour",
        icon="mdi:fire",
        native_unit_of_measurement="kcal",
        value_fn=lambda c: (j := c.jour(0)[1]) and j.calories or 0,
    ),
    JMGSensorDescription(
        key="repas_a_payer",
        name="Repas à payer",
        icon="mdi:receipt-text-clock",
        native_unit_of_measurement="repas",
        state_class=SensorStateClass.MEASUREMENT,
        value_fn=lambda c: c.data.repas_a_payer,
    ),
    JMGSensorDescription(
        key="montant_a_payer",
        name="Montant à payer",
        icon="mdi:cash-clock",
        device_class=SensorDeviceClass.MONETARY,
        native_unit_of_measurement="EUR",
        suggested_display_precision=2,
        value_fn=lambda c: c.data.montant_a_payer,
    ),
)


async def async_setup_entry(
    hass: HomeAssistant,
    entry: JMGConfigEntry,
    async_add_entities: AddConfigEntryEntitiesCallback,
) -> None:
    c = entry.runtime_data
    async_add_entities(JMGSensor(c, d) for d in SENSORS)


class JMGSensor(CoordinatorEntity[JMGCoordinator], SensorEntity):
    _attr_has_entity_name = True
    _attr_attribution = ATTRIBUTION
    entity_description: JMGSensorDescription

    def __init__(self, coordinator: JMGCoordinator, description: JMGSensorDescription) -> None:
        super().__init__(coordinator)
        entry = coordinator.config_entry
        self.entity_description = description
        self._attr_unique_id = f"{entry.unique_id or entry.entry_id}_{description.key}"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, entry.entry_id)},
            name=NOM,
            manufacturer="J.M.G. Traiteur",
            model="Commande de repas",
            entry_type=DeviceEntryType.SERVICE,
            configuration_url=BASE_URL,
        )

    @property
    def native_value(self) -> Any:
        return self.entity_description.value_fn(self.coordinator)

    @property
    def extra_state_attributes(self) -> dict[str, Any] | None:
        if self.entity_description.attrs_fn is None:
            return None
        return self.entity_description.attrs_fn(self.coordinator)
