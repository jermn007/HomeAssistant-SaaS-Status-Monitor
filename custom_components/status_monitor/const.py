DOMAIN = "status_monitor"
CONF_PROVIDER = "provider"
CONF_ENDPOINT = "endpoint"
CONF_COMPONENTS_ENDPOINT = "components_endpoint"
CONF_INTERVAL = "interval"
CONF_HEADERS = "headers"
CONF_VERIFY_SSL = "verify_ssl"
CONF_STATUS_PATH = "status_path"
CONF_COMPONENTS_PATH = "components_path"
CONF_COMPONENT_NAME_PATH = "component_name_path"
CONF_COMPONENT_STATUS_PATH = "component_status_path"
CONF_STATUS_MAP = "status_map"

DEFAULT_INTERVAL = 300  # 5 minutes
MIN_INTERVAL = 300
MAX_INTERVAL = 900  # 15 minutes
REQUEST_TIMEOUT = 30  # seconds, for one whole poll
# Consecutive failed polls before entities become unavailable. A failed poll is
# usually local (DNS, Wi-Fi) and says nothing about the monitored service.
FAILED_POLLS_BEFORE_UNAVAILABLE = 3

PROVIDERS = {
    "statuspage": {
        "name": "Atlassian Statuspage",
        "status_endpoint": "/api/v2/status.json",
        "components_endpoint": "/api/v2/components.json",
        "status_path": "status.indicator",
        "component_list_path": "components",
        "component_name_path": "name",
        "component_status_path": "status",
        "status_map": {
            # Overall indicator values
            "none": "operational",
            "minor": "degraded",
            "major": "partial_outage",
            "critical": "major_outage",
            "maintenance": "maintenance",
            # Component status values
            "operational": "operational",
            "under_maintenance": "maintenance",
            "degraded_performance": "degraded",
            "partial_outage": "partial_outage",
            "major_outage": "major_outage"
        }
    },
    "betterstack": {
        "name": "Better Stack",
        "status_endpoint": "/index.json",
        "status_map": {
            "operational": "operational",
            "degraded": "degraded",
            "downtime": "major_outage",
            "maintenance": "maintenance",
        }
    },
    "instatus": {
        "name": "Instatus",
        "status_endpoint": "/summary.json",
        "components_endpoint": "/v2/components.json",
        "status_map": {
            # Page status values; the incidents tell how bad HASISSUES is
            "UP": "operational",
            "HASISSUES": "degraded",
            # Component status and incident impact values
            "OPERATIONAL": "operational",
            "UNDERMAINTENANCE": "maintenance",
            "DEGRADEDPERFORMANCE": "degraded",
            "PARTIALOUTAGE": "partial_outage",
            "MAJOROUTAGE": "major_outage",
        }
    }
}

SEVERITY_ORDER = ["operational", "maintenance", "degraded", "partial_outage", "major_outage", "unknown"]
