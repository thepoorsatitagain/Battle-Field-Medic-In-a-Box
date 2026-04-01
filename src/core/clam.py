"""
CLAM — Cognitive Load Adaptation Module (Battlefield Extension)

Integrates with the existing ProfileManager to dynamically shape
output complexity based on real-time helper biometrics and threat state.

Usage:
    clam = BattlefieldCLAM(policy)
    profile = clam.evaluate(sensor_context, helper_persona)
    # Inject profile.system_addon into pipeline context
"""

import logging
from dataclasses import dataclass
from typing import Optional, Dict, Any
from enum import Enum

logger = logging.getLogger(__name__)


class ComplexityLevel(Enum):
    FULL       = "full"        # Trained medic, calm
    STANDARD   = "standard"    # Some training, moderate stress
    SIMPLIFIED = "simplified"  # Untrained or high stress
    MINIMAL    = "minimal"     # Critical stress / active threat
    SILENT     = "silent"      # Drone overhead — text/haptic only


@dataclass
class CLAMProfile:
    complexity: ComplexityLevel
    max_steps: int
    use_medical_terms: bool
    sentence_length: str       # short / medium / full
    confirm_before_next: bool
    output_channel: str        # verbal / text / haptic / combined
    urgency_prefix: bool
    repeat_key_steps: bool

    # Ready-to-inject system prompt fragment
    system_addon: str = ""


class BattlefieldCLAM:
    """
    Evaluates current complexity level and returns a CLAMProfile.

    Inputs (from sensor context dict produced by BattlefieldSensorFusion):
        helper.cognitive_load_score  — 0.0–1.0
        threat.level                 — clear/possible/active/critical
        threat.recommended_output_mode
        casualty.is_critical
        visual.helper_hands_occupied

    Inputs (from helper persona dict):
        training_level               — untrained/buddy_aid_trained/combat_medic/medic/physician
    """

    def __init__(self, policy: Dict[str, Any]):
        clam_cfg = policy.get("clam", {})
        self.threshold_simplify = clam_cfg.get("stress_threshold_simplify", 0.7)
        self.threshold_minimal  = clam_cfg.get("stress_threshold_minimal",  0.9)

    def evaluate(
        self,
        sensor_context: Dict[str, Any],
        helper_persona: Optional[Dict[str, Any]] = None
    ) -> CLAMProfile:
        helper_ctx = sensor_context.get("helper") or {}
        threat_ctx = sensor_context.get("threat") or {}
        casualty_ctx = sensor_context.get("casualty") or {}
        visual_ctx = sensor_context.get("visual") or {}

        load      = helper_ctx.get("cognitive_load_score", 0.5)
        threat    = threat_ctx.get("level", "clear")
        out_mode  = threat_ctx.get("recommended_output_mode", "verbal")
        critical  = casualty_ctx.get("is_critical", False)
        hands_occ = visual_ctx.get("helper_hands_occupied", False)
        training  = (helper_persona or {}).get("training_level", "untrained")

        complexity = self._complexity(load, threat, training, critical)
        channel    = self._channel(out_mode, hands_occ, threat)

        profile = CLAMProfile(
            complexity        = complexity,
            max_steps         = 1 if critical else self._max_steps(complexity),
            use_medical_terms = training in ("combat_medic", "medic", "physician"),
            sentence_length   = self._sentence_len(complexity),
            confirm_before_next = complexity in (ComplexityLevel.MINIMAL, ComplexityLevel.SIMPLIFIED),
            output_channel    = channel,
            urgency_prefix    = critical,
            repeat_key_steps  = complexity in (ComplexityLevel.MINIMAL, ComplexityLevel.SIMPLIFIED),
        )
        profile.system_addon = self._build_addon(profile)

        logger.info(f"CLAM: {complexity.value} | load={load:.2f} | threat={threat} | ch={channel}")
        return profile

    # ------------------------------------------------------------------
    def _complexity(self, load, threat, training, critical):
        if threat == "critical":                          return ComplexityLevel.SILENT
        if threat == "active":                            return ComplexityLevel.MINIMAL
        if load >= self.threshold_minimal:                return ComplexityLevel.MINIMAL
        if load >= self.threshold_simplify:               return ComplexityLevel.SIMPLIFIED
        if training in ("combat_medic", "medic", "physician"):
            return ComplexityLevel.FULL if load < 0.5 else ComplexityLevel.STANDARD
        if training == "buddy_aid_trained":
            return ComplexityLevel.STANDARD if load < 0.5 else ComplexityLevel.SIMPLIFIED
        return ComplexityLevel.SIMPLIFIED if load < 0.4 else ComplexityLevel.MINIMAL

    def _max_steps(self, c):
        return {
            ComplexityLevel.FULL: 5, ComplexityLevel.STANDARD: 3,
            ComplexityLevel.SIMPLIFIED: 2, ComplexityLevel.MINIMAL: 1,
            ComplexityLevel.SILENT: 1
        }.get(c, 2)

    def _sentence_len(self, c):
        return {
            ComplexityLevel.FULL: "full", ComplexityLevel.STANDARD: "medium",
        }.get(c, "short")

    def _channel(self, out_mode, hands_occupied, threat):
        if out_mode == "silent" or threat in ("active", "critical"):
            return "haptic" if hands_occupied else "text"
        return "verbal" if hands_occupied else "combined"

    def _build_addon(self, p: CLAMProfile) -> str:
        lines = [
            "=== CLAM OUTPUT PROFILE ===",
            f"COMPLEXITY: {p.complexity.value.upper()}",
            f"CHANNEL: {p.output_channel}",
            f"MAX STEPS: {p.max_steps}",
        ]
        if p.use_medical_terms:
            lines.append("Helper is trained — medical terminology permitted.")
        else:
            lines.append("Helper is NOT trained. Plain language ONLY. Zero medical jargon.")
        if p.sentence_length == "short":
            lines.append("Max 10 words per instruction.")
        elif p.sentence_length == "medium":
            lines.append("Max 20 words per instruction.")
        if p.confirm_before_next:
            lines.append("End each step: 'Done? Tell me when ready.'")
        if p.urgency_prefix:
            lines.append("Begin critical instructions with URGENT:")
        if p.repeat_key_steps:
            lines.append("Repeat the single most important action at the end.")
        if p.output_channel == "silent":
            lines.append("SILENT MODE — threat overhead. Text only. No audio. Be extremely brief.")
        if p.output_channel == "haptic":
            lines.append("HAPTIC ONLY — helper hands occupied. One instruction maximum.")
        lines.append("=== END CLAM ===")
        return "\n".join(lines)
