# Remote API for Smartphone / Service Use

This prototype already supports local browser use. This document adds a small authenticated HTTP API for a phone or thin client when network service is available.

## Design intent

- **Online path**: phone or remote client calls a deployed instance over HTTPS.
- **Offline path**: the same battlefield runtime still works locally without the remote API.
- **Authentication**: Bearer token or `X-API-Key`.
- **Versioned routes**: `/api/v1/...`

## Enable the remote API

Copy `config/api.example.json` to `config/api.json` and set a token, or set environment variables:

```bash
export EXPERT_REMOTE_API_ENABLED=true
export EXPERT_API_TOKEN="replace-this-token"
export EXPERT_ALLOWED_ORIGINS="*"
python -m src.main --web --battlefield --roster config/unit_roster.example.json
```

## Endpoints

### Health

`GET /api/v1/health`

Returns whether the remote API is available and which backend is active.

### Battlefield status

`GET /api/v1/battlefield/status`

Requires auth. Returns battlefield state, output mode, and available verified reference topics.

### Battlefield query

`POST /api/v1/battlefield/query`

Requires auth.

Example request body:

```json
{
  "message": "Need narkan instructions under drone threat",
  "reading_level": "general",
  "helper_id": "soldier_001",
  "casualty_id": "casualty_001",
  "raw_sensors": {
    "audio": {
      "frequencies": [8200],
      "pattern": "continuous_high",
      "amplitude_db": 62
    }
  }
}
```

Example `curl`:

```bash
curl -X POST http://localhost:8080/api/v1/battlefield/query \
  -H "Authorization: Bearer replace-this-token" \
  -H "Content-Type: application/json" \
  -d '{
    "message": "Need CPR steps now",
    "reading_level": "general"
  }'
```

## Notes

- For real deployment, put the Flask app behind a TLS terminator or reverse proxy.
- The remote API is for connected use only. It does **not** replace the mandatory offline local path.
- The demo token can live in `config/api.json`, but environment variables are cleaner for anything beyond a throwaway prototype.


## Unified client mode for the same frontend

The built-in web UI can now act as a thin client. Instead of the browser deciding where to send requests, the local Flask app proxies requests and chooses the target backend.

That gives you one interface with three modes:

- `local`: always use the on-device runtime
- `remote`: always use the configured remote API
- `auto`: try remote first, then fall back to local if remote is unavailable

This keeps the remote API token on the server side instead of exposing it in browser JavaScript.

### Configure unified client mode

Copy `config/api_client.example.json` to `config/api_client.json` and set the remote URL and token, or use environment variables:

```bash
export EXPERT_REMOTE_CLIENT_ENABLED=true
export EXPERT_REMOTE_CLIENT_URL="https://your-remote-expert-host.example"
export EXPERT_REMOTE_CLIENT_TOKEN="replace-this-token"
export EXPERT_REMOTE_CLIENT_DEFAULT_BACKEND=auto
```

The UI will show:

- which backend mode was requested
- whether the remote target is configured
- which transport was actually used (`local_runtime` or `remote_http`)
- when `auto` mode had to fall back to local

### Useful proxy routes for the UI

- `GET /api/client/status`
- `POST /api/client/query`

Example body:

```json
{
  "message": "Need choking guidance under drone threat",
  "backend_mode": "auto",
  "battlefield": true,
  "reading_level": "general",
  "helper_id": "soldier_001",
  "raw_sensors": {
    "audio": {
      "frequencies": [8200],
      "pattern": "continuous_high",
      "amplitude_db": 62
    }
  }
}
```
