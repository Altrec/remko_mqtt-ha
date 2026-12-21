"""Remko MQTT heat pump main code."""

from collections.abc import Callable
from datetime import timedelta
import json
import logging
import time
from typing import Any

from homeassistant.components import mqtt
from homeassistant.config_entries import ConfigEntry
from homeassistant.core import HomeAssistant
from homeassistant.exceptions import HomeAssistantError
from homeassistant.helpers import entity_registry as er
from homeassistant.helpers.event import async_track_time_interval

from .const import CONF_FREQ, CONF_ID, CONF_MODEL, CONF_MQTT_NODE, DOMAIN
from .remko_regs import (
    FIELD_ACTION,
    FIELD_FACTOR,
    FIELD_REGID,
    FIELD_REGTYPE,
    get_remko_regs,
)
from .timeprogram_converter import RemkoTimeProgramConverter

_LOGGER = logging.getLogger(__name__)

CONF_ENABLED_GROUPS = "enabled_groups"
DEFAULT_MODEL = "WKF"

# Constants
_KEEP_ALIVE_INTERVAL = 30  # seconds
_WATCHDOG_TIMEOUT = 300  # 5 minutes
_WATCHDOG_CHECK_INTERVAL = timedelta(minutes=1)


class ToggleSwitch:
    """One feedback register and an action triggered by a change of bit."""

    def __init__(self, state_id: str, action_id: str) -> None:
        self.state_id = state_id
        self.action_id = action_id
        self.sample_time = 0.0
        self.pending: tuple[bool, bool] | None = None
        self.sent_at = 0.0

    def update(self, values: dict, state: dict) -> None:
        """Only accept both bits from the same live snapshot."""
        if self.state_id not in values and self.action_id not in values:
            return
        previous = state[self.state_id], state[self.action_id]
        for key in (self.state_id, self.action_id):
            value = values.get(key)
            if isinstance(value, str):
                value = value.strip()
            state[key] = value == "01" if value in ("00", "01") else None
        self.sample_time = time.monotonic()
        pair = state[self.state_id], state[self.action_id]
        if None in pair:
            return
        # Another controller may change the bit before feedback catches up.
        if self.pending is None and previous == (pair[0], not pair[1]):
            self.pending = not pair[0], pair[1]
            self.sent_at = self.sample_time
        if pair == self.pending or self.sample_time - self.sent_at >= 15:
            self.pending = None

    def command(self, desired: bool, state: dict) -> int | None:
        """Reserve one edge before yielding to the MQTT publisher."""
        active, bit = state[self.state_id], state[self.action_id]
        if (
            None in (active, bit)
            or time.monotonic() - self.sample_time > _WATCHDOG_TIMEOUT
        ):
            raise HomeAssistantError("No current toggle switch feedback")
        if self.pending is not None:
            if desired == self.pending[0]:
                return None
            raise HomeAssistantError("Waiting for toggle switch feedback")
        if active == desired:
            return None
        self.pending = desired, not bit
        self.sent_at = time.monotonic()
        return int(not bit)


