# VCKB_MODULE_PACKS.md
## Version-Controlled Knowledge Base — Module Pack Reference

**Source of truth:** `packs/battlefield/`

---

## What a Module Pack Is

A module pack is a self-contained knowledge and prompt bundle that the system loads for a specific domain. Packs contain the system prompt, worker instructions, auditor instructions, and a knowledge folder with authoritative reference documents.

The base Expert-in-a-Box system already defines the pack format. Battlefield edition adds one new pack: `packs/battlefield/`.

---

## Pack Structure

```
packs/battlefield/
├── manifest.json          # Pack metadata, protocol list, capability flags
├── system_prompt.md       # Base instructions for the AI in this domain
├── worker_prompt.md       # Worker model: response format and rules
├── auditor_prompt.md      # Auditor model: what to check and how to flag
└── knowledge/
    ├── tccc_protocols.md          # TCCC care under fire, tactical field care, MARCH
    └── drone_threat_response.md   # Drone acoustic signatures, silent mode protocols
```

---

## What Lives in Packs vs Core Logic

| In packs | In core code |
|----------|-------------|
| Clinical protocols (TCCC, MARCH) | Sensor data parsing |
| Drone acoustic signature descriptions | Drone detection algorithm |
| Improvised care procedures | CLAM complexity calculation |
| System/worker/auditor prompts | Pipeline wiring |
| Domain-specific knowledge | Policy enforcement |

The rule: if it could change without changing how the system works, it belongs in a pack. If changing it would break the pipeline, it belongs in code.

This means TCCC protocol updates, new drone signatures, and refined prompt language can all be pushed via burst relay VCKB update without a code deployment.

---

## Pack Loading

Packs are auto-discovered by the base system on startup from the `packs/` directory. The `manifest.json` tells the system which modes the pack applies to, what safety profile it uses, and which optional components (sensor adapter, CLAM, AI Space) it requires.

Battlefield pack manifest flags:
```json
"requires_sensor_adapter": true,
"requires_clam": true,
"requires_ai_space": true
```

If those components are not enabled in policy, the pack will load but sensor-dependent features degrade gracefully.

---

## Knowledge Versioning

Knowledge files in `packs/battlefield/knowledge/` are the VCKB content layer. In production deployment:

- Files are signed before deployment
- Signature verified on load
- Version tracked in manifest
- Updates pushed via RAO burst relay
- Rollback available if update fails integrity check

For current prototype: files are plain markdown, no signing. Signing layer is in the base system RAO stub (`src/core/rao.py`) pending implementation.

---

## Adding New Knowledge

To add a new protocol or reference document:

1. Add markdown file to `packs/battlefield/knowledge/`
2. Reference it in `manifest.json` under `protocols_included`
3. Update worker and auditor prompts to cite it if needed
4. Increment pack version in `manifest.json`

No code changes required. The base system's RAG pipeline picks up new knowledge files automatically.

---

## Planned Additional Packs

These are not yet built but fit naturally into the battlefield module pack system:

| Pack | Purpose |
|------|---------|
| `battlefield_medic` | Higher complexity version for trained combat medics — full TCCC, medication dosing, advanced airway |
| `battlefield_triage` | Multi-casualty sorting for mass casualty events |
| `battlefield_evac` | Evacuation coordination, MEDEVAC request procedures, landing zone preparation |
| `psych_first_aid` | Acute stress reaction, buddy support, trauma-informed guidance for helpers dealing with casualties they know |
