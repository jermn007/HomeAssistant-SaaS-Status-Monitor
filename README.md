<p align="center"><img src="https://raw.githubusercontent.com/jermn007/HomeAssistant-SaaS-Status-Monitor/master/custom_components/status_monitor/brand/icon@2x.png" alt="SaaS Status Monitor icon" width="128" height="128"></p>

<h1 align="center">SaaS Status Monitor</h1>

SaaS Status Monitor is a custom Home Assistant integration that polls SaaS status pages (Atlassian Statuspage, Better Stack, Instatus or any JSON endpoint) and exposes normalized status entities for automations.

## Features
- Polls status endpoints every 5-15 minutes (configurable)
- Finds the API of Atlassian Statuspage, Better Stack and Instatus pages from the page address
- Supports other JSON endpoints with JMESPath extraction
- Creates an overall status sensor, component sensors, and a degraded binary sensor
- Adds debug logging and last refresh attributes for verification
- Optional automation blueprint for light/voice alerts

## Installation

Requires Home Assistant 2026.3 or later.

### Marketplace (Home Assistant 2026.11 or later)

The Marketplace is what HACS became in Home Assistant 2026.11. Adding a repository by link needs a connected GitHub account; the Marketplace asks for it if there is none.

[![Open this repository in the Marketplace](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=jermn007&repository=HomeAssistant-SaaS-Status-Monitor&category=integration)

Or go to **Settings > Marketplace**, select **Add from link**, and enter `https://github.com/jermn007/HomeAssistant-SaaS-Status-Monitor`. Open the repository, install it, then restart Home Assistant.

### HACS (Home Assistant 2026.3 to 2026.10)

[![Open this repository in HACS](https://my.home-assistant.io/badges/hacs_repository.svg)](https://my.home-assistant.io/redirect/hacs_repository/?owner=jermn007&repository=HomeAssistant-SaaS-Status-Monitor&category=integration)

Or in HACS, open the menu, choose **Custom repositories**, and add `https://github.com/jermn007/HomeAssistant-SaaS-Status-Monitor` as an **Integration**. Download it, then restart Home Assistant.

### Manual

Copy `custom_components/status_monitor` into `/config/custom_components/status_monitor`, then restart Home Assistant.

## Configuration

Go to **Settings > Devices & Services > Add Integration** and choose **SaaS Status Monitor**.

- **Detect automatically:** enter a name and the address you open in a browser, such as `https://status.example.com/`. This works for pages hosted by Atlassian Statuspage, Better Stack or Instatus, and for others that offer a Statuspage-compatible API.
- **Other page with JSON data:** enter the exact address of the JSON data, then [JMESPath](https://jmespath.org) expressions for the overall status and, optionally, the components. A status map turns the page's values into `operational`, `maintenance`, `degraded`, `partial_outage` or `major_outage`, for example `{"up": "operational", "down": "major_outage"}`.

Request headers, SSL verification and the polling interval (300 to 900 seconds) are optional. The interval and SSL verification can be changed later under **Configure**.

## Entities
Each monitored service is one device, and its entities are named after it:

- `sensor.<entry_name>_overall` - normalized overall status
- `sensor.<entry_name>_<component>` - status per component (if components are available)
- `binary_sensor.<entry_name>_degraded` - on when overall status is degraded/partial/major/maintenance, `unknown` when the page reports a value the integration does not recognize (add it to the status map)

When a page uses the same component name more than once, for example per region, the names include the component's group.

Upgrading keeps existing entity IDs; only displayed names change. Version 0.7.0 adds sensors for repeated component names, which earlier versions left out.

A failed poll (DNS, Wi-Fi, timeout) is not treated as an outage. Entities keep their last status and become `unavailable` only after 3 failed polls in a row. The `failed_polls` attribute on the overall sensor counts them.

Attributes include `last_refresh`, `last_update_success`, and `last_update_success_time`.

## Blueprint
The repo includes `blueprint/notify_on_degrade.yaml` for light/voice alerts. The Marketplace and HACS do not install it; import it separately:

[![Import the blueprint](https://my.home-assistant.io/badges/blueprint_import.svg)](https://my.home-assistant.io/redirect/blueprint_import/?blueprint_url=https%3A%2F%2Fgithub.com%2Fjermn007%2FHomeAssistant-SaaS-Status-Monitor%2Fblob%2Fmaster%2Fblueprint%2Fnotify_on_degrade.yaml)

Updating the integration does not update an installed blueprint; import it again.

`unavailable` and `unknown` do not trigger alerts, because they mean the status page could not be read.

## Troubleshooting
- Enable debug logging for `custom_components.status_monitor` to see polling logs
- If sensors are unavailable, check endpoint reachability and JSON path settings

## Development
`pip install -r requirements_test.txt`, then `pytest` (Linux, macOS or WSL; Home Assistant does not run on native Windows).

The integration icon is `custom_components/status_monitor/brand/`, rendered from `assets/icon.svg` at 256px and 512px. Home Assistant 2026.3 or later loads it from there.

## Limitations
This integration requires JSON endpoints reachable by Home Assistant and currently supports auth via headers only.

## Tested with
- `https://status.xyleme.com` (Statuspage)
- `https://status.kaltura.com` (Statuspage)
- `https://status.avarra.ai` (Better Stack)
- `https://status.wistia.com` (Instatus)

## License
[MIT](LICENSE)
