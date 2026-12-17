"""Added by Remko with assistance from OpenAI Codex on 2026-12-17.
Check WSP one-time DHW commands without a broker or a live heat pump.
"""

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
        self.hp._active_regs = [5058]
        self.button = HeatPumpButton(
            hass, self.hp, entry, "dhw_heating", "5693", "action", True
        )
        self.switch = HeatPumpSwitch(hass, self.hp, entry, "dhw_once", "5058", True)
        self.active = False
        self.bit = 1
        self.writes = []
        self.enterContext(patch.object(heatpump.mqtt, "async_publish", self.publish))
        self.enterContext(patch.object(asyncio, "sleep", new=AsyncMock()))

    async def publish(self, hass, topic, payload, qos, retain):
        self.assertFalse(retain)
        data = json.loads(payload)
        if "values" in data:
            self.writes.append(data["values"])
            self.bit = 1 - self.bit
            self.assertEqual(data["values"], {"5693": f"{self.bit:02d}"})
            self.active = not self.active
            return
        self.assertTrue({5058, 5693}.issubset(data["query_list"]))
        values = {"5058": f"{int(self.active):02d}", "5693": f"{self.bit:02d}"}
        for retained, sample in [
            (True, values),
            (False, {"5058": "00"}),
            (False, dict(values, **{"5693": "FF"})),
            (False, values),
        ]:
            self.assertFalse(self.hp._dhw_reply.done())
            await self.hp._process_message(
                SimpleNamespace(
                    topic=self.hp._data_topic,
                    retain=retained,
                    payload=json.dumps({"values": sample}),
                )
            )

    async def test_start_stop_and_repeated_requests(self):
        for bit in (0, 1):
            self.bit = bit
            self.writes.clear()
            await self.switch.async_turn_off()
            self.assertFalse(self.writes)
            await asyncio.gather(self.button.async_press(), self.switch.async_turn_on())
            await self.button.async_press()
            await self.switch.async_update()
            self.assertTrue(self.switch._attr_is_on)
            self.assertEqual(len(self.writes), 1)
            await self.switch.async_turn_off()
            await self.switch.async_turn_off()
            await self.switch.async_update()
            self.assertFalse(self.switch._attr_is_on)
            self.assertEqual(len(self.writes), 2)

    async def test_unconfirmed_write_is_not_retried(self):
        self.hp._read_dhw_once = AsyncMock(return_value=(False, 1))
        with self.assertRaises(HomeAssistantError):
            await self.button.async_press()
        self.assertEqual(self.writes, [{"5693": "00"}])

    async def test_missing_status_prevents_write(self):
        with patch.object(heatpump.mqtt, "async_publish", new=AsyncMock()) as send:
            with patch.object(asyncio, "wait_for", side_effect=TimeoutError):
                with self.assertRaises(HomeAssistantError):
                    await self.button.async_press()
            self.assertEqual(send.await_count, 1)
            self.assertNotIn("values", json.loads(send.await_args.args[2]))

    async def test_startup_poll_and_model_scope(self):
        entry = SimpleNamespace(disabled=False, unique_id=self.switch._attr_unique_id)
        self.hp._active_regs = [5001]
        self.hp.mqtt_keep_alive = AsyncMock()
        with patch.object(heatpump.er, "async_get"), patch.object(
            heatpump.er, "async_entries_for_config_entry", return_value=[entry]
        ):
            await self.hp.build_query_list(self.hp._hass)
        self.assertEqual(self.hp._active_regs, [5058])
        self.assertNotIn("dhw_once", get_remko_regs(WKF))
        self.hp._model = WKF
        self.hp.send_mqtt_reg = AsyncMock()
        await self.button.async_press()
        self.hp.send_mqtt_reg.assert_awaited_once_with("dhw_heating", 0)
