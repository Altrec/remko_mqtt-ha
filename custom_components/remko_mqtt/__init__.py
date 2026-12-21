"""Remko MQTT custom integration."""

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_ID, DOMAIN, ENTITY_VER
from .heatpump import HeatPump

_LOGGER = logging.getLogger(__name__)


PLATFORMS = [
    "binary_sensor",
    "button",
    "number",
    "select",
    "sensor",
    "switch",
]


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up Remko-MQTT integration."""
    _LOGGER.info("Set up Remko-MQTT integration")
    hass.data.setdefault(DOMAIN, RemkoWorker(hass))
    return True


def _migrate_heating_target(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Replace this pump's heating water number with a read-only sensor."""
    registry = er.async_get(hass)
    unique_id = f"{entry.data[CONF_ID]}_heat_water_temp_req"
    number_id = registry.async_get_entity_id("number", DOMAIN, unique_id)
    if not number_id:
        return

    number = registry.async_get(number_id)
    if not number or number.config_entry_id != entry.entry_id:
        return

    # Leave an existing sensor's settings intact on retry.
    sensor_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
    if sensor_id:
        existing = registry.async_get(sensor_id)
        if not existing or existing.config_entry_id != entry.entry_id:
            return
    else:
        sensor = registry.async_get_or_create(
            "sensor",
            DOMAIN,
            unique_id,
            config_entry=entry,
            device_id=number.device_id,
            suggested_object_id=number_id.split(".", 1)[1],
            disabled_by=number.disabled_by,
            hidden_by=number.hidden_by,
        )
        registry.async_update_entity(
            sensor.entity_id,
            name=number.name,
            icon=number.icon,
            area_id=number.area_id,
            labels=number.labels,
        )
    registry.async_remove(number_id)


async def async_migrate_entry(hass: HomeAssistant, config_entry: ConfigEntry) -> bool:
    """Migrate configuration entry if needed."""
    if config_entry.version != ENTITY_VER:
        _LOGGER.debug(
            "Migrating config entry %s from version %s to version %s",
            config_entry.entry_id,
            config_entry.version,
            ENTITY_VER,
        )
        ent_reg = er.async_get(hass)
        entry_entities = er.async_entries_for_config_entry(
            ent_reg, config_entry.entry_id
        )

        removed_count = 0
        for entity_entry in list(entry_entities):
            ent_reg.async_remove(entity_entry.entity_id)
            removed_count += 1

        _LOGGER.info(
            "Removed %s entity registry entries during migration to entity_ver=%s",
            removed_count,
            ENTITY_VER,
        )

        hass.config_entries.async_update_entry(config_entry, version=ENTITY_VER)

    if config_entry.version == ENTITY_VER and config_entry.minor_version < 2:
        _migrate_heating_target(hass, config_entry)
        hass.config_entries.async_update_entry(config_entry, minor_version=2)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up component from a config entry."""
    _LOGGER.info("Set up Remko-MQTT integration entry %s", entry.data[CONF_ID])

    # One common RemkoWorker serves all HeatPump objects
    worker = hass.data.setdefault(DOMAIN, RemkoWorker(hass))

    # add new heatpump to worker
    heatpump = await worker.add_entry(entry)

    # Register update listener and ensure it is cleaned up on unload
    unload_update_listener = entry.add_update_listener(reload_entry)
    entry.async_on_unload(unload_update_listener)

    async def handle_hass_started(_event: Event) -> None:
        await heatpump.setup_mqtt()

    # Load the platforms for heatpump
    await hass.config_entries.async_forward_entry_setups(entry, PLATFORMS)

    if hass.is_running:
        # Immediately start MQTT setup if HA already running
        await heatpump.setup_mqtt()
    else:
        # Wait for hass to start and then setup mqtt
        hass.bus.async_listen_once(EVENT_HOMEASSISTANT_STARTED, handle_hass_started)

    async def handle_update_timeprogram(service_call):
        try:
            entity_id = service_call.data.get("entity_id")
            timeprogram = service_call.data.get("timeprogram")

            if not entity_id or not timeprogram:
                _LOGGER.error("Missing data")
                return

            entity = hass.states.get(entity_id)
            if not entity:
                _LOGGER.error("Entity not found: %s", entity_id)
                return

            new_attrs = dict(entity.attributes)
            new_attrs["timeprogram"] = timeprogram

            event_name = f"{DOMAIN}_timeprogram_updated"

            hass.bus.async_fire(
                event_name,
                {
                    "entity_id": entity_id,
                    "timeprogram": timeprogram,
                    "attributes": new_attrs,
                },
            )

        except Exception:
            _LOGGER.exception("Error handling update_timeprogram service")

    # Registriere den Custom Service
    hass.services.async_register(
        DOMAIN, "update_timeprogram", handle_update_timeprogram, schema=None
    )

    _LOGGER.info("Registered service: %s.update_timeprogram", DOMAIN)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        worker: RemkoWorker = hass.data[DOMAIN]
        worker.remove_entry(entry)
        if worker.is_idle():
            # also remove worker if not used by any entry any more
            hass.data.pop(DOMAIN, None)

    return unload_ok


async def reload_entry(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Reload config entry when options change."""
    if DOMAIN in hass.data:
        await hass.config_entries.async_reload(entry.entry_id)


class RemkoWorker:
    """Worker object. Stored in hass.data."""

    def __init__(self, hass: HomeAssistant) -> None:
        """Initialize the instance."""
        self._hass = hass
        self._heatpumps: dict[str, Any] = {}
        self._worker = True

    @property
    def worker(self) -> bool:
        """Return worker status."""
        return self._worker

    @property
    def heatpumps(self) -> dict:
        """Return all heat pump instances."""
        return self._heatpumps

    def get_heatpump(self, heatpump_id: str) -> HeatPump | None:
        """Return heat pump instance by ID."""
        return self._heatpumps.get(heatpump_id)

    async def add_entry(self, config_entry: ConfigEntry) -> HeatPump:
        """Add entry and create HeatPump instance."""
        heatpump = HeatPump(self._hass, config_entry)
        await heatpump.update_config(config_entry)
        self._heatpumps[config_entry.data[CONF_ID]] = heatpump
        self._hass.bus.async_fire(
            f"{DOMAIN}_changed",
            {"action": "add", "heatpump": config_entry.data[CONF_ID]},
        )
        return heatpump

    def remove_entry(self, config_entry: ConfigEntry) -> None:
        """Remove entry if present."""
        self._hass.bus.async_fire(
            f"{DOMAIN}_changed",
            {"action": "remove", "heatpump": config_entry.data[CONF_ID]},
        )
        # pop safely to avoid KeyError
        self._heatpumps.pop(config_entry.data[CONF_ID], None)

    async def update_heatpump_entry(self, config_entry: ConfigEntry) -> None:
        """Update heatpump configuration and restart MQTT setup."""
        hp = self._heatpumps.get(config_entry.data[CONF_ID])
        if not hp:
            return
        await hp.update_config(config_entry)
        await hp.setup_mqtt()

    def is_idle(self) -> bool:
        """Return whether the worker has no active heat pumps."""
        return not bool(self._heatpumps)
