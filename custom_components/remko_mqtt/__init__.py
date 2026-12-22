"""Remko MQTT custom integration."""

import logging
from typing import Any

from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EVENT_HOMEASSISTANT_STARTED
from homeassistant.core import Event, HomeAssistant
from homeassistant.helpers import entity_registry as er

from .const import CONF_ID, CONF_MODEL, DOMAIN, ENTITY_VER
from .heatpump import HeatPump
from .remko_regs import GROUP_CORE, get_remko_regs

_LOGGER = logging.getLogger(__name__)

CONF_ENABLED_GROUPS = "enabled_groups"
SERVICE_UPDATE_TIMEPROGRAM = "update_timeprogram"

PLATFORMS = [
    "binary_sensor",
    "button",
    "number",
    "select",
    "sensor",
    "switch",
]


def _entry_key(entry: ConfigEntry) -> str:
    """Return a stable worker key for the config entry."""
    return entry.data.get(CONF_ID) or entry.entry_id


def _effective_groups(entry: ConfigEntry) -> set[str]:
    """Return active register groups including always-on core."""
    raw_groups = entry.options.get(
        CONF_ENABLED_GROUPS,
        entry.data.get(CONF_ENABLED_GROUPS, []),
    )
    groups = {g for g in raw_groups if isinstance(g, str)}
    groups.add(GROUP_CORE)
    return groups


def _expected_unique_ids(entry: ConfigEntry) -> set[str]:
    """Compute expected entity unique_ids for the entry's model and active groups."""
    model = entry.options.get(CONF_MODEL, entry.data.get(CONF_MODEL))
    entry_id_prefix = entry.data.get(CONF_ID, entry.entry_id)
    groups = _effective_groups(entry)

    try:
        regs = get_remko_regs(model, enabled_groups=groups)
    except TypeError:
        regs = get_remko_regs(model)

    return {f"{entry_id_prefix}_{reg_key}" for reg_key in regs}


async def _async_prune_stale_entities(
    hass: HomeAssistant,
    entry: ConfigEntry,
    active_unique_ids: set[str],
) -> int:
    """Remove entity registry entries that are no longer active."""
    if not active_unique_ids:
        _LOGGER.debug(
            "Skipping entity pruning for entry %s because active_unique_ids is empty",
            entry.entry_id,
        )
        return 0

    ent_reg = er.async_get(hass)
    removed = 0
    for entity_entry in list(
        er.async_entries_for_config_entry(ent_reg, entry.entry_id)
    ):
        if entity_entry.unique_id not in active_unique_ids:
            ent_reg.async_remove(entity_entry.entity_id)
            removed += 1

    if removed:
        _LOGGER.info(
            "Pruned %s stale entities for config entry %s",
            removed,
            entry.entry_id,
        )
    return removed


async def async_setup(hass: HomeAssistant, config: dict) -> bool:
    """Set up Remko-MQTT integration."""
    _LOGGER.info("Set up Remko-MQTT integration")
    hass.data.setdefault(DOMAIN, RemkoWorker(hass))
    return True


