"""Drive the shipped blueprint through state changes and count what it runs."""
from pathlib import Path
import shutil

import pytest
from homeassistant.setup import async_setup_component
from pytest_homeassistant_custom_component.common import async_mock_service

ENTITY = "binary_sensor.example_degraded"
BLUEPRINT = Path(__file__).parents[1] / "blueprint" / "notify_on_degrade.yaml"


@pytest.fixture(params=[False, True], ids=["default", "any_change"])
async def run(hass, tmp_path, request):
    hass.config.config_dir = str(tmp_path)
    target = tmp_path / "blueprints" / "automation" / "sm" / BLUEPRINT.name
    target.parent.mkdir(parents=True)
    shutil.copy(BLUEPRINT, target)
    calls = {
        name: async_mock_service(hass, "test", name)
        for name in ("light_bad", "light_ok", "voice_bad", "voice_ok")
    }
    hass.states.async_set(ENTITY, "off")
    assert await async_setup_component(
        hass,
        "automation",
        {
            "automation": {
                "alias": "Rings",
                "use_blueprint": {
                    "path": f"sm/{BLUEPRINT.name}",
                    "input": {
                        "target_entities": [ENTITY],
                        "alert_on_any_change": request.param,
                        "enable_lights": True,
                        "enable_voice": True,
                        "light_actions_degraded": [{"action": "test.light_bad"}],
                        "light_actions_recovered": [{"action": "test.light_ok"}],
                        "voice_actions_degraded": [{"action": "test.voice_bad"}],
                        "voice_actions_recovered": [{"action": "test.voice_ok"}],
                    },
                },
            }
        },
    )
    await hass.async_block_till_done()
    assert hass.states.get("automation.rings").state == "on"

    async def _run(*states):
        for state in states:
            hass.states.async_set(ENTITY, state)
            await hass.async_block_till_done()
        return {name: len(c) for name, c in calls.items()}

    return _run


@pytest.mark.parametrize("gap", ["unavailable", "unknown"])
async def test_connection_gap_is_silent(run, gap):
    assert await run(gap, "off") == dict(light_bad=0, light_ok=0, voice_bad=0, voice_ok=0)


async def test_outage_and_recovery(run):
    assert await run("on") == dict(light_bad=1, light_ok=0, voice_bad=1, voice_ok=0)
    assert await run("off") == dict(light_bad=1, light_ok=1, voice_bad=1, voice_ok=1)


async def test_lost_contact_during_outage_clears_light_without_claiming_recovery(run):
    assert await run("on", "unavailable", "off") == dict(
        light_bad=1, light_ok=1, voice_bad=1, voice_ok=0
    )
