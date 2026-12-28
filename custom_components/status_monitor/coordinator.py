from __future__ import annotations

import asyncio
import logging
from datetime import timedelta
from typing import Any, Dict, List, Optional

from homeassistant.core import HomeAssistant
from homeassistant.helpers.update_coordinator import DataUpdateCoordinator, UpdateFailed
from homeassistant.util import dt as dt_util

from .const import FAILED_POLLS_BEFORE_UNAVAILABLE, REQUEST_TIMEOUT
from .providers import BaseProvider

_LOGGER = logging.getLogger(__name__)

class StatusCoordinator(DataUpdateCoordinator[Dict[str, Any]]):
    def __init__(self, hass: HomeAssistant, provider: BaseProvider, name: str, update_interval: timedelta):
        super().__init__(hass, _LOGGER, name=name, update_interval=update_interval)
        self.provider = provider
        self.last_update_success_time = None
        self.failed_polls = 0

    async def _async_update_data(self) -> Dict[str, Any]:
        try:
            async with asyncio.timeout(REQUEST_TIMEOUT):
                data = await self.provider.async_fetch()
            self.failed_polls = 0
            self.last_update_success_time = dt_util.utcnow()
            _LOGGER.debug(
                "Status update succeeded for %s: overall=%s components=%s",
                self.name,
                data.get("overall"),
                len(data.get("components", [])),
            )
            return data
        except Exception as err:
            self.failed_polls += 1
            _LOGGER.debug(
                "Status update failed for %s (%s in a row)", self.name, self.failed_polls, exc_info=err
            )
            if self.data is not None and self.failed_polls < FAILED_POLLS_BEFORE_UNAVAILABLE:
                return self.data
            raise UpdateFailed(str(err) or type(err).__name__) from err
