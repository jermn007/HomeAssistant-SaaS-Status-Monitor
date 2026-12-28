from pathlib import Path

import pytest
from homeassistant.setup import async_setup_component

BRAND = Path(__file__).parents[1] / "custom_components" / "status_monitor" / "brand"


@pytest.mark.parametrize(
    ("requested", "served"),
    [("icon.png", "icon.png"), ("dark_icon@2x.png", "icon@2x.png"), ("logo.png", "icon.png")],
)
async def test_home_assistant_serves_our_icon(hass, hass_client, requested, served):
    assert await async_setup_component(hass, "brands", {})
    client = await hass_client()
    resp = await client.get(f"/api/brands/integration/status_monitor/{requested}")
    assert resp.status == 200
    assert await resp.read() == (BRAND / served).read_bytes()
