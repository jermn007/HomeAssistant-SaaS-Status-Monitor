"""Status pages reuse component names, for example once per hosting region."""
import pytest
from homeassistant.helpers import entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry

BASE = "https://status.example.com/api/v2"
US = {"id": "g1", "name": "US", "status": "operational", "group": True, "group_id": None}
EU = {"id": "g2", "name": "EU", "status": "operational", "group": True, "group_id": None}
US_WEB = {"id": "c1", "name": "Web", "status": "operational", "group_id": "g1"}
EU_WEB = {"id": "c2", "name": "Web", "status": "major_outage", "group_id": "g2"}
API = {"id": "c3", "name": "API", "status": "operational", "group_id": "g1"}


@pytest.fixture
def entry(hass):
    entry = MockConfigEntry(
        domain="status_monitor",
        title="Acme",
        data={
            "provider": "statuspage",
            "endpoint": f"{BASE}/status.json",
            "components_endpoint": f"{BASE}/components.json",
            "interval": 300,
        },
    )
    entry.add_to_hass(hass)
    return entry


@pytest.fixture
def load(hass, entry, aioclient_mock):
    async def _load(*components):
        aioclient_mock.clear_requests()
        aioclient_mock.get(f"{BASE}/status.json", json={"status": {"indicator": "none"}})
        aioclient_mock.get(f"{BASE}/components.json", json={"components": list(components)})
        await hass.config_entries.async_unload(entry.entry_id)
        assert await hass.config_entries.async_setup(entry.entry_id)
        await hass.async_block_till_done()

    return _load


async def test_same_name_gets_a_sensor_per_group(hass, load):
    await load(US, US_WEB, API, EU, EU_WEB)
    names = {s.name: s.state for s in hass.states.async_all("sensor")}
    assert names["Acme US Web"] == "operational"
    assert names["Acme EU Web"] == "major_outage"
    assert names["Acme API"] == "operational"


async def test_upgrade_keeps_id_and_follows_the_same_component(hass, load, entry):
    old = er.async_get(hass).async_get_or_create(
        "sensor",
        "status_monitor",
        f"{entry.entry_id}_comp_Web",
        config_entry=entry,
        suggested_object_id="status_web",
    )
    assert old.entity_id == "sensor.status_web"
    await load(US, US_WEB, EU, EU_WEB)
    assert hass.states.get("sensor.status_web").state == "operational"
    # The page lists the regions the other way round; the sensor must not switch.
    await load(EU, EU_WEB, US, US_WEB)
    assert hass.states.get("sensor.status_web").state == "operational"
    assert len(hass.states.async_all("sensor")) == 5


async def test_component_without_an_id_is_known_by_name(hass, load):
    await load({"name": "Web", "status": "operational"})
    assert hass.states.get("sensor.acme_web").state == "operational"
