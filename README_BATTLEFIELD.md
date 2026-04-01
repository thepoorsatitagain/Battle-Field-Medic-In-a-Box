# Battlefield Expert V2

**Tactical casualty care runtime for non-medical helpers when evacuation and medics cannot reach.**

*Robert Leroy Bates Jr. — Kalamazoo, MI*  
*Built on: https://github.com/thepoorsatitagain/Tutor-to-disaster-expert*

---

## What This Package Includes

| Component | File | Purpose |
|-----------|------|---------|
| Base runtime | `src/main.py` | Core Expert-in-a-Box application entry point |
| Sensor adapters | `src/adapters/sensor_adapter_battlefield.py` | Battlefield wearable/audio/video adapters |
| CLAM | `src/core/clam.py` | Combat stress adaptation of output complexity |
| AI Space | `src/core/ai_space.py` | Helper + casualty persona state and roster integration |
| Sensor fusion | `src/battlefield/sensor_fusion.py` | Unified context plus explicit uncertainty rollup |
| Battlefield app | `src/battlefield/app.py` | Battlefield wrapper around the base runtime |
| Hydra pipeline | `src/battlefield/hydra_pipeline.py` | Optional recursive Worker/Auditor pipeline |
| Battlefield pack | `packs/battlefield/` | Battlefield prompts and manifest |
| Battlefield policy | `config/policy.battlefield.json` | Battlefield-oriented default policy |
| Example roster | `config/unit_roster.example.json` | Example helper/casualty roster schema |
| Demo payload | `examples/sample_battlefield_input.json` | Local smoke-test input |
| Handoff docs | `docs/` | Architecture and governance reference set |

---

## Quick Start

```bash
python -m venv venv
source venv/bin/activate  # Windows: venv\Scriptsctivate
pip install -r requirements.txt
python -m src.main
```

The package ships with `config/policy.json` copied from the battlefield policy so the base runtime starts without extra config edits.

### Battlefield Demo Run

```bash
python -m src.battlefield.demo
```

This runs the bundled sample payload in `examples/sample_battlefield_input.json` and prints a JSON result.

### Battlefield Runtime Example

```python
from pathlib import Path
from src.battlefield.app import BattlefieldApp

app = BattlefieldApp(
    config_dir=Path("config"),
    roster_path="config/unit_roster.example.json"  # optional
)

assert app.setup()
app.identify_helper("soldier_001")
app.identify_casualty("casualty_001")

result = app.battlefield_query(
    message="He's bleeding really bad what do I do",
    raw_sensors={
        "casualty_wearable": {
            "hr": 120, "spo2": 94, "sys_bp": 88, "orientation": "prone",
            "responsiveness": "semi_conscious"
        },
        "helper_wearable": {
            "hr": 145, "voice_stress": 0.8, "response_latency_ms": 4500
        },
        "audio": {
            "frequencies": [7500, 8200], "pattern": "continuous_high",
            "amplitude_db": 65
        },
        "visual": {
            "wound_visible": True, "wound_location": "upper left thigh",
            "bleeding_severity": "severe",
            "available_materials": ["clothing", "belt"],
            "helper_hands_occupied": True
        }
    }
)

print(result["response"])
print(result["output_mode"])
print(result["sensor_confidence"])
print(result["limitations"])
```

---

## New in This Pass

- explicit per-source sensor confidence and stale/missing input tracking
- `UNCERTAINTY STATUS` block injected into the model prompt
- battlefield query results now return `sensor_confidence`, `known_inputs`, `missing_inputs`, and `limitations`
- local demo entry point: `python -m src.battlefield.demo`

The point is not to pretend certainty under chaos. The runtime now carries a cleaner distinction between what is known, inferred, and unknown.

---

## Output Modes

| Mode | When | Behavior |
|------|------|----------|
| verbal | Clear environment | Full voice guidance |
| minimal | Possible threat | Short, quiet, essential only |
| silent | Active drone / incoming | Screen text + haptic, no audio |
| monitor | Helper incapacitated | Monitor vitals, signal for help |

---

## Included Reference Docs

- `docs/ARCHITECTURE.md`
- `docs/CONCEPT_V1_Core_Problem_and_Architecture.md`
- `docs/CLAM_BATTLEFIELD_EXTENSION.md`
- `docs/SENSOR_ARCHITECTURE.md`
- `docs/VCKB_MODULE_PACKS.md`
- `docs/EXPERT_OWNED_SURFACES.md`
- `docs/GOVERNANCE_Append_Only_Protocol.md`
- `docs/README_HANDOFF.md`

This integrated package includes both the base runtime and the battlefield extension. There are no additional base-repo files required to run the packaged code.
