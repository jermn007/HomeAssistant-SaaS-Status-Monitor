import pytest

# Imported first so the test plugin's own custom_components folder does not win.
import custom_components  # noqa: F401


@pytest.fixture(autouse=True)
def _enable_custom_integrations(enable_custom_integrations):
    yield
