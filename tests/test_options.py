from datetime import timedelta
from unittest.mock import patch

import pytest
from pytest_homeassistant_custom_component.common import MockConfigEntry

URL = "https://status.example.com/api/v2/status.json"


@pytest.fixture
async def entry(hass, aioclient_mock):
    aioclient_mock.get(URL, json={"status": {"indicator": "none"}})
    entry = MockConfigEntry(
        domain="status_monitor",
        title="Example",
        data={"provider": "statuspage", "endpoint": URL, "interval": 600, "verify_ssl": False},
    )
    entry.add_to_hass(hass)
    assert await hass.config_entries.async_setup(entry.entry_id)
    await hass.async_block_till_done()
    return entry


async def test_dialog_opens_with_the_current_settings(hass, entry):
    form = await hass.config_entries.options.async_init(entry.entry_id)
    assert form["type"] == "form"
    assert form["data_schema"]({}) == {"interval": 600, "verify_ssl": False}


async def test_saved_options_take_effect(hass, entry):
    form = await hass.config_entries.options.async_init(entry.entry_id)
    with patch("custom_components.status_monitor.get_provider", wraps=_get_provider()) as provider:
        await hass.config_entries.options.async_configure(
            form["flow_id"], {"interval": 900, "verify_ssl": True}
        )
        await hass.async_block_till_done()
    assert provider.call_args.args[1]["verify_ssl"] is True
    coordinator = hass.data["status_monitor"][entry.entry_id]
    assert coordinator.update_interval == timedelta(seconds=900)


def _get_provider():
    from custom_components.status_monitor.providers import get_provider

    return get_provider
