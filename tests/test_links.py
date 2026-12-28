import json
from pathlib import Path

from homeassistant.util.yaml import load_yaml

ROOT = Path(__file__).parents[1]
REPO = "https://github.com/jermn007/HomeAssistant-SaaS-Status-Monitor"


def test_documentation_link_is_this_repo():
    manifest = json.loads((ROOT / "custom_components/status_monitor/manifest.json").read_text())
    assert manifest["documentation"] == REPO


def test_blueprint_source_link_is_the_shipped_file():
    path = "blueprint/notify_on_degrade.yaml"
    blueprint = load_yaml(str(ROOT / path))["blueprint"]
    assert blueprint["source_url"] == f"{REPO}/blob/master/{path}"
