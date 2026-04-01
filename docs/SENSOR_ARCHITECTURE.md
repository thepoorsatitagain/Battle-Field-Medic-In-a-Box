# SENSOR_ARCHITECTURE.md
## Battlefield Edition — Sensor Inputs, Fusion, and Failure Modes

**Source of truth:** `src/adapters/sensor_adapter.py`

---

## Sensor Inputs

| Sensor | Device | Data Provided |
|--------|--------|---------------|
| Casualty wearable | Smartwatch / medical band | HR, SpO2, BP, RR, temp, orientation, movement |
| Helper wearable | Smartwatch / fitness band | HR, HRV, GSR, movement intensity |
| Microphone | Device mic | Ambient audio, drone acoustic signatures, voice stress |
| Camera | Device camera | Wound type/location, bleeding severity, available materials, tourniquet status |

All four inputs are optional. The system degrades gracefully when any sensor is absent — it simply omits that lane from the context payload and works with what it has.

---

## Fusion Flow

```
casualty_wearable ──┐
helper_wearable   ──┤
microphone        ──┤──► BattlefieldSensorAdapter.read() ──► unified context dict
camera            ──┘
```

Each sensor has its own ingestion method:
- `ingest_casualty_wearable(raw_data)`
- `ingest_helper_wearable(raw_data)`
- `ingest_audio(raw_data)`
- `ingest_visual(raw_data)`

`read()` returns one unified dict. This dict is the context lane payload injected into the Hydra/pipeline prompt construction. See `src/battlefield/pipeline.py` for how it is consumed.

---

## Key Derived Signals

**`CasualtyVitals.is_critical()`** — True if any vital is in danger range. Triggers `critical_alert` flag in context payload. Auditor treats this as highest priority.

**`HelperState.cognitive_load_score()`** — 0.0 (calm) to 1.0 (overwhelmed). Weighted combination of HR, voice stress, and response latency. Primary input to CLAM.

**`ThreatAssessment.recommended_output_mode`** — Derived from drone detection confidence and incoming fire detection. Automatically sets VERBAL / MINIMAL / SILENT / MONITOR. See `CLAM_BATTLEFIELD_EXTENSION.md`.

**`VisualAssessment.available_materials`** — List of materials confirmed visible in camera frame. The auditor uses this to reject any instruction referencing unavailable equipment.

---

## Drone Detection

Audio input is matched against a signature library keyed by frequency range and pattern type (continuous high / intermittent mid / continuous low / doppler). Confidence scored 0.0–1.0. Threshold for active detection: 0.6. Threshold for possible: 0.3.

Signature library is in `BattlefieldSensorAdapter._drone_signatures`. In production this should be loaded from a VCKB module pack so it can be updated via burst relay without a code deployment.

---

## Offline Behavior

All sensor processing runs locally. No network required. Sensor adapter has no external dependencies beyond the Python standard library and dataclasses.

Sensor data format is defined by the dataclasses in `sensor_adapter.py`. Hardware drivers and BLE/WiFi ingestion layers sit outside this file — they feed raw dicts into the ingestion methods.

---

## Failure Modes

| Failure | Behavior |
|---------|----------|
| Casualty wearable offline | Vitals omitted from context. System flags "no vitals data." Visual assessment becomes primary. |
| Helper wearable offline | CLAM defaults to 0.5 load score (moderate stress assumed). |
| Microphone offline | Threat detection disabled. System assumes VERBAL mode safe. |
| Camera offline | No material constraints applied. Auditor cannot reject unavailable-equipment instructions. |
| All sensors offline | System falls back to text-only query mode, same as base Expert-in-a-Box. |
