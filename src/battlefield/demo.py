"""Scenario-driven local demo entry point for the battlefield package."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from .app import BattlefieldApp
from .demo_scenarios import list_scenario_summaries, load_scenario


def _print_summary(scenario: dict, result: dict) -> None:
    missing = result.get("missing_inputs", [])
    stale = result.get("stale_inputs", [])
    lines = [
        f"Scenario: {scenario.get('title', scenario.get('id', 'unknown'))}",
        f"Description: {scenario.get('description', '')}",
        f"Output mode: {result.get('output_mode', 'unknown')}",
        f"Sensor confidence: {result.get('sensor_confidence', 0.0):.2f}",
        f"Known inputs: {', '.join(result.get('known_inputs', [])) or 'none'}",
        f"Missing inputs: {', '.join(missing) or 'none'}",
        f"Stale inputs: {', '.join(stale) or 'none'}",
        f"Critical alert: {bool(result.get('critical_alert'))}",
        f"Drone active: {bool(result.get('drone_active'))}",
    ]
    if result.get("reference_card"):
        ref = result["reference_card"]
        lines.append(f"Verified reference: {ref.get('title', ref.get('id', 'unknown'))}")
    print("\n".join(lines))
    print("\n--- Response ---")
    print(result.get("response", ""))


def main() -> None:
    base_dir = Path(__file__).resolve().parents[2]
    scenario_summaries = list_scenario_summaries(base_dir)
    scenario_ids = [item["id"] for item in scenario_summaries]

    parser = argparse.ArgumentParser(description="Run battlefield prototype demo scenarios.")
    parser.add_argument(
        "--scenario",
        default="full_sensor_drone_bleed",
        choices=scenario_ids,
        help="Named scenario to run.",
    )
    parser.add_argument(
        "--list-scenarios",
        action="store_true",
        help="List available named scenarios and exit.",
    )
    parser.add_argument(
        "--json-only",
        action="store_true",
        help="Print only the raw JSON result.",
    )
    args = parser.parse_args()

    if args.list_scenarios:
        for item in scenario_summaries:
            print(f"{item['id']}: {item['title']}")
            if item.get("description"):
                print(f"  {item['description']}")
            print(f"  sensors: {', '.join(item.get('sensor_sources', [])) or 'none'}")
            if item.get("missing_sensor_sources"):
                print(f"  missing: {', '.join(item['missing_sensor_sources'])}")
        return

    payload = load_scenario(base_dir, args.scenario)

    app = BattlefieldApp(
        config_dir=base_dir / "config",
        data_dir=base_dir / "data",
        roster_path=str(base_dir / "config" / "unit_roster.example.json"),
    )

    if not app.setup():
        raise SystemExit("BattlefieldApp setup failed")

    app.identify_helper(payload.get("helper_id", "soldier_001"))
    app.identify_casualty(payload.get("casualty_id", "casualty_001"))

    result = app.battlefield_query(
        message=payload["message"],
        raw_sensors=payload.get("raw_sensors") or {},
    )
    result["demo_scenario"] = {
        "id": payload.get("id", args.scenario),
        "title": payload.get("title", args.scenario),
        "description": payload.get("description", ""),
    }

    if not args.json_only:
        _print_summary(payload, result)
        print("\n--- JSON ---")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
