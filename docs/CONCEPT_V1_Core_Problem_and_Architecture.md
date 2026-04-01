# Battlefield Expert V2 — Version 1: Core Problem and Architecture

**Robert Bates — Kalamazoo, MI**
*Initial concept document*

---

## The Gap This Fills

Modern battlefield medicine has a problem that training and equipment alone cannot solve: the helper is often not a medic, cannot become a medic in time, and cannot be reached by one.

Drones, suppressing fire, and operational tempo create windows — sometimes hours — where a casualty is alive but untended, with only a buddy, a civilian, or another wounded soldier nearby.

Current systems assume:
- A trained medic will eventually arrive
- The helper can follow a checklist
- The environment is stable enough to act

Battlefield edition assumes none of that.

---

## What the System Actually Knows

At any moment the system has:

**About the casualty:**
- Vitals from wearable (heart rate, blood pressure, SpO2, temperature)
- Orientation and position (upright, prone, how long in current state)
- Estimated bleed rate from sensor data
- Pre-loaded medical history if available (blood type, allergies, conditions)
- Visual wound assessment from camera

**About the helper:**
- Identity and skill level from AI Space persona vector
- Current physiological state from their wearable (heart rate, stress markers)
- Cognitive load estimate from CLAM
- Language and communication preferences
- What they have done so far in this incident

**About the environment:**
- Acoustic threat signature (drone type identification, incoming rounds)
- Visual threat assessment from camera
- Whether speaking is currently safe
- Available materials visible in camera frame

---

## CLAM in Combat

The Cognitive Load Adaptation Module has a harder job on the battlefield than in a classroom.

In education: CLAM adjusts complexity because the learner is confused or tired.

In combat: CLAM adjusts complexity because the helper may be:
- In shock
- Wounded themselves
- Under active fire
- Watching their friend die
- Running on no sleep for 30 hours

Same principle, much higher stakes. The system has to know when a person is past the point where a five-step protocol is processable, and collapse it to: "Press here. Hard. Don't stop."

CLAM reads this from:
- Helper heart rate and stress markers (wearable)
- Voice stress analysis (microphone)
- Response latency and coherence (how long they take to respond, what they say)
- Situational context (active fire vs. lull)

---

## AI Space Persona Vectors — Battlefield Specific

Standard persona vectors track learning preferences and history.

Battlefield persona vectors track:

**Helper profile:**
- Training level (combat medic / buddy aid trained / untrained civilian / unknown)
- Experience (first deployment / veteran / prior incident history)
- Current unit and role
- Language and dialect
- Physical state (known injuries)

**Casualty profile:**
- Pre-loaded medical data if available
- Incident history (how long ago, what has already been done)
- Responsiveness level (conscious / semi-conscious / unresponsive)
- Dynamic updating as situation changes

Persona vectors are not static. A helper who starts coherent and becomes overwhelmed needs the system to recognize that shift and adapt without being told.

---

## The Drone Problem

Drones change the calculus in ways no previous casualty care system was designed for:

- Movement attracts targeting
- Speech can be detected
- Light from a screen can be detected
- The helper cannot leave to get help
- Evacuation is impossible until the drone is gone or loses interest

The system handles this by:

**Acoustic drone detection:** Microphone identifies drone acoustic signatures, classifies threat level, triggers silent mode automatically.

**Silent mode:** All guidance shifts to screen text and haptic feedback on helper wearable. No audio output. Minimal screen brightness.

**Stay-in-place protocols:** VCKB module specifically for interventions that require no movement, no noise, minimal light.

**Threat window tracking:** System monitors acoustic signature continuously, signals when drone has moved off, resumes normal mode.

---

## Hydra Kernel Routing

All sensor inputs arrive as separate context lanes. The Hydra kernel routes them to specialist models:

- Casualty state model: reads vitals, produces clinical picture
- Threat assessment model: reads audio and visual for environmental danger
- Helper state model: reads helper biometrics, feeds CLAM
- Protocol selection model: reads casualty picture + helper capability + available materials
- Output calibration model: reads CLAM output, shapes final communication

No single model sees everything. No single model makes the final call alone. The mediated output is the product of all lanes working in governed coordination.

---

## Offline-First Inherited Architecture

From the Tutor-to-disaster-expert foundation:

- Full functionality with zero connectivity
- VCKB pre-loaded with all relevant protocols before deployment
- Burst relay updates when connectivity becomes available
- DRE logs everything for post-incident review, legal traceability, after-action analysis
- Zipped handoff when device changes hands or is recovered

---

## What Success Looks Like

A soldier with no medical training, pinned down, one hand on a wound, the other holding a phone — hears or sees exactly what to do, calibrated to what they can actually process in this moment, in language they understand, with instructions that match what they can physically do from where they are.

The drone overhead does not matter. The missing medic does not matter. The missing equipment does not matter.

The system knows what is there and works with it.
