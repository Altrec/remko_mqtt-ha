"""Check flow rate discovery without importing Home Assistant."""

import runpy
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "custom_components/remko_mqtt"
regs = runpy.run_path(str(MODULE / "remko_regs.py"))


class FlowRateTest(unittest.TestCase):
    """Check model and group filtering for flow rates."""

    def test_flow_rate_discovery(self):
        """Only WKF exposes source flow, and both models expose heating flow."""
        for model in (regs["WSP"], regs["WKF"]):
            with self.subTest(model=model):
                core = regs["get_remko_regs"](model)
                self.assertNotIn("source_flow_rate", core)
                self.assertNotIn("heating_flow_rate", core)
                sensors = regs["get_remko_regs"](model, {regs["GROUP_DIAGNOSTICS"]})
                field = regs["FIELD_REGID"]
                self.assertEqual(sensors["heating_flow_rate"][field], "5582")
                if model == regs["WKF"]:
                    self.assertEqual(sensors["source_flow_rate"][field], "5529")
                else:
                    self.assertNotIn("source_flow_rate", sensors)
                    self.assertNotIn("5529", [s[field] for s in sensors.values()])
