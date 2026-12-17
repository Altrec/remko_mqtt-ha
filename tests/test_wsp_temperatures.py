"""Added by Remko with assistance from OpenAI Codex on 2026-12-17.
Check WSP temperature decoding, stale state removal and recovery.
"""

from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock

from homeassistant.const import STATE_UNKNOWN

from custom_components.remko_mqtt.const import (
    CONF_FREQ,
    CONF_ID,
    CONF_MODEL,
    CONF_MQTT_NODE,
)
from custom_components.remko_mqtt.heatpump import HeatPump
from custom_components.remko_mqtt.remko_regs import WKF, WSP
from custom_components.remko_mqtt.sensor import HeatPumpSensor


def make_pump(model=WSP):
    data = {CONF_ID: "test", CONF_FREQ: 60, CONF_MODEL: model, CONF_MQTT_NODE: "test"}
    entry = SimpleNamespace(data=data, options={})
    return HeatPump(Mock(), entry)


class TestWspTemperatures(IsolatedAsyncioTestCase):
    async def test_event_and_poll_clear_stale_value_and_recover(self):
        for path in ("event", "poll"):
            with self.subTest(path=path):
                pump = make_pump()
                sensor = HeatPumpSensor(
                    Mock(),
                    pump,
                    SimpleNamespace(data={}),
                    "circulation_temp",
                    "5027",
                    True,
                    "sensor_temp",
                    "ºC",
                )
                sensor.async_write_ha_state = Mock()
                for raw, expected in [
                    ("0190", 40.0),
                    ("0BB8", STATE_UNKNOWN),
                    ("F448", STATE_UNKNOWN),
                    ("0000", 0.0),
                    ("0bb8", STATE_UNKNOWN),
                    ("FFCE", -5.0),
                ]:
                    pump._update_hpstate("5027", raw)
                    if path == "event":
                        await sensor._async_update_from_event(None)
                    else:
                        await sensor.async_update()
                    self.assertEqual(sensor.state, expected)
                    self.assertTrue(sensor._attr_available)
                if path == "event":
                    self.assertEqual(sensor.async_write_ha_state.call_count, 5)

    def test_wsp_measurements(self):
        pump = make_pump()
        for code in (
            "5027",
            "5032",
            "5034",
            "5036",
            "5039",
            "5048",
            "5055",
            "5056",
            "5076",
            "5107",
            "5123",
            "5124",
            "5131",
            "5132",
            "5139",
            "5145",
            "5146",
            "5158",
            "5190",
            "5466",
            "5581",
            "5609",
            "5610",
            "5612",
        ):
            with self.subTest(code=code):
                for invalid in ("0BB8", "F448"):
                    pump._update_hpstate(code, "0190")
                    self.assertEqual(pump.get_value(code), 40.0)
                    pump._update_hpstate(code, invalid)
                    self.assertEqual(pump.get_value(code), STATE_UNKNOWN)

    def test_other_models_targets_inputs_and_offsets_keep_existing_scaling(self):
        for model, code in [(WKF, "5027"), (WSP, "5003"), (WSP, "1082"), (WSP, "5718")]:
            with self.subTest(model=model, code=code):
                pump = make_pump(model)
                pump._update_hpstate(code, "0BB8")
                self.assertEqual(pump.get_value(code), 300.0)

    def test_normal_samples_still_respect_update_interval(self):
        pump = make_pump()
        pump._update_hpstate("5032", "0055")
        pump._update_hpstate("5032", "0064")
        self.assertEqual(pump.get_value("5032"), 8.5)
