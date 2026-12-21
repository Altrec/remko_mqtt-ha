# Monitoring the unmixed heating circuit (HC0) on WKF and WSP

Select HC0 in the integration options. On the Remko MQTT device page,
open the disabled entities and enable the
readings you need. These sensors are read-only. The pump demand indicates
a request to run and does not confirm water flow.

| Reading | Register | Entity key |
|---|---:|---|
| Circuit target temperature | 5033 | `hc0_target_temp` |
| Actual circuit temperature (existing) | 5034 | `hc0_actual_temp` |
| Actual room temperature | 5050 | `hc0_room_temp` |
| Operating mode | 5069 | `hc0_op_mode` |
| Corrected room setpoint | 5075 | `hc0_room_target_temp` |
| Relative pump speed (existing) | 5576 | `hc0_pump_speed_rel` |
| Pump demand | 5849 | `hc0_pump_demand` |

Compare the circuit target with the existing actual temperature (5034).
Room readings depend on the configured room controller. On Smart-Control
4.29.37741 the HC0 menu requires 1021 = 1 and the room readings are shown
when room control (1287) is nonzero.

After repeated communication errors, the controller can substitute the
corrected room setpoint for the measured room temperature. Check the
controller for faults if the two readings remain identical.
