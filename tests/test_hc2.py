"""Verify the WKF and WSP second mixed circuit temperature sensors."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

from custom_components.remko_mqtt import sensor
from custom_components.remko_mqtt.const import (
    CONF_FREQ,
    CONF_ID,
    CONF_MODEL,
    CONF_MQTT_NODE,
    DOMAIN,
)
from custom_components.remko_mqtt.heatpump import HeatPump
from custom_components.remko_mqtt.remko_regs import (
    FIELD_REGID,
    GROUP_HC0,
    GROUP_HC1,
    GROUP_HC2,
    WKF,
    WSP,
    get_remko_regs,
)

HC2 = {
    "hc2_target_temp": "5774",
    "hc2_actual_temp": "5775",
    "hc2_flow_temp": "5784",
    "hc2_return_temp": "5256",
}


class TestHC2(IsolatedAsyncioTestCase):
    def test_scope_and_shared_outdoor_sensor(self):
        for model in (WSP, WKF):
            regs = get_remko_regs(model, {GROUP_HC0, GROUP_HC1, GROUP_HC2})
            for name, code in {**HC2, "mixed_temp": "5055"}.items():
                matches = [
                    key for key, fields in regs.items() if fields[FIELD_REGID] == code
                ]
                self.assertEqual(matches, [name])

    async def test_without_hc2(self):
        for model in (WSP, WKF):
            for groups in ([], [GROUP_HC0], [GROUP_HC1], [GROUP_HC0, GROUP_HC1]):
                with self.subTest(model=model, groups=groups):
                    pump, entities = await self._discover(model, groups)
                    self.assertTrue(HC2.keys().isdisjoint(entities))
                    self.assertTrue(set(HC2.values()).isdisjoint(pump._reg_name))
                    self.assertEqual("mixed_temp" in entities, bool(groups))

    async def test_temperature_entities(self):
        for model in (WSP, WKF):
            with self.subTest(model=model):
                await self._check_temperature_entities(model)

    async def _discover(self, model, groups):
        hass = Mock()
        data = {
            CONF_ID: "test",
            CONF_FREQ: 60,
            CONF_MODEL: model,
            CONF_MQTT_NODE: "test",
        }
        entry = SimpleNamespace(data=data, options={sensor.CONF_ENABLED_GROUPS: groups})
        pump = HeatPump(hass, entry)
        hass.data = {DOMAIN: Mock()}
        hass.data[DOMAIN].get_heatpump.return_value = pump
        entities = []
        await sensor.async_setup_entry(hass, entry, entities.extend)
        by_name = {item._attr_translation_key: item for item in entities}
        return pump, by_name

    async def _check_temperature_entities(self, model):
        pump, by_name = await self._discover(model, [GROUP_HC2])
        self.assertIn("mixed_temp", by_name)
        for name, code in HC2.items():
            item = by_name[name]
            self.assertFalse(item._attr_entity_registry_enabled_default)
            self.assertEqual(item.extra_state_attributes["remko_code"], code)
            self.assertEqual(
                item._attr_native_unit_of_measurement, sensor.UnitOfTemperature.CELSIUS
            )
        for code, raw in [
            ("5774", "012C"),
            ("5775", "0113"),
            ("5784", "0131"),
            ("5256", "00F5"),
        ]:
            pump._update_hpstate(code, raw)
        for key, expected in [
            ("target", 30.0),
            ("actual", 27.5),
            ("flow", 30.5),
            ("return", 24.5),
        ]:
            item = by_name[f"hc2_{key}_temp"]
            await item.async_update()
            self.assertEqual(item.state, expected)

    def test_translations(self):
        directory = Path(sensor.__file__).parent / "translations"
        for path in directory.glob("*.json"):
            with self.subTest(language=path.stem):
                labels = json.loads(path.read_text(encoding="utf-8"))["entity"][
                    "sensor"
                ]
                self.assertEqual(len({labels[key]["name"] for key in HC2}), 4)
                for key in HC2:
                    self.assertTrue(labels[key]["name"])
                    self.assertNotEqual(
                        labels[key]["name"], labels[key.replace("hc2_", "hc1_")]["name"]
                    )
