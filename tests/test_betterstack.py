"""Better Stack serves its JSON at /index.json, and its HTML page for any other path."""
import pytest

SITE = "https://status.example.com"
HTML = {"text": "<!DOCTYPE html>", "headers": {"Content-Type": "text/html"}}


def page(state="operational", resource="operational"):
    def item(kind, id_, **attributes):
        return {"id": id_, "type": kind, "attributes": attributes}

    return {
        "data": {"id": "1", "type": "status_page", "attributes": {"aggregate_state": state}},
        "included": [
            item("status_page_section", "10", name="Website"),
            item("status_page_section", "11", name="Voice"),
            item("status_page_resource", "20", public_name="App", status_page_section_id=10, status=resource),
            item("status_page_resource", "21", public_name="App", status_page_section_id=11, status="not_monitored"),
            item("status_page_resource", "22", public_name="API", status_page_section_id=10, status="operational"),
            item("status_report", "30", title="Old incident", aggregate_state="resolved"),
        ],
    }


async def add(hass, aioclient_mock, address=SITE + "/", **states):
    aioclient_mock.get(f"{SITE}/api/v2/status.json", **HTML)
    aioclient_mock.get(
        f"{SITE}/index.json",
        json=page(**states),
        headers={"Content-Type": "text/html; charset=utf-8"},
    )
    form = await hass.config_entries.flow.async_init("status_monitor", context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"name": "Acme", "endpoint": address}
    )
    await hass.async_block_till_done()
    return result


@pytest.mark.parametrize("address", ["status.example.com", f"{SITE}/", f"{SITE}/index.json"])
async def test_found_from_a_plain_address(hass, aioclient_mock, address):
    result = await add(hass, aioclient_mock, address)
    assert result["type"] == "create_entry"
    assert result["data"]["provider"] == "betterstack"
    assert result["data"]["endpoint"] == f"{SITE}/index.json"
    assert {s.name: s.state for s in hass.states.async_all("sensor")} == {
        "Acme Overall": "operational",
        "Acme Website App": "operational",
        "Acme Voice App": "unknown",
        "Acme API": "operational",
    }


@pytest.mark.parametrize(
    ("raw", "expected"),
    [("downtime", "major_outage"), ("degraded", "degraded"), ("maintenance", "maintenance")],
)
async def test_problems_are_reported(hass, aioclient_mock, raw, expected):
    await add(hass, aioclient_mock, state=raw, resource=raw)
    assert hass.states.get("sensor.acme_overall").state == expected
    assert hass.states.get("sensor.acme_website_app").state == expected
    assert hass.states.get("binary_sensor.acme_degraded").state == "on"
