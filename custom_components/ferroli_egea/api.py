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

    async def _call(
        self, method: str, url: str, payload: dict | None, *, auth: bool
    ) -> Any:
        if auth and self._token is None:
            await self.login()

        async def _do() -> Any:
            headers = {"Content-Type": "application/json"}
            if auth:
                headers["Authorization"] = f"Bearer {self._token}"
            kwargs: dict[str, Any] = {
                "headers": headers,
                "timeout": aiohttp.ClientTimeout(total=HTTP_TIMEOUT),
            }
            if method == "POST":
                kwargs["json"] = payload if payload is not None else {}
            async with self._session.request(method, url, **kwargs) as resp:
                resp.raise_for_status()
                return await resp.json(content_type=None)

        try:
            return await _do()
        except aiohttp.ClientResponseError as err:
            if auth and err.status in (401, 403):
                await self.login()  # token expired: refresh once and retry
                try:
                    return await _do()
                except (aiohttp.ClientError, TimeoutError, ValueError) as err2:
                    raise FerroliEgeaApiError(str(err2)) from err2
            raise FerroliEgeaApiError(f"HTTP {err.status} for {url}") from err
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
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
        except (aiohttp.ClientError, TimeoutError, ValueError) as err:
            raise FerroliEgeaApiError(str(err)) from err

        # An empty or non-object body is a server fault, not bad credentials.
        if not isinstance(data, dict):
            raise FerroliEgeaApiError("Unexpected login response")
        token = data.get("accessToken")
        if not token:
            raise FerroliEgeaAuthError("Login response did not include a token")
        self._token = token

    async def async_get_devices(self) -> list[dict]:
        """Return the list of devices bound to the account (GET)."""
        data = await self._call(
            "GET", f"{API_BASE}/v1/Device/GetUserDevicesWithSlavePlain", None, auth=True
        )
        return data if isinstance(data, list) else []

    async def async_get_operation_modes(self) -> list[dict]:
        """Return the available operation modes with their GUIDs (GET)."""
        data = await self._call(
            "GET", f"{API_BASE}/v1/OperationMode/GetOperationModes", None, auth=True
        )
        return data if isinstance(data, list) else []

    async def async_get_values(self, device_id: str) -> dict:
        """Return the live values of a device (GET).

        GetAllLastValuesFromDevice returns a superset of GetLastValuesFromDevice
        (DeviceLastValuesCompleteDataJson in the API's Swagger spec): the same
        fields plus the individual probes (tank bottom/upper, defrost, ...).
        """
        data = await self._call(
            "GET",
            f"{API_BASE}/v1/DeviceCommand/{device_id}/GetAllLastValuesFromDevice",
            None,
            auth=True,
        )
        return data if isinstance(data, dict) else {}

    async def async_set_configuration(
        self,
        device_id: str,
        *,
        set_point_temperature: int,
        operation_mode_id: str,
        silent: bool = False,
    ) -> None:
        """Push a manual configuration (setpoint + mode) to the device (POST).

        Note on ``isCurrentConfigurationAlwaysMainteining`` (sic -- the typo is
        in the vendor API): despite the name suggesting "keep what I am
        sending", it means *keep the configuration the device already has*.
        Sending ``True`` makes the cloud answer ``{"code":200}`` with an empty
        payload while the appliance silently ignores the command, so writes look
        successful and never take effect. Sending ``False`` applies the change,
        which the device picks up within about 20 seconds.

        Verified against a Ferroli Egea 200 HT on 2026-08-03: with ``False`` the
        setpoint was written and ``realSetPointTemperature`` followed from 50 to
        51; with ``True`` neither value moved.
        """
        await self._call(
            "POST",
            f"{API_BASE}/v1/DeviceCommand/SetManualConfiguration",
            {
                "deviceId": device_id,
                "setPointTemperature": int(set_point_temperature),
                "operationModeId": operation_mode_id,
                "isSilentModeActive": bool(silent),
                "isCurrentConfigurationAlwaysMainteining": False,
                "waterfallUseLevelId": None,
            },
            auth=True,
        )
