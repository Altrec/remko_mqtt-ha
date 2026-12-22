"""Check shared sensor discovery and registry upgrades without MQTT."""

from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, Mock, patch

from custom_components import remko_mqtt as integration
from custom_components.remko_mqtt import sensor
from custom_components.remko_mqtt.const import CONF_ID, CONF_MODEL, DOMAIN
from custom_components.remko_mqtt.heatpump import HeatPump
from custom_components.remko_mqtt.remko_regs import ALL, GROUP_HC0, GROUP_HC1, GROUP_HC2


class CoreSensorTests(IsolatedAsyncioTestCase):
    """Cover both model families and direct upgrades from ungrouped releases."""

    def setUp(self):
        """Provide a config entry and a registry with editable sensor rows."""
        self.entry = Mock(
            entry_id="entry", data={CONF_ID: "pump", CONF_MODEL: "WSP"}, options={}
        )
        self.hass = Mock(data={}, is_running=False)
        self.hass.config_entries.async_forward_entry_setups = AsyncMock()
        self.rows = {}
        self.registry = Mock()
        self.registry.async_get.side_effect = self.rows.get
        self.registry.async_get_entity_id.side_effect = self.lookup
        self.registry.async_update_entity.side_effect = self.update
        self.registry.async_remove.side_effect = self.rows.pop
        er = self.enterContext(patch.object(integration, "er"))
        er.async_get.return_value = self.registry
        er.async_entries_for_config_entry.side_effect = lambda registry, entry_id: [
            row for row in self.rows.values() if row.config_entry_id == entry_id
        ]

    def lookup(self, domain, platform, unique_id):
        """Resolve only this integration's sensors."""
        self.assertEqual((domain, platform), ("sensor", DOMAIN))
        return next(
            (key for key, row in self.rows.items() if row.unique_id == unique_id), None
        )

    def update(self, entity_id, *, new_unique_id):
        """Allow only an in-place unique ID change."""
        self.rows[entity_id].unique_id = new_unique_id

    def add(self, name, key, owner="entry"):
        """Create a user-customized entity."""
        entity_id = f"sensor.{name}"
        self.rows[entity_id] = SimpleNamespace(
            entity_id=entity_id,
            unique_id="pump_" + key,
            config_entry_id=owner,
            name=name,
            disabled_by="user",
            area_id="utility",
        )

    async def test_discovery(self):
        """Discover each disabled sensor once, including without any circuits."""
        expected = {
            "5055": "pump_mixed_temp",
            "5132": "pump_hc0_flow_temp",
            "5148": "pump_room_climate",
        }
        for model in ALL:
            for groups in (
                [],
                [GROUP_HC0],
                [GROUP_HC1],
                [GROUP_HC2],
                [GROUP_HC0, GROUP_HC1],
            ):
                with self.subTest(model=model, groups=groups):
                    self.entry.data[CONF_MODEL] = model
                    self.entry.options = {"enabled_groups": groups}
                    pump = HeatPump(self.hass, self.entry)
                    self.hass.data[DOMAIN] = Mock(get_heatpump=Mock(return_value=pump))
                    readings = []
                    await sensor.async_setup_entry(
                        self.hass, self.entry, readings.extend
                    )
                    for reg, uid in expected.items():
                        (item,) = [s for s in readings if s._reg_id == reg]
                        self.assertEqual(item._attr_unique_id, uid)
                        self.assertFalse(item._attr_entity_registry_enabled_default)
                        self.assertIn(uid, integration._expected_unique_ids(self.entry))

    async def test_upgrade_before_pruning(self):
        """Keep entity IDs and preferences across setup and reload."""
        self.add("supply", "hp_flow_temp")
        self.add("mode", "hc1_room_climate")
        self.add("outside", "mixed_temp")
        self.add("other", "out_temp")
        expected = {key: vars(row).copy() for key, row in self.rows.items()}
        expected["sensor.supply"]["unique_id"] = "pump_hc0_flow_temp"
        expected["sensor.mode"]["unique_id"] = "pump_room_climate"
        with patch.object(integration.RemkoWorker, "add_entry", new_callable=AsyncMock):
            for _ in range(2):
                await integration.async_setup_entry(self.hass, self.entry)
                self.assertEqual(
                    {key: vars(row) for key, row in self.rows.items()}, expected
                )
        self.assertEqual(self.registry.async_update_entity.call_count, 2)
        self.registry.async_remove.assert_not_called()

    async def test_existing_destination(self):
        """Keep the current sensor when both keys exist."""
        self.add("old", "hp_flow_temp")
        self.add("current", "hc0_flow_temp")
        integration._migrate_core_sensors(self.hass, self.entry)
        await integration._async_prune_stale_entities(
            self.hass, self.entry, integration._expected_unique_ids(self.entry)
        )
        self.assertEqual(list(self.rows), ["sensor.current"])
        self.registry.async_update_entity.assert_not_called()

    def test_foreign_entries(self):
        """Never reassign a different pump's sensor or overwrite its destination."""
        self.add("foreign", "hp_flow_temp", "other")
        integration._migrate_core_sensors(self.hass, self.entry)
        self.add("old", "hc1_room_climate")
        self.add("occupied", "room_climate", "other")
        with self.assertRaises(ValueError):
            integration._migrate_core_sensors(self.hass, self.entry)
        self.registry.async_update_entity.assert_not_called()
        self.registry.async_remove.assert_not_called()
