"""Check WKF and WSP temperature decoding, stale state removal and recovery."""

import json
from itertools import product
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
from custom_components.remko_mqtt.heatpump import CONF_ENABLED_GROUPS, HeatPump
from custom_components.remko_mqtt.remko_regs import (
    FIELD_REGID,
    FIELD_REGTYPE,
    GROUP_CIRCULATION,
    REMKO_REGISTERS,
    WKF,
    WSP,
    get_remko_regs,
)
from custom_components.remko_mqtt.sensor import HeatPumpSensor

ALL_GROUPS = {group for _, _, _, groups in REMKO_REGISTERS for group in groups}


def make_pump(model, groups=ALL_GROUPS):
    data = {CONF_ID: "test", CONF_FREQ: 60, CONF_MODEL: model, CONF_MQTT_NODE: "test"}
    entry = SimpleNamespace(data=data, options={CONF_ENABLED_GROUPS: list(groups)})
    return HeatPump(Mock(), entry)


class TestTemperatures(IsolatedAsyncioTestCase):
    async def test_event_and_poll_clear_stale_value_and_recover(self):
        for model, path in product((WKF, WSP), ("event", "poll")):
            with self.subTest(model=model, path=path):
                pump = make_pump(model)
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

    async def test_empty_values_do_not_interrupt_temperature_updates(self):
        for model in (WKF, WSP):
            with self.subTest(model=model):
                pump = make_pump(model, {GROUP_CIRCULATION})
                pump._active_regs = [5027, 5032]
                pump._update_hpstate("5032", "0055")
                pump._update_hpstate("5027", "0190")
                pump._reg_time.pop("5032", None)
                for empty, raw, expected in [
                    ("", " 0BB8 ", STATE_UNKNOWN),
                    (None, "FFCE", -5.0),
                    ("  ", "F448", STATE_UNKNOWN),
                ]:
                    values = {"5032": empty, "5027": raw}
                    await pump._process_message(
                        SimpleNamespace(
                            topic=pump._data_topic,
                            payload=json.dumps({"values": values}),
                        )
                    )
                    self.assertEqual(pump.get_value("5032"), 8.5)
                    self.assertEqual(pump.get_value("5027"), expected)

    def test_all_read_only_temperatures(self):
        for model in (WKF, WSP):
            pump = make_pump(model)
            for name, fields in get_remko_regs(model, ALL_GROUPS).items():
                if fields[FIELD_REGTYPE] != "sensor_temp":
                    continue
                code = fields[FIELD_REGID]
                with self.subTest(model=model, register=name):
                    for invalid in ("0BB8", "F448"):
                        pump._update_hpstate(code, "0190")
                        self.assertEqual(pump.get_value(code), 40.0)
                        pump._update_hpstate(code, invalid)
                        self.assertEqual(pump.get_value(code), STATE_UNKNOWN)

    def test_writable_temperatures_keep_existing_scaling(self):
        for model in (WKF, WSP):
            for name, fields in get_remko_regs(model, ALL_GROUPS).items():
                kind = fields[FIELD_REGTYPE]
                if kind != "sensor_temp_inp":
                    continue
                code = fields[FIELD_REGID]
                for raw, expected in (("0BB8", 300.0), ("F448", -300.0)):
                    with self.subTest(model=model, register=name, raw=raw):
                        pump = make_pump(model)
                        pump._update_hpstate(code, raw)
                        self.assertEqual(pump.get_value(code), expected)

    def test_normal_samples_still_respect_update_interval(self):
        for model in (WKF, WSP):
            pump = make_pump(model)
            pump._update_hpstate("5032", "0055")
            pump._update_hpstate("5032", "0064")
            self.assertEqual(pump.get_value("5032"), 8.5)
