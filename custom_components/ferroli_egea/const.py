"""Constants for the Ferroli Egea integration."""
from __future__ import annotations

from datetime import timedelta

DOMAIN = "ferroli_egea"

# Four Solid / Ferroli Home cloud API (reverse-engineered).
AUTH_URL = "https://usermanagerservice4s.azurewebsites.net/api/User/login"
API_BASE = "https://foursolid0015-egea.azurewebsites.net"

# Config entry keys
CONF_DEVICE_ID = "device_id"
CONF_DEVICE_NAME = "device_name"

DEFAULT_SCAN_INTERVAL = timedelta(minutes=5)
HTTP_TIMEOUT = 20

MANUFACTURER = "Ferroli"
