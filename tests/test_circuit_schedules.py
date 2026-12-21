"""Check heating circuit time programs without a live broker."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from custom_components import remko_mqtt as integration
from custom_components.remko_mqtt import select, sensor
from custom_components.remko_mqtt.const import CONF_ID, CONF_MODEL, DOMAIN
from custom_components.remko_mqtt.heatpump import HeatPump
from custom_components.remko_mqtt.remko_regs import ALL, GROUP_SCHEDULES
from custom_components.remko_mqtt.timeprogram_converter import RemkoTimeProgramConverter

# Function, program A, B and C in profile order.
CIRCUITS = {
    "hc0": ("2149", "1785", "1941", "1942"),
    "hc1": ("2150", "1784", "1943", "1944"),
    "hc2": ("2153", "2194", "2195", "2196"),
    "hc3": ("2154", "1559", "1558", "1077"),
    "hc4": ("2155", "2108", "2110", "2112"),
}
PROGRAMS = {
    f"timeprogram_{group}_{letter}": code
    for group, codes in CIRCUITS.items()
    for letter, code in zip("abc", codes[1:], strict=True)
}


def entry_for(model, groups):
    """Select the supplied optional groups."""
    return SimpleNamespace(
        entry_id="test",
        data={CONF_ID: "pump", CONF_MODEL: model},
        options={"enabled_groups": list(groups)},
    )


async def discover(model, groups, platform):
    """Build the platform's entities with a simulated pump."""
    entry = entry_for(model, groups)
    hass = Mock()
    pump = HeatPump(hass, entry)
    pump.send_mqtt_reg = AsyncMock()
    hass.data = {DOMAIN: Mock(get_heatpump=Mock(return_value=pump))}
    entities = []
    await platform.async_setup_entry(hass, entry, entities.extend)
    return pump, {item._attr_translation_key: item for item in entities}


class CircuitScheduleTests(IsolatedAsyncioTestCase):
    """Verify group boundaries, registration and MQTT routing on both models."""

    async def test_schedule_events(self):
        """Only the targeted schedule should receive a weekly update."""
        week = {"mon": {"timeslots": [{"start": "21:15", "stop": "24:00", "on": True}]}}
        for model in ALL:
            pump, entities = await discover(model, [GROUP_SCHEDULES], sensor)
            for name in PROGRAMS:
                item = entities[name]
                item.entity_id = f"sensor.{name}"
                item.async_write_ha_state = Mock()
                self.assertFalse(item._attr_entity_registry_enabled_default)
            for name, code in PROGRAMS.items():
                with self.subTest(model=model, program=name):
                    self.assertEqual(pump._reg_name[code], name)
                    event = SimpleNamespace(
                        data={
                            "entity_id": entities[name].entity_id,
                            "timeprogram": week,
                        }
                    )
                    for key in PROGRAMS:
                        await entities[key]._process_timeprogram_event(event)
                    pump.send_mqtt_reg.assert_awaited_once()
                    target, encoded = pump.send_mqtt_reg.await_args.args
                    self.assertEqual(target, name)
                    self.assertEqual(len(bytes.fromhex(encoded)), 84)
                    payload = pump._build_mqtt_payload(
                        code, "timeprogram", target, encoded
                    )
                    self.assertEqual(json.loads(payload), {"values": {code: encoded}})
                    pump._update_hpstate(code, encoded)
                    stored = entities[name].extra_state_attributes["timeprogram"]
                    self.assertEqual(stored["mon"], week["mon"])
                    self.assertEqual(
                        RemkoTimeProgramConverter.timeprogram_to_hex(stored), encoded
                    )
                    pump.send_mqtt_reg.reset_mock()

    async def test_function_selects(self):
        """Expose a two-option select only in its circuit group."""
        for model in ALL:
            for group, (code, *_) in CIRCUITS.items():
                with self.subTest(model=model, group=group):
                    pump, entities = await discover(model, [group], select)
                    key = f"{group}_timemode"
                    self.assertEqual(
                        {k for k in entities if k.endswith("_timemode")}, {key}
                    )
                    self.assertTrue(PROGRAMS.keys().isdisjoint(pump._remko_reg))
                    item = entities[key]
                    self.assertEqual(
                        item._attr_entity_registry_enabled_default, group == "hc0"
                    )
                    self.assertEqual(item._attr_options, ["0", "1"])
                    self.assertEqual(pump._reg_name[code], key)
                    for option in item._attr_options:
                        pump._update_hpstate(code, "0" + str(1 - int(option)))
                        await item.async_select_option(option)
                        pump.send_mqtt_reg.assert_awaited_once_with(key, int(option))
                        payload = pump._build_mqtt_payload(
                            code, "select_input", key, int(option)
                        )
                        self.assertEqual(
                            json.loads(payload), {"values": {code: "0" + option}}
                        )
                        pump.send_mqtt_reg.reset_mock()
                        pump._update_hpstate(code, "0" + option)
                        await item.async_select_option(option)
                        pump.send_mqtt_reg.assert_not_awaited()

    async def test_registry_cleanup(self):
        """Deselecting schedules and circuit groups prunes their own entries."""
        programs = {"pump_" + name for name in PROGRAMS}
        functions = {f"pump_{group}_timemode" for group in CIRCUITS}
        for model in ALL:
            for groups, removed in [
                ([GROUP_SCHEDULES], functions),
                (list(CIRCUITS), programs),
                ([], programs | functions),
                ([GROUP_SCHEDULES, *CIRCUITS], set()),
            ]:
                entry = entry_for(model, groups)
                expected = integration._expected_unique_ids(entry)
                with patch.object(integration, "er") as registry:
                    registry.async_entries_for_config_entry.return_value = [
                        SimpleNamespace(unique_id=k, entity_id=k)
                        for k in programs | functions
                    ]
                    await integration._async_prune_stale_entities(
                        Mock(), entry, expected
                    )
                    calls = registry.async_get.return_value.async_remove.call_args_list
                    self.assertEqual({call.args[0] for call in calls}, removed)

    def test_translations(self):
        """Check labels and numeric option keys in every locale."""
        for path in (Path(sensor.__file__).parent / "translations").glob("*.json"):
            entities = json.loads(path.read_text())["entity"]
            labels = {entities["sensor"][name]["name"] for name in PROGRAMS}
            self.assertEqual(len(labels), 15)
            for group in CIRCUITS:
                mode = entities["select"][f"{group}_timemode"]
                self.assertTrue(mode["name"])
                self.assertEqual(set(mode["state"]), {"0", "1"})
