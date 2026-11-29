"""Module for Remko MQTT sensor integration."""

import logging
from typing import Any

from homeassistant.components.sensor import (
    SensorDeviceClass,
    SensorEntity,
    SensorStateClass,
)
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import UnitOfTemperature
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .documented_codes import NUMERIC_CODES
from .const import CONF_ID, CONF_NAME, CONF_VER, DOMAIN
from .heatpump import HeatPump
from .remko_regs import (
    FIELD_ACTIVE,
    FIELD_REGID,
    FIELD_REGTYPE,
    FIELD_UNIT,
    get_remko_regs,
    remko_reg_translation,
)
from .timeprogram_converter import RemkoTimeProgramConverter

_LOGGER = logging.getLogger(__name__)

# Constants
_SENSOR_TYPES = {
    "sensor",
    "sensor_counter",
    "sensor_el",
    "sensor_en",
    "sensor_freq",
    "sensor_input",
    "sensor_mode",
    "sensor_num",
    "sensor_temp",
    "timeprogram",
}

_STATE_CLASS_MAPPING = {
    "sensor_counter": SensorStateClass.TOTAL_INCREASING,
    "sensor_en": SensorStateClass.TOTAL_INCREASING,
}

_ICON_MAPPING = {
    "sensor_temp": "mdi:temperature-celsius",
    "sensor_en": "mdi:lightning-bolt",
    "sensor_counter": "mdi:counter",
    "sensor_num": "mdi:numeric",
    "timeprogram": "mdi:calendar-clock",
}

_UNIT_MAPPING = {
    "sensor_temp": UnitOfTemperature.CELSIUS,
}

_DEFAULT_ICON = "mdi:gauge"

_UNIT_TO_DEVICE_CLASS: dict[str, SensorDeviceClass] = {
    "°C": SensorDeviceClass.TEMPERATURE,
    "kWh": SensorDeviceClass.ENERGY,
    "W": SensorDeviceClass.POWER,
}


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
    discovery_info: dict[str, Any] | None = None,
) -> None:
    """Set up sensor platform from config entry.

    Called by the HA framework after async_setup_platforms has been called
    during initialization of a new integration.
    """
    heatpump = hass.data[DOMAIN].get_heatpump(config_entry.data[CONF_ID])
    entities = []

    # Register-Map für das spezifische Wärmepumpen-Modell abrufen
    registers = get_remko_regs(heatpump.model)

    for reg_name, reg_data in registers.items():
        reg_type = reg_data[FIELD_REGTYPE]
        reg_id = reg_data[FIELD_REGID]
        active = reg_data.get(FIELD_ACTIVE, True)

        # Only create sensors for supported types that are available
        if reg_type not in _SENSOR_TYPES:
            continue

        # Get friendly name from translation (list indexed by language)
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

        if heatpump.model == "wkf" and reg_id in ("5048", "5077"):
            names = {
                "5048": (
                    "Mixed circuit actual room temperature",
                    "Raum Ist-Temp. gemischt",
                ),
                "5077": (
                    "Mixed circuit target room temperature",
                    "Raum Soll-Temp. gemischt",
                ),
            }
            friendly_name = names[reg_id][heatpump.langid]

        entities.append(
            HeatPumpSensor(
                hass=hass,
                heatpump=heatpump,
                config_entry=config_entry,
                reg_name=reg_name,
                reg_id=reg_id,
                active=active,
                reg_type=reg_type,
                reg_unit=reg_data.get(FIELD_UNIT),
                friendly_name=friendly_name,
            )
        )

    async_add_entities(entities)


