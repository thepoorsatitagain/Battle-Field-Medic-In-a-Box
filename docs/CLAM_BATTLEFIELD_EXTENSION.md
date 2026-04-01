# CLAM_BATTLEFIELD_EXTENSION.md
## Cognitive Load Adaptation Module — Battlefield Extension

**Source of truth:** `src/core/clam.py`

---

## What CLAM Does in Battlefield Mode

The base Expert-in-a-Box CLAM adjusts output complexity based on reading level and user preferences. The battlefield extension replaces the complexity signal entirely with real-time physiological and environmental data.

The question is no longer "what reading level is this person?" It is "what can this person actually process right now, given what their body is doing and what is happening around them?"

---

## Complexity Levels

| Level | Description | Max Steps | Medical Terms | Sentence Length |
|-------|-------------|-----------|--------------|-----------------|
| FULL | Trained medic, calm | 5 | Yes | Full |
| STANDARD | Some training or moderate stress | 3 | No | Medium |
| SIMPLIFIED | Untrained or high stress | 2 | No | Short |
| MINIMAL | Critical stress or active threat | 1 | No | Short |
| SILENT | Drone overhead / incoming | 1 | No | Short (text/haptic only) |

---

## How Complexity Is Determined

Three inputs are weighted in order of priority:

**1. Threat level (highest priority)**
- CRITICAL threat → SILENT
- ACTIVE threat → MINIMAL
- Overrides all other signals

**2. Cognitive load score from helper wearable**
- Score ≥ 0.9 → MINIMAL
- Score ≥ 0.7 → SIMPLIFIED
- Thresholds configurable in `policy.battlefield.json` under `clam`

**3. Training level from AI Space persona**
- combat_medic / medic / physician: FULL or STANDARD
- buddy_aid_trained: STANDARD or SIMPLIFIED
- untrained / unknown: SIMPLIFIED or MINIMAL

See `BattlefieldCLAM._determine_complexity()` in `clam.py`.

---

## Output Mode Switching

CLAM produces a `CLAMProfile` that includes the output channel:

| Channel | Condition |
|---------|-----------|
| verbal | Safe environment, hands free |
| combined | Safe environment, hands occupied |
| text | Drone active / silent mode |
| haptic | Silent mode AND hands occupied |

Output channel is determined by threat level and visual assessment (are the helper's hands occupied). Silent mode triggers automatically from the sensor adapter — the helper does not need to do anything.

---

## System Prompt Injection

`BattlefieldCLAM.build_system_prompt_addon(profile)` returns a text block injected into the worker model's system prompt. This is how CLAM controls model behavior at runtime — not by filtering output after the fact, but by instructing the model before generation.

The block specifies: complexity level, max steps, whether to use medical terms, sentence length targets, confirmation behavior, urgency prefixes, and silent mode status.

See `src/battlefield/pipeline.py` — `_build_system_addon()` for how this is assembled with the threat context and visual constraints.

---

## Escalation Logic

CLAM does not escalate directly. It sets `output_channel = "monitor"` when `cognitive_load_score >= 0.9` AND no threat is active — meaning the helper appears incapacitated. The pipeline interprets MONITOR mode as a signal to shift from instruction delivery to continuous vitals monitoring and distress signaling.

Future work: integrate with RAO to signal for human expert escalation when helper is unresponsive and casualty is critical.

---

## Configuration

All thresholds are in `config/policy.battlefield.json` under `"clam"`:

```json
"clam": {
    "enabled": true,
    "battlefield_mode": true,
    "stress_threshold_simplify": 0.7,
    "stress_threshold_minimal": 0.9,
    "silent_mode_auto_trigger": true,
    "drone_silence_auto": true
}
```
