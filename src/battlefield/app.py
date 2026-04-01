"""
BattlefieldApp — Extends ExpertInABox for battlefield casualty care.

Wires sensor fusion, CLAM, AI Space, and (optionally) the HydraPipeline
into the existing ExpertInABox architecture without replacing it.
"""

import logging
import shutil
from pathlib import Path
from typing import Optional, Dict, Any

from ..main import ExpertInABox
from ..core.clam import BattlefieldCLAM
from ..core.ai_space import AISpace
from .sensor_fusion import BattlefieldSensorFusion
from .verified_reference import BattlefieldVerifiedReferenceLibrary

logger = logging.getLogger(__name__)


class BattlefieldApp(ExpertInABox):
    """
    Extends ExpertInABox with:
    - BattlefieldSensorFusion (wearables + audio + video)
    - BattlefieldCLAM (combat stress adaptation)
    - AISpace (helper + casualty persona vectors)
    """

    def __init__(self, config_dir: Path = None, data_dir: Path = None, roster_path: Optional[str] = None):
        super().__init__(config_dir, data_dir)
        self._roster_path = roster_path
        self._sensors: Optional[BattlefieldSensorFusion] = None
        self._clam: Optional[BattlefieldCLAM] = None
        self._ai_space: Optional[AISpace] = None
        self._last_sensor_ctx: Dict[str, Any] = {}
        self._reference_library: Optional[BattlefieldVerifiedReferenceLibrary] = None

    def setup(self) -> bool:
        """Setup base system then initialise battlefield components."""
        policy_path = self.config_dir / "policy.json"
        battlefield_policy = self.config_dir / "policy.battlefield.json"
        if not policy_path.exists() and battlefield_policy.exists():
            shutil.copyfile(battlefield_policy, policy_path)
            logger.info("Copied policy.battlefield.json to policy.json for setup")

        if not super().setup():
            return False

        cfg = self.policy.to_dict()
        self._sensors = BattlefieldSensorFusion(cfg)
        self._clam = BattlefieldCLAM(cfg)
        self._ai_space = AISpace(cfg, self.profile, self._roster_path)
        self._reference_library = BattlefieldVerifiedReferenceLibrary(self.packs_dir / "battlefield" / "verified_reference")
        self._reference_library.load()

        logger.info("Battlefield extension initialised")
        return True

    def identify_helper(self, identifier: str):
        if self._ai_space:
            return self._ai_space.identify_helper(identifier)

    def identify_casualty(self, identifier: str):
        if self._ai_space:
            return self._ai_space.identify_casualty(identifier)

    def record_treatment(self, treatment: str):
        if self._ai_space:
            self._ai_space.record_treatment(treatment)
            self.audit.log("treatment_recorded", {"treatment": treatment})

    def battlefield_query(
        self,
        message: str,
        raw_sensors: Optional[Dict[str, Any]] = None,
        session_id: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Process a battlefield query with full sensor context injection.
        """
        if raw_sensors and self._sensors:
            self._sensors.ingest(raw_sensors)
            self._last_sensor_ctx = self._sensors.read()

            if self._ai_space:
                self._ai_space.update_from_sensor_context(self._last_sensor_ctx)

        ctx = self._last_sensor_ctx

        helper_persona = None
        if self._ai_space and self._ai_space.helper:
            helper_persona = {
                "training_level": self._ai_space.helper.training_level,
                "experience_deployments": self._ai_space.helper.experience_deployments,
            }

        clam_profile = self._clam.evaluate(ctx, helper_persona) if self._clam else None
        output_mode = ctx.get("recommended_output_mode", "verbal")

        reference_result = self._render_reference_result(message, output_mode, ctx, session_id)
        if reference_result is not None:
            result = reference_result
        else:
            enriched_message = self._build_enriched_message(message, ctx, clam_profile)
            result = self.query(enriched_message, session_id=session_id, module="battlefield")

        result["output_mode"] = output_mode
        result["critical_alert"] = ctx.get("critical_alert", False)
        result["alert_message"] = ctx.get("alert_message")
        result["clam_complexity"] = clam_profile.complexity.value if clam_profile else "unknown"
        result["drone_active"] = ctx.get("threat", {}).get("drone_detected", False) if ctx.get("threat") else False

        uncertainty = ctx.get("uncertainty", {})
        result["sensor_confidence"] = uncertainty.get("overall_confidence", 0.0)
        result["uncertainty_state"] = uncertainty.get("state", "insufficient_data")
        result["guidance_posture"] = uncertainty.get("guidance_posture", "minimal_only")
        result["known_inputs"] = uncertainty.get("known", [])
        result["inferred_inputs"] = uncertainty.get("inferred", [])
        result["missing_inputs"] = uncertainty.get("missing_inputs", [])
        result["stale_inputs"] = uncertainty.get("stale_inputs", [])
        result["limitations"] = uncertainty.get("advisory_messages", [])

        result = self._apply_uncertainty_controls(result, ctx)

        self.audit.log("battlefield_query", {
            "output_mode": result["output_mode"],
            "critical_alert": result["critical_alert"],
            "clam": result["clam_complexity"],
            "sensor_confidence": result["sensor_confidence"],
            "missing_inputs": result["missing_inputs"],
            "stale_inputs": result["stale_inputs"],
        })

        return result

    def _render_reference_result(
        self,
        message: str,
        output_mode: str,
        ctx: Dict[str, Any],
        session_id: Optional[str],
    ) -> Optional[Dict[str, Any]]:
        if not self._reference_library:
            return None

        card = self._reference_library.match(message)
        if not card:
            return None

        rendered = self._reference_library.render_card(card, output_mode=output_mode, battlefield_context=ctx)
        active_session_id = session_id or self.new_session()
        self.audit.log("verified_reference_card", {
            "card_id": card.id,
            "topic": card.topic,
            "output_mode": output_mode,
        }, active_session_id)

        return {
            "response": rendered["response"],
            "caveats": rendered.get("caveats", []),
            "action": "send",
            "module": "battlefield",
            "mode": self.policy.current_mode.value,
            "session_id": active_session_id,
            "override_available": False,
            "override_scope": None,
            "citations": rendered.get("citations", []),
            "reference_card": rendered.get("reference_card"),
            "reasoning": rendered.get("reasoning", ""),
            "worker_confidence": rendered.get("confidence", 0.9),
        }

    def _apply_uncertainty_controls(self, result: Dict[str, Any], ctx: Dict[str, Any]) -> Dict[str, Any]:
        """Turn uncertainty state into an actual response boundary."""
        uncertainty = ctx.get("uncertainty", {})
        state = uncertainty.get("state", "insufficient_data")
        caveats = list(result.get("caveats", []))
        for limitation in result.get("limitations", []):
            if limitation not in caveats:
                caveats.append(limitation)

        def ensure_action(current: str) -> str:
            if current in {"reject", "escalate"}:
                return current
            return "send_with_caveat"

        if state == "inferred":
            boundary = "Partial-input guidance only — confirm bleeding, breathing, responsiveness, and available equipment before escalating care."
            if boundary not in caveats:
                caveats.append(boundary)
            result["action"] = ensure_action(result.get("action", "send"))
        elif state == "low_confidence":
            boundary = "Conservative-only guidance — act only on immediate threats you can directly see, hear, or feel right now."
            if boundary not in caveats:
                caveats.append(boundary)
            result["action"] = ensure_action(result.get("action", "send"))
            response = result.get("response", "")
            prefix = "Low-confidence state — use only conservative actions you can directly confirm. "
            if response and not response.startswith(prefix):
                result["response"] = prefix + response
        elif state == "insufficient_data":
            boundary = "Minimal-only guidance — do not proceed beyond immediate stabilization and scene safety until more is confirmed."
            if boundary not in caveats:
                caveats.append(boundary)
            result["action"] = ensure_action(result.get("action", "send"))
            result["response"] = self._build_minimal_safe_response(ctx)

        result["caveats"] = caveats
        return result

    def _build_minimal_safe_response(self, ctx: Dict[str, Any]) -> str:
        threat = ctx.get("threat") or {}
        casualty = ctx.get("casualty") or {}
        fragments = []
        if threat.get("drone_detected") and not threat.get("safe_to_move", True):
            fragments.append("Stay covered and keep all care in the current position.")
        elif threat.get("drone_detected"):
            fragments.append("Reduce exposure and balance care with the active threat.")
        else:
            fragments.append("Start with scene safety.")

        if casualty.get("is_critical"):
            fragments.append("Treat only the most immediate life threat you can directly confirm.")
        else:
            fragments.append("Confirm the immediate life threat before doing anything more complex.")

        fragments.append("Control major bleeding you can clearly see.")
        fragments.append("Check breathing and responsiveness by direct observation.")
        fragments.append("Gather more confirmed information before giving or following further procedural steps.")
        return " ".join(fragments)

    def _build_enriched_message(self, message: str, ctx: Dict, clam_profile) -> str:
        """
        Prepend sensor context and CLAM instructions to the user message
        so the existing Worker model receives the full picture.
        """
        parts = []

        if clam_profile:
            parts.append(clam_profile.system_addon)

        if self._ai_space:
            persona_ctx = self._ai_space.build_prompt_context()
            if persona_ctx:
                parts.append(persona_ctx)

        uncertainty = ctx.get("uncertainty", {})
        if uncertainty:
            uncertainty_lines = [
                f"UNCERTAINTY STATE: {uncertainty.get('state', 'insufficient_data')}",
                f"GUIDANCE POSTURE: {uncertainty.get('guidance_posture', 'minimal_only')}",
                f"OVERALL CONFIDENCE: {uncertainty.get('overall_confidence', 0.0):.2f}",
                f"KNOWN INPUTS: {', '.join(uncertainty.get('known', [])) or 'none'}",
                f"INFERRED INPUTS: {', '.join(uncertainty.get('inferred', [])) or 'none'}",
                f"UNKNOWN INPUTS: {', '.join(uncertainty.get('unknown', [])) or 'none'}",
                "RESPONSE BOUNDARY: If uncertainty is not high_confidence, keep guidance conservative and explicit about what is unconfirmed.",
                "RESPONSE BOUNDARY: If uncertainty is insufficient_data, do not provide a detailed procedural chain beyond immediate stabilization and scene safety.",
            ]
            for advisory in uncertainty.get("advisory_messages", []):
                uncertainty_lines.append(f"LIMITATION: {advisory}")
            parts.append("UNCERTAINTY STATUS:\n" + "\n".join(uncertainty_lines))

        situation = []
        if ctx.get("casualty"):
            situation.append(f"CASUALTY: {ctx['casualty'].get('vitals_summary', 'unknown')}")
            if ctx["casualty"].get("is_critical"):
                situation.append("⚠ CASUALTY CRITICAL")
        if ctx.get("helper"):
            situation.append(f"HELPER: {ctx['helper'].get('stress_label')} (load {ctx['helper'].get('cognitive_load_score', 0):.0%})")
        if ctx.get("threat") and ctx["threat"].get("drone_detected"):
            situation.append(f"⚠ DRONE: {ctx['threat'].get('drone_type', 'detected')}")
            if not ctx["threat"].get("safe_to_speak"):
                situation.append("SILENT MODE — no audio output")
            if not ctx["threat"].get("safe_to_move"):
                situation.append("DO NOT MOVE — all care in current position")
        if ctx.get("visual"):
            situation.append(f"VISUAL: {ctx['visual'].get('summary', 'none')}")
            materials = ctx["visual"].get("available_materials", [])
            if materials:
                situation.append(f"AVAILABLE: {', '.join(materials)}")
            else:
                situation.append("NO EQUIPMENT CONFIRMED — improvised only")

        if situation:
            parts.append("CURRENT SITUATION:\n" + "\n".join(situation))

        parts.append(f"HELPER SAYS: {message}")
        return "\n\n".join(parts)

    def get_battlefield_status(self) -> Dict[str, Any]:
        """Extended status including sensor and persona state."""
        base = self.get_status()
        base["battlefield"] = {
            "helper": self._ai_space.helper.to_prompt_context() if self._ai_space and self._ai_space.helper else None,
            "casualty": self._ai_space.casualty.to_prompt_context() if self._ai_space and self._ai_space.casualty else None,
            "last_threat": self._last_sensor_ctx.get("threat"),
            "last_vitals": self._last_sensor_ctx.get("casualty"),
            "output_mode": self._last_sensor_ctx.get("recommended_output_mode", "verbal"),
            "uncertainty": self._last_sensor_ctx.get("uncertainty", {}),
            "uncertainty_state": (self._last_sensor_ctx.get("uncertainty", {}) or {}).get("state"),
            "verified_reference_topics": [
                {
                    "id": card["id"],
                    "title": card["title"],
                    "topic": card["topic"],
                }
                for card in (self._reference_library.list_cards() if self._reference_library else [])
            ],
        }
        return base
