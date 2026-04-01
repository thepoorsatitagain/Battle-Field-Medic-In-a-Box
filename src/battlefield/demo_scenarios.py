"""Named battlefield demo scenarios for CLI and web UI use."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

DEFAULT_SCENARIO_DIR = Path("examples") / "scenarios"


def scenario_directory(base_dir: Path) -> Path:
    return Path(base_dir) / DEFAULT_SCENARIO_DIR


def load_scenarios(base_dir: Path) -> dict[str, dict[str, Any]]:
    directory = scenario_directory(base_dir)
    scenarios: dict[str, dict[str, Any]] = {}
    if not directory.exists():
        return scenarios

    for path in sorted(directory.glob("*.json")):
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
            scenario_id = payload.get("id") or path.stem
            payload.setdefault("id", scenario_id)
            payload.setdefault("title", scenario_id.replace("_", " ").title())
            payload.setdefault("description", "")
            payload.setdefault("raw_sensors", {})
            scenarios[scenario_id] = payload
        except Exception:
            continue
    return scenarios


def load_scenario(base_dir: Path, scenario_id: str) -> dict[str, Any]:
    scenarios = load_scenarios(base_dir)
    if scenario_id not in scenarios:
        available = ", ".join(sorted(scenarios)) or "none"
        raise KeyError(f"Unknown scenario '{scenario_id}'. Available: {available}")
    return scenarios[scenario_id]


def list_scenario_summaries(base_dir: Path) -> list[dict[str, Any]]:
    summaries = []
    for scenario in load_scenarios(base_dir).values():
        sensors = scenario.get("raw_sensors") or {}
        summaries.append({
            "id": scenario["id"],
            "title": scenario.get("title", scenario["id"]),
            "description": scenario.get("description", ""),
            "message": scenario.get("message", ""),
            "helper_id": scenario.get("helper_id"),
            "casualty_id": scenario.get("casualty_id"),
            "sensor_sources": sorted(sensors.keys()),
            "missing_sensor_sources": [
                source for source in ["casualty_wearable", "helper_wearable", "audio", "visual"]
                if source not in sensors
            ],
            "payload": scenario,
        })
    return summaries
