# Second mixed heating circuit (HC2) on WKF and WSP

If your system has a second mixed circuit, open the Remko MQTT device in
Home Assistant and enable the HC2 temperature sensors you need. All four
are read-only and disabled by default.

| Reading | Register | Entity key |
|---|---:|---|
| Target temperature | 5774 | `hc2_target_temp` |
| Actual circuit temperature | 5775 | `hc2_actual_temp` |
| Flow temperature | 5784 | `hc2_flow_temp` |
| Return temperature | 5256 | `hc2_return_temp` |

Smart-Control 4.29.37741 shows the HC2 menu when register 2210 is 1.
The controller calculates the actual circuit temperature by averaging internal
flow and return signals. The integration reads that result directly from 5775.
For mixed outside temperature use the existing shared sensor (5055).

Thanks to [Joris (@jorismocking)](https://github.com/Altrec/remko_mqtt-ha/issues/41#issuecomment-7675912960)
for identifying the HC2 registers in issue #41.
