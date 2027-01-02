"""Check pressure register scaling without importing Home Assistant."""

import runpy
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "custom_components/remko_mqtt"
regs = runpy.run_path(str(MODULE / "remko_regs.py"))


class PressureTest(unittest.TestCase):
    """Check both models' diagnostic pressure sensors."""

    def test_tenths_of_a_bar(self):
        """Both sensors use the numeric decoder with a factor of 0.1."""
        for model in (regs["WSP"], regs["WKF"]):
            sensors = regs["get_remko_regs"](model, {regs["GROUP_DIAGNOSTICS"]})
            for name in ("evaporating_pressure", "condensing_pressure"):
                with self.subTest(model=model, sensor=name):
                    sensor = sensors[name]
                    self.assertEqual(sensor[regs["FIELD_REGTYPE"]], "sensor_num")
                    self.assertEqual(sensor[regs["FIELD_UNIT"]], "bar")
                    self.assertEqual(sensor[regs["FIELD_FACTOR"]], 0.1)