class HeatPumpSensor(SensorEntity):
    """Sensor entity for Remko heat pump registers."""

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
        reg_type: str,
        reg_unit: str | None,
        friendly_name: str | None,
    ) -> None:
        """Initialize sensor entity."""
        self.hass = hass
        self._heatpump = heatpump

        # Entity metadata
        self._attr_unique_id = f"{heatpump.id}_{reg_name}"
        self._attr_name = friendly_name
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, heatpump.id)},
            name=config_entry.data.get(CONF_NAME, "Remko Wärmepumpe"),
            manufacturer="Remko",
            model=config_entry.data.get(CONF_VER, "WKF"),
            entry_type=DeviceEntryType.SERVICE,
        )

        # Set entity registry enabled default based on active flag
        self._attr_entity_registry_enabled_default = active

        # Register metadata
        self._reg_name = reg_name
        self._reg_id = reg_id
        self._reg_type = reg_type

        # State
        self._state = None
        self._previous_timeprogram = None

        # Active flag
        self._active = active

        # Configure based on register type
        self._configure_sensor_type(reg_type, reg_unit)

    @property
    def state(self) -> Any:
        """Return the state of the sensor."""
        return self._state

    @property
    def device_class(self) -> SensorDeviceClass | None:
        """Return the device class of this sensor."""
        return _UNIT_TO_DEVICE_CLASS.get(self._attr_native_unit_of_measurement)

    @property
    def extra_state_attributes(self) -> dict[str, Any]:
        """Return entity attributes including reg_id and optional timeprogram."""
        attributes: dict[str, Any] = {
            "remko_code": self._reg_id,
        }

        if self._heatpump.model == "wkf" and self._reg_id in NUMERIC_CODES:
            attributes["configuration_code"] = self._heatpump.get_value(self._reg_id)
            if self._reg_id == "1287":
                attributes["room_control_code"] = attributes["configuration_code"]

        if self._reg_type == "timeprogram":
            timeprogram = self._heatpump.get_value(self._reg_id)
            if isinstance(timeprogram, dict) and "mon" in timeprogram:
                attributes["timeprogram"] = timeprogram

        return attributes

    def _configure_sensor_type(self, reg_type: str, reg_unit: str | None) -> None:
        """Configure sensor attributes based on register type."""
        # State class
        if reg_type in _STATE_CLASS_MAPPING:
            self._attr_state_class = _STATE_CLASS_MAPPING[reg_type]
        elif reg_type not in ("generated_sensor", "sensor_mode", "timeprogram"):
            self._attr_state_class = SensorStateClass.MEASUREMENT

        if self._heatpump.model == "wkf" and self._reg_id in NUMERIC_CODES:
            self._attr_state_class = None

        # Icon
        self._attr_icon = _ICON_MAPPING.get(reg_type, _DEFAULT_ICON)

        # Unit of measurement
        if reg_type in _UNIT_MAPPING:
            self._attr_native_unit_of_measurement = _UNIT_MAPPING[reg_type]
        else:
            self._attr_native_unit_of_measurement = reg_unit or None

    def _room_control_label(self, value: Any) -> str:
        labels = NUMERIC_CODES[self._reg_id][self._heatpump.langid]
        return labels.get(value, f"Unknown ({value})")

    async def async_added_to_hass(self) -> None:
        """Register event listeners when entity is added to Home Assistant."""

        # MQTT data update listener
        @callback
        def _handle_mqtt_event(event) -> None:
            """Handle MQTT message received event."""
            self.hass.async_create_task(self._async_update_from_event(event))

        mqtt_event = f"{self._heatpump.domain}_{self._heatpump.id}_msg_rec_event"
        mqtt_listener = self.hass.bus.async_listen(mqtt_event, _handle_mqtt_event)
        self.async_on_remove(mqtt_listener)
        _LOGGER.debug("MQTT event listener registered for %s", self.entity_id)

        # Timeprogram update listener (only for timeprogram sensors)
        if self._reg_type == "timeprogram":

            @callback
            def _handle_timeprogram_event(event) -> None:
                """Handle timeprogram update event."""
                self.hass.async_create_task(self._process_timeprogram_event(event))

            event_name = f"{DOMAIN}_timeprogram_updated"
            timeprogram_listener = self.hass.bus.async_listen(
                event_name, _handle_timeprogram_event
            )
            self.async_on_remove(timeprogram_listener)
            _LOGGER.debug(
                "Timeprogram event listener registered for %s", self.entity_id
            )

    async def _async_update_from_event(self, event) -> None:
        """Update state from MQTT event."""
        _LOGGER.debug("MQTT event received for %s", self._reg_name)

        value = self._heatpump.get_value(self._reg_id)

        if value is None or (
            self._reg_id == "5027"
            and (not isinstance(value, (int, float)) or not -60 <= value <= 250)
        ):
            if self._attr_available:
                self._attr_available = False
                self.async_write_ha_state()
            return
        was_available = self._attr_available
        self._attr_available = True

        # For timeprogram, set state to "loaded" instead of the dict
        if self._reg_type == "timeprogram":
            if isinstance(value, dict):
                new_state = "loaded"
            else:
                return
        elif self._heatpump.model == "wkf" and self._reg_id in NUMERIC_CODES:
            new_state = self._room_control_label(value)
        else:
            new_state = value

        if self._state != new_state or not was_available:
            self._state = new_state
            self.async_write_ha_state()
            _LOGGER.debug("State updated: %s -> %s", self._reg_name, new_state)

    async def _process_timeprogram_event(self, event) -> None:
        """Handle timeprogram update event from service call."""
        event_entity_id = event.data.get("entity_id")
        timeprogram = event.data.get("timeprogram")

        _LOGGER.debug(
            "Timeprogram event for entity %s (self=%s)", event_entity_id, self.entity_id
        )

        # Ignore if not targeted at this entity
        if event_entity_id != self.entity_id:
            return

        # Validate timeprogram data
        if not isinstance(timeprogram, dict):
            _LOGGER.error(
                "Invalid timeprogram data for %s: expected dict, got %s",
                self.entity_id,
                type(timeprogram).__name__,
            )
            return

        # Save locally
        self._previous_timeprogram = timeprogram

        # Convert to device format
        try:
            timeprogram_hex = RemkoTimeProgramConverter.timeprogram_to_hex(timeprogram)
        except Exception:
            _LOGGER.exception("Failed converting timeprogram for %s", self.entity_id)
            return

        # Send to heat pump
        await self._heatpump.send_mqtt_reg(self._reg_name, timeprogram_hex)

        # Notify Home Assistant
        self.async_write_ha_state()
        _LOGGER.debug("Timeprogram sent and state updated for %s", self.entity_id)

    async def async_update(self) -> None:
        """Fetch latest value from heat pump and update state."""
        _LOGGER.debug("Updating sensor state for %s", self._reg_name)

        value = self._heatpump.get_value(self._reg_id)

        if value is None or (
            self._reg_id == "5027"
            and (not isinstance(value, (int, float)) or not -60 <= value <= 250)
        ):
            _LOGGER.debug("Could not retrieve valid value for %s", self._reg_name)
            self._attr_available = False
            return

        self._attr_available = True

        # For timeprogram, set state to "loaded" instead of the dict
        if self._reg_type == "timeprogram":
            if isinstance(value, dict):
                self._state = "loaded"
        elif self._heatpump.model == "wkf" and self._reg_id in NUMERIC_CODES:
            self._state = self._room_control_label(value)
        else:
            self._state = value
