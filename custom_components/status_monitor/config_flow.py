from __future__ import annotations

import asyncio
import json
import logging
from typing import Any

import jmespath
import voluptuous as vol
from homeassistant import config_entries
from homeassistant.const import CONF_NAME, CONF_VERIFY_SSL
from homeassistant.data_entry_flow import FlowResult
from homeassistant.helpers import selector
from homeassistant.helpers.aiohttp_client import async_get_clientsession
from yarl import URL

from .const import (
    CONF_COMPONENTS_ENDPOINT,
    CONF_COMPONENTS_PATH,
    CONF_COMPONENT_NAME_PATH,
    CONF_COMPONENT_STATUS_PATH,
    CONF_ENDPOINT,
    CONF_HEADERS,
    CONF_INTERVAL,
    CONF_PROVIDER,
    CONF_STATUS_MAP,
    CONF_STATUS_PATH,
    DEFAULT_INTERVAL,
    DOMAIN,
    MAX_INTERVAL,
    MIN_INTERVAL,
    PROVIDERS,
    REQUEST_TIMEOUT,
)
from .providers import get_provider

_LOGGER = logging.getLogger(__name__)

MULTILINE = selector.TextSelector(selector.TextSelectorConfig(multiline=True))
USER_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_NAME): str,
        vol.Required(CONF_PROVIDER, default="auto"): selector.SelectSelector(
            selector.SelectSelectorConfig(
                options=["auto", "generic"], translation_key=CONF_PROVIDER
            )
        ),
        vol.Required(CONF_ENDPOINT): str,
        vol.Optional(CONF_HEADERS): MULTILINE,
        vol.Optional(CONF_VERIFY_SSL, default=True): bool,
        vol.Optional(CONF_INTERVAL, default=DEFAULT_INTERVAL): vol.All(
            int, vol.Clamp(min=MIN_INTERVAL, max=MAX_INTERVAL)
        ),
    }
)
GENERIC_PATHS = (
    CONF_STATUS_PATH,
    CONF_COMPONENTS_PATH,
    CONF_COMPONENT_NAME_PATH,
    CONF_COMPONENT_STATUS_PATH,
)
GENERIC_SCHEMA = vol.Schema(
    {
        vol.Required(CONF_STATUS_PATH): str,
        vol.Optional(CONF_COMPONENTS_PATH): str,
        vol.Optional(CONF_COMPONENT_NAME_PATH, default="name"): str,
        vol.Optional(CONF_COMPONENT_STATUS_PATH, default="status"): str,
        vol.Optional(CONF_STATUS_MAP): MULTILINE,
    }
)


def _parse_json_dict(value: str | None) -> dict:
    data = json.loads(value) if value else {}
    if not isinstance(data, dict):
        raise ValueError("JSON must be an object")
    return data


def _parse_url(value: str) -> URL:
    value = value.strip()
    url = URL(value if "://" in value else f"https://{value}")
    if url.scheme not in ("http", "https") or not url.host:
        raise ValueError("Not a web address")
    return url


def _candidates(url: URL) -> list[dict[str, str]]:
    """The API of each supported system, for any page of its site or its exact JSON address."""
    exact = url.path.endswith(".json")
    statuspage, betterstack = PROVIDERS["statuspage"], PROVIDERS["betterstack"]
    instatus = PROVIDERS["instatus"]
    site = url.origin()
    return [
        {
            CONF_PROVIDER: "statuspage",
            CONF_ENDPOINT: str(url if exact else site.with_path(statuspage["status_endpoint"])),
            CONF_COMPONENTS_ENDPOINT: str(
                url.with_name("components.json")
                if exact
                else site.with_path(statuspage["components_endpoint"])
            ),
        },
        {
            CONF_PROVIDER: "betterstack",
            CONF_ENDPOINT: str(url if exact else site.with_path(betterstack["status_endpoint"])),
        },
        {
            CONF_PROVIDER: "instatus",
            CONF_ENDPOINT: str(url if exact else site.with_path(instatus["status_endpoint"])),
            CONF_COMPONENTS_ENDPOINT: str(site.with_path(instatus["components_endpoint"])),
        },
    ]


