# Register evidence and review notes

Source: local Smart Control exports `/json/smt18.json` (962 printed pages) and `/json/smtmain.json` (220 printed pages), captured 28 November 2026. Page numbers refer to these local exports, not a public manual. Full vendor exports are not redistributed. The CSV is the earlier v2.3 metadata audit, not a fresh validation of every entity; the following amendments supersede it for v2.3.2.

| Register | Evidence / interpretation | Candidate behavior |
|---|---|---|
| 1975 | smt18 pp.231,264: raw min 100/max 500; p.297 step 10; p.331 one decimal; p.364 default 00c8; p.899 fixed setpoint description | 10–50 °C, 0.1 °C HA step (local MQTT observation, not vendor UI step) |
| 1972/1973 | smtmain pp.96–97 heatingCircuitMode_t: 0 curve, 1 fixed, 2 screed drying | WKF text sensor; 1972 switch retained for 0/1 |
| 1974 | smt18 pp.231,264 raw min 100/max 600 | Existing 20–60 °C bounds retained; review separately |
| 1287 | smt18 p.541 AIselect_t, p.685 Room control; smtmain p.73 enum | 0 Off, 1–3 ControlPanel, 4 KNX, 5 Room sensor, 6 EC-1, 7 combined |
| 1021 | smt18 p.892 unmixed circuit activation | 0/1 text |
| 1231 | smt18 pp.616,894 source buffer tank for modular heat pumps | 0/1 text; renamed |
| 2192/2193 | smtmain p.151 circuitFunction_t | 0 heating, 1 cooling, 2 both |
| 5001 | smt18 pp.539,670 operationModeV2_t; smtmain pp.136–137 | 0–16 labels; derived binary sensors for 2,3,4,6,10,11,15 |
| 5613/5614 | smt18 p.354 decimal precision 1 | factor 0.1, bar |
| 5059/5529 | earlier metadata audit, decimal precision 1 | factor 0.1, l/min |
| 2179/5774 | earlier metadata audit, temperature_t, decimal precision 1 | signed temperature decoder; °C |
| 5027 | smt18 p.665 actual circulation temperature | invalid/missing values filtered; chosen plausibility range −60 to 250 °C is not a verified vendor limit |
| 5085 | local write attempts did not change target; controller computes target | WKF read-only; not proof of universal firmware behavior |

## Scope cautions
The code applies some numeric factors and names to ALL models. WSP definitions have not been independently checked. Other enum mappings are listed in documented_codes.py and the CSV; their full semantic accuracy and firmware applicability remain review items. The candidate also changes query-list construction and MQTT parsing relative to the local baseline. Derived mode sensors use localized strings, and a future implementation could use raw mode codes instead. The switch write guard checks cached mode, not freshness. The candidate does not enforce physical floor temperature limits.

## Statistics migration
For 2179/5774, old raw unitless statistics must not simply be relabeled as °C. Verify affected IDs in Developer Tools > Statistics, back up and reset obsolete statistics if appropriate. Pressure and flow history may also contain old scaling despite unchanged units. Review automations using the former 5085 number entity. No automatic migration is implemented.
