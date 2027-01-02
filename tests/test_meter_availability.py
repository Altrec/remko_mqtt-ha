"""Test WSP electrical sensor discovery, polling and MQTT transitions."""

import json
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from custom_components.remko_mqtt.const import CONF_ID, CONF_MODEL
from custom_components.remko_mqtt.heatpump import CONF_ENABLED_GROUPS, HeatPump
from custom_components.remko_mqtt.remko_regs import GROUP_DIAGNOSTICS, WKF, WSP
from custom_components.remko_mqtt.sensor import HeatPumpSensor


class MeterTest(IsolatedAsyncioTestCase):
    """Use the integration's decoder and entities with a simulated broker."""

    def setUp(self):
        """Create a WSP with Diagnostics selected."""
        self.hass = Mock()
        self.entry = SimpleNamespace(
            entry_id="test",
            data={CONF_ID: "hp", CONF_MODEL: WSP},
            options={CONF_ENABLED_GROUPS: [GROUP_DIAGNOSTICS]},
        )
        self.pump = HeatPump(self.hass, self.entry)
        self.pump.mqtt_keep_alive = AsyncMock()

    def sensor(self, name):
        """Create a sensor from the selected model's register metadata."""
        reg = self.pump._remko_reg[name]
        entity = HeatPumpSensor(
            self.hass, self.pump, self.entry, name, reg[0], reg[6], reg[1], reg[2]
        )
        entity.async_write_ha_state = Mock()
        return entity

    async def receive(self, values, retain=False):
        """Send a synthetic MQTT snapshot to the integration."""
        await self.pump._process_message(
            SimpleNamespace(
                topic=self.pump._data_topic,
                payload=json.dumps({"values": values}),
                retain=retain,
            )
        )

    @patch("custom_components.remko_mqtt.heatpump.er")
    async def test_polling(self, registry):
        """An enabled but unavailable sensor still requests its dependency."""
        self.hass.states.get.return_value = None
        power = SimpleNamespace(unique_id="hp_el_consumption", disabled=True)
        energy = SimpleNamespace(unique_id="hp_energy_electric", disabled=True)
        registry.async_entries_for_config_entry.return_value = [power, energy]
        for power_on, energy_on, expected in (
            (False, False, []),
            (True, False, [1848, 5320]),
            (False, True, [1848, 5105]),
            (True, True, [1848, 5105, 5320]),
        ):
            power.disabled = not power_on
            energy.disabled = not energy_on
            await self.pump.build_query_list(self.hass)
            self.assertEqual(self.pump._active_regs, expected)
        self.entry.options[CONF_ENABLED_GROUPS] = []
        self.pump._apply_entry_config(self.entry)
        self.assertNotIn("energy_electric", self.pump._remko_reg)
        self.assertNotIn("el_consumption", self.pump._remko_reg)
        self.assertFalse(self.pump._meter_inputs)

    async def test_availability(self):
        """OFF discards old readings and resets throttling on both sensors."""
        power = self.sensor("el_consumption")
        energy = self.sensor("energy_electric")
        samples = {"5320": "0003", "5105": "000A"}
        for entity in (power, energy):
            self.assertFalse(entity.available)
            self.assertFalse(entity.entity_registry_enabled_default)
        await self.receive({"1848": "01", **samples}, retain=True)
        for values, expected in (
            (samples, (None, None)),
            ({**samples, "1848": "00"}, (None, None)),
            ({"1848": "0A", **samples}, (300, 10)),
            ({"5321": "0005"}, (300, 10)),
            ({"1848": "00"}, (None, None)),
            ({"1848": "13"}, (None, None)),
            ({"5320": "00", "5105": "00"}, (0, 0)),
            ({"1848": "FF"}, (None, None)),
            ({**samples, "1848": "01"}, (300, 10)),
            ({"1848": "invalid"}, (None, None)),
        ):
            with self.subTest(values=values):
                await self.receive(values)
                for entity, state in zip((power, energy), expected, strict=True):
                    await entity._async_update_from_event(None)
                    self.assertEqual(entity.available, state is not None)
                    self.assertEqual(entity.state, state)
                    await entity.async_update()
                    self.assertEqual(entity.available, state is not None)
                    self.assertEqual(entity.state, state)
        for entity in (power, energy):
            self.assertEqual(entity.async_write_ha_state.call_count, 6)

    async def test_other_readings(self):
        """Leave thermal power, PV self-use and WKF electrical readings alone."""
        await self.receive({"1848": "00", "5321": "01", "5231": "02"})
        self.assertEqual(self.pump.get_value("5321"), 100)
        self.assertEqual(self.pump.get_value("5231"), 200)
        self.entry.options[CONF_MODEL] = WKF
        self.pump._apply_entry_config(self.entry)
        self.assertFalse(self.pump._meter_inputs)
        await self.receive({"1848": "00", "5320": "03", "5105": "04"})
        self.assertEqual(self.pump.get_value("5320"), 300)
        self.assertEqual(self.pump.get_value("5105"), 4)
