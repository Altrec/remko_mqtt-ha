"""Check source and brine temperature discovery without Home Assistant."""

import runpy
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "custom_components/remko_mqtt"
regs = runpy.run_path(str(MODULE / "remko_regs.py"))


class BrineTemperatureTest(unittest.TestCase):
    """Check temperature registers in the Diagnostics group."""

    def test_temperature_discovery(self):
        """Both models retain source temperatures. Only WKF exposes the extra pair."""
        source = {"source_inlet_temp": "5107", "source_outlet_temp": "5076"}
        brine = {"brine_inlet_temp": "5158", "brine_outlet_temp": "5466"}
        for model in (regs["WSP"], regs["WKF"]):
            with self.subTest(model=model):
                core = regs["get_remko_regs"](model)
                self.assertTrue(core.keys().isdisjoint(source | brine))
                sensors = regs["get_remko_regs"](model, {regs["GROUP_DIAGNOSTICS"]})
                ids = {key: data[regs["FIELD_REGID"]] for key, data in sensors.items()}
                expected = source | brine if model == regs["WKF"] else source
                for key, reg_id in expected.items():
                    self.assertEqual(ids[key], reg_id)
                if model == regs["WSP"]:
                    self.assertTrue(ids.keys().isdisjoint(brine))
                    self.assertTrue(set(ids.values()).isdisjoint(brine.values()))
