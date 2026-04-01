"""Minimal example remote client for phone-friendly or thin-client integration."""

from __future__ import annotations

import json
import os
import requests

BASE_URL = os.environ.get("EXPERT_BASE_URL", "http://localhost:8080")
API_TOKEN = os.environ.get("EXPERT_API_TOKEN", "change-me-demo-token")

payload = {
    "message": "Need CPR steps now",
    "reading_level": "general",
    "helper_id": "soldier_001",
    "raw_sensors": {
        "audio": {
            "frequencies": [8200],
            "pattern": "continuous_high",
            "amplitude_db": 62,
        }
    },
}

response = requests.post(
    f"{BASE_URL}/api/v1/battlefield/query",
    headers={
        "Authorization": f"Bearer {API_TOKEN}",
        "Content-Type": "application/json",
    },
    json=payload,
    timeout=30,
)
response.raise_for_status()
print(json.dumps(response.json(), indent=2))
