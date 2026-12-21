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

## Debugging
Make sure you see proper mqtt messages from the heatpump in a MQTT-Explorer before setting up HA.

Debug messages are not yet fully implemented.

# Features and Limitations
- Allows control over the heatpump
- Only a basic set of sensors is active initially; additional sensors can be enabled by the user in Home Assistant
- When enabling additional sensors, check yourself whether your heat pump can provide the data (for example, in case of a second heating circuit), as not all sensors necessarily deliver values
- Only works with software versions 4.26+ (earlier version are not yet tested)

## WKF and WSP heating circuits

Select the corresponding HC0 through HC4 groups in the integration options. Enable controls only for installed circuits configured for heating. The integration checks the mode, but does not detect circuit installation, cooling-only settings or source-buffer overrides. All ten are disabled by default.

| Circuit | Heating mode | Fixed temperature |
| --- | --- | --- |
| Unmixed (HC0) | 1972 | 1975 (10–50 °C) |
| Mixed 1 (HC1) | 1973 | 1974 (10–60 °C) |
| Mixed 2 (HC2) | 2186 | 2187 (10–60 °C) |
| Mixed 3 (HC3) | 1664 | 1996 (10–60 °C) |
| Mixed 4 (HC4) | 2103 | 2105 (10–60 °C) |

HC3 and HC4 require a cascade installation. The minimum for HC1 changes from 20 °C to 10 °C to match firmware 4.29.37741 (parInfo.ini). The stored temperature is unchanged.

The fixed temperature is unavailable until the pump reports Fixed temperature mode and a numeric setpoint. Heating curve leaves the stored setpoint unchanged. The integration polls the mode even if only the temperature control is enabled.

**Upgrading WKF or WSP** The old heating circuit mode switch is removed. Enable the HC0 Heating mode select and update dashboards and automations. Use `select.select_option` with option `"0"` for Heating curve or `"1"` for Fixed temperature. The HC1 number keeps its current hc1_fixed_temp_req key. Older installations using fixed_temp_req must update references to that entity.

# Contributing
Contributions are welcome! If you'd like to contribute, feel free to pick up anything on the current [GitHub issues](https://github.com/Altrec/remko_mqtt-ha/issues) list!
The naming, translation and grouping of registers can be improved, your input is appreciated. Most of it is in the [remko_regs.py](https://github.com/Altrec/remko_mqtt-ha/blob/master/custom_components/remko_mqtt/remko_regs.py)  

All help improving the integration is appreciated!
