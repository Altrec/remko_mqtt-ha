"""Verify WKF and WSP diagnostic entities and controller records without a live broker."""

import json
from datetime import UTC, datetime
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from homeassistant.components.binary_sensor import BinarySensorDeviceClass
from homeassistant.components.sensor import SensorDeviceClass
from homeassistant.const import EntityCategory

from custom_components import remko_mqtt as integration
from custom_components.remko_mqtt import binary_sensor, heatpump, sensor
from custom_components.remko_mqtt.const import (
    CONF_FREQ,
    CONF_ID,
    CONF_MODEL,
    CONF_MQTT_NODE,
    DOMAIN,
)
from custom_components.remko_mqtt.diagnostic import (
    DiagnosticEntity,
    RecordActive,
    RecordTimestamp,
)
from custom_components.remko_mqtt.remko_regs import (
    FIELD_REGID,
    FIELD_REGTYPE,
    GROUP_DIAGNOSTICS,
    REMKO_REGISTERS,
    WKF,
    WSP,
    get_remko_regs,
)

SHARED_CODES = {7109, 7156, 7206, 8101, 8132}
WSP_ONLY_CODES = {
    7103,
    7150,
    7246,
    7255,
    7258,
    7259,
    7260,
    7263,
    7264,
    7267,
    7269,
    7270,
    7271,
    7272,
    7278,
    7282,
    7285,
    7287,
    7288,
    7289,
    7321,
    7322,
    7325,
    7326,
    7332,
    8109,
}


