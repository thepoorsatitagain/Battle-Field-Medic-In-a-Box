"""Helpers for exposing a small authenticated remote API."""

from __future__ import annotations

import hashlib
import hmac
import json
import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Iterable, Mapping, Optional


@dataclass
class RemoteAPIConfig:
    enabled: bool = False
    api_token: Optional[str] = None
    api_token_hash: Optional[str] = None
    allowed_origins: list[str] = field(default_factory=lambda: ["*"])
    allow_health_without_auth: bool = True

    @property
    def auth_required(self) -> bool:
        return self.enabled and bool(self.api_token or self.api_token_hash)

    def is_authorized(self, token: Optional[str]) -> bool:
        if not self.enabled:
            return False
        if not self.auth_required:
            return True
        if not token:
            return False
        if self.api_token is not None:
            return hmac.compare_digest(token, self.api_token)
        token_hash = hashlib.sha256(token.encode("utf-8")).hexdigest()
        return hmac.compare_digest(token_hash, self.api_token_hash or "")


DEFAULT_CONFIG = {
    "remote_api_enabled": False,
    "allowed_origins": ["*"],
    "allow_health_without_auth": True,
}


def load_remote_api_config(config_dir: Path) -> RemoteAPIConfig:
    data = dict(DEFAULT_CONFIG)
    api_config_path = config_dir / "api.json"
    if api_config_path.exists():
        loaded = json.loads(api_config_path.read_text())
        if isinstance(loaded, dict):
            data.update(loaded)

    env_enabled = os.environ.get("EXPERT_REMOTE_API_ENABLED")
    if env_enabled is not None:
        data["remote_api_enabled"] = env_enabled.strip().lower() in {"1", "true", "yes", "on"}

    env_token = os.environ.get("EXPERT_API_TOKEN")
    if env_token:
        data["api_token"] = env_token
        data.pop("api_token_hash", None)

    env_allowed_origins = os.environ.get("EXPERT_ALLOWED_ORIGINS")
    if env_allowed_origins:
        data["allowed_origins"] = [item.strip() for item in env_allowed_origins.split(",") if item.strip()]

    return RemoteAPIConfig(
        enabled=bool(data.get("remote_api_enabled", False)),
        api_token=data.get("api_token"),
        api_token_hash=data.get("api_token_hash"),
        allowed_origins=list(data.get("allowed_origins") or ["*"]),
        allow_health_without_auth=bool(data.get("allow_health_without_auth", True)),
    )


def extract_api_token(headers: Mapping[str, str]) -> Optional[str]:
    auth_header = headers.get("Authorization") or headers.get("authorization")
    if auth_header:
        scheme, _, value = auth_header.partition(" ")
        if scheme.lower() == "bearer" and value:
            return value.strip()
    x_api_key = headers.get("X-API-Key") or headers.get("x-api-key")
    if x_api_key:
        return x_api_key.strip()
    return None


def is_origin_allowed(origin: Optional[str], allowed_origins: Iterable[str]) -> bool:
    allowed = list(allowed_origins)
    if not origin:
        return True
    if "*" in allowed:
        return True
    return origin in allowed


def cors_headers_for_origin(origin: Optional[str], allowed_origins: Iterable[str]) -> dict[str, str]:
    if not is_origin_allowed(origin, allowed_origins):
        return {}
    response_origin = "*" if "*" in allowed_origins else (origin or list(allowed_origins)[0])
    return {
        "Access-Control-Allow-Origin": response_origin,
        "Access-Control-Allow-Headers": "Authorization, Content-Type, X-API-Key",
        "Access-Control-Allow-Methods": "GET, POST, OPTIONS",
    }
