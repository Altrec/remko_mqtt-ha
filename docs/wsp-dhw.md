<!-- Added by Remko with assistance from OpenAI Codex on 2026-12-17 to explain WSP one-time DHW control. -->

# One-time domestic hot water heating on WSP

Use the **1x DHW heating** switch to request or cancel a single cycle.
The switch follows the controller's one-time request flag (5058), including
changes made at the controller. It does not indicate compressor operation.

Existing automations can keep calling the **1x DHW heating** button.
It only requests a start while the one-time request is inactive.
Use the switch's turn-on and turn-off actions for new automations.

On WSP 140 firmware 4.29.37741, the web interface changes the action bit
(5693) in either direction. A fixed value can repeat the previous bit and
produce no action. Both controls read the two registers together before
changing the bit. If confirmation fails, check the controller before
trying again. Other clients can change the bit between a read and a write.