class TestWSPDiagnostics(IsolatedAsyncioTestCase):
    """Cover both platforms, the wire format and the shared query list."""

    model = WSP
    expected_codes = SHARED_CODES | WSP_ONLY_CODES

    def setUp(self):
        """Create a config entry with mocked Home Assistant services."""
        self.hass = Mock()
        self.entry = SimpleNamespace(
            entry_id="test",
            options={integration.CONF_ENABLED_GROUPS: [GROUP_DIAGNOSTICS]},
            data={
                CONF_ID: "test",
                CONF_MODEL: self.model,
                CONF_MQTT_NODE: "test",
                CONF_FREQ: 60,
            },
        )
        self.pump = heatpump.HeatPump(self.hass, self.entry)
        self.hass.data = {DOMAIN: Mock(get_heatpump=Mock(return_value=self.pump))}
        self.records = {
            name: data[FIELD_REGID]
            for name, data in get_remko_regs(self.model, {GROUP_DIAGNOSTICS}).items()
            if data[FIELD_REGTYPE] in heatpump.RECORD_TYPES
        }

    async def test_platforms(self):
        """Both entities are opt-in and retain distinct, stable IDs."""
        entities = []
        for module in (binary_sensor, sensor):
            await module.async_setup_entry(self.hass, self.entry, entities.extend)
        records = [
            entity for entity in entities if isinstance(entity, DiagnosticEntity)
        ]
        self.assertEqual(len(records), 2 * len(self.expected_codes))
        self.assertEqual(
            len({entity._attr_unique_id for entity in records}),
            2 * len(self.expected_codes),
        )
        for entity in records:
            code = entity._attr_extra_state_attributes["remko_code"]
            key = f"fault_{code}"
            self.assertEqual(self.records[key], code)
            self.assertEqual(entity._attr_translation_key, f"diagnostic_{code}")
            self.assertEqual(entity._attr_extra_state_attributes, {"remko_code": code})
            self.assertEqual(entity._attr_entity_category, EntityCategory.DIAGNOSTIC)
            self.assertFalse(entity._attr_entity_registry_enabled_default)
            if isinstance(entity, RecordActive):
                expected = (
                    BinarySensorDeviceClass.RUNNING
                    if code == "8132"
                    else BinarySensorDeviceClass.PROBLEM
                )
                self.assertEqual(entity.device_class, expected)
                self.assertEqual(entity._attr_unique_id, f"test_{key}_active")
            else:
                self.assertEqual(entity._attr_device_class, SensorDeviceClass.TIMESTAMP)
                self.assertEqual(entity._attr_unique_id, f"test_{key}_changed")

    async def test_group_and_registry_cleanup(self):
        """Keep both IDs on reload, then remove both when Diagnostics is deselected."""
        pairs = {
            f"test_fault_{code}_{suffix}"
            for code in self.expected_codes
            for suffix in ("active", "changed")
        }
        core_id = "test_out_temp"
        rows = [
            SimpleNamespace(unique_id=uid, entity_id=uid) for uid in pairs | {core_id}
        ]
        with patch.object(integration, "er") as registry:
            registry.async_entries_for_config_entry.return_value = rows
            remove = registry.async_get.return_value.async_remove
            expected = integration._expected_unique_ids(self.entry)
            self.assertTrue(pairs <= expected)
            self.assertNotIn("test_fault_7109", expected)
            self.assertEqual(
                await integration._async_prune_stale_entities(
                    self.hass, self.entry, expected
                ),
                0,
            )
            remove.assert_not_called()

            self.entry.options[integration.CONF_ENABLED_GROUPS] = []
            expected = integration._expected_unique_ids(self.entry)
            self.assertEqual(
                await integration._async_prune_stale_entities(
                    self.hass, self.entry, expected
                ),
                len(pairs),
            )
            self.assertEqual({call.args[0] for call in remove.call_args_list}, pairs)

        entities = []
        for module in (binary_sensor, sensor):
            await module.async_setup_entry(self.hass, self.entry, entities.extend)
        self.assertFalse(any(isinstance(e, DiagnosticEntity) for e in entities))
        pump = heatpump.HeatPump(self.hass, self.entry)
        self.assertTrue(set(self.records.values()).isdisjoint(pump._reg_name))

    async def test_model_change(self):
        """Switching to WKF retains shared pairs only."""
        self.entry.options[CONF_MODEL] = WKF
        expected = integration._expected_unique_ids(self.entry)
        for code in SHARED_CODES | WSP_ONLY_CODES:
            for suffix in ("active", "changed"):
                self.assertEqual(
                    f"test_fault_{code}_{suffix}" in expected, code in SHARED_CODES
                )

    def test_registers(self):
        """Check ordering and the exact records available on this model."""
        ids = []
        for _, data, _, groups in REMKO_REGISTERS:
            if data[FIELD_REGTYPE] in heatpump.RECORD_TYPES:
                self.assertEqual(groups, {GROUP_DIAGNOSTICS})
                ids.append(int(data[FIELD_REGID]))
        self.assertEqual(ids, sorted(ids))
        self.assertEqual(
            {int(code) for code in self.records.values()}, self.expected_codes
        )
        for key, code in self.records.items():
            self.assertEqual(key, f"fault_{code}")
            self.pump._update_hpstate(code, f"00000001ABCD{int(code):04x}")
            self.assertEqual(
                self.pump.get_value(code), (True, datetime.fromtimestamp(1, UTC))
            )

    def test_decode(self):
        """A cleared record can retain a timestamp. Invalid records are unknown."""
        decode = heatpump.decode_record
        self.assertEqual(decode("7206", "0000000000000000"), (False, None))
        self.assertEqual(
            decode("7206", "6ADB5BAE00000000"),
            (False, datetime(2026, 10, 23, 13, 5, 50, tzinfo=UTC)),
        )
        self.assertEqual(decode("7206", "0000000000001C26"), (True, None))
        for value in (
            None,
            0,
            "unknown",
            "0000",
            "0" * 17,
            "0" * 15 + "z",
            "0" * 15 + " ",
            "0" * 12 + "1C27",
        ):
            self.assertIsNone(decode("7206", value))

    async def test_event_updates(self):
        """A cached initial sample, activation, clearance and malformed feedback."""
        key = "fault_7206"
        data = get_remko_regs(self.model, {GROUP_DIAGNOSTICS})[key]
        pair = [
            cls(self.pump, self.entry, key, data)
            for cls in (RecordActive, RecordTimestamp)
        ]
        active, stamp = pair
        self.pump._update_hpstate("7206", "0" * 16)
        for entity in pair:
            entity.hass = self.hass
            entity.async_on_remove = Mock()
            entity.async_write_ha_state = Mock()
            await entity.async_added_to_hass()
            entity.async_on_remove.assert_called_once()
        self.assertIs(active.is_on, False)
        self.assertIsNone(stamp.native_value)
        self.assertEqual(self.hass.bus.async_listen.call_count, 2)
        self.pump._active_regs = [7206]

        async def receive(value):
            await self.pump._process_message(
                SimpleNamespace(
                    topic=self.pump._data_topic,
                    payload=json.dumps({"values": {"7206": value}}),
                    retain=False,
                )
            )
            for call in self.hass.bus.async_listen.call_args_list:
                self.assertEqual(
                    call.args[0], self.hass.bus.async_fire.call_args.args[0]
                )
                call.args[1](Mock())

        await receive("0000000100001C26")
        self.assertTrue(active.is_on)
        self.assertEqual(stamp.native_value, datetime.fromtimestamp(1, UTC))
        await receive("0000000100001C26")
        active.async_write_ha_state.assert_called_once()
        await receive("0000000200000000")
        self.assertFalse(active.is_on)
        self.assertEqual(stamp.native_value, datetime.fromtimestamp(2, UTC))
        await receive("bad")
        self.assertIsNone(active.is_on)
        self.assertIsNone(stamp.native_value)

    async def test_query_list(self):
        """Either half of a pair requests one register, even with both enabled."""
        self.pump.mqtt_keep_alive = AsyncMock()
        entries = [
            SimpleNamespace(entity_id=domain + ".test", disabled=False)
            for domain in ("sensor", "binary_sensor")
        ]
        self.hass.states.get.return_value.attributes = {"remko_code": "7206"}
        with patch.object(heatpump, "er") as registry:
            registry.async_entries_for_config_entry.return_value = entries
            for first, second in [
                (False, False),
                (False, True),
                (True, False),
                (True, True),
            ]:
                entries[0].disabled = first
                entries[1].disabled = second
                await self.pump.build_query_list(self.hass)
                self.assertEqual(
                    self.pump._active_regs, [] if first and second else [7206]
                )

    def test_translations(self):
        """Both platforms have sorted and complete translations in every locale."""
        root = Path(heatpump.__file__).parent / "translations"
        for language in ("de", "en", "fr", "it", "nl", "pl"):
            entities = json.loads(
                (root / f"{language}.json").read_text(encoding="utf-8")
            )["entity"]
            for domain in ("binary_sensor", "sensor"):
                group = entities[domain]
                expected = {f"diagnostic_{code}" for code in self.records.values()}
                self.assertEqual(
                    [key for key in group if key in expected], sorted(expected)
                )
                for code in self.records.values():
                    name = group[f"diagnostic_{code}"]["name"]
                    self.assertTrue(name.strip())
                    if domain == "binary_sensor" and code != "8132":
                        self.assertTrue(name.endswith(f" (ID{code})"))
                    else:
                        self.assertNotRegex(name, r"\d{4}")


class TestWKFDiagnostics(TestWSPDiagnostics):
    model = WKF
    expected_codes = SHARED_CODES