class HeatPump:
    """MQTT interface for Remko heat pump systems."""

    def __init__(self, hass: HomeAssistant, entry: ConfigEntry) -> None:
        """Initialize heat pump instance."""
        self._hass = hass
        self._entry = entry

        self._domain = DOMAIN
        self._id = entry.data.get(CONF_ID) or entry.entry_id

        self._model = DEFAULT_MODEL
        self._freq = 60
        self._remko_reg: dict[str, dict[str, Any]] = {}

        self._mqtt_base = ""
        self._data_topic = ""
        self._cmd_topic = ""

        self._reg_name: dict[str, str] = {}
        self._hpstate: dict[str, Any] = {}
        self._reg_time: dict[str, float] = {}

        self._active_regs: list[int] = [5001]

        self._unsub_data: Callable[[], None] | None = None
        self._unsub_cmd: Callable[[], None] | None = None
        self._watchdog_unsub: Callable[[], None] | None = None

        self._last_time = time.time()
        self._keep_alive_delay = time.time() - _KEEP_ALIVE_INTERVAL

        self._apply_entry_config(entry)

    # --- Public Properties ---

    @property
    def id(self) -> str:
        """Return the heat pump unique ID."""
        return self._id

    @property
    def domain(self) -> str:
        """Return the integration domain."""
        return self._domain

    @property
    def model(self) -> str:
        """Return the heat pump model."""
        return self._model

    @property
    def hpstate(self) -> dict[str, Any]:
        """Return current heat pump state."""
        return self._hpstate

    # --- Internal & Public Methods ---

    def _effective_groups(self, entry: ConfigEntry) -> list[str]:
        """Return configured optional entity groups."""
        raw = entry.options.get(
            CONF_ENABLED_GROUPS,
            entry.data.get(CONF_ENABLED_GROUPS, []),
        )
        return [g for g in raw if isinstance(g, str)]

    def _apply_entry_config(self, entry: ConfigEntry) -> None:
        """Apply config entry values, register set, and lookup tables."""
        self._entry = entry
        self._model = entry.options.get(
            CONF_MODEL, entry.data.get(CONF_MODEL, DEFAULT_MODEL)
        )
        self._freq = entry.options.get(CONF_FREQ, entry.data.get(CONF_FREQ, 60))

        mqtt_node = str(
            entry.options.get(CONF_MQTT_NODE, entry.data.get(CONF_MQTT_NODE, ""))
        ).rstrip("/")
        self._mqtt_base = f"{mqtt_node}/SMTID/"
        self._data_topic = f"{self._mqtt_base}HOST2CLIENT"
        self._cmd_topic = f"{self._mqtt_base}CLIENT2HOST"

        enabled_groups = self._effective_groups(entry)
        self._remko_reg = get_remko_regs(self._model, enabled_groups=enabled_groups)

        previous_state = self._hpstate
        self._reg_name.clear()
        self._build_reverse_lookup()
        # The first keep-alive can precede the next entity registry scan.
        self._active_regs = [
            code for code in self._active_regs if str(code) in self._reg_name
        ]
        self._hpstate = {
            reg_id: (
                None
                if previous_state.get(reg_id) == "unknown"
                else previous_state.get(reg_id)
            )
            for reg_id in self._reg_name
        }
        # A reconfigured pump needs fresh feedback before accepting a toggle.
        for toggle in set(self._toggles.values()):
            self._hpstate[toggle.state_id] = self._hpstate[toggle.action_id] = None
        self._reg_time = {
            reg_id: ts
            for reg_id, ts in self._reg_time.items()
            if reg_id in self._reg_name
        }

    def _build_reverse_lookup(self) -> None:
        """Build reverse lookup dictionary for register mapping."""
        self._toggles: dict[str, ToggleSwitch] = {}
        for name, data in self._remko_reg.items():
            reg_id = str(data[FIELD_REGID])
            self._reg_name[reg_id] = name
            if data[FIELD_REGTYPE] == "toggle_switch":
                action = data[FIELD_ACTION]
                toggle = ToggleSwitch(
                    data[FIELD_REGID], self._remko_reg[action][FIELD_REGID]
                )
                self._toggles[name] = self._toggles[action] = toggle

    async def build_query_list(self, hass: HomeAssistant) -> None:
        """Check entity registry for entity state (enabled/disabled) and build query list."""
        ent_reg = er.async_get(hass)
        current_active_regs: list[int] = []

        entries = er.async_entries_for_config_entry(ent_reg, self._entry.entry_id)

        for entry in entries:
            if not entry.disabled:
                name = entry.unique_id.removeprefix(f"{self.id}_")
                if toggle := self._toggles.get(name):
                    current_active_regs.extend(
                        (int(toggle.state_id), int(toggle.action_id))
                    )
                    continue
                state_obj = hass.states.get(entry.entity_id)
                if state_obj:
                    remko_code = state_obj.attributes.get("remko_code")
                    if remko_code is not None:
                        try:
                            code_int = int(remko_code)
                        except ValueError, TypeError:
                            continue
                        if str(code_int) in self._reg_name:
                            current_active_regs.append(code_int)

        current_active_regs = sorted(set(current_active_regs))

        if current_active_regs != self._active_regs:
            _LOGGER.info("[%s] Build new Remko query list", self._id)
            self._active_regs = current_active_regs
            if self._active_regs:
                await self.mqtt_keep_alive()

    async def message_received(self, message) -> None:
        """Handle new MQTT messages."""
        _LOGGER.debug("[%s] MQTT message received: topic=%s", self._id, message.topic)
        try:
            await self._process_message(message)
        except ValueError, TypeError:
            _LOGGER.error(
                "MQTT payload could not be parsed as JSON: %s", message.payload
            )

    async def _process_message(self, message) -> None:
        """Process MQTT message by topic."""
        if message.topic == self._cmd_topic:
            if "CLIENT_ID" in str(message.payload):
                _LOGGER.debug(
                    "Message from other client, delaying query_list for 30 seconds"
                )
                self._keep_alive_delay = time.time()
                return

        if message.topic == self._data_topic:
            self._last_time = time.time()
            payload_obj = json.loads(str(message.payload).strip())
            json_dict = (
                payload_obj.get("values", {}) if isinstance(payload_obj, dict) else {}
            )

            if not message.retain:
                for toggle in set(self._toggles.values()):
                    toggle.update(json_dict, self._hpstate)

            for register_id, value in json_dict.items():
                reg_id_str = str(register_id)
                if reg_id_str in self._reg_name:
                    if value is None or (
                        isinstance(value, str) and value.strip() == ""
                    ):
                        _LOGGER.debug(
                            "Skipping empty value for register %s", reg_id_str
                        )
                        continue
                    self._update_hpstate(reg_id_str, value)

            active_regs_str = {str(reg) for reg in self._active_regs}
            received_regs_str = {str(reg) for reg in json_dict}

            if active_regs_str and not active_regs_str.issubset(received_regs_str):
                _LOGGER.debug("Missing registries in MQTT message, sending keep-alive")
                await self.mqtt_keep_alive()

            self._hass.bus.async_fire(f"{self._domain}_{self._id}_msg_rec_event", {})

    def _update_hpstate(self, reg_id: str, value: Any) -> None:
        """Update heat pump state with converted register value."""
        _LOGGER.debug("[%s] Register %s: %s", self._id, reg_id, value)
        reg_meta = self._remko_reg.get(self._reg_name[reg_id])
        if not reg_meta:
            return

        reg_type = reg_meta[FIELD_REGTYPE]
        value_str = str(value).strip()

        try:
            if reg_type == "switch":
                self._hpstate[reg_id] = int(value_str, 16) > 0
            elif reg_type == "timeprogram":
                self._hpstate[reg_id] = RemkoTimeProgramConverter.hex_to_timeprogram(
                    value_str
                )
            elif reg_type == "sensor_el":
                if (
                    reg_id not in self._reg_time
                    or time.time() - self._reg_time[reg_id] > self._freq
                ):
                    self._reg_time[reg_id] = time.time()
                    self._hpstate[reg_id] = int(value_str, 16) * 100
            elif reg_type in (
                "sensor_en",
                "sensor_counter",
                "sensor_freq",
                "sensor_num",
                "sensor_percent_inp",
            ):
                if (
                    reg_id not in self._reg_time
                    or time.time() - self._reg_time[reg_id] > self._freq
                ):
                    self._reg_time[reg_id] = time.time()
                    factor = reg_meta.get(FIELD_FACTOR)
                    if factor == "" or factor is None:
                        factor = 1
                    self._hpstate[reg_id] = int(value_str, 16) * factor
            elif reg_type in ("sensor_temp", "sensor_temp_inp"):
                if (
                    reg_id not in self._reg_time
                    or time.time() - self._reg_time[reg_id] > self._freq
                ):
                    self._reg_time[reg_id] = time.time()
                    raw = int(value_str, 16)
                    self._hpstate[reg_id] = (
                        raw - 0x10000 if raw >= 0x8000 else raw
                    ) / 10.0
            elif reg_type in ("sensor_mode", "select_input"):
                self._hpstate[reg_id] = int(value_str, 16)
            elif reg_type == "binary_sensor":
                self._hpstate[reg_id] = f"{int(value_str, 16):02X}"
            elif reg_type == "sensor_err":
                raw = int(value_str, 16)
                self._hpstate[reg_id] = "0" if raw == 0 else f"E{raw:02d}"
        except (ValueError, TypeError) as err:
            _LOGGER.warning(
                "[%s] Failed to parse register %s (%s) value %r: %s",
                self._id,
                reg_id,
                reg_type,
                value,
                err,
            )

    async def setup_mqtt(self) -> None:
        """Initialize MQTT subscriptions and watchdog."""
        await self.remove_mqtt()

        self._unsub_data = await mqtt.async_subscribe(
            self._hass,
            self._data_topic,
            self.message_received,
        )
        self._unsub_cmd = await mqtt.async_subscribe(
            self._hass,
            self._cmd_topic,
            self.message_received,
        )

        self.watchdog()

        self._hass.bus.async_fire(f"{self._domain}_{self._id}_msg_rec_event", {})

    async def remove_mqtt(self) -> None:
        """Remove all MQTT subscriptions and timers."""
        unsubs = [self._unsub_data, self._unsub_cmd, self._watchdog_unsub]
        for unsub in unsubs:
            if unsub is not None:
                try:
                    unsub()
                except (RuntimeError, ValueError) as e:
                    _LOGGER.debug("Error unsubscribing: %s", e)

        self._unsub_data = None
        self._unsub_cmd = None
        self._watchdog_unsub = None

    async def update_config(self, entry: ConfigEntry) -> None:
        """Update configuration from config entry."""
        self._apply_entry_config(entry)

        _LOGGER.debug(
            "Heat pump %s configured with MQTT base: %s, model: %s",
            self._id,
            self._mqtt_base,
            self._model,
        )

        await self.setup_mqtt()
        await self.mqtt_keep_alive()

    async def async_reset(self) -> bool:
        """Reset heat pump to default state."""
        return True

    def get_value(self, item: str) -> Any:
        """Get value for sensor."""
        res = self._hpstate.get(item)
        _LOGGER.debug("get_value(%s)=%s", item, res)
        return res

    def update_state(self, command: str, state_command: str) -> None:
        """Send MQTT message to heat pump."""
        _LOGGER.debug("update_state: %s %s", command, state_command)

    async def send_mqtt_reg(self, reg_name: str, value: Any) -> None:
        """Send register value to heat pump via MQTT."""
        if value is None:
            _LOGGER.error("Cannot send register - value is None: %s", reg_name)
            return

        reg_meta = self._remko_reg.get(reg_name)
        if not reg_meta:
            _LOGGER.error("Unknown register name: %s", reg_name)
            return

        reg_id = str(reg_meta[FIELD_REGID])
        reg_type = reg_meta[FIELD_REGTYPE]
        if reg_id not in self._reg_name:
            _LOGGER.error("Unknown register: %s", reg_id)
            return

        _LOGGER.debug("Sending register: %s (type: %s)", reg_id, reg_type)

        if toggle := self._toggles.get(reg_name):
            # An action button always requests ON. Switches supply the target.
            desired = reg_id == toggle.action_id or bool(value)
            value = toggle.command(desired, self._hpstate)
            if value is None:
                return
            reg_id = toggle.action_id
            reg_name = self._reg_name[reg_id]
            reg_type = self._remko_reg[reg_name][FIELD_REGTYPE]

        payload = self._build_mqtt_payload(reg_id, reg_type, reg_name, value)

        _LOGGER.debug("MQTT topic: %s, payload: %s", self._cmd_topic, payload)

        await mqtt.async_publish(
            self._hass, self._cmd_topic, payload, qos=2, retain=False
        )

    def _build_mqtt_payload(
        self, reg_id: str, reg_type: str, reg_name: str, value: Any
    ) -> str:
        """Build MQTT payload based on reg_type."""
        if reg_type == "timeprogram":
            return json.dumps({"values": {reg_id: value}})
        if reg_type == "sensor_temp_inp":
            hex_str = f"{round(value * 10) & 0xFFFF:04X}"
            return json.dumps({"values": {reg_id: hex_str}})
        if reg_type == "sensor_percent_inp":
            hex_str = f"{round(value) & 0xFFFF:04X}"
            return json.dumps({"values": {reg_id: hex_str}})
        if reg_type == "select_input":
            int_value = int(value) + (1 if reg_name == "main_mode" else 0)
            return json.dumps({"values": {reg_id: str(int_value).zfill(2)}})
        if reg_type in ("switch", "action"):
            hex_str = hex(int(value))[2:].zfill(2)
            return json.dumps({"values": {reg_id: hex_str}})

        return json.dumps({"values": {reg_id: value}})

    async def mqtt_keep_alive(self) -> None:
        """Send keep-alive message to heat pump."""
        if time.time() - self._keep_alive_delay < _KEEP_ALIVE_INTERVAL:
            return

        self._keep_alive_delay = time.time()
        query_list = (
            [int(act) for act in self._active_regs] if self._active_regs else []
        )

        payload = json.dumps(
            {
                "FORCE_RESPONSE": True,
                "query_list": query_list,
            }
        )

        _LOGGER.debug("Sending keep-alive message to heat pump")

        await mqtt.async_publish(
            self._hass, self._cmd_topic, payload, qos=2, retain=False
        )

    def watchdog(self) -> None:
        """Monitor MQTT connection, trigger keep-alive when needed and check for entity registry changes."""

        async def _check(now) -> None:
            """Check if keep-alive is needed."""
            if time.time() - self._last_time >= _WATCHDOG_TIMEOUT:
                _LOGGER.debug("No MQTT message for 5 minutes, triggering keep-alive")
                await self.mqtt_keep_alive()

            await self.build_query_list(self._hass)

        self._watchdog_unsub = async_track_time_interval(
            self._hass, _check, _WATCHDOG_CHECK_INTERVAL
        )
