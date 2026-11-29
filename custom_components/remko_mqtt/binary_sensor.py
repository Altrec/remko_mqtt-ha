"""Module for Remko MQTT binary sensor integration."""

import logging
from typing import Any

from homeassistant.components.binary_sensor import BinarySensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ID, CONF_NAME, CONF_VER, DOMAIN
from .heatpump import HeatPump
from .remko_regs import (
    FIELD_ACTIVE,
    FIELD_REGID,
    FIELD_REGTYPE,
    get_remko_regs,
    remko_reg_translation,
)

_LOGGER = logging.getLogger(__name__)

# Constants
_BINARY_SENSOR_TYPES = {"binary_sensor"}
_BINARY_STATE_ON = "01"


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
    discovery_info: dict[str, Any] | None = None,
) -> None:
    """Set up binary sensor platform from config entry.

    Called by the HA framework after async_setup_platforms has been called
    during initialization of a new integration.
    """
    heatpump = hass.data[DOMAIN].get_heatpump(config_entry.data[CONF_ID])
    entities: list[BinarySensorEntity] = []

    # Register-Map für das spezifische Wärmepumpen-Modell abrufen
    registers = get_remko_regs(heatpump.model)

    for reg_name, reg_data in registers.items():
        reg_type = reg_data[FIELD_REGTYPE]
        reg_id = reg_data[FIELD_REGID]

        # Only create binary sensors for binary_sensor type that are available
        if reg_type not in _BINARY_SENSOR_TYPES:
            continue

        active = reg_data.get(FIELD_ACTIVE, False)

        # Get friendly name from translation
        friendly_name = None
        if reg_name in remko_reg_translation:
            try:
                friendly_name = remko_reg_translation[reg_name][heatpump.langid]
            except (IndexError, KeyError):
                _LOGGER.warning(
                    "Could not get translation for %s at language index %s",
                    reg_name,
                    heatpump.langid,
                )

        entities.append(
            HeatPumpBinarySensor(
                hass=hass,
                heatpump=heatpump,
                config_entry=config_entry,
                reg_name=reg_name,
                reg_id=reg_id,
                active=active,
                friendly_name=friendly_name,
            )
        )

    if heatpump.model == "wkf":
        for key, code, english, german in (
            ("defrost_active", 2, "Defrost active", "Abtauung aktiv"),
            (
                "defrost_buffer_loading",
                3,
                "Defrost buffer loading",
                "Abtaupuffer laden",
            ),
            (
                "dhw_heating_active",
                4,
                "DHW heating active",
                "Warmwasserbereitung aktiv",
            ),
            ("space_heating_active", 6, "Space heating active", "Heizen aktiv"),
            ("standby_active", 10, "Standby active", "Standby aktiv"),
            (
                "screed_drying_active",
                11,
                "Screed drying active",
                "Estrichtrocknung aktiv",
            ),
            ("hygiene_active", 15, "Hygiene active", "Hygienefunktion aktiv"),
        ):
            entities.append(
                OperatingModeBinarySensor(
                    hass,
                    heatpump,
                    config_entry,
                    key,
                    code,
                    german if heatpump.langid == 1 else english,
                )
            )

    async_add_entities(entities)


class HeatPumpBinarySensor(BinarySensorEntity):
    """Binary sensor entity for Remko heat pump registers."""

    _attr_has_entity_name = False
    _attr_available = True

    def __init__(
        self,
        hass: HomeAssistant,
        heatpump: HeatPump,
        config_entry: ConfigEntry,
        reg_name: str,
        reg_id: str,
        active: bool,
        friendly_name: str | None,
    ) -> None:
        """Initialize binary sensor entity."""
        self.hass = hass
        self._heatpump = heatpump

        # Entity metadata
        self._attr_unique_id = f"{heatpump.id}_{reg_name}"
        self._attr_name = friendly_name
        self._attr_icon = "mdi:gauge"
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, heatpump.id)},
            name=config_entry.data.get(CONF_NAME, "Remko Wärmepumpe"),
            manufacturer="Remko",
            model=config_entry.data.get(CONF_VER, "WKF"),
            entry_type=DeviceEntryType.SERVICE,
        )

        # Register metadata
        self._reg_name = reg_name
        self._reg_id = reg_id

        # Set entity registry enabled default based on active flag
        self._attr_entity_registry_enabled_default = active

        # State
        self._attr_is_on: bool | None = None

        # Active flag
        self._active = active

        _LOGGER.debug(
            "Creating binary sensor %s for register %s", self._attr_unique_id, reg_name
        )

    @property
    def is_on(self) -> bool | None:
        """Return True if binary sensor is on."""
        return self._attr_is_on

    @property
    def device_class(self) -> str:
        """Return the device class of this binary sensor."""
        return f"{DOMAIN}_HeatPumpSensor"

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Add reg_id to entity."""
        return {"remko_code": self._reg_id}

    async def async_added_to_hass(self) -> None:
        """Register MQTT event listener when entity is added to Home Assistant."""

        @callback
        def _handle_mqtt_event(event) -> None:
            """Handle MQTT message received event."""
            self.hass.async_create_task(self._async_update_from_event(event))

        mqtt_event = f"{self._heatpump.domain}_{self._heatpump.id}_msg_rec_event"
        listener = self.hass.bus.async_listen(mqtt_event, _handle_mqtt_event)
        self.async_on_remove(listener)
        _LOGGER.debug("MQTT event listener registered for %s", self.entity_id)

    async def async_update(self) -> None:
        """Fetch latest value from heat pump and update state."""
        _LOGGER.debug("Updating binary sensor state for %s", self._reg_name)
        value = self._heatpump.get_value(self._reg_id)

        if value is None:
            _LOGGER.warning("Could not retrieve value for %s", self._reg_name)
            self._attr_available = False
            return

        self._attr_available = True
        self._attr_is_on = value == _BINARY_STATE_ON

    async def _async_update_from_event(self, event) -> None:
        """Handle MQTT event and update state if changed."""
        _LOGGER.debug("MQTT event received for %s", self._reg_name)
        value = self._heatpump.get_value(self._reg_id)

        if value is None:
            _LOGGER.debug("Could not retrieve value for %s", self._reg_name)
            return

        new_state = value == _BINARY_STATE_ON

        if self._attr_is_on != new_state:
            self._attr_is_on = new_state
            self.async_write_ha_state()
            _LOGGER.debug("State updated: %s -> %s", self._reg_name, new_state)


class OperatingModeBinarySensor(HeatPumpBinarySensor):
    """Read-only view of the existing decoded operating mode."""

    def __init__(self, hass, heatpump, config_entry, key, code, name):
        super().__init__(hass, heatpump, config_entry, key, "5001", True, name)
        self._code = code
        self._attr_available = False

    @property
    def device_class(self):
        return None

    def _refresh_mode(self):
        value = self._heatpump.get_value("5001")
        # The stable decoder returns a localized label, not the raw hex code.
        codes = [
            code
            for code in range(17)
            if value == remko_reg_translation[f"opmode{code}"][self._heatpump.langid]
        ]
        self._attr_available = len(codes) == 1
        self._attr_is_on = codes[0] == self._code if self._attr_available else None

    async def async_update(self):
        self._refresh_mode()

    async def _async_update_from_event(self, event):
        self._refresh_mode()
        self.async_write_ha_state()
