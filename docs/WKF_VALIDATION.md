# WKF v2.3.2 validation

Checked on 29 November 2026 against the live upstream `Altrec/remko_mqtt-ha` master and fork master, both at `1f18fd75d4db78a596ed4b4ae1daf6013dabfa1e` (manifest 0.9.4.2). The supplied `remko_v2_3_2.patch` passed `git apply --check` and applied without conflicts. Production changes follow that patch; Black formatting, regression tests and this report were added during submission preparation.

## Reproducible local checks

Environment: Python 3.12.14, Black 26.10.1.

```sh
python -m unittest discover -s tests -v
python -m black --check custom_components/remko_mqtt tests
git diff --check
```

Results: 8 unit tests passed; Black check passed for the integration and tests; whitespace check passed. All integration Python files parse successfully. The malformed-JSON test deliberately emits one warning.

The dependency-free test loader executes production class definitions from the AST and replaces Home Assistant boundaries. It exercises the production decoder, payload builder, reverse lookup, MQTT message processor and switch write guard. It does not import or initialize the Home Assistant integration.

Covered cases:

- Signed temperature decoding for 2179/5774, including negative values.
- Pressure and flow scaling for 5613/5614/5059/5529.
- English/German enum decoding and unknown-code fallback.
- Duplicate 1972 lookup and raw modes 0, 1 and 2.
- WKF read-only 5085 and retained WSP writable definition.
- 1975 metadata bounds and 10/25/25.1/50 degree payload round trips.
- 1972 switch guard permits cached 0/1 and rejects 2/missing/unknown values.
- Invalid JSON, invalid values containers, invalid individual register values and recovery on a later valid message.

## Outstanding before merge

No live heat pump or Home Assistant runtime test was performed during this submission. Previous local hardware observations in the supplied notes were not independently repeated. WSP numeric scaling and enum semantics still need hardware confirmation. No automatic entity/statistics migration is included. Test 5085 entity replacement, recorder migration, derived operating-mode sensors, query scheduling/deduplication, mode transitions and entity availability in HA. The 1972 write guard uses cached data and does not establish freshness. The 1975 bounds test verifies register metadata and encoding, not physical floor safety or universal firmware support for 0.1 degree writes.
