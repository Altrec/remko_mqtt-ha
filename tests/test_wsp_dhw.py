"""Tests for toggle switches with separate action and state registers."""

import asyncio
import json
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from homeassistant.exceptions import HomeAssistantError

from custom_components.remko_mqtt import heatpump
from custom_components.remko_mqtt.button import HeatPumpButton
from custom_components.remko_mqtt.const import (
    CONF_FREQ,
    CONF_ID,
    CONF_MODEL,
    CONF_MQTT_NODE,
)
from custom_components.remko_mqtt.remko_regs import WKF, WSP, get_remko_regs
from custom_components.remko_mqtt.switch import HeatPumpSwitch


class TestOneTimeDHW(IsolatedAsyncioTestCase):
    def setUp(self):
        hass = Mock()
        data = {CONF_ID: "test", CONF_MODEL: WSP, CONF_FREQ: 60, CONF_MQTT_NODE: "test"}
        entry = SimpleNamespace(data=data, options={}, entry_id="test")
        self.hp = heatpump.HeatPump(hass, entry)
        self.button = HeatPumpButton(
            hass, self.hp, entry, "dhw_heating", "5693", "action", True
        )
        self.switch = HeatPumpSwitch(hass, self.hp, entry, "dhw_once", "5058", True)
        self.hp._active_regs = [5058, 5693]
        self.publish = self.enterContext(
            patch.object(heatpump.mqtt, "async_publish", new_callable=AsyncMock)
        )

    async def sample(self, active, bit, retain=False):
        values = {"5058": active}
        if bit is not None:
            values["5693"] = bit
        await self.hp._process_message(
            SimpleNamespace(
                topic=self.hp._data_topic,
                payload=json.dumps({"values": values}),
                retain=retain,
            )
        )
        await self.switch.async_update()

    def writes(self):
        return [
            json.loads(c.args[2])["values"]
            for c in self.publish.call_args_list
            if "values" in json.loads(c.args[2])
        ]

    async def test_recorded_transitions(self):
        await self.sample("00", "01")
        await self.switch.async_turn_off()
        await asyncio.gather(self.button.async_press(), self.switch.async_turn_on())
        await self.sample("00", "00")
        self.assertFalse(self.switch._attr_is_on)
        await self.button.async_press()
        with self.assertRaises(HomeAssistantError):
            await self.switch.async_turn_off()
        await self.sample("01", "00")
        self.assertTrue(self.switch._attr_is_on)
        await self.button.async_press()
        self.assertEqual(self.writes(), [{"5693": "00"}])
        await self.switch.async_turn_off()
        await self.sample("01", "00")
        await self.switch.async_turn_off()
        await self.sample("00", "01")
        self.assertFalse(self.switch._attr_is_on)
        self.assertEqual(self.writes(), [{"5693": "00"}, {"5693": "01"}])
        self.assertEqual(self.publish.await_count, 2)
        for call in self.publish.call_args_list:
            self.assertFalse(call.kwargs["retain"])
            self.assertNotIn("FORCE_RESPONSE", json.loads(call.args[2]))

    async def test_completion_and_reversed_bit(self):
        await self.sample("00", "00")
        await self.switch.async_turn_on()
        await self.sample("01", "01")
        await self.sample("00", "01")
        await self.button.async_press()
        self.assertEqual(self.writes(), [{"5693": "01"}, {"5693": "00"}])

    async def test_invalid_or_stale(self):
        for args in [("00", "01", True), ("02", "00"), ("01", None), ("00", "ff")]:
            await self.sample(*args)
            with self.assertRaises(HomeAssistantError):
                await self.button.async_press()
        await self.sample("00", "01")
        self.hp._toggles["dhw_once"].sample_time -= 301
        with self.assertRaises(HomeAssistantError):
            await self.switch.async_turn_on()
        self.assertFalse(self.writes())

    async def test_query_dependencies(self):
        self.hp.mqtt_keep_alive = AsyncMock()
        with patch.object(heatpump, "er") as registry:
            for names in [("dhw_heating",), ("dhw_once",), ("dhw_once", "dhw_heating")]:
                registry.async_entries_for_config_entry.return_value = [
                    SimpleNamespace(unique_id=f"test_{name}", disabled=False)
                    for name in names
                ]
                await self.hp.build_query_list(self.hp._hass)
                self.assertEqual(self.hp._active_regs, [5058, 5693])

    async def test_other_controls(self):
        await self.hp.send_mqtt_reg("party_mode", 1)
        self.hp._remko_reg = get_remko_regs(WKF)
        self.hp._build_reverse_lookup()
        self.assertNotIn("dhw_once", self.hp._remko_reg)
        await self.button.async_press()
        self.assertEqual(self.writes(), [{"1894": "01"}, {"5693": "00"}])

    async def test_timeout_requires_new_feedback(self):
        await self.sample("00", "01")
        await self.button.async_press()
        self.hp._toggles["dhw_once"].sent_at -= 16
        await self.button.async_press()
        self.assertEqual(len(self.writes()), 1)
        await self.sample("00", "01")
        await self.button.async_press()
        self.assertEqual(len(self.writes()), 2)

    async def test_external_start(self):
        await self.sample("00", "01")
        await self.sample("00", "00")
        await self.button.async_press()
        await self.sample("01", "00")
        await self.button.async_press()
        self.assertFalse(self.writes())
