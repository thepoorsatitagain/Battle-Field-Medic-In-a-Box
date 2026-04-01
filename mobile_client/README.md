# Battlefield Mobile Client

A small standalone mobile-first client for the Battlefield Expert V2 battlefield API.

## What it does

- calls `/api/v1/battlefield/status`
- calls `/api/v1/battlefield/query`
- stores API URL and token locally on the device
- supports a primary API URL and an optional fallback URL
- supports an **offline demo mode** with built-in canned battlefield scenarios
- renders verified reference cards separately from normal battlefield responses
- shows output mode, sensor confidence, missing inputs, stale inputs, caveats, and source notes
- works as an installable PWA shell when served over HTTPS or localhost

## Quick start

Serve this directory over HTTP or HTTPS. For local preview:

```bash
python -m http.server 4173 -d mobile_client --bind 0.0.0.0
```

Or use the helper script:

```bash
python examples/serve_mobile_client.py --host 0.0.0.0 --port 4173
```

Then open the URL on the phone browser and enter:

- Primary API URL: your Battlefield Expert V2 remote host
- API token: the bearer token configured on that host

If you want to test the flow without any network, switch **Request mode** to `Offline demo only` or `Remote auto + offline demo`.

## Notes

- Browsers will generally reject invalid or self-signed TLS certificates.
- The client stores config and recent history in browser local storage on that device.
- The service worker caches the app shell and the offline demo data.
- Offline demo mode uses canned local responses; it does not execute the Python runtime on device.
