"""
AI Space — Battlefield Persona Vectors

Extends the existing ProfileEnvelope/ProfileManager with battlefield-specific
helper and casualty profiles. Loads from pre-deployed unit roster and
updates dynamically as the incident progresses.
"""

import json
import time
import logging
from dataclasses import dataclass, field
from typing import Optional, Dict, Any, List
from pathlib import Path

# Extend existing profile system
from .profile import ProfileEnvelope, ProfileManager

logger = logging.getLogger(__name__)


@dataclass
class HelperPersona:
    id: str = "unknown"
    name: Optional[str] = None
    training_level: str = "untrained"
    # untrained / buddy_aid_trained / combat_medic / medic / physician
    experience_deployments: int = 0
    language: str = "en"
    language_dialect: Optional[str] = None
    known_injuries: List[str] = field(default_factory=list)
    dominant_hand: str = "right"
    # Dynamic — updated each sensor cycle
    current_stress_label: str = "unknown"
    current_cognitive_load: float = 0.5
    actions_taken: List[str] = field(default_factory=list)
    last_updated: float = field(default_factory=time.time)

    def to_profile_envelope(self) -> ProfileEnvelope:
        """Convert to existing ProfileEnvelope for pipeline compatibility."""
        level_map = {
            "physician": "expert",
            "medic": "technical",
            "combat_medic": "technical",
            "buddy_aid_trained": "general",
            "untrained": "general",
        }
        return ProfileEnvelope(
            profile_id=self.id,
            name=self.name,
            reading_level=level_map.get(self.training_level, "general"),
            format_preference="step_by_step",
            language=self.language,
            custom={
                "training_level": self.training_level,
                "experience_deployments": self.experience_deployments,
                "cognitive_load": self.current_cognitive_load,
                "stress_label": self.current_stress_label,
                "actions_taken": self.actions_taken[-5:],
            }
        )

    def to_prompt_context(self) -> str:
        lines = [
            "HELPER:",
            f"  Training: {self.training_level}",
            f"  Deployments: {self.experience_deployments}",
            f"  Language: {self.language}" + (f" ({self.language_dialect})" if self.language_dialect else ""),
            f"  Stress: {self.current_stress_label} (load {self.current_cognitive_load:.0%})",
        ]
        if self.known_injuries:
            lines.append(f"  Helper injuries: {', '.join(self.known_injuries)}")
        if self.actions_taken:
            lines.append(f"  Actions taken: {', '.join(self.actions_taken[-5:])}")
        return "\n".join(lines)


@dataclass
class CasualtyPersona:
    id: str = "unknown"
    name: Optional[str] = None
    blood_type: Optional[str] = None
    allergies: List[str] = field(default_factory=list)
    medications: List[str] = field(default_factory=list)
    conditions: List[str] = field(default_factory=list)
    weight_kg: Optional[float] = None
    age_estimate: Optional[int] = None
    # Dynamic
    incident_start_time: float = field(default_factory=time.time)
    treatments_applied: List[str] = field(default_factory=list)
    current_vitals_summary: str = "unknown"
    responsiveness: str = "unknown"
    last_updated: float = field(default_factory=time.time)

    def minutes_since_incident(self) -> int:
        return int((time.time() - self.incident_start_time) / 60)

    def to_prompt_context(self) -> str:
        lines = [
            "CASUALTY:",
            f"  Time since incident: {self.minutes_since_incident()} min",
            f"  Status: {self.current_vitals_summary}",
            f"  Responsiveness: {self.responsiveness}",
        ]
        if self.blood_type:
            lines.append(f"  Blood type: {self.blood_type}")
        if self.allergies:
            lines.append(f"  ⚠ ALLERGIES: {', '.join(self.allergies)}")
        if self.medications:
            lines.append(f"  Medications: {', '.join(self.medications)}")
        if self.conditions:
            lines.append(f"  Conditions: {', '.join(self.conditions)}")
        if self.treatments_applied:
            lines.append(f"  Treatments: {', '.join(self.treatments_applied[-5:])}")
        if self.weight_kg:
            lines.append(f"  Weight: {self.weight_kg}kg")
        return "\n".join(lines)


