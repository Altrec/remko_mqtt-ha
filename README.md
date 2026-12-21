# Home Assistant Remko-MQTT Integration

![python badge](https://img.shields.io/badge/Made%20with-Python-limegreen)
![HassFest tests](https://github.com/Altrec/remko_mqtt-ha/workflows/Validate%20with%20hassfest/badge.svg)
![github contributors](https://img.shields.io/github/contributors/Altrec/remko_mqtt-ha)
![last commit](https://img.shields.io/github/last-commit/Altrec/remko_mqtt-ha)

This integration allows you to control and monitor your Remko heatpump from Home Assistant. 

# Prerequisite
You need a configured MQTT connection to your heatpump. (Directly or via a broker/bridge like Mosquitto). Username and password are needed for the connection.
- The username is "0000000000000000"
- The password can be found in the smt.min.js file from the web interface.
- ![smt.min.js](docs/smt.min.js.png)

Example config for Mosquitto: (add to mosquitto.conf)
```
# Remko
connection remko-bridge
address <ip_adress>:1883

# Maybe edit V04P28 to match the topic of your heatpump
topic V04P28/# both 0

remote_username 0000000000000000
remote_password <your_password>

start_type automatic
cleansession true
bridge_protocol_version mqttv311
```

# Steps to install
The integration can be installed via [HACS](https://hacs.xyz/), or by manually copying the [`remko_mqtt`](https://github.com/Altrec/remko_mqtt-ha/tree/master/custom_components/) directory to Home Assistant's `config/custom_components/` directory.

There's a [`custom card`](https://github.com/Altrec/remko_mqtt-ha/blob/master/remko_timeprogram_card.js) available to edit the heatpump's time programs (dhw and hc) which has to be added manually.

Use 15-minute boundaries for heating and DHW time programs. A full day is displayed as `00:00` to `24:00`. The `remko_mqtt.update_timeprogram` action also accepts `00:00` as a midnight stop for existing automations. Use `24:00` only as a stop time.

# Configuration
This integration can be configured through the Home Assistant UI. From the Devices & Services page click 'Add Integration' and search for 'Remko MQTT'.

_The heatpump sends a message every second. To reduce log entries you can skip messages with the 'Skipped MQTT messages' config option._

## Heating circuit schedules

On WKF and WSP, select **Schedules** for the weekly programs. Select a circuit group (HC0–HC4) for its **Timeprogram function** dropdown, which determines what happens outside scheduled hours. The two group choices are independent. HC0 retains its current keys and defaults.

| Circuit | Function | Program A | Program B | Program C |
| --- | --- | --- | --- | --- |
| HC0 | 2149 | 1785 | 1941 | 1942 |
| HC1 | 2150 | 1784 | 1943 | 1944 |
| HC2 | 2153 | 2194 | 2195 | 2196 |
| HC3 | 2154 | 1559 | 1558 | 1077 |
| HC4 | 2155 | 2108 | 2110 | 2112 |

Each circuit stores three independent weekly schedules. The shared User profile (1936) selects A, B or C across all circuits. HC3 and HC4 require a cascade. The four new function selects and twelve new schedule sensors are disabled by default.

Enable the relevant schedule sensor on the device page. Read its `timeprogram` attribute and use the `remko_mqtt.update_timeprogram` action with that sensor's entity ID and the complete weekly schedule. Omitted days are cleared. Editing a schedule does not select the active profile.

The integration does not detect installed circuits or cascade status. For automations, use `select.select_option` with `"0"` for Reduction or `"1"` for Deactivation. The latter applies to that circuit only.

## Debugging
Make sure you see proper mqtt messages from the heatpump in a MQTT-Explorer before setting up HA.

Debug messages are not yet fully implemented.

# Features and Limitations
- Allows control over the heatpump
- Only a basic set of sensors is active initially; additional sensors can be enabled by the user in Home Assistant
- When enabling additional sensors, check yourself whether your heat pump can provide the data (for example, in case of a second heating circuit), as not all sensors necessarily deliver values
- Only works with software versions 4.26+ (earlier version are not yet tested)

# Contributing
Contributions are welcome! If you'd like to contribute, feel free to pick up anything on the current [GitHub issues](https://github.com/Altrec/remko_mqtt-ha/issues) list!
The naming, translation and grouping of registers can be improved, your input is appreciated. Most of it is in the [remko_regs.py](https://github.com/Altrec/remko_mqtt-ha/blob/master/custom_components/remko_mqtt/remko_regs.py)  

All help improving the integration is appreciated!
