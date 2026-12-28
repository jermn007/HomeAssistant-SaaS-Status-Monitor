"""Instatus serves /summary.json for the page and /v2/components.json for its components."""
import pytest

SITE = "https://status.example.com"


def component(id_, name, status="OPERATIONAL", group=None):
    return {"id": id_, "name": name, "status": status, "group": group and {"id": "g", "name": group}}


async def add(hass, aioclient_mock, address=SITE + "/", status="UP", impacts=(), components=()):
    aioclient_mock.get(f"{SITE}/api/v2/status.json", status=404)
    aioclient_mock.get(f"{SITE}/index.json", status=404)
    summary = {"page": {"name": "Acme", "url": SITE, "status": status}}
    if impacts:
        summary["activeIncidents"] = [{"name": "Trouble", "impact": i} for i in impacts]
    aioclient_mock.get(f"{SITE}/summary.json", json=summary)
    aioclient_mock.get(f"{SITE}/v2/components.json", json={"components": list(components)})
    form = await hass.config_entries.flow.async_init("status_monitor", context={"source": "user"})
    result = await hass.config_entries.flow.async_configure(
        form["flow_id"], {"name": "Acme", "endpoint": address}
    )
    await hass.async_block_till_done()
    return result


@pytest.mark.parametrize("address", ["status.example.com", f"{SITE}/", f"{SITE}/summary.json"])
async def test_found_from_a_plain_address(hass, aioclient_mock, address):
    components = [
        component("1", "Web", group="US"),
        component("2", "Web", "MAJOROUTAGE", group="EU"),
        component("3", "API", "PARTIALOUTAGE"),
        component("4", "Mail", "DEGRADEDPERFORMANCE"),
        component("5", "Jobs", "UNDERMAINTENANCE"),
    ]
    result = await add(hass, aioclient_mock, address, components=components)
    assert result["type"] == "create_entry"
    assert result["data"]["provider"] == "instatus"
    assert result["data"]["endpoint"] == f"{SITE}/summary.json"
    assert result["data"]["components_endpoint"] == f"{SITE}/v2/components.json"
    assert {s.name: s.state for s in hass.states.async_all("sensor")} == {
        "Acme Overall": "operational",
        "Acme US Web": "operational",
        "Acme EU Web": "major_outage",
        "Acme API": "partial_outage",
        "Acme Mail": "degraded",
        "Acme Jobs": "maintenance",
    }


@pytest.mark.parametrize(
    ("status", "impacts", "expected"),
    [
        ("HASISSUES", ["PARTIALOUTAGE", "MAJOROUTAGE", "DEGRADEDPERFORMANCE"], "major_outage"),
        ("HASISSUES", ["PARTIALOUTAGE"], "partial_outage"),
        ("HASISSUES", ["SOMETHINGNEW"], "degraded"),
        ("HASISSUES", [], "degraded"),
        ("UNDERMAINTENANCE", [], "maintenance"),
    ],
)
async def test_problem_is_as_bad_as_its_worst_incident(hass, aioclient_mock, status, impacts, expected):
    await add(hass, aioclient_mock, status=status, impacts=impacts)
    assert hass.states.get("sensor.acme_overall").state == expected
    assert hass.states.get("binary_sensor.acme_degraded").state == "on"