def _migrate_heating_target(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Replace this pump's heating water number with a read-only sensor."""
    registry = er.async_get(hass)
    prefix = _entry_key(entry)
    unique_id = f"{prefix}_heat_water_temp_req"

    # Prefer the grouped number if an older ungrouped entry also survives.
    numbers = []
    for key in (f"{prefix}_hc1_heat_water_temp_req", unique_id):
        number_id = registry.async_get_entity_id("number", DOMAIN, key)
        if number_id:
            number = registry.async_get(number_id)
            if number and number.config_entry_id == entry.entry_id:
                numbers.append(number)
    if not numbers:
        return

    sensor_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
    if sensor_id:
        # Keep existing sensor preferences. Do not let pruning discard a
        # pending migration if another entry owns the destination.
        existing = registry.async_get(sensor_id)
        if not existing or existing.config_entry_id != entry.entry_id:
            raise ValueError(f"Conflicting registry entry for {sensor_id}")
    else:
        source = numbers[0]
        sensor = registry.async_get_or_create(
            "sensor",
            DOMAIN,
            unique_id,
            config_entry=entry,
            device_id=source.device_id,
            suggested_object_id=source.entity_id.split(".", 1)[1],
            disabled_by=source.disabled_by,
            hidden_by=source.hidden_by,
        )
        try:
            registry.async_update_entity(
                sensor.entity_id,
                name=source.name,
                icon=source.icon,
                area_id=source.area_id,
                labels=source.labels,
            )
        except Exception:
            # Retry from the original number, not a partially copied sensor.
            registry.async_remove(sensor.entity_id)
            raise

    for number in numbers:
        registry.async_remove(number.entity_id)


def _migrate_heating_actual(hass: HomeAssistant, entry: ConfigEntry) -> None:
    """Restore the original sensor key before HC1 registry pruning."""
    registry = er.async_get(hass)
    prefix = _entry_key(entry)
    old_id = registry.async_get_entity_id(
        "sensor", DOMAIN, f"{prefix}_hc1_heating_actual_temp"
    )
    if not old_id:
        return
    source = registry.async_get(old_id)
    if not source or source.config_entry_id != entry.entry_id:
        return

    unique_id = f"{prefix}_heating_actual_temp"
    existing_id = registry.async_get_entity_id("sensor", DOMAIN, unique_id)
    if existing_id:
        existing = registry.async_get(existing_id)
        if not existing or existing.config_entry_id != entry.entry_id:
            raise ValueError(f"Conflicting registry entry for {existing_id}")
        # Keep the original sensor. Normal pruning removes the HC1 duplicate.
        return

    registry.async_update_entity(old_id, new_unique_id=unique_id)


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

    if config_entry.version == ENTITY_VER and config_entry.minor_version < 3:
        if config_entry.minor_version < 2:
            _migrate_heating_target(hass, config_entry)
        _migrate_heating_actual(hass, config_entry)
        hass.config_entries.async_update_entry(config_entry, minor_version=3)
    return True


async def async_setup_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Set up component from a config entry."""
    entry_label = _entry_key(entry)
    _LOGGER.info("Set up Remko-MQTT integration entry %s", entry_label)

    # One common RemkoWorker serves all HeatPump objects
    worker: RemkoWorker = hass.data.setdefault(DOMAIN, RemkoWorker(hass))

    # Prune entities from deselected groups before forwarding platform setups
    try:
        expected_ids = _expected_unique_ids(entry)
        await _async_prune_stale_entities(hass, entry, expected_ids)
    except Exception:
        _LOGGER.exception(
            "Failed to prune stale entities for entry %s; continuing setup",
            entry.entry_id,
        )

    # Add new heatpump to worker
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
        # Wait for hass to start and clean up listener on early unload
        remove_start_listener = hass.bus.async_listen_once(
            EVENT_HOMEASSISTANT_STARTED, handle_hass_started
        )
        entry.async_on_unload(remove_start_listener)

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

    if not hass.services.has_service(DOMAIN, SERVICE_UPDATE_TIMEPROGRAM):
        hass.services.async_register(
            DOMAIN,
            SERVICE_UPDATE_TIMEPROGRAM,
            handle_update_timeprogram,
            schema=None,
        )
        _LOGGER.info("Registered service: %s.%s", DOMAIN, SERVICE_UPDATE_TIMEPROGRAM)

    return True


async def async_unload_entry(hass: HomeAssistant, entry: ConfigEntry) -> bool:
    """Unload a config entry."""
    unload_ok = await hass.config_entries.async_unload_platforms(entry, PLATFORMS)
    if unload_ok:
        worker: RemkoWorker | None = hass.data.get(DOMAIN)
        if isinstance(worker, RemkoWorker):
            worker.remove_entry(entry)
            if worker.is_idle():
                if hass.services.has_service(DOMAIN, SERVICE_UPDATE_TIMEPROGRAM):
                    hass.services.async_remove(DOMAIN, SERVICE_UPDATE_TIMEPROGRAM)
                    _LOGGER.info(
                        "Removed service: %s.%s", DOMAIN, SERVICE_UPDATE_TIMEPROGRAM
                    )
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
        key = _entry_key(config_entry)
        heatpump = HeatPump(self._hass, config_entry)
        await heatpump.update_config(config_entry)
        self._heatpumps[key] = heatpump
        self._hass.bus.async_fire(
            f"{DOMAIN}_changed",
            {"action": "add", "heatpump": key},
        )
        return heatpump

    def remove_entry(self, config_entry: ConfigEntry) -> None:
        """Remove entry if present."""
        key = _entry_key(config_entry)
        self._hass.bus.async_fire(
            f"{DOMAIN}_changed",
            {"action": "remove", "heatpump": key},
        )
        self._heatpumps.pop(key, None)

    async def update_heatpump_entry(self, config_entry: ConfigEntry) -> None:
        """Update heatpump configuration and restart MQTT setup."""
        key = _entry_key(config_entry)
        hp = self._heatpumps.get(key)
        if not hp:
            return
        await hp.update_config(config_entry)
        await hp.setup_mqtt()

    def is_idle(self) -> bool:
        """Return whether the worker has no active heat pumps."""
        return not bool(self._heatpumps)
