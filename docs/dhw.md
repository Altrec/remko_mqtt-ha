# WKF and WSP one-time DHW heating

Select the DHW group in the integration options to expose these controls.
The switch defaults to enabled and the existing start button stays opt-in.
Removing DHW removes both entities. After re-enabling it, wait for a fresh
MQTT update before requesting a cycle.

The switch follows the controller's single-cycle request, including changes
made at the controller. It does not show compressor operation. The existing
button requests ON only. Either enabled entity polls both registers.

A toggle_switch names its action in FIELD_ACTION. On both models the state comes
from 5058 and a change to 5693 triggers the action. Both bits must come
from one non-retained snapshot within the watchdog interval. Commands
return after MQTT publication. Check the switch for actual feedback.

Repeated requests during the transition issue no additional write. An
opposite request raises an error until feedback matches or a fresh valid
pair arrives at least 15 seconds after the command. No automatic retries.
Other clients can still change the controller between a sample and a write.
