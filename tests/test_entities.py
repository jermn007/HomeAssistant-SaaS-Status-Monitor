from homeassistant.helpers import device_registry as dr, entity_registry as er
from pytest_homeassistant_custom_component.common import MockConfigEntry


async def add_service(hass, aioclient_mock, title, indicator="none"):
    base = f"https://{title.split()[0].lower()}.example.com"
    aioclient_mock.get(f"{base}/status.json", json={"status": {"indicator": indicator}})
    aioclient_mock.get(
        f"{base}/components.json",
        json={"components": [{"id": "1", "name": "Web", "status": "operational"}]},
    )
    entry = MockConfigEntry(
        domain="status_monitor",
        title=title,
        data={
            "provider": "statuspage",
            "endpoint": f"{base}/status.json",
            "components_endpoint": f"{base}/components.json",
            "interval": 300,
        },
    )
    entry.add_to_hass(hass)
    return entry


async def test_unrecognized_status_is_unknown_not_a_problem(hass, aioclient_mock):
    entry = await add_service(hass, aioclient_mock, "Acme Status", indicator="brand_new_value")
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get("binary_sensor.acme_status_degraded").state == "unknown"


async def test_each_service_has_its_own_device_and_names(hass, aioclient_mock):
    entries = [await add_service(hass, aioclient_mock, t) for t in ("Acme Status", "Globex Status")]
    # Setting up one entry loads the integration, which sets up the other too.
    assert await hass.config_entries.async_setup(entries[0].entry_id)
    await hass.async_block_till_done()

    for entry in entries:
        (device,) = dr.async_entries_for_config_entry(dr.async_get(hass), entry.entry_id)
        assert device.name == entry.title
        entities = er.async_entries_for_config_entry(er.async_get(hass), entry.entry_id)
        assert {e.device_id for e in entities} == {device.id}
        assert {hass.states.get(e.entity_id).name for e in entities} == {
            f"{entry.title} Overall",
            f"{entry.title} Degraded",
            f"{entry.title} Web",
        }


async def test_upgrade_keeps_existing_entity_ids(hass, aioclient_mock):
    entry = await add_service(hass, aioclient_mock, "Acme Status")
    old = {
        "sensor.status_overall": ("sensor", "overall"),
        "sensor.status_web": ("sensor", "comp_Web"),
        "binary_sensor.acme_status_degraded": ("binary_sensor", "degraded"),
    }
    registry = er.async_get(hass)
    for entity_id, (domain, suffix) in old.items():
        registry.async_get_or_create(
            domain,
            "status_monitor",
            f"{entry.entry_id}_{suffix}",
            config_entry=entry,
            suggested_object_id=entity_id.split(".")[1],
        )
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    entities = er.async_entries_for_config_entry(registry, entry.entry_id)
    assert {e.entity_id for e in entities} == set(old)
    assert all(hass.states.get(e).state != "unavailable" for e in old)
