# WKF and WSP diagnostics

Both models offer five records. Their relevance depends on the equipment
and controller configuration.

| ID | Condition |
|---|---|
| 7109 | Communication fault with heat pump 1 (model-dependent) |
| 7156 | HC0 Room thermostat offline |
| 7206 | Outdoor temperature sensor open circuit |
| 8101 | Insufficient flow for heat pump start |
| 8132 | Frost protection mode active |

WSP also offers 26 records from the RS2A-HTW driver. WKF support is
based on firmware analysis of Smart-Control 4.29.37741 and has not
been verified on WKF hardware.

Select Diagnostics under Entity groups in the integration options.
Open the Remko MQTT device in Home Assistant and enable the diagnostic
entities you want. Each record offers two independently optional
entities. Enabling either one requests the register once per query list.
The integration uses its existing MQTT subscription and sends no control
commands for these entities. Reloading preserves both entities while the
group is selected. Deselecting Diagnostics removes both from the registry.

- A binary sensor reports the current condition. For example, **HC0 Room thermostat offline
  (ID7156)** is a problem. The problem names include the register ID.
- **Frost protection mode active** (8132) uses the running class because
  normal heating schedules can activate it.
- A timestamp sensor such as **HC0 Room thermostat offline last change** shows the time
  stored by the controller. It can remain populated after a problem clears.
  A zero timestamp is unknown.

## Interpreting the records

On WSP 140 firmware 4.29.37741 each record contains eight bytes. The first
four encode Unix time in seconds, the next two are auxiliary data, and the
last two hold the active register number or zero when inactive. For example,
the MQTT value `6ADB5BAE00000000` for 7206 indicates an inactive condition
with a recorded change at 2026-10-23 13:05:50 UTC. A malformed record or
different nonzero code makes both states unknown.

The controller can update the time on activation or clearance. The time
can lag the binary transition or be refreshed after a controller restart.
It is neither a history of occurrences nor necessarily the last activation
in the controller's error log. The integration never substitutes its own clock.
