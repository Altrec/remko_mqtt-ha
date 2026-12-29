# Unknown WKF and WSP temperatures

A WSP 140 running Smart-Control 4.29.37741 reported `0BB8` for DHW
circulation (5027), HC1 return and flow (5123 and 5124), and buffer
temperature (5131) on an installation without those circuits or a buffer.
The outdoor sensor (5032) in the same response reported `0055` (8.5 °C).

For read-only WKF and WSP temperatures, the integration reports the two converter
limits `0BB8` (+300 °C) and `F448` (−300 °C) as **unknown**. A missing
probe or a sensor fault can therefore give the same displayed state.
Check the controller if a fitted probe persistently shows unknown.

An empty MQTT field is skipped and leaves the previous reading unchanged.
The next valid sample restores the reading immediately. Zero and ordinary
negative values remain valid. Existing history is unchanged.

The same rule applies to read-only targets and offsets. Writable temperature
settings retain their existing handling.
