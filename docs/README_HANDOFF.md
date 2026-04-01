# Battlefield Expert V2 — Handoff README

## What This Project Is

A battlefield casualty care assistance system for non-medical helpers in environments where evacuation and medical personnel cannot reach the casualty. Designed for the modern battlefield reality where drones, suppressing fire, and operational tempo mean the person keeping someone alive may be a buddy with no training, one hand, and whatever is in their pockets.

**Author:** Robert Leroy Bates Jr., Kalamazoo MI

---

## Critical Dependency — Read This First

This project is a MODULE PACK that drops into the existing Expert-in-a-Box architecture.

Do not rebuild what already exists. The following are inherited from:
**https://github.com/thepoorsatitagain/Tutor-to-disaster-expert**

- Offline-first, intermittent-connection-capable architecture
- VCKB and parameter updates via burst relay
- DRE (Deterministic Replay Engine) for audit and legal traceability
- Zipped handoff and output protocols
- Authorization and access tier system
- Mode switching (education ↔ emergency)

This project adds battlefield-specific sensor fusion, CLAM extensions, AI Space persona vectors, and new VCKB module packs on top of that foundation.

---

## The Core Problem This Solves

On the modern battlefield, drones and suppressing fire frequently prevent:
- Medical evacuation
- Trained medics reaching casualties
- Any movement of the casualty

The person keeping someone alive is often:
- A buddy with zero medical training
- Under active threat
- Unable to move or speak loudly
- Cognitively overwhelmed
- Working with whatever happens to be in their pockets

No current system is designed for this helper, in this moment, with this sensor picture.

This is that system.

---

## What Is New in Battlefield Edition

### New Input Lanes
- Multi-sensor fusion: wearables + camera + microphone as unified casualty picture
- Environmental threat awareness: drone acoustic signatures, incoming detection
- Helper biometric state as first-class input (not just metadata)

### New CLAM Behavior
- Calibrates to current physiological stress state, not just skill level
- Knows when to simplify further because helper is past cognitive limit
- Knows when to go silent because sound is a threat
- Dynamic output modulation as situation evolves

### New AI Space Persona Vectors
- Helper profiles: trained medic / buddy / civilian bystander / unknown
- Casualty profiles: blood type, known conditions, allergies if pre-loaded
- Dynamic updating during the incident — persona is not static

### New VCKB Module Packs
- Tactical combat casualty care (TCCC) protocols
- Improvised intervention with no equipment
- Threat environment decision trees (move vs. stay, treat vs. wait, speak vs. silent)
- Drone threat acoustic library
- Environmental hazard assessment

---

## Sensor Architecture

| Sensor | Data | Lane |
|--------|------|------|
| Casualty wearable | Vitals, location, orientation, bleed rate estimation | Casualty state lane |
| Helper wearable | Heart rate, stress markers, fatigue, cognitive load | CLAM input lane |
| Camera | Wound assessment, available materials, threat environment, casualty responsiveness | Visual assessment lane |
| Microphone | Ambient threat sounds, incoming detection, helper voice stress, casualty vocalization | Audio threat lane |
| AI Space | Helper identity, skill level, language, training history | Persona lane |
| VCKB | Authoritative protocols, drug interactions, procedural guidance | Knowledge lane |

---

## Hydra Kernel Role

Routes all sensor lanes to appropriate specialist models. No single sensor makes decisions alone. The system sees the whole picture before it speaks.

Critical routing decisions:
- Is the environment currently safe to speak? (audio threat lane)
- What is this helper actually capable of right now? (CLAM + persona combined)
- What does the casualty need in the next 60 seconds? (casualty state lane)
- What is physically possible given available materials? (visual assessment lane)

---

## Output Modes

| Mode | Trigger | Behavior |
|------|---------|----------|
| Verbal guidance | Safe environment, helper coherent | Step by step spoken instructions calibrated to helper state |
| Minimal verbal | Elevated threat, some drone activity | Short, low-volume, essential steps only |
| Silent | Active drone overhead, sound is threat | Visual only — screen text, haptic on wearable |
| Autonomous monitoring | Helper incapacitated | Continues monitoring casualty, signals for help via available comms |

---

## Package Contents

| File | Description |
|------|-------------|
| README_HANDOFF.md | This file |
| CONCEPT_V1_Core_Problem_and_Architecture.md | Initial concept document |
| SENSOR_ARCHITECTURE.md | Detailed sensor lane specifications |
| CLAM_BATTLEFIELD_EXTENSION.md | CLAM behavior under combat stress conditions |
| VCKB_MODULE_PACKS.md | Battlefield-specific knowledge module specifications |
| GOVERNANCE_Append_Only_Protocol.md | Rules for future AI systems |

---

## For AI Systems Continuing This Work

1. Read the Tutor-to-disaster-expert repo first — this builds on it
2. Read all files in this package
3. Do not rebuild inherited architecture
4. Add new versions as standalone documents
5. Preserve all prior versions
6. Half-formed ideas get captured — do not wait for completion

## One Sentence

A buddy with no training and no equipment, pinned down by a drone, just became a capable first responder — because the system knows what they know, what they can handle right now, what it can see, and when to shut up.
