# Mobile Client

The standalone mobile client lives in `mobile_client/` and is intentionally small.

## Purpose

It gives a phone-friendly front end for the authenticated battlefield API when network service is available. It also includes a limited offline demo mode so the mobile flow can still be shown with no service.

Primary live endpoints:

- `GET /api/v1/battlefield/status`
- `POST /api/v1/battlefield/query`

Offline demo behavior:

- built-in canned scenarios for battlefield queries
- built-in canned verified-reference cards for CPR, AED, naloxone, and choking
- no Python runtime or live inference on device

## Design choices

- Plain HTML/CSS/JavaScript instead of a framework
- Installable PWA shell for demos
- Config stored locally on the device
- Primary and fallback API URLs for simple failover
- Offline demo fallback when remote service is absent or intentionally disabled
- Battlefield-specific rendering for:
  - verified reference cards
  - output mode
  - sensor confidence
  - missing and stale inputs
  - caveats and citations

## Running it

```bash
python examples/serve_mobile_client.py --host 0.0.0.0 --port 4173
```

Then browse to that address from the phone on the same network.

## Remote API requirements

The remote server should already expose CORS headers and token auth. A typical startup looks like:

```bash
export EXPERT_REMOTE_API_ENABLED=true
export EXPERT_API_TOKEN="replace-this-token"
export EXPERT_ALLOWED_ORIGINS="*"
python -m src.main --web --battlefield --roster config/unit_roster.example.json
```

## Request modes

- `Primary only`: only the primary API URL is used
- `Remote auto fallback`: try primary, then fallback API URL
- `Offline demo only`: never call the network; use built-in canned scenarios
- `Remote auto + offline demo`: try remote endpoints first, then fall back to the canned scenarios

## Limits

- A browser client cannot bypass bad TLS certificates.
- The token lives in browser local storage on that device for the prototype.
- The service worker caches the app shell and offline demo data, not live API responses.
- Offline demo responses are canned. Real offline runtime still belongs in the local runtime or a future on-device client.
