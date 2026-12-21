"""Event-driven diagnostic entities backed by a shared controller record."""

from datetime import datetime

from homeassistant.components.binary_sensor import (
    BinarySensorDeviceClass,
    BinarySensorEntity,
)
from homeassistant.components.sensor import SensorDeviceClass, SensorEntity
from homeassistant.config_entries import ConfigEntry
from homeassistant.const import EntityCategory
from homeassistant.core import Event, callback
from homeassistant.helpers.device_registry import DeviceEntryType
from homeassistant.helpers.entity import DeviceInfo, Entity

from .const import CONF_MODEL, CONF_NAME, DOMAIN
from .heatpump import DiagnosticRecord, HeatPump
from .remko_regs import (
    ACTIVE_SUFFIX,
    CHANGED_SUFFIX,
    FIELD_ACTIVE,
    FIELD_REGID,
    FIELD_REGTYPE,
)


class DiagnosticEntity(Entity):
    """Listen for a diagnostic record and expose its register for polling."""

    _attr_has_entity_name = True
    _attr_should_poll = False
    _attr_entity_category = EntityCategory.DIAGNOSTIC
    _suffix: str

    def __init__(
        self, pump: HeatPump, entry: ConfigEntry, name: str, data: dict
    ) -> None:
        """Attach this entity to the existing heat pump device."""
        self._pump = pump
        self._reg_id = data[FIELD_REGID]
        self._reg_type = data[FIELD_REGTYPE]
        # Keep the existing unique IDs for both faults and operating modes.
        self._attr_translation_key = f"diagnostic_{self._reg_id}"
        self._attr_unique_id = f"{pump.id}_{name}_{self._suffix}"
        self._attr_entity_registry_enabled_default = data[FIELD_ACTIVE]
        self._attr_device_info = DeviceInfo(
            identifiers={(DOMAIN, pump.id)},
            name=entry.data.get(CONF_NAME, "Remko MQTT"),
            manufacturer="Remko",
            model=entry.data.get(CONF_MODEL, pump.model),
            entry_type=DeviceEntryType.SERVICE,
        )
        self._attr_extra_state_attributes = {"remko_code": self._reg_id}
        self._record: DiagnosticRecord | None = None

    def _read_record(self) -> DiagnosticRecord | None:
        """Ignore the cache's initial unknown marker."""
        value = self._pump.get_value(self._reg_id)
        return value if isinstance(value, DiagnosticRecord) else None

    async def async_added_to_hass(self) -> None:
        """Subscribe to the existing event and load any earlier sample."""
        await super().async_added_to_hass()
        event = f"{self._pump.domain}_{self._pump.id}_msg_rec_event"
        self.async_on_remove(self.hass.bus.async_listen(event, self._refresh))
        self._record = self._read_record()

    @callback
    def _refresh(self, event: Event) -> None:
        """Publish changes, including loss of a valid reading."""
        record = self._read_record()
        if record != self._record:
            self._record = record
            self.async_write_ha_state()


class RecordActive(DiagnosticEntity, BinarySensorEntity):
    """Indicate an active problem or operating mode."""

    _suffix = ACTIVE_SUFFIX

    @property
    def device_class(self) -> BinarySensorDeviceClass:
        """Distinguish normal modes from faults."""
        if self._reg_type == "mode_record":
            return BinarySensorDeviceClass.RUNNING
        return BinarySensorDeviceClass.PROBLEM

    @property
    def is_on(self) -> bool | None:
        """Return the controller's current indication."""
        return self._record.active if self._record else None


class RecordTimestamp(DiagnosticEntity, SensorEntity):
    """Expose the last controller transition, including clearance."""

    _suffix = CHANGED_SUFFIX
    _attr_device_class = SensorDeviceClass.TIMESTAMP

    @property
    def native_value(self) -> datetime | None:
        """Return the controller timestamp when present."""
        return self._record.changed if self._record else None
