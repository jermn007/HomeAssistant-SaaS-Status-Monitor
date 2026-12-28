from __future__ import annotations

import abc
from typing import Any, Dict, List, Optional

import aiohttp
import jmespath

from homeassistant.const import CONF_TIMEOUT, CONF_VERIFY_SSL
from homeassistant.helpers.aiohttp_client import async_get_clientsession

from ..const import (
    CONF_COMPONENTS_ENDPOINT,
    CONF_COMPONENTS_PATH,
    CONF_COMPONENT_NAME_PATH,
    CONF_COMPONENT_STATUS_PATH,
    CONF_ENDPOINT,
    CONF_HEADERS,
    CONF_PROVIDER,
    CONF_STATUS_MAP,
    CONF_STATUS_PATH,
    SEVERITY_ORDER,
    PROVIDERS,
)

class BaseProvider(abc.ABC):
    def __init__(self, name: str, session: aiohttp.ClientSession, config: Dict[str, Any]):
        self.name = name
        self.session = session
        self.config = config

    @abc.abstractmethod
    async def async_fetch(self) -> Dict[str, Any]:
        ...

    def _normalize_status(self, raw: str, status_map: Dict[str, str]) -> str:
        return status_map.get(raw, raw if raw in SEVERITY_ORDER else "unknown")

    def _severity(self, status: str) -> int:
        return SEVERITY_ORDER.index(status) if status in SEVERITY_ORDER else len(SEVERITY_ORDER)

class StatuspageProvider(BaseProvider):
    async def async_fetch(self) -> Dict[str, Any]:
        base = self.config[CONF_ENDPOINT].rstrip("/")
        headers = self.config.get(CONF_HEADERS) or {}
        verify_ssl = self.config.get(CONF_VERIFY_SSL, True)

        async with self.session.get(base, headers=headers, ssl=verify_ssl) as resp:
            resp.raise_for_status()
            status_json = await resp.json()

        # optional components endpoint
        components_endpoint = self.config.get(CONF_COMPONENTS_ENDPOINT)
        components = []
        if components_endpoint:
            async with self.session.get(components_endpoint, headers=headers, ssl=verify_ssl) as resp2:
                resp2.raise_for_status()
                comp_json = await resp2.json()
                components = comp_json.get("components", [])

        default_map = PROVIDERS.get("statuspage", {}).get("status_map", {})
        map_cfg = {**default_map, **(self.config.get(CONF_STATUS_MAP) or {})}
        overall_raw = jmespath.search("status.indicator", status_json)
        if overall_raw is None:
            raise ValueError("Response has no status.indicator")
        overall = self._normalize_status(overall_raw, map_cfg)

        groups = {c.get("id"): c.get("name") for c in components if c.get("group")}
        normalized_components = []
        for c in components:
            normalized_components.append(
                {
                    "id": c.get("id"),
                    "name": c.get("name"),
                    "group": groups.get(c.get("group_id")),
                    "raw_status": c.get("status"),
                    "status": self._normalize_status(c.get("status"), map_cfg),
                }
            )

        return {
            "overall": overall,
            "overall_raw": overall_raw,
            "severity": self._severity(overall),
            "components": normalized_components,
            "raw": status_json,
        }

class BetterStackProvider(BaseProvider):
    async def async_fetch(self) -> Dict[str, Any]:
        headers = self.config.get(CONF_HEADERS) or {}
        verify_ssl = self.config.get(CONF_VERIFY_SSL, True)
        async with self.session.get(self.config[CONF_ENDPOINT], headers=headers, ssl=verify_ssl) as resp:
            resp.raise_for_status()
            # Better Stack labels this JSON as text/html.
            data = await resp.json(content_type=None)

        status_map = {**PROVIDERS["betterstack"]["status_map"], **(self.config.get(CONF_STATUS_MAP) or {})}
        overall_raw = jmespath.search("data.attributes.aggregate_state", data)
        if overall_raw is None:
            raise ValueError("Response has no aggregate_state")
        overall = self._normalize_status(overall_raw, status_map)

        included = data.get("included") or []
        sections = {
            str(item["id"]): item["attributes"].get("name")
            for item in included
            if item.get("type") == "status_page_section"
        }
        components = []
        for item in included:
            if item.get("type") != "status_page_resource":
                continue
            attributes = item["attributes"]
            raw_status = attributes.get("status")
            components.append(
                {
                    "id": item["id"],
                    "name": attributes.get("public_name"),
                    "group": sections.get(str(attributes.get("status_page_section_id"))),
                    "raw_status": raw_status,
                    "status": self._normalize_status(raw_status, status_map),
                }
            )

        return {
            "overall": overall,
            "overall_raw": overall_raw,
            "severity": self._severity(overall),
            "components": components,
            "raw": data,
        }

