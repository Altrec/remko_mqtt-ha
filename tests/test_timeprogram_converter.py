"""Check time program boundaries without importing Home Assistant."""

import runpy
import unittest
from pathlib import Path

MODULE = Path(__file__).resolve().parents[1] / "custom_components/remko_mqtt"
Converter = runpy.run_path(str(MODULE / "timeprogram_converter.py"))[
    "RemkoTimeProgramConverter"
]


def clock(slot):
    """Format a quarter-hour boundary."""
    return f"{slot // 4:02d}:{slot % 4 * 15:02d}"


def interval(day, start, stop):
    """Build one enabled interval."""
    return {day: {"timeslots": [{"start": start, "stop": stop, "on": True}]}}


class TestTimeProgramConverter(unittest.TestCase):
    """Verify wire bits independently of the converter's round trip."""

    def test_quarters(self):
        """Each quarter sets exactly one bit, including 23:45 to 24:00."""
        for index, day in enumerate(("sat", "fri", "tue", "wed", "thu", "mon", "sun")):
            for slot in range(96):
                with self.subTest(day=day, slot=slot):
                    program = interval(day, clock(slot), clock(slot + 1))
                    expected = f"{1 << ((6 - index) * 96 + slot):0168X}"
                    self.assertEqual(Converter.timeprogram_to_hex(program), expected)
                    self.assertEqual(
                        Converter.hex_to_timeprogram(expected)[day], program[day]
                    )

    def test_midnight(self):
        """Accept both stop spellings and report midnight as 24:00."""
        for stop in ("00:00", "24:00"):
            self.assertEqual(
                Converter.timeprogram_to_hex(interval("sat", "23:45", stop)),
                "8" + "0" * 167,
            )
            self.assertEqual(
                Converter.timeprogram_to_hex(interval("sat", "00:00", stop)),
                "F" * 24 + "0" * 144,
            )
        for day, data in Converter.hex_to_timeprogram("F" * 168).items():
            self.assertEqual(data, interval(day, "00:00", "24:00")[day])

    def test_invalid_boundaries(self):
        """Invalid times must not produce a payload."""
        for start, stop in (("24:00", "24:00"), ("21:00", "24:15"), ("09:10", "10:00")):
            with self.assertLogs(level="ERROR"):
                self.assertIsNone(
                    Converter.timeprogram_to_hex(interval("mon", start, stop))
                )
