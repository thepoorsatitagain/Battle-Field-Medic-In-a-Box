# EXPERT_OWNED_SURFACES.md
## What the Platform Decides, What It Adapts, What Only Experts Can Define

---

## The Core Boundary

This system is a governed adaptive runtime for expert-authored crisis-response knowledge packs. It is not a medical authority. It is not a tactical authority. It does not know what a terrified 19-year-old in a foxhole can understand under fire. The people who do know those things are doctors, military medical officers, and operators who have been there.

The platform's job is to make validated expert knowledge deployable in the places and situations where a printed manual is useless — and to do that safely, with full audit trail, under degraded conditions.

---

## What the Platform Decides (Architecture Layer)

These are technical decisions made by the system automatically, within the bounds experts have set:

| Decision | Mechanism |
|----------|-----------|
| Current output mode (verbal / minimal / silent / haptic) | Audio threat sensor + CLAM |
| Complexity level for this helper right now | CLAM cognitive load score |
| How many steps to give at once | CLAM profile |
| Whether an instruction references unavailable equipment | Visual sensor + Auditor |
| Whether movement is safe | Threat assessment |
| Which module pack to load | Policy config |
| Whether to log and how | Policy config + DRE |
| Whether output is auditable and replayable | Always — not optional |

---

## What the Platform Adapts (Runtime Layer)

These are things the system adjusts dynamically based on sensor data and persona vectors, within ranges defined by experts:

| Parameter | Adapted By | Bounded By |
|-----------|-----------|------------|
| Instruction length and sentence complexity | CLAM profile | Expert-defined thresholds in policy |
| Medical vs plain language | Helper persona (training level) | Expert-authored prompts |
| Repetition of key steps | CLAM (confirm_before_next) | Expert-defined in auditor prompt |
| Output channel | Threat + visual sensor | Policy toggles |
| Urgency signaling | Casualty criticality flag | Expert-defined in worker prompt |
| Fallback instruction when primary not possible | Auditor + worker | Expert-authored knowledge pack |

---

## What Only Experts Can Define (Content Layer)

These are not platform decisions. They must be defined by qualified medical, military, and human-factors authorities before deployment. The platform provides the structure. Experts fill it.

| Parameter | Who Owns It | Where It Lives |
|-----------|------------|----------------|
| Clinical protocols (TCCC, MARCH, etc.) | Military medical authority | `packs/*/knowledge/` |
| Acceptable risk thresholds per scenario | Military / medical command | Pack prompts + policy |
| Escalation logic values (when to stop, when to call) | Medical + tactical authority | Auditor prompt |
| Phrasing and language for real users under real stress | Human factors + operators | System prompt + worker prompt |
| What an untrained helper can be expected to do | Human factors SMEs | Worker prompt constraints |
| Prompt length limits for stress conditions | Human factors SMEs | CLAM thresholds in policy |
| When the system must say "I don't know" | Medical + legal authority | Auditor prompt + confidence floor |
| Contraindications, drug interactions, dosing | Medical authority | Knowledge pack — signed VCKB |
| Rules of engagement for content | Deploying organization | Policy toggles |
| Age / training eligibility for specific packs | Deploying organization | Policy + key registry |

---

## Uncertainty Model

This is the platform's current gap and the most important thing to get right before operational deployment.

The system can currently issue instructions without clearly flagging how confident it is in the underlying sensor data or clinical inference. That is a problem. Overtrusting a system that is working from a blocked camera and an absent wearable is dangerous.

**Planned uncertainty states (to be implemented):**

| State | Meaning | System Behavior |
|-------|---------|-----------------|
| HIGH CONFIDENCE | Sensor data complete, protocol match clear | Normal instruction delivery |
| INFERRED | One or more sensors absent, instruction based on partial data | Flag inference in output: "Based on what I can see..." |
| LOW CONFIDENCE | Multiple sensors absent or conflicting | Simplest safe default + explicit flag: "I cannot verify — do this and watch for..." |
| UNKNOWN | No sensor data, no visual, no context | Most conservative protocol only: stop bleeding, keep warm, wait |

Expert input is required to define the thresholds and phrasing for each state. The platform provides the structure. Experts define what "high confidence" means clinically and what language is appropriate for each state in the target user context.

---

## What This Means for Deployment

No version of this system should be deployed without:

1. A qualified medical authority reviewing and signing the knowledge pack content
2. A military or operational authority defining acceptable use conditions
3. Human factors input on output rules for the target user population
4. A defined confidence floor below which the system defaults to safest conservative action
5. Legal review of liability boundaries and disclosure requirements

The platform can be built, tested, and validated architecturally without those inputs. It cannot be deployed operationally without them.

---

## Summary

The platform handles: runtime, governance, sensor fusion, adaptation, audit, offline operation, and pack loading.

Experts handle: what to say, when to say it, how to say it to real people under real stress, and what the system must never say when it does not know.

That boundary is a feature, not a limitation.
