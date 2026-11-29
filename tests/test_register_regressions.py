"""Dependency-free tests of production methods, with HA boundaries replaced.

AST loading avoids importing Home Assistant; these are unit tests, not HA runtime tests.
Run: python -m unittest discover -s tests -v
"""

import ast
import asyncio
import json
import logging
from pathlib import Path
import runpy
import time
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock

ROOT = Path(__file__).resolve().parents[1] / "custom_components/remko_mqtt"
REGS = runpy.run_path(str(ROOT / "remko_regs.py"))
CODES = runpy.run_path(str(ROOT / "documented_codes.py"))


def load_class(filename, classname, **extra):
    tree = ast.parse((ROOT / filename).read_text())
    node = next(
        n for n in tree.body if isinstance(n, ast.ClassDef) and n.name == classname
    )
    node.bases = []
    namespace = dict(
        REGS,
        **CODES,
        json=json,
        time=time,
        _LOGGER=logging.getLogger(__name__),
        **extra,
    )
    module = ast.Module(
        body=[
            ast.ImportFrom(
                module="__future__", names=[ast.alias(name="annotations")], level=0
            ),
            node,
        ],
        type_ignores=[],
    )
    exec(compile(ast.fix_missing_locations(module), filename, "exec"), namespace)
    return namespace[classname]


HeatPump = load_class("heatpump.py", "HeatPump")
Switch = load_class(
    "switch.py", "HeatPumpSwitch", callback=lambda f: f, HomeAssistantError=RuntimeError
)


def pump(model="wkf", lang=0):
    hp = HeatPump.__new__(HeatPump)
    hp._id = "test"
    hp._model = model
    hp._langid = lang
    hp._freq = 0
    hp._reg_time = {}
    hp._reg_name = {}
    hp._hpstate = {}
    hp._remko_reg = REGS["get_remko_regs"](model)
    hp._build_reverse_lookup()
    return hp


class RegisterTests(unittest.TestCase):
    def test_signed_temperatures(self):
        for reg in ("2179", "5774"):
            hp = pump()
            hp._update_hpstate(reg, "FF9C")
            self.assertEqual(hp.get_value(reg), -10)
            hp._update_hpstate(reg, "00FB")
            self.assertEqual(hp.get_value(reg), 25.1)

    def test_pressure_and_flow(self):
        for reg in ("5613", "5614", "5059", "5529"):
            hp = pump()
            hp._update_hpstate(reg, "007B")
            self.assertAlmostEqual(hp.get_value(reg), 12.3)

    def test_mode_decoding_and_unknown(self):
        for lang, expected in ((0, "static"), (1, "statisch")):
            hp = pump(lang=lang)
            hp._update_hpstate("1144", "01")
            self.assertEqual(hp.get_value("1144"), expected)
            hp._update_hpstate("1144", "FF")
            self.assertEqual(hp.get_value("1144"), "Unknown (255)")

    def test_duplicate_lookup_preserves_hc1_mode(self):
        hp = pump()
        self.assertEqual(hp._reg_name["1972"], "heating_circ_mode")
        for code in (0, 1, 2):
            hp._update_hpstate("1972", f"{code:02X}")
            self.assertEqual(hp.get_value("1972"), code)

    def test_model_specific_5085(self):
        self.assertEqual(pump()._remko_reg["heat_water_temp_req"][1], "sensor_temp")
        self.assertEqual(
            pump("wsp")._remko_reg["heat_water_temp_req"][1], "sensor_temp_inp"
        )

    def test_fixed_setpoint_bounds_and_round_trip(self):
        hp = pump()
        self.assertEqual(
            [hp._remko_reg["fixed_temp_req_unmixed"][i] for i in (3, 4)], [10.0, 50.0]
        )
        for value in (10.0, 25.0, 25.1, 50.0):
            payload = hp._build_mqtt_payload(
                "1975", "sensor_temp_inp", "fixed_temp_req_unmixed", value
            )
            hp._update_hpstate("1975", json.loads(payload)["values"]["1975"])
            self.assertEqual(hp.get_value("1975"), value)

    def test_switch_blocks_unconfirmed_modes(self):
        switch = Switch.__new__(Switch)
        switch._heatpump = pump()
        switch._reg_id = "1972"
        for value in (2, None, "unknown", 3):
            switch._heatpump._hpstate["1972"] = value
            with self.assertRaises(RuntimeError):
                switch._check_hc1_write()
        for value in (0, 1):
            switch._heatpump._hpstate["1972"] = value
            switch._check_hc1_write()

    def test_malformed_mqtt_and_partial_recovery(self):
        hp = pump()
        hp._data_topic, hp._cmd_topic = "data", "cmd"
        hp._domain = "remko_mqtt"
        hp._active_regs = []
        hp._hass = SimpleNamespace(bus=SimpleNamespace(fire=Mock()))
        hp.mqtt_keep_alive = AsyncMock()
        for payload in ("{", "[]", "{}", '{"values": []}'):
            asyncio.run(
                hp._process_message(SimpleNamespace(topic="data", payload=payload))
            )
        payload = json.dumps(
            {"values": {"2179": "bad hex", "5774": "00FB", "1972": None}}
        )
        asyncio.run(hp._process_message(SimpleNamespace(topic="data", payload=payload)))
        self.assertEqual(hp.get_value("2179"), "unknown")
        self.assertEqual(hp.get_value("1972"), "unknown")
        self.assertEqual(hp.get_value("5774"), 25.1)
        payload = json.dumps({"values": {"2179": "00FA"}})
        asyncio.run(hp._process_message(SimpleNamespace(topic="data", payload=payload)))
        self.assertEqual(hp.get_value("2179"), 25.0)


if __name__ == "__main__":
    unittest.main()
