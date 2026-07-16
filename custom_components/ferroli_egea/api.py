"""Async client for the Ferroli Egea / Four Solid cloud API."""
from __future__ import annotations

import logging
from typing import Any

import aiohttp

from .const import API_BASE, AUTH_URL, HTTP_TIMEOUT

_LOGGER = logging.getLogger(__name__)


class FerroliEgeaAuthError(Exception):
    """Raised when authentication fails (bad credentials)."""


class FerroliEgeaApiError(Exception):
    """Raised on a generic API/transport error."""


class FerroliEgeaApi:
    """Thin async wrapper around the Four Solid REST API.

    Auth is a JWT (~24 h) obtained from the user manager service and sent as a
    Bearer token to the device service. The token is cached and refreshed on a
    401/403.
    """

    def __init__(
        self, session: aiohttp.ClientSession, username: str, password: str
    ) -> None:
        self._session = session
        self._username = username
        self._password = password
        self._token: str | None = None

    async def _request(
        self, url: str, payload: dict | None, *, auth: bool
    ) -> Any:
        headers = {"Content-Type": "application/json"}
        if auth:
            if self._token is None:
                await self.login()
            headers["Authorization"] = f"Bearer {self._token}"
        try:
            async with self._session.post(
                url,
                json=payload if payload is not None else {},
                headers=headers,
                timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT),
            ) as resp:
                if auth and resp.status in (401, 403):
                    # Token expired: re-login once and retry.
                    await self.login()
                    headers["Authorization"] = f"Bearer {self._token}"
                    async with self._session.post(
                        url,
                        json=payload if payload is not None else {},
                        headers=headers,
                        timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT),
                    ) as retry:
                        retry.raise_for_status()
                        return await retry.json(content_type=None)
                resp.raise_for_status()
                return await resp.json(content_type=None)
        except aiohttp.ClientResponseError as err:
            raise FerroliEgeaApiError(f"HTTP {err.status} for {url}") from err
        except (aiohttp.ClientError, TimeoutError) as err:
            raise FerroliEgeaApiError(str(err)) from err

    async def login(self) -> None:
        """Authenticate and cache the access token."""
        try:
            async with self._session.post(
                AUTH_URL,
                json={"userName": self._username, "password": self._password},
                headers={"Content-Type": "application/json"},
                timeout=aiohttp.ClientTimeout(total=HTTP_TIMEOUT),
            ) as resp:
                if resp.status in (400, 401, 403):
                    raise FerroliEgeaAuthError("Invalid username or password")
                resp.raise_for_status()
                data = await resp.json(content_type=None)
        except aiohttp.ClientError as err:
            raise FerroliEgeaApiError(str(err)) from err

        token = (data or {}).get("accessToken")
        if not token:
            raise FerroliEgeaAuthError("Login response did not include a token")
        self._token = token

    async def async_get_devices(self) -> list[dict]:
        """Return the list of devices bound to the account."""
        data = await self._request(
            f"{API_BASE}/v1/Device/GetUserDevicesWithSlavePlain", None, auth=True
        )
        return data if isinstance(data, list) else []

    async def async_get_values(self, device_id: str) -> dict:
        """Return the live values of a device (temperatures, setpoint, mode...)."""
        data = await self._request(
            f"{API_BASE}/v1/DeviceCommand/{device_id}/GetLastValuesFromDevice",
            {},
            auth=True,
        )
        return data if isinstance(data, dict) else {}

    async def async_get_operation_modes(self) -> list[dict]:
        """Return the available operation modes (with their GUIDs)."""
        data = await self._request(
            f"{API_BASE}/v1/OperationMode/GetOperationModes", None, auth=True
        )
        return data if isinstance(data, list) else []

    async def async_set_configuration(
        self,
        device_id: str,
        *,
        set_point_temperature: int,
        operation_mode_id: str,
        silent: bool = False,
    ) -> None:
        """Push a manual configuration (setpoint + mode) to the device."""
        await self._request(
            f"{API_BASE}/v1/DeviceCommand/SetManualConfiguration",
            {
                "deviceId": device_id,
                "setPointTemperature": int(set_point_temperature),
                "operationModeId": operation_mode_id,
                "isSilentModeActive": bool(silent),
                "isCurrentConfigurationAlwaysMainteining": True,
                "waterfallUseLevelId": None,
            },
            auth=True,
        )
