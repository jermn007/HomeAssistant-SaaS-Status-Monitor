# SaaS Status Monitor

SaaS Status Monitor is a custom Home Assistant integration that polls SaaS status pages (Statuspage.io or any JSON endpoint) and exposes normalized status entities for automations.

## Features
- Polls status endpoints every 5-15 minutes (configurable)
- Supports Atlassian Statuspage (status + components) and generic JSON with JMESPath extraction
- Creates an overall status sensor, component sensors, and a degraded binary sensor
- Adds debug logging and last refresh attributes for verification
- Optional automation blueprint for light/voice alerts

## Installation
1. Copy `custom_components/status_monitor` into `/config/custom_components/status_monitor`.
2. Restart Home Assistant.
3. Add "SaaS Status Monitor" from Settings > Devices & Services.

## Configuration (UI)
- Provider: `statuspage` or `generic`
- Status endpoint URL (and optional components endpoint)
- Optional headers (JSON), verify SSL, polling interval
- For generic provider, provide JMESPath expressions for status and components fields
- Optional status map (JSON) to normalize values

## Entities
Each monitored service is one device, and its entities are named after it:

- `sensor.<entry_name>_overall` - normalized overall status
- `sensor.<entry_name>_<component>` - status per component (if components are available)
- `binary_sensor.<entry_name>_degraded` - on when overall status is degraded/partial/major/maintenance, `unknown` when the page reports a value the integration does not recognize (add it to the status map)

Upgrading from 0.6.1 or earlier keeps existing entity IDs; only the displayed names change.

A failed poll (DNS, Wi-Fi, timeout) is not treated as an outage. Entities keep their last status and become `unavailable` only after 3 failed polls in a row. The `failed_polls` attribute on the overall sensor counts them.

Attributes include `last_refresh`, `last_update_success`, and `last_update_success_time`.

## Blueprint
The repo includes `blueprint/notify_on_degrade.yaml` for light/voice alerts. Import it into HA (Settings > Automations & Scenes > Blueprints) or copy it into `/config/blueprints/automation/Custom`. Updating the integration does not update an installed blueprint; copy it again.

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