class AISpace:
    """
    Manages helper and casualty persona vectors for a battlefield incident.
    Extends the existing ProfileManager rather than replacing it.
    """

    def __init__(self, policy: Dict[str, Any], profile_manager: ProfileManager, roster_path: Optional[str] = None):
        self.policy = policy
        self.profile_manager = profile_manager
        self.helper: Optional[HelperPersona] = None
        self.casualty: Optional[CasualtyPersona] = None
        self._roster: Dict[str, Any] = {}
        if roster_path:
            self._load_roster(roster_path)

    def _load_roster(self, path: str):
        try:
            with open(path) as f:
                self._roster = json.load(f)
            logger.info(f"Roster: {len(self._roster.get('personnel', []))} personnel")
        except Exception as e:
            logger.warning(f"Roster load failed: {e}")

    def _find_in_roster(self, identifier: str) -> Optional[Dict]:
        for p in self._roster.get("personnel", []):
            if p.get("id") == identifier or p.get("name") == identifier:
                return p
        return None

    def identify_helper(self, identifier: str) -> HelperPersona:
        entry = self._find_in_roster(identifier)
        if entry:
            self.helper = HelperPersona(
                id=entry.get("id", identifier),
                name=entry.get("name"),
                training_level=entry.get("training_level", "untrained"),
                experience_deployments=entry.get("deployments", 0),
                language=entry.get("language", "en"),
                language_dialect=entry.get("dialect"),
                known_injuries=entry.get("known_injuries", []),
                dominant_hand=entry.get("dominant_hand", "right"),
            )
            logger.info(f"Helper: {self.helper.name} ({self.helper.training_level})")
        else:
            self.helper = HelperPersona(id=identifier)
            logger.info("Helper unknown — defaulting to untrained")
        # Push into existing ProfileManager
        self.profile_manager.load(self.helper.to_profile_envelope().to_dict())
        return self.helper

    def identify_casualty(self, identifier: str) -> CasualtyPersona:
        entry = self._find_in_roster(identifier)
        if entry:
            self.casualty = CasualtyPersona(
                id=entry.get("id", identifier),
                name=entry.get("name"),
                blood_type=entry.get("blood_type"),
                allergies=entry.get("allergies", []),
                medications=entry.get("medications", []),
                conditions=entry.get("conditions", []),
                weight_kg=entry.get("weight_kg"),
                age_estimate=entry.get("age"),
            )
            logger.info(f"Casualty: {self.casualty.name} (BT {self.casualty.blood_type})")
        else:
            self.casualty = CasualtyPersona(id=identifier)
            logger.info("Casualty unknown — no medical history")
        return self.casualty

    def update_from_sensor_context(self, ctx: Dict[str, Any]):
        """Update persona vectors from latest sensor cycle."""
        if self.helper and ctx.get("helper"):
            h = ctx["helper"]
            self.helper.current_stress_label = h.get("stress_label", "unknown")
            self.helper.current_cognitive_load = h.get("cognitive_load_score", 0.5)
            self.helper.last_updated = time.time()
            # Keep ProfileManager in sync
            self.profile_manager.load(self.helper.to_profile_envelope().to_dict())

        if self.casualty and ctx.get("casualty"):
            c = ctx["casualty"]
            self.casualty.current_vitals_summary = c.get("vitals_summary", "unknown")
            self.casualty.responsiveness = c.get("responsiveness", "unknown")
            self.casualty.last_updated = time.time()

    def record_treatment(self, treatment: str):
        ts = time.strftime("%H:%M")
        if self.casualty:
            self.casualty.treatments_applied.append(f"{treatment} @{ts}")
        if self.helper:
            self.helper.actions_taken.append(treatment)

    def build_prompt_context(self) -> str:
        parts = []
        if self.helper:
            parts.append(self.helper.to_prompt_context())
        if self.casualty:
            parts.append(self.casualty.to_prompt_context())
        return "\n\n".join(parts) if parts else "No persona data."
