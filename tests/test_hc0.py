"""Check WKF and WSP unmixed heating circuit entities and translations."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

from custom_components.remko_mqtt import binary_sensor, sensor
from custom_components.remko_mqtt.const import (
    CONF_FREQ,
    CONF_ID,
    CONF_MODEL,
    CONF_MQTT_NODE,
    DOMAIN,
)
from custom_components.remko_mqtt.heatpump import HeatPump
from custom_components.remko_mqtt.remko_regs import (
    WKF,
    WSP,
    FIELD_REGID,
    get_remko_regs,
)

HC0 = {
    "hc0_target_temp": "5033",
    "hc0_room_temp": "5050",
    "hc0_op_mode": "5069",
    "hc0_room_target_temp": "5075",
    "hc0_pump_demand": "5849",
}


class TestHC0(IsolatedAsyncioTestCase):
    def test_scope_and_existing_registers(self):
        for model in (WSP, WKF):
            regs = get_remko_regs(model)
            for name, code in {
                **HC0,
                "pump_speed_rel": "5576",
                "actual_temp": "5034",
            }.items():
                matches = [
                    key for key, fields in regs.items() if fields[FIELD_REGID] == code
                ]
                self.assertEqual(matches, [name])

    async def test_platforms_and_readings(self):
        for model in (WKF, WSP):
            with self.subTest(model=model):
                await self._check_platforms_and_readings(model)

    async def _check_platforms_and_readings(self, model):
        hass = Mock()
        data = {
            CONF_ID: "test",
            CONF_FREQ: 60,
            CONF_MODEL: model,
            CONF_MQTT_NODE: "test",
        }
        entry = SimpleNamespace(data=data, options={})
        pump = HeatPump(hass, entry)
        hass.data = {DOMAIN: Mock()}
        hass.data[DOMAIN].get_heatpump.return_value = pump
        entities = []
        for platform in (sensor, binary_sensor):
            await platform.async_setup_entry(hass, entry, entities.extend)
        by_name = {item._attr_translation_key: item for item in entities}
        for name, code in HC0.items():
            item = by_name[name]
            self.assertFalse(item._attr_entity_registry_enabled_default)
            self.assertEqual(item.extra_state_attributes["remko_code"], code)
        for name, raw, expected in [
            ("hc0_target_temp", "0046", 7.0),
            ("hc0_room_temp", "00C8", 20.0),
            ("hc0_room_target_temp", "00C8", 20.0),
            ("hc0_op_mode", "03", 3),
            ("pump_speed_rel", "0000", 0),
        ]:
            item = by_name[name]
            pump._update_hpstate(item.extra_state_attributes["remko_code"], raw)
            await item.async_update()
            self.assertEqual(item.state, expected)
        self.assertEqual(by_name["hc0_op_mode"]._attr_options, list("01234"))
        demand = by_name["hc0_pump_demand"]
        for raw, expected in [("00", False), ("01", True), ("00", False)]:
            pump._update_hpstate("5849", raw)
            await demand.async_update()
            self.assertIs(demand.is_on, expected)

    def test_translations(self):
        directory = Path(sensor.__file__).parent / "translations"
        for path in directory.glob("*.json"):
            with self.subTest(language=path.stem):
                entities = json.loads(path.read_text(encoding="utf-8"))["entity"]
                for key in HC0:
                    platform = "binary_sensor" if key == "hc0_pump_demand" else "sensor"
                    self.assertTrue(entities[platform][key]["name"])
                modes = entities["sensor"]["hc0_op_mode"]["state"]
                self.assertEqual(set(modes), set("01234"))