class InstatusProvider(BaseProvider):
    async def _get_json(self, url: str) -> Dict[str, Any]:
        headers = self.config.get(CONF_HEADERS) or {}
        verify_ssl = self.config.get(CONF_VERIFY_SSL, True)
        async with self.session.get(url, headers=headers, ssl=verify_ssl) as resp:
            resp.raise_for_status()
            return await resp.json()

    async def async_fetch(self) -> Dict[str, Any]:
        summary = await self._get_json(self.config[CONF_ENDPOINT])
        status_map = {**PROVIDERS["instatus"]["status_map"], **(self.config.get(CONF_STATUS_MAP) or {})}
        overall_raw = jmespath.search("page.status", summary)
        if overall_raw is None:
            raise ValueError("Response has no page.status")
        overall = self._normalize_status(overall_raw, status_map)
        if overall_raw == "HASISSUES":
            impacts = [
                self._normalize_status(incident.get("impact"), status_map)
                for incident in summary.get("activeIncidents") or []
            ]
            overall = max([overall, *(i for i in impacts if i != "unknown")], key=self._severity)

        data = await self._get_json(self.config[CONF_COMPONENTS_ENDPOINT])
        components = [
            {
                "id": c.get("id"),
                "name": c.get("name"),
                "group": (c.get("group") or {}).get("name"),
                "raw_status": c.get("status"),
                "status": self._normalize_status(c.get("status"), status_map),
            }
            for c in data.get("components", [])
        ]

        return {
            "overall": overall,
            "overall_raw": overall_raw,
            "severity": self._severity(overall),
            "components": components,
            "raw": summary,
        }

class GenericProvider(BaseProvider):
    async def async_fetch(self) -> Dict[str, Any]:
        headers = self.config.get(CONF_HEADERS) or {}
        verify_ssl = self.config.get(CONF_VERIFY_SSL, True)
        async with self.session.get(self.config[CONF_ENDPOINT], headers=headers, ssl=verify_ssl) as resp:
            resp.raise_for_status()
            data = await resp.json()

        status_path = self.config[CONF_STATUS_PATH]
        components_path = self.config.get(CONF_COMPONENTS_PATH)
        name_path = self.config.get(CONF_COMPONENT_NAME_PATH)
        status_field_path = self.config.get(CONF_COMPONENT_STATUS_PATH)
        map_cfg = self.config.get(CONF_STATUS_MAP, {})

        overall_raw = jmespath.search(status_path, data)
        overall = self._normalize_status(overall_raw, map_cfg)

        normalized_components = []
        if components_path and name_path and status_field_path:
            for comp in jmespath.search(components_path, data) or []:
                raw_status = jmespath.search(status_field_path, comp)
                normalized_components.append(
                    {
                        "id": comp.get("id"),
                        "name": jmespath.search(name_path, comp),
                        "raw_status": raw_status,
                        "status": self._normalize_status(raw_status, map_cfg),
                    }
                )

        return {
            "overall": overall,
            "overall_raw": overall_raw,
            "severity": self._severity(overall),
            "components": normalized_components,
            "raw": data,
        }

def get_provider(provider_key: str, config: Dict[str, Any], session: aiohttp.ClientSession) -> BaseProvider:
    if provider_key == "statuspage":
        return StatuspageProvider("statuspage", session, config)
    if provider_key == "betterstack":
        return BetterStackProvider("betterstack", session, config)
    if provider_key == "instatus":
        return InstatusProvider("instatus", session, config)
    return GenericProvider("generic", session, config)
