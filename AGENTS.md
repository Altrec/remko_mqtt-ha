# AGENTS.md

## Project Overview
Home Assistant custom integration for **Remko MQTT** heat pumps (supporting `WKF` and `WSP` series). It communicates bidirectionally with the heat pump controller via MQTT (`HOST2CLIENT` / `CLIENT2HOST`), maps raw hex register values to typed Home Assistant entities, and uses Home Assistant's native translation system for all UI strings and entity states.

## Repository Structure
```text
custom_components/remko_mqtt/
├── __init__.py                 # Integration setup, entry migration, platform forwarding
├── binary_sensor.py            # Binary sensor entities
├── button.py                   # Action / button entities (e.g., 1x DHW heating, time programs)
├── config_flow.py              # Config and options flow (no language selector)
├── const.py                    # Constants (DOMAIN, CONF_*, ENTITY_VER, etc.)
├── heatpump.py                 # MQTT client, watchdog, query list builder, state handling
├── manifest.json               # Home Assistant integration manifest
├── number.py                   # Writable numeric setpoint entities
├── remko_regs.py               # Central register definitions and model filtering
├── select.py                   # Mode/option select entities
├── sensor.py                   # Telemetry, energy, and enum sensor entities
├── services.yaml               # Custom Home Assistant services (e.g., time programs)
├── switch.py                   # Switch entities
├── timeprogram_converter.py    # Hex <-> JSON converter for Remko time programs
└── translations/
    ├── cs.json
    ├── de.json
    ├── en.json
    ├── fr.json
    ├── it.json
    ├── nl.json
    └── pl.json
```

## Key Architecture & Conventions
- **Register definitions (`remko_regs.py`):**
  - Model constants: `WKF = "wkf"`, `WSP = "wsp"`, `ALL = {WKF, WSP}`.
  - `REMKO_REGISTERS` tuple format: `(Entity_Key, [Register_ID, Type, Unit, Min, Max, Factor, Active], Supported_Models, Groups)`.
  - Field index constants: `FIELD_REGID = 0`, `FIELD_REGTYPE = 1`, `FIELD_UNIT = 2`, `FIELD_MINVALUE = 3`, `FIELD_MAXVALUE = 4`, `FIELD_FACTOR = 5`, `FIELD_ACTIVE = 6`.
  - Organize entities by **logical groups** (e.g., `core`, `dhw`, `hc0`, `hc1`, `hc2`, `diagnostics`). `core` is always enabled; optional groups are controlled via `enabled_groups` in the config/options flow.
  - Include **only basic and diagnostic entities**—do **not** add or reintroduce expert/installer configuration registers (those should be changed directly on the heat pump).
  - Keep `REMKO_REGISTERS` **strictly sorted first by group, then by `reg_id`**.
  - Do **not** reintroduce removed helpers or mappings (`MODE_KEY_MAPS`, `get_mode_key`, `get_mode_int_from_key`, or register-to-key mapping tables).
- **Native HA translations (`translations/*.json`):**
  - `CONF_LANGUAGE` has been completely removed; all localization is handled natively by Home Assistant across `cs.json`, `de.json`, `en.json`, `fr.json`, `it.json`, `nl.json`, and `pl.json`.
  - Entities use `_attr_has_entity_name = True` and `_attr_translation_key = "<entity_key>"`. Do not hardcode display strings in Python code.
  - Keep entries in all translation files **sorted alphabetically** and structurally in sync across all 7 languages.
- **Async & Event Handling:**
  - Entities are event-driven (listening to `{domain}_{id}_msg_rec_event`). Avoid unnecessary `async_create_task` wrappers when you can `await` directly or use a synchronous callback.
  - Use explicit tuple syntax for multiple exceptions: `except (ValueError, TypeError):`.
  - Use `%s` formatting in `_LOGGER` calls rather than f-strings.
- **Config Flow & Migrations:**
  - When changing config/options flow fields in `config_flow.py`, update `config.step.user.data` and `options.step.user.data` in all translation files.
  - Bump `ENTITY_VER` in `const.py` when breaking entity registry changes require `async_migrate_entry` cleanup.

## Validation & Tooling
- **GitHub Actions:** `hassfest` and HACS validation are active on the repository. Ensure `manifest.json`, `services.yaml`, and all `translations/*.json` files remain valid and compliant.
- **Linting:** Follow `ruff` rules (used locally in VS Code), including:
  - Module-level docstrings (`D100`) and docstrings for classes/methods.
  - Sorted imports (`I001`: stdlib, third-party / Home Assistant, local relative imports).
  - Clean exception handling and logging style.

## Guardrails
- Keep protocol logic (register IDs, scaling factors, hex/int conversions, model flags `WKF`/`WSP`) centralized in `remko_regs.py` and `heatpump.py`—do not scatter register-specific special cases across platform files.
- Do not change existing register IDs, scaling factors, or supported-model assignments without explicit confirmation.
- Preserve existing ordering: `remko_regs.py` sorted first by group, then by `reg_id`, and `translations/*.json` sorted alphabetically.
