"""Config flow for Remko MQTT integration."""

import logging
from typing import Any

import probatio as vol

from homeassistant import config_entries
from homeassistant.components.mqtt import valid_subscribe_topic
from homeassistant.core import callback
from homeassistant.helpers import config_validation as cv, selector

from .const import CONF_FREQ, CONF_ID, CONF_MODEL, CONF_MQTT_NODE, DOMAIN, ENTITY_VER
from .remko_regs import (
    GROUP_BUFFER,
    GROUP_CIRCULATION,
    GROUP_CORE,
    GROUP_DHW,
    GROUP_DIAGNOSTICS,
    GROUP_HC0,
    GROUP_HC1,
    GROUP_HC2,
    GROUP_HC3,
    GROUP_HC4,
    GROUP_SCHEDULES,
    WKF,
    WSP,
)

_LOGGER = logging.getLogger(__name__)

CONF_ENABLED_GROUPS = "enabled_groups"
DEFAULT_ENABLED_GROUPS = [GROUP_DHW, GROUP_HC0, GROUP_HC1]

MODEL_OPTIONS = [
    selector.SelectOptionDict(value=WKF, label="WKF Serie"),
    selector.SelectOptionDict(value=WSP, label="WSP Serie"),
]

GROUP_OPTIONS = [
    selector.SelectOptionDict(value=GROUP_DHW, label="DHW"),
    selector.SelectOptionDict(value=GROUP_CIRCULATION, label="Circulation"),
    selector.SelectOptionDict(value=GROUP_BUFFER, label="Buffer"),
    selector.SelectOptionDict(value=GROUP_HC0, label="HC0"),
    selector.SelectOptionDict(value=GROUP_HC1, label="HC1"),
    selector.SelectOptionDict(value=GROUP_HC2, label="HC2"),
    selector.SelectOptionDict(value=GROUP_HC3, label="HC3"),
    selector.SelectOptionDict(value=GROUP_HC4, label="HC4"),
    selector.SelectOptionDict(value=GROUP_SCHEDULES, label="Schedules"),
    selector.SelectOptionDict(value=GROUP_DIAGNOSTICS, label="Diagnostics"),
]

ALLOWED_GROUPS = {opt["value"] for opt in GROUP_OPTIONS}


def _normalize_prefix(prefix: str) -> str:
    if prefix.endswith("/#"):
        return prefix[:-2]
    if prefix.endswith("/"):
        return prefix[:-1]
    return prefix


class DomainConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    """Component config flow."""

    VERSION = ENTITY_VER

    async def async_step_user(self, user_input: dict[str, Any] | None = None):
        """Handle initial step."""
        schema = vol.Schema(
            {
                vol.Required(CONF_ID, default="REMKO_MQTT"): cv.string,
                vol.Required(CONF_MODEL, default=WKF): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=MODEL_OPTIONS,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    ),
                ),
                vol.Required(CONF_MQTT_NODE, default="V04P28"): cv.string,
                vol.Required(CONF_FREQ, default=60): cv.positive_int,
                vol.Optional(
                    CONF_ENABLED_GROUPS, default=DEFAULT_ENABLED_GROUPS
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=GROUP_OPTIONS,
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    ),
                ),
            }
        )

        if user_input is None:
            return self.async_show_form(step_id="user", data_schema=schema)

        id_name = user_input.get(CONF_ID, "")
        if not id_name or " " in id_name:
            return self.async_show_form(
                step_id="user", data_schema=schema, errors={"base": "invalid_id"}
            )

        await self.async_set_unique_id(id_name)
        self._abort_if_unique_id_configured()

        prefix = _normalize_prefix(user_input.get(CONF_MQTT_NODE, ""))
        try:
            valid_subscribe_topic(f"{prefix}/#")
        except ValueError, TypeError:
            return self.async_show_form(
                step_id="user", data_schema=schema, errors={"base": "invalid_nodename"}
            )

        selected_groups = [
            g
            for g in user_input.get(CONF_ENABLED_GROUPS, DEFAULT_ENABLED_GROUPS)
            if g in ALLOWED_GROUPS and g != GROUP_CORE
        ]

        return self.async_create_entry(
            title=id_name,
            data={
                CONF_ID: id_name,
                CONF_MODEL: user_input[CONF_MODEL],
                CONF_MQTT_NODE: prefix,
                CONF_FREQ: user_input[CONF_FREQ],
            },
            options={
                CONF_MODEL: user_input[CONF_MODEL],
                CONF_MQTT_NODE: prefix,
                CONF_FREQ: user_input[CONF_FREQ],
                CONF_ENABLED_GROUPS: selected_groups,
            },
        )

    @staticmethod
    @callback
    def async_get_options_flow(
        config_entry: config_entries.ConfigEntry,
    ) -> config_entries.OptionsFlow:
        """Return the options flow handler for the provided config entry."""
        return OptionsFlow()


class OptionsFlow(config_entries.OptionsFlow):
    """Remko MQTT config flow options handler."""

    async def async_step_init(self, user_input: dict[str, Any] | None = None):
        """Manage the options."""
        opts = self.config_entry.options
        data = self.config_entry.data

        current_model = opts.get(CONF_MODEL, data.get(CONF_MODEL, WKF))
        current_node = opts.get(CONF_MQTT_NODE, data.get(CONF_MQTT_NODE, ""))
        current_freq = opts.get(CONF_FREQ, data.get(CONF_FREQ, 60))
        current_groups = [
            g
            for g in opts.get(CONF_ENABLED_GROUPS, DEFAULT_ENABLED_GROUPS)
            if g in ALLOWED_GROUPS and g != GROUP_CORE
        ]

        schema = vol.Schema(
            {
                vol.Required(
                    CONF_MODEL, default=current_model
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=MODEL_OPTIONS,
                        mode=selector.SelectSelectorMode.DROPDOWN,
                    ),
                ),
                vol.Required(CONF_MQTT_NODE, default=current_node): cv.string,
                vol.Required(CONF_FREQ, default=current_freq): cv.positive_int,
                vol.Optional(
                    CONF_ENABLED_GROUPS, default=current_groups
                ): selector.SelectSelector(
                    selector.SelectSelectorConfig(
                        options=GROUP_OPTIONS,
                        multiple=True,
                        mode=selector.SelectSelectorMode.LIST,
                    ),
                ),
            }
        )

        if user_input is None:
            return self.async_show_form(step_id="init", data_schema=schema)

        prefix = _normalize_prefix(user_input.get(CONF_MQTT_NODE, ""))
        try:
            valid_subscribe_topic(f"{prefix}/#")
        except ValueError, TypeError:
            return self.async_show_form(
                step_id="init", data_schema=schema, errors={"base": "invalid_nodename"}
            )

        selected_groups = [
            g
            for g in user_input.get(CONF_ENABLED_GROUPS, [])
            if g in ALLOWED_GROUPS and g != GROUP_CORE
        ]

        return self.async_create_entry(
            title="",
            data={
                CONF_MODEL: user_input[CONF_MODEL],
                CONF_MQTT_NODE: prefix,
                CONF_FREQ: user_input[CONF_FREQ],
                CONF_ENABLED_GROUPS: selected_groups,
            },
        )
