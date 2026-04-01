"""Helpers for local-vs-remote client mode used by the web UI."""

from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Optional

import requests


VALID_BACKEND_MODES = {"auto", "local", "remote"}
DEFAULT_CLIENT_CONFIG = {
    "remote_client_enabled": False,
    "base_url": None,
    "timeout_seconds": 8,
    "default_backend": "auto",
    "verify_tls": True,
}


@dataclass
class RemoteClientConfig:
    enabled: bool = False
    base_url: Optional[str] = None
    api_token: Optional[str] = None
    timeout_seconds: float = 8.0
    default_backend: str = "auto"
    verify_tls: bool = True

    @property
    def can_proxy_remote(self) -> bool:
        return self.enabled and bool(self.base_url)

    @property
    def normalized_base_url(self) -> Optional[str]:
        return self.base_url.rstrip("/") if self.base_url else None

    @property
    def resolved_default_backend(self) -> str:
        candidate = sanitize_backend_mode(self.default_backend, default="auto")
        if candidate == "remote" and not self.can_proxy_remote:
            return "local"
        if candidate == "auto" and not self.can_proxy_remote:
            return "local"
        return candidate


@dataclass
class RemoteRequestResult:
    ok: bool
    payload: dict[str, Any]
    status_code: int
    error: Optional[str] = None


class RemoteAPIClient:
    def __init__(self, config: RemoteClientConfig, session=None):
        self.config = config
        self._session = session or requests

    def health(self) -> RemoteRequestResult:
        return self._request("GET", "/api/v1/health")

    def status(self, battlefield: bool = False) -> RemoteRequestResult:
        path = "/api/v1/battlefield/status" if battlefield else "/api/v1/status"
        return self._request("GET", path)

    def query(self, payload: dict[str, Any], battlefield: bool = False) -> RemoteRequestResult:
        path = "/api/v1/battlefield/query" if battlefield else "/api/v1/query"
        return self._request("POST", path, json_payload=payload)

    def _request(self, method: str, path: str, json_payload: Optional[dict[str, Any]] = None) -> RemoteRequestResult:
        if not self.config.can_proxy_remote:
            return RemoteRequestResult(
                ok=False,
                payload={"error": "Remote client not configured."},
                status_code=503,
                error="remote_client_not_configured",
            )

        headers = {"Accept": "application/json"}
        if self.config.api_token:
            headers["Authorization"] = f"Bearer {self.config.api_token}"
        if json_payload is not None:
            headers["Content-Type"] = "application/json"

        url = f"{self.config.normalized_base_url}{path}"

        try:
            response = self._session.request(
                method=method,
                url=url,
                headers=headers,
                json=json_payload,
                timeout=self.config.timeout_seconds,
                verify=self.config.verify_tls,
            )
        except requests.RequestException as exc:
            return RemoteRequestResult(
                ok=False,
                payload={"error": f"Remote request failed: {exc}"},
                status_code=502,
                error=str(exc),
            )

        try:
            payload = response.json()
        except ValueError:
            payload = {"error": "Remote API returned non-JSON content."}

        return RemoteRequestResult(
            ok=response.ok,
            payload=payload if isinstance(payload, dict) else {"data": payload},
            status_code=response.status_code,
            error=None if response.ok else payload.get("error", f"HTTP {response.status_code}"),
        )


def sanitize_backend_mode(value: Optional[str], default: str = "auto") -> str:
    candidate = (value or default or "auto").strip().lower()
    return candidate if candidate in VALID_BACKEND_MODES else default


def choose_backend(requested_mode: Optional[str], config: RemoteClientConfig, remote_ready: bool) -> str:
    mode = sanitize_backend_mode(requested_mode, default=config.resolved_default_backend)
    if mode == "local":
        return "local"
    if mode == "remote":
        return "remote" if config.can_proxy_remote else "local"
    if config.can_proxy_remote and remote_ready:
        return "remote"
    return "local"


def load_remote_client_config(config_dir: Path) -> RemoteClientConfig:
    data = dict(DEFAULT_CLIENT_CONFIG)
    config_path = config_dir / "api_client.json"
    if config_path.exists():
        loaded = json.loads(config_path.read_text())
        if isinstance(loaded, dict):
            data.update(loaded)

    env_enabled = os.environ.get("EXPERT_REMOTE_CLIENT_ENABLED")
    if env_enabled is not None:
        data["remote_client_enabled"] = env_enabled.strip().lower() in {"1", "true", "yes", "on"}

    env_url = os.environ.get("EXPERT_REMOTE_CLIENT_URL")
    if env_url:
        data["base_url"] = env_url

    env_token = os.environ.get("EXPERT_REMOTE_CLIENT_TOKEN") or os.environ.get("EXPERT_API_TOKEN")
    if env_token:
        data["api_token"] = env_token

    env_backend = os.environ.get("EXPERT_REMOTE_CLIENT_DEFAULT_BACKEND")
    if env_backend:
        data["default_backend"] = env_backend

    env_timeout = os.environ.get("EXPERT_REMOTE_CLIENT_TIMEOUT")
    if env_timeout:
        try:
            data["timeout_seconds"] = float(env_timeout)
        except ValueError:
            pass

    env_verify = os.environ.get("EXPERT_REMOTE_CLIENT_VERIFY_TLS")
    if env_verify is not None:
        data["verify_tls"] = env_verify.strip().lower() in {"1", "true", "yes", "on"}

    return RemoteClientConfig(
        enabled=bool(data.get("remote_client_enabled", False)),
        base_url=data.get("base_url"),
        api_token=data.get("api_token"),
        timeout_seconds=float(data.get("timeout_seconds", 8)),
        default_backend=sanitize_backend_mode(data.get("default_backend"), default="auto"),
        verify_tls=bool(data.get("verify_tls", True)),
    )
