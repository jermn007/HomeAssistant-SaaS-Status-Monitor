"""A failed poll says nothing about the service, so it must not look like an outage."""
from datetime import timedelta

import aiohttp
import pytest
from homeassistant.util import dt as dt_util
from pytest_homeassistant_custom_component.common import (
    MockConfigEntry,
    async_fire_time_changed,
)

URL = "https://status.example.com/api/v2/status.json"
COMPONENTS_URL = "https://status.example.com/api/v2/components.json"
DEGRADED = "binary_sensor.example_degraded"
OVERALL = "sensor.example_overall"


def serve(aioclient_mock, indicator="none", exc=None, body=None):
    aioclient_mock.clear_requests()
    if exc:
        aioclient_mock.get(URL, exc=exc)
        aioclient_mock.get(COMPONENTS_URL, exc=exc)
        return
    aioclient_mock.get(URL, json=body if body is not None else {"status": {"indicator": indicator}})
    aioclient_mock.get(
        COMPONENTS_URL, json={"components": [{"id": "1", "name": "Web", "status": "operational"}]}
    )


@pytest.fixture
async def poll(hass, aioclient_mock):
    serve(aioclient_mock)
    entry = MockConfigEntry(
        domain="status_monitor",
        title="Example",
        data={
            "provider": "statuspage",
            "endpoint": URL,
            "components_endpoint": COMPONENTS_URL,
            "interval": 300,
        },
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    assert hass.states.get(DEGRADED).state == "off"
    now = dt_util.utcnow()

    async def _poll(**response):
        nonlocal now
        serve(aioclient_mock, **response)
        now += timedelta(seconds=310)
        async_fire_time_changed(hass, now)
        await hass.async_block_till_done(wait_background_tasks=True)

    return _poll


@pytest.mark.parametrize("exc", [aiohttp.ClientError("dns"), TimeoutError()])
async def test_brief_failures_keep_last_status(hass, poll, exc):
    for failures in (1, 2):
        await poll(exc=exc)
        assert hass.states.get(DEGRADED).state == "off"
        overall = hass.states.get(OVERALL)
        assert overall.state == "operational"
        assert overall.attributes["failed_polls"] == failures
    await poll()
    assert hass.states.get(OVERALL).attributes["failed_polls"] == 0


async def test_brief_failure_keeps_a_real_outage_on(hass, poll):
    await poll(indicator="critical")
    await poll(exc=aiohttp.ClientError())
    assert hass.states.get(DEGRADED).state == "on"


async def test_lasting_failure_is_unavailable_then_recovers(hass, poll):
    for _ in range(3):
        await poll(exc=aiohttp.ClientError())
    assert hass.states.get(DEGRADED).state == "unavailable"
    await poll()
    assert hass.states.get(DEGRADED).state == "off"


async def test_response_without_a_status_is_a_failed_poll(hass, poll):
    await poll(body={"error": "try later"})
    assert hass.states.get(DEGRADED).state == "off"


@pytest.mark.parametrize(
    ("indicator", "expected"),
    [
        ("minor", "degraded"),
        ("major", "partial_outage"),
        ("critical", "major_outage"),
        ("maintenance", "maintenance"),
    ],
)
async def test_reported_incident_shows_on_first_poll(hass, poll, indicator, expected):
    await poll(indicator=indicator)
    assert hass.states.get(OVERALL).state == expected
    assert hass.states.get(DEGRADED).state == "on"
