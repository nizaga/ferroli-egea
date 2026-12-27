# Ferroli Egea — Home Assistant integration

[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg)](https://github.com/hacs/integration)

Unofficial Home Assistant integration for **Ferroli Egea** heat‑pump water heaters
(the ones controlled by the **Ferroli Home** app). It talks to the same cloud API
the app uses (Four Solid, hosted on Azure), so you get the real tank temperature
and full control from Home Assistant.

> ⚠️ **Unofficial / reverse‑engineered.** Not affiliated with or endorsed by
> Ferroli. The cloud API may change at any time. Use at your own risk.

## Supported devices

Any Egea registered in the **Ferroli Home** app, e.g. **Egea HT 200 / LT**
(`Scaldacqua HP`). The account can hold several units — you pick which one during
setup.

> Note: the older **Egea LT** that pairs via **Tuya/Smart Life** is *not* this
> integration — use Tuya Local for those. This one is for the Ferroli Home /
> Four Solid cloud models.

## Features

- 🌡️ **Water heater entity** — real tank temperature, target temperature control,
  **on/off**, and the heating operation modes (Eco / Heat pump / Booster / Electric).
- 🔀 **Operation mode select** — full mode control including **Off**, **Standby**
  and **Fan**, not just the heating modes.
- **Sensors** — water temperature, external temperature, user & real setpoints,
  user & running operation modes, waterfall level, last communication, and the
  individual probes: tank bottom, tank upper, defrost (coil), evaporator
  inlet/outlet, compressor discharge.
- **Binary sensors** — alarm, anti‑legionella running, silent mode, scheduling.
  Waterfall level, last communication, evaporator inlet/outlet, compressor
  discharge, silent mode and scheduling are disabled by default.
- Local UI configuration (config flow) — no YAML, no secrets files.
- Cloud polling every 5 minutes; each poll asks the device for fresh values.

## Installation

Requires Home Assistant **2025.3.0** or newer.

### HACS (recommended)

1. HACS → ⋮ → **Custom repositories**.
2. Add `https://github.com/nizaga/ferroli-egea` with category **Integration**.
3. Search for **Ferroli Egea**, install it, and **restart Home Assistant**.

### Manual

Copy `custom_components/ferroli_egea` into your Home Assistant
`config/custom_components/` folder and restart.

## Configuration

1. **Settings → Devices & Services → Add Integration → Ferroli Egea**.
2. Enter the **email and password** of your Ferroli Home account.
3. If the account has more than one device, choose the Egea you want.

That's it — a *Ferroli Egea* device appears with all its entities.

## How it works

| Action | Endpoint |
| --- | --- |
| Login | `POST usermanagerservice4s.azurewebsites.net/api/User/login` → JWT |
| Read live values | `GET foursolid…/v1/DeviceCommand/{id}/GetAllLastValuesFromDevice` |
| Set temperature / mode | `POST foursolid…/v1/DeviceCommand/SetManualConfiguration` |

The access token (~24 h) is cached and refreshed automatically. Setting the
temperature preserves the current operation mode. If the cloud cannot be reached
while the integration is starting, Home Assistant retries the setup.

## Troubleshooting

- **Invalid email or password** — the credentials are the ones from the Ferroli
  Home app, not Tuya/Smart Life.
- **Changed your Ferroli Home password?** Home Assistant asks you to sign in
  again once the cloud rejects the stored credentials (this may take until the
  cached token expires, about 24 h; restarting forces a new login). Use the
  account that holds the configured Egea.
- **No devices found** — make sure the Egea shows up in the Ferroli Home app for
  that account.

## Roadmap

- Optional scheduling support.
- Submit to the HACS default store.

## License

MIT — see [LICENSE](LICENSE).