class StatusMonitorConfigFlow(config_entries.ConfigFlow, domain=DOMAIN):
    VERSION = 1

    def __init__(self) -> None:
        self._data: dict[str, Any] = {}

    @staticmethod
    def async_get_options_flow(config_entry):
        return StatusMonitorOptionsFlow()

    async def _async_fetch(self, data: dict[str, Any]) -> dict[str, Any] | None:
        provider = get_provider(data[CONF_PROVIDER], data, async_get_clientsession(self.hass))
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                return await provider.async_fetch()
        except Exception as err:
            _LOGGER.debug("Could not read %s as %s", data[CONF_ENDPOINT], data[CONF_PROVIDER], exc_info=err)
            return None

    async def async_step_user(self, user_input=None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            self._data = dict(user_input)
            try:
                url = _parse_url(user_input[CONF_ENDPOINT])
            except ValueError:
                errors[CONF_ENDPOINT] = "invalid_url"
            try:
                self._data[CONF_HEADERS] = _parse_json_dict(user_input.get(CONF_HEADERS))
            except ValueError:
                errors[CONF_HEADERS] = "invalid_json"

            if not errors and user_input[CONF_PROVIDER] == "generic":
                self._data[CONF_ENDPOINT] = str(url)
                return await self.async_step_generic()
            if not errors:
                for candidate in _candidates(url):
                    data = {**self._data, **candidate}
                    if await self._async_fetch(data):
                        return self.async_create_entry(title=user_input[CONF_NAME], data=data)
                errors["base"] = "cannot_connect"

        return self.async_show_form(
            step_id="user",
            data_schema=self.add_suggested_values_to_schema(USER_SCHEMA, user_input),
            errors=errors,
        )

    async def async_step_generic(self, user_input=None) -> FlowResult:
        errors: dict[str, str] = {}
        if user_input is not None:
            for key in GENERIC_PATHS:
                try:
                    if user_input.get(key):
                        jmespath.compile(user_input[key])
                except jmespath.exceptions.JMESPathError:
                    errors[key] = "invalid_path"
            try:
                status_map = _parse_json_dict(user_input.get(CONF_STATUS_MAP))
            except ValueError:
                errors[CONF_STATUS_MAP] = "invalid_json"

            if not errors:
                self._data |= {key: user_input.get(key) for key in GENERIC_PATHS}
                self._data[CONF_STATUS_MAP] = status_map
                result = await self._async_fetch(self._data)
                if result is None:
                    errors["base"] = "cannot_connect"
                elif result["overall_raw"] is None:
                    errors[CONF_STATUS_PATH] = "status_not_found"
                else:
                    return self.async_create_entry(title=self._data[CONF_NAME], data=self._data)

        return self.async_show_form(
            step_id="generic",
            data_schema=self.add_suggested_values_to_schema(GENERIC_SCHEMA, user_input),
            errors=errors,
        )


class StatusMonitorOptionsFlow(config_entries.OptionsFlow):
    async def async_step_init(self, user_input=None):
        if user_input:
            return self.async_create_entry(title="", data=user_input)

        current = {**self.config_entry.data, **self.config_entry.options}
        schema = vol.Schema(
            {
                vol.Optional(
                    CONF_INTERVAL,
                    default=current.get(CONF_INTERVAL, DEFAULT_INTERVAL),
                ): vol.All(int, vol.Clamp(min=MIN_INTERVAL, max=MAX_INTERVAL)),
                vol.Optional(
                    CONF_VERIFY_SSL,
                    default=current.get(CONF_VERIFY_SSL, True),
                ): bool,
            }
        )
        return self.async_show_form(step_id="init", data_schema=schema)
