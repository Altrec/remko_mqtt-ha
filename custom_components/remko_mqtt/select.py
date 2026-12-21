"""Module for Remko MQTT select input integration."""

import logging
from typing import Any

from homeassistant.components.select import SelectEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant, callback
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.entity import DeviceInfo
from homeassistant.helpers.entity_platform import AddEntitiesCallback

from .const import CONF_ID, CONF_NAME, CONF_MODEL, DOMAIN
from .heatpump import HeatPump
from .remko_regs import FIELD_ACTIVE, FIELD_REGID, FIELD_REGTYPE, get_remko_regs

_LOGGER = logging.getLogger(__name__)

# Constants
_SELECT_TYPES = {"select_input"}
_DEFAULT_ICON = "mdi:gauge"

CONF_ENABLED_GROUPS = "enabled_groups"

# Option ranges for each select register (option keys match translations.*.json state keys)
_OPTION_CONFIG = {
    "dhw_opmode": {"count": 4, "start": 0},
    "hc0_heating_circ_mode": {"count": 2, "start": 0},
    "hc0_timemode": {"count": 2, "start": 0},
    "hc1_heating_circ_mode": {"count": 2, "start": 0},
    "hc1_timemode": {"count": 2, "start": 0},
    "hc2_heating_circ_mode": {"count": 2, "start": 0},
    "hc2_timemode": {"count": 2, "start": 0},
    "hc3_heating_circ_mode": {"count": 2, "start": 0},
    "hc3_timemode": {"count": 2, "start": 0},
    "hc4_heating_circ_mode": {"count": 2, "start": 0},
    "hc4_timemode": {"count": 2, "start": 0},
    "main_mode": {"count": 4, "start": 1},
    "user_profile": {"count": 3, "start": 0},
}


def _effective_groups(config_entry: ConfigEntry) -> list[str]:
    """Return configured optional entity groups."""
    raw = config_entry.options.get(
        CONF_ENABLED_GROUPS,
        config_entry.data.get(CONF_ENABLED_GROUPS, []),
    )
    return [g for g in raw if isinstance(g, str)]


async def async_setup_entry(
    hass: HomeAssistant,
    config_entry: ConfigEntry,
    async_add_entities: AddEntitiesCallback,
    discovery_info: dict[str, Any] | None = None,
) -> None:
    """Set up select platform from config entry.

    Called by the HA framework after async_setup_platforms has been called
    during initialization of a new integration.
    """
    heatpump = hass.data[DOMAIN].get_heatpump(config_entry.data[CONF_ID])
    entities: list[SelectEntity] = []

    # get reg map for selected model
    enabled_groups = _effective_groups(config_entry)
    registers = get_remko_regs(heatpump.model, enabled_groups=enabled_groups)

    for reg_name, reg_data in registers.items():
        reg_type = reg_data[FIELD_REGTYPE]
        reg_id = reg_data[FIELD_REGID]
        active = reg_data.get(FIELD_ACTIVE, True)

        # Only create select entities for select_input type that are available
        if reg_type not in _SELECT_TYPES:
            continue

        # Get options for this select
        options = _get_select_options(reg_name)

        entities.append(
            HeatPumpSelect(
                hass=hass,
                heatpump=heatpump,
                config_entry=config_entry,
                reg_name=reg_name,
                reg_id=reg_id,
                active=active,
                options=options,
            )
        )

    async_add_entities(entities)


def _get_select_options(reg_name: str) -> list[str]:
    """Return numeric option keys for a select register."""
    if reg_name not in _OPTION_CONFIG:
        return []

    config = _OPTION_CONFIG[reg_name]
    return [str(i) for i in range(config["start"], config["start"] + config["count"])]


class HeatPumpSelect(SelectEntity):
    """Select entity for Remko heat pump option registers."""

    _attr_has_entity_name = True
    _attr_available = True

    def __init__(
        self,
        hass: HomeAssistant,
        heatpump: HeatPump,
        config_entry: ConfigEntry,
        reg_name: str,
        reg_id: str,
        active: bool,
        options: list[str],
    ) -> None:
        """Initialize select entity."""
        self.hass = hass
        self._heatpump = heatpump

        # Entity metadata
        self._attr_unique_id = f"{heatpump.id}_{reg_name}"
        self._attr_translation_key = reg_name
        self._attr_icon = _DEFAULT_ICON
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, heatpump.id)},
            name=config_entry.data.get(CONF_NAME, "Remko MQTT"),
            manufacturer="Remko",
            model=config_entry.data.get(CONF_MODEL, "WKF"),
            entry_type=DeviceEntryType.SERVICE,
        )

        # Register metadata
        self._reg_name = reg_name
        self._reg_id = reg_id

        # Options and state
        self._attr_options = options
        self._attr_current_option: str | None = None

        # Set entity registry enabled default based on active flag
        self._attr_entity_registry_enabled_default = active

        # Active flag
        self._active = active

        _LOGGER.debug(
            "Creating select entity %s for register %s with %d options",
            self._attr_unique_id,
            reg_name,
            len(options),
        )

    @property
    def device_class(self) -> str:
        """Return the device class of this select."""
        return f"{DOMAIN}_HeatPumpSelect"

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

    async def _async_update_from_event(self, event) -> None:
        """Handle MQTT event and update state if changed."""
        _LOGGER.debug("MQTT event received for %s", self._reg_name)

        value = self._heatpump.get_value(self._reg_id)

        if value is None:
            _LOGGER.debug("Could not retrieve value for %s", self._reg_name)
            return

        new_option = str(value) if str(value) in self._attr_options else None
        if new_option is not None and self._attr_current_option != new_option:
            self._attr_current_option = new_option
            self.async_write_ha_state()
            _LOGGER.debug("State updated: %s -> %s", self._reg_name, new_option)
        elif new_option is None and str(value) != "unknown":
            _LOGGER.warning(
                "Received unknown option value %r for %s (valid options: %s)",
                value,
                self._reg_name,
                self._attr_options,
            )

    async def async_select_option(self, option: str) -> None:
        """Select a new option and write it to the device via MQTT."""
        _LOGGER.debug("Selecting option for %s: %s", self._reg_name, option)

        if option not in self._attr_options:
            _LOGGER.error(
                "Option %s not valid for %s. Valid options: %s",
                option,
                self._attr_unique_id,
                self._attr_options,
            )
            return

        option_value = int(option)
        current = self._heatpump.get_value(self._reg_id)
        current_value = (
            int(current)
            if isinstance(current, (int, str)) and str(current).isdigit()
            else None
        )

        # Skip if no change
        if option_value == current_value:
            _LOGGER.debug("Option unchanged for %s, skipping send", self._reg_name)
            return

        # Send option index to heat pump
        await self._heatpump.send_mqtt_reg(self._reg_name, option_value)

        _LOGGER.info(
            "Option sent for %s: %s (index: %d)", self._reg_name, option, option_value
        )
