"""Check heating circuit selection, feedback and writes without a broker."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from homeassistant.exceptions import HomeAssistantError

from custom_components import remko_mqtt as integration
from custom_components.remko_mqtt import heatpump, number, select
from custom_components.remko_mqtt.const import CONF_ID, CONF_MODEL, DOMAIN
from custom_components.remko_mqtt.remko_regs import ALL, get_remko_regs

CIRCUITS = {
    "hc0": ("1972", "1975", 50),
    "hc1": ("1973", "1974", 60),
    "hc2": ("2186", "2187", 60),
    "hc3": ("1664", "1996", 60),
    "hc4": ("2103", "2105", 60),
}


def entry_for(model, groups):
    """Build an entry with the selected groups."""
    return SimpleNamespace(
        entry_id="test",
        data={CONF_ID: "pump", CONF_MODEL: model},
        options={"enabled_groups": groups},
    )


class CircuitTests(IsolatedAsyncioTestCase):
    """Exercise all five circuits on each model."""

    async def test_controls(self):
        """Check paired mode polling, disabled defaults and guarded writes."""
        for model in ALL:
            for group, (mode_id, temp_id, maximum) in CIRCUITS.items():
                with self.subTest(model=model, group=group):
                    entry = entry_for(model, [group])
                    hass = Mock()
                    pump = heatpump.HeatPump(hass, entry)
                    hass.data = {DOMAIN: Mock(get_heatpump=Mock(return_value=pump))}
                    controls = []
                    for platform in (number, select):
                        await platform.async_setup_entry(hass, entry, controls.extend)
                    by_id = {entity._reg_id: entity for entity in controls}
                    mode, temp = by_id[mode_id], by_id[temp_id]
                    self.assertEqual(mode._attr_options, ["0", "1"])
                    self.assertEqual(temp._attr_native_min_value, 10)
                    self.assertEqual(temp._attr_native_max_value, maximum)
                    for entity in (mode, temp):
                        self.assertFalse(entity._attr_entity_registry_enabled_default)
                    pump.mqtt_keep_alive = AsyncMock()
                    hass.states.get.return_value = None
                    with patch.object(heatpump, "er") as registry:
                        registry.async_entries_for_config_entry.return_value = [
                            SimpleNamespace(
                                unique_id=temp._attr_unique_id,
                                entity_id="number.test",
                                disabled=False,
                            )
                        ]
                        await pump.build_query_list(hass)
                    self.assertEqual(
                        pump._active_regs, sorted(map(int, (mode_id, temp_id)))
                    )
                    temp.async_write_ha_state = Mock()
                    pump.send_mqtt_reg = AsyncMock()
                    pump._update_hpstate(mode_id, "01")
                    await temp.async_update()
                    self.assertFalse(temp._attr_available)
                    pump._update_hpstate(temp_id, "00C8")
                    for value in (None, 0, 2, 1, 0):
                        pump.hpstate[mode_id] = value
                        await temp._async_update_from_event(None)
                        self.assertEqual(temp._attr_available, value == 1)
                        if value == 1:
                            self.assertEqual(temp._attr_native_value, 20)
                            await temp.async_set_native_value(21.5)
                            pump.send_mqtt_reg.assert_awaited_once_with(
                                temp._reg_name, 21.5
                            )
                            pump.send_mqtt_reg.reset_mock()
                        else:
                            with self.assertRaises(HomeAssistantError):
                                await temp.async_set_native_value(21)
                            pump.send_mqtt_reg.assert_not_awaited()
                    await mode.async_select_option("1")
                    pump.send_mqtt_reg.assert_awaited_once_with(mode._reg_name, 1)
                    self.assertEqual(pump.get_value(temp_id), 20)
                    for entity, kind, value, expected in (
                        (mode, "select_input", 1, "01"),
                        (mode, "select_input", 0, "00"),
                        (temp, "sensor_temp_inp", 21.5, "00D7"),
                    ):
                        payload = pump._build_mqtt_payload(
                            entity._reg_id, kind, entity._reg_name, value
                        )
                        self.assertEqual(
                            json.loads(payload), {"values": {entity._reg_id: expected}}
                        )

    async def test_group_cleanup(self):
        """Keep selected pairs and prune the old switch and deselected controls."""
        for model in ALL:
            for group in CIRCUITS:
                entry = entry_for(model, [group])
                expected = integration._expected_unique_ids(entry)
                obsolete = {"pump_heating_circ_mode", "pump_fixed_temp_req"}
                keys = set(obsolete)
                for circuit in CIRCUITS:
                    for suffix in ("heating_circ_mode", "fixed_temp_req"):
                        uid = f"pump_{circuit}_{suffix}"
                        self.assertEqual(uid in expected, circuit == group)
                        keys.add(uid)
                with patch.object(integration, "er") as registry:
                    registry.async_entries_for_config_entry.return_value = [
                        SimpleNamespace(unique_id=k, entity_id=k) for k in keys
                    ]
                    await integration._async_prune_stale_entities(
                        Mock(), entry, expected
                    )
                    removed = (
                        registry.async_get.return_value.async_remove.call_args_list
                    )
                    self.assertEqual(
                        {call.args[0] for call in removed}, keys - expected
                    )
                self.assertTrue(
                    keys.isdisjoint(
                        integration._expected_unique_ids(entry_for(model, []))
                    )
                )
                self.assertIn(f"{group}_fixed_temp_req", get_remko_regs(model, {group}))

    def test_labels(self):
        """Ensure every locale provides both options, the number and the error."""
        for path in (Path(heatpump.__file__).parent / "translations").glob("*.json"):
            data = json.loads(path.read_text())
            self.assertTrue(data["exceptions"]["fixed_mode_required"]["message"])
            for group in CIRCUITS:
                self.assertTrue(data["selector"]["enabled_groups"]["options"][group])
                entities = data["entity"]
                mode = entities["select"][f"{group}_heating_circ_mode"]
                self.assertEqual(set(mode["state"]), {"0", "1"})
                self.assertTrue(entities["number"][f"{group}_fixed_temp_req"]["name"])
