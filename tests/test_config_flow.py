import json
from pathlib import Path

import aiohttp
import pytest

BASE = "https://status.example.com/api/v2"
TRANSLATIONS = (
    Path(__file__).parents[1] / "custom_components/status_monitor/translations/en.json"
)


@pytest.fixture
def page(aioclient_mock):
    aioclient_mock.get(f"{BASE}/status.json", json={"status": {"indicator": "none"}})
    aioclient_mock.get(f"{BASE}/components.json", json={"components": []})
    aioclient_mock.get("https://down.example.com/api/v2/status.json", exc=aiohttp.ClientError())
    aioclient_mock.get("https://down.example.com/index.json", exc=aiohttp.ClientError())
    aioclient_mock.get("https://down.example.com/summary.json", exc=aiohttp.ClientError())
    aioclient_mock.get("https://api.example.com/health", json={"state": "none", "parts": []})
    aioclient_mock.get("https://api.example.com/noindicator.json", json={"nope": 1})


async def start(hass):
    return await hass.config_entries.flow.async_init("status_monitor", context={"source": "user"})


async def submit(hass, form, **values):
    result = await hass.config_entries.flow.async_configure(form["flow_id"], values)
    await hass.async_block_till_done()
    return result


@pytest.mark.parametrize(
    "address",
    ["status.example.com", "https://status.example.com/", " https://status.example.com/history ", f"{BASE}/status.json"],
)
async def test_a_page_address_is_enough(hass, page, address):
    result = await submit(hass, await start(hass), name="Acme", endpoint=address)
    assert result["type"] == "create_entry"
    assert result["title"] == "Acme"
    assert result["data"]["provider"] == "statuspage"
    assert result["data"]["endpoint"] == f"{BASE}/status.json"
    assert result["data"]["components_endpoint"] == f"{BASE}/components.json"


async def test_form_does_not_suggest_someone_elses_page(hass):
    form = await start(hass)
    assert "xyleme" not in str(
        [(str(k), getattr(k, "default", None), k.description) for k in form["data_schema"].schema]
    ).lower()
    assert next(k for k in form["data_schema"].schema if k == "endpoint").default.__class__.__name__ == "Undefined"


async def test_problems_are_reported_and_can_be_corrected(hass, page):
    form = await start(hass)
    form = await submit(hass, form, name="Acme", endpoint="down.example.com")
    assert form["errors"] == {"base": "cannot_connect"}
    form = await submit(hass, form, name="Acme", endpoint="http://")
    assert form["errors"] == {"endpoint": "invalid_url"}
    form = await submit(hass, form, name="Acme", endpoint="status.example.com", headers="[1]")
    assert form["errors"] == {"headers": "invalid_json"}
    result = await submit(hass, form, name="Acme", endpoint="status.example.com")
    assert result["type"] == "create_entry"


async def test_generic_page_asks_where_the_status_is(hass, page):
    form = await submit(
        hass, await start(hass), name="Api", provider="generic", endpoint="api.example.com/health"
    )
    assert form["step_id"] == "generic"
    form = await submit(hass, form, status_path="missing")
    assert form["errors"] == {"status_path": "status_not_found"}
    form = await submit(hass, form, status_path="[[[")
    assert form["errors"] == {"status_path": "invalid_path"}
    result = await submit(
        hass, form, status_path="state", components_path="parts", status_map='{"none": "operational"}'
    )
    assert result["type"] == "create_entry"
    assert result["data"]["endpoint"] == "https://api.example.com/health"
    assert hass.states.get("sensor.api_overall").state == "operational"


async def test_every_field_and_error_has_text(hass, page):
    text = json.loads(TRANSLATIONS.read_text(encoding="utf-8"))
    user = await start(hass)
    generic = await submit(
        hass, user, name="Api", provider="generic", endpoint="api.example.com/health"
    )
    for form in (user, generic):
        labels = text["config"]["step"][form["step_id"]]["data"]
        assert set(labels) == {str(k) for k in form["data_schema"].schema}
    assert set(text["config"]["error"]) == {
        "cannot_connect", "invalid_json", "invalid_path", "invalid_url", "status_not_found",
    }
    assert set(text["options"]["step"]["init"]["data"]) == {"interval", "verify_ssl"}
    assert set(text["selector"]["provider"]["options"]) == {"auto", "generic"}
