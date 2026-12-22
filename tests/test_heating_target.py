"""Verify the heating water sensors and registry migrations offline."""

import json
from pathlib import Path
from types import SimpleNamespace
from unittest import IsolatedAsyncioTestCase
from unittest.mock import Mock, patch

from custom_components import remko_mqtt as integration
from custom_components.remko_mqtt import number, sensor
from custom_components.remko_mqtt.const import CONF_ID, CONF_MODEL, DOMAIN, ENTITY_VER
from custom_components.remko_mqtt.heatpump import HeatPump
from custom_components.remko_mqtt.remko_regs import ALL, GROUP_HC0, GROUP_HC1

KEY = "heat_water_temp_req"
UID = "pump_" + KEY
GROUPED_UID = "pump_hc1_" + KEY
ACTUAL = "pump_heating_actual_temp"
GROUPED_ACTUAL = "pump_hc1_heating_actual_temp"


def entry_for(model, groups):
    """Simulate a version 2.1 config entry."""
    return SimpleNamespace(
        entry_id="test",
        version=ENTITY_VER,
        minor_version=1,
        data={CONF_ID: "pump", CONF_MODEL: model},
        options={"enabled_groups": groups},
    )


class HeatingTargetTests(IsolatedAsyncioTestCase):
    """Check core discovery and upgrade safety for both families."""

    async def test_core_sensor(self):
        """Create both read-only sensors regardless of selected circuits."""
        for model in ALL:
            for groups in ([], [GROUP_HC0], [GROUP_HC1], [GROUP_HC0, GROUP_HC1]):
                with self.subTest(model=model, groups=groups):
                    entry = entry_for(model, groups)
                    hass = Mock()
                    pump = HeatPump(hass, entry)
                    hass.data = {DOMAIN: Mock(get_heatpump=Mock(return_value=pump))}
                    controls, readings = [], []
                    await number.async_setup_entry(hass, entry, controls.extend)
                    await sensor.async_setup_entry(hass, entry, readings.extend)
                    self.assertFalse(
                        any(c._reg_id in {"5085", "5190"} for c in controls)
                    )
                    (target,) = [s for s in readings if s._reg_id == "5085"]
                    self.assertEqual(target._attr_unique_id, UID)
                    self.assertFalse(target._attr_entity_registry_enabled_default)
                    pump._update_hpstate("5085", "0064")
                    await target.async_update()
                    self.assertEqual(target.state, 10.0)
                    expected = integration._expected_unique_ids(entry)
                    (actual,) = [s for s in readings if s._reg_id == "5190"]
                    self.assertEqual(actual._attr_unique_id, ACTUAL)
                    self.assertTrue(actual._attr_entity_registry_enabled_default)
                    pump._update_hpstate("5190", "00B9")
                    await actual.async_update()
                    self.assertEqual(actual.state, 18.5)
                    self.assertIn(ACTUAL, expected)
                    self.assertNotIn(GROUPED_ACTUAL, expected)
                    self.assertIn(UID, expected)
                    self.assertNotIn(GROUPED_UID, expected)

    def test_labels(self):
        """Check each shipped locale."""
        for path in (Path(sensor.__file__).parent / "translations").glob("*.json"):
            entities = json.loads(path.read_text())["entity"]
            self.assertTrue(entities["sensor"][KEY]["name"])
            self.assertNotIn("hc1_" + KEY, entities["number"])
            self.assertNotIn(KEY, entities["number"])
            self.assertTrue(entities["sensor"]["heating_actual_temp"]["name"])
            self.assertNotIn("hc1_heating_actual_temp", entities["sensor"])

    def setUp(self):
        """Provide a registry scoped by domain, platform and unique ID."""
        self.hass = Mock()
        self.hass.config_entries.async_update_entry.side_effect = (
            lambda entry, **updates: vars(entry).update(updates)
        )
        self.registry = Mock()
        self.rows = {}
        self.registry.async_get_entity_id.side_effect = (
            lambda domain, platform, uid: next(
                (
                    r.entity_id
                    for r in self.rows.values()
                    if r.entity_id.startswith(domain + ".")
                    and r.platform == platform
                    and r.unique_id == uid
                ),
                None,
            )
        )
        self.registry.async_get.side_effect = self.rows.get
        self.registry.async_remove.side_effect = self.rows.pop
        self.registry.async_get_or_create.side_effect = self.create_sensor
        self.registry.async_update_entity.side_effect = self.update_entity
        self.er = self.enterContext(patch.object(integration, "er"))
        self.er.async_get.return_value = self.registry
        self.er.async_entries_for_config_entry.side_effect = lambda registry, owner: [
            r for r in self.rows.values() if r.config_entry_id == owner
        ]

    def update_entity(self, entity_id, **updates):
        """Apply unique ID changes without renaming the entity."""
        if "new_unique_id" in updates:
            updates["unique_id"] = updates.pop("new_unique_id")
        vars(self.rows[entity_id]).update(updates)

    def add(self, entity_id, uid, owner="test", **fields):
        """Insert a registry record."""
        row = SimpleNamespace(
            entity_id=entity_id,
            unique_id=uid,
            platform=DOMAIN,
            config_entry_id=owner,
            **fields
        )
        self.rows[entity_id] = row
        return row

    def create_sensor(self, domain, platform, uid, **fields):
        """Simulate assignment of the new sensor entity ID."""
        self.assertEqual((domain, platform, uid), ("sensor", DOMAIN, UID))
        return self.add(
            "sensor." + fields.pop("suggested_object_id"),
            uid,
            fields.pop("config_entry").entry_id,
            **fields
        )

    async def test_transfer_before_pruning(self):
        """Preserve both legacy key variants through an HC1 deselection."""
        for model in ALL:
            for uid in (UID, GROUPED_UID):
                for disabled in (None, "user", "integration"):
                    self.rows.clear()
                    entry = entry_for(model, [])
                    prefs = dict(
                        device_id="device",
                        disabled_by=disabled,
                        hidden_by="user",
                        name="Custom",
                        icon="mdi:water",
                        area_id="room",
                        labels={"heat"},
                    )
                    self.add("number.custom", uid, **prefs)
                    self.add("sensor.other", "pump_out_temp")
                    for _ in range(2):
                        self.assertTrue(
                            await integration.async_migrate_entry(self.hass, entry)
                        )
                    self.assertEqual(entry.minor_version, 3)
                    await integration._async_prune_stale_entities(
                        self.hass, entry, integration._expected_unique_ids(entry)
                    )
                    self.assertEqual(set(self.rows), {"sensor.custom", "sensor.other"})
                    for key, value in prefs.items():
                        self.assertEqual(
                            getattr(self.rows["sensor.custom"], key), value
                        )

    async def test_existing_sensor_and_foreign_number(self):
        """Retain the destination and skip numbers owned by other entries."""
        self.add("number.old", UID, "other")
        self.add("number.grouped", GROUPED_UID)
        self.add("sensor.saved", UID, name="Keep")
        integration._migrate_heating_target(self.hass, entry_for("WKF", []))
        self.assertEqual(set(self.rows), {"number.old", "sensor.saved"})
        self.registry.async_update_entity.assert_not_called()
        self.registry.async_get_or_create.assert_not_called()

    async def test_failed_transfer(self):
        """Roll back partial creation and keep the originals for retry."""
        entry = entry_for("WSP", [])
        self.add("number.old", UID)
        self.add(
            "number.grouped",
            GROUPED_UID,
            device_id=None,
            disabled_by=None,
            hidden_by=None,
            name="Preferred",
            icon=None,
            area_id=None,
            labels=set(),
        )
        self.registry.async_update_entity.side_effect = RuntimeError
        with self.assertRaises(RuntimeError):
            await integration.async_migrate_entry(self.hass, entry)
        self.assertEqual(entry.minor_version, 1)
        self.assertEqual(set(self.rows), {"number.old", "number.grouped"})
        self.registry.async_update_entity.side_effect = None
        await integration.async_migrate_entry(self.hass, entry)
        self.assertEqual(set(self.rows), {"sensor.grouped"})
        self.assertEqual(
            self.registry.async_update_entity.call_args.kwargs["name"], "Preferred"
        )

    async def test_foreign_destination(self):
        """Do not delete the source when the sensor belongs to another entry."""
        self.add("number.old", UID)
        self.add("sensor.other", UID, "other")
        with self.assertRaises(ValueError):
            integration._migrate_heating_target(self.hass, entry_for("WSP", []))
        self.registry.async_remove.assert_not_called()

    async def test_actual_upgrade(self):
        """Handle direct and draft upgrades before pruning, including retries."""
        for model in ALL:
            for minor in (1, 2):
                for groups in ([], [GROUP_HC1]):
                    self.rows.clear()
                    entry = entry_for(model, groups)
                    entry.minor_version = minor
                    row = self.add(
                        "sensor.custom", GROUPED_ACTUAL, name="Keep", disabled_by="user"
                    )
                    self.add("sensor.target", UID)
                    for _ in range(2):
                        await integration.async_migrate_entry(self.hass, entry)
                        await integration._async_prune_stale_entities(
                            self.hass, entry, integration._expected_unique_ids(entry)
                        )
                    self.assertEqual(entry.minor_version, 3)
                    self.assertIs(self.rows["sensor.custom"], row)
                    self.assertEqual(row.unique_id, ACTUAL)
                    self.assertEqual((row.name, row.disabled_by), ("Keep", "user"))
                    self.assertIn("sensor.target", self.rows)

    async def test_actual_duplicate(self):
        """Prefer the original sensor if both names exist in this entry."""
        entry = entry_for("WKF", [])
        self.add("sensor.original", ACTUAL, name="Keep")
        self.add("sensor.grouped", GROUPED_ACTUAL)
        await integration.async_migrate_entry(self.hass, entry)
        await integration._async_prune_stale_entities(
            self.hass, entry, integration._expected_unique_ids(entry)
        )
        self.assertEqual(set(self.rows), {"sensor.original"})
        self.registry.async_update_entity.assert_not_called()

    async def test_actual_ownership(self):
        """Leave foreign sensors alone and keep a failed upgrade retryable."""
        entry = entry_for("WSP", [])
        entry.minor_version = 2
        row = self.add("sensor.grouped", GROUPED_ACTUAL, "other")
        integration._migrate_heating_actual(self.hass, entry)
        self.registry.async_update_entity.assert_not_called()
        row.config_entry_id = entry.entry_id
        self.add("sensor.original", ACTUAL, "other")
        with self.assertRaises(ValueError):
            await integration.async_migrate_entry(self.hass, entry)
        self.assertEqual(entry.minor_version, 2)
        self.assertEqual(row.unique_id, GROUPED_ACTUAL)
        self.registry.async_remove.assert_not_called()
