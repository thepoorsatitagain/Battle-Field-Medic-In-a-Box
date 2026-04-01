# Battlefield Verified Reference Layer

This prototype slice adds a deterministic reference gate for a few narrow emergency topics that may appear inside a battlefield scenario.

## What it does

When a battlefield query matches one of the approved topics below, the app can bypass freeform model generation and return a fixed, source-linked reference card instead.

Approved topics in this prototype:
- Hands-Only CPR
- AED basics
- naloxone nasal spray
- choking (adult/child)

## Why this exists

The rest of the prototype still uses a Worker/Auditor pipeline. That is useful for exploration, but it is a weak place to put short, procedural reminders that should come from a small approved set. This layer demonstrates a safer and more testable path:

1. Match the query to a narrow topic.
2. Load a deterministic card from `packs/battlefield/verified_reference`.
3. Render the card in a stress-tolerant style.
4. Preserve source metadata for the caller/UI.

## Current limitations

- Query matching is keyword and alias based.
- Cards are concise paraphrases, not full training materials.
- The battlefield layer does not diagnose or choose between many medical branches.
- This is still a local prototype path, not a validated field system.

## Files

- `src/battlefield/verified_reference.py`
- `packs/battlefield/verified_reference/*.json`
- `src/battlefield/app.py` integration

## Example topics

- `How do I do CPR?`
- `Need narcan instructions now`
- `Use the AED`
- `He is choking`
