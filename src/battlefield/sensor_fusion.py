"""
Battlefield Sensor Fusion

Aggregates all sensor adapters into one unified context dict.
This is what gets injected into the pipeline context each cycle.
"""

import logging
import time
from typing import Dict, Any

from ..adapters.sensor_adapter_battlefield import (
    BattlefieldWearableAdapter,
    BattlefieldAudioAdapter,
    BattlefieldVideoAdapter,
    OutputMode,
)

logger = logging.getLogger(__name__)


class BattlefieldSensorFusion:
    """
    Collects readings from all battlefield sensor adapters and
    produces a single unified context dict per cycle.

    This pass adds explicit uncertainty handling:
    - per-source availability/confidence
    - stale input detection
    - overall confidence rollup
    - known/inferred/unknown surfaces for downstream prompts
    """

    def __init__(self, policy: Dict[str, Any]):
        cfg = policy.get("sensors", {})
        self.casualty_wearable = BattlefieldWearableAdapter(role="casualty") if cfg.get("wearables", {}).get("enabled") else None
        self.helper_wearable   = BattlefieldWearableAdapter(role="helper")   if cfg.get("wearables", {}).get("enabled") else None
        self.audio             = BattlefieldAudioAdapter()                    if cfg.get("audio", {}).get("enabled") else None
        self.video             = BattlefieldVideoAdapter()                    if cfg.get("video", {}).get("enabled") else None

        uncertainty_cfg = policy.get("uncertainty", {})
        self.stale_after_seconds = uncertainty_cfg.get("stale_after_seconds", 20)
        self.low_confidence_threshold = uncertainty_cfg.get("low_confidence_threshold", 0.55)
        self.minimum_sources_for_high_confidence = uncertainty_cfg.get("minimum_sources_for_high_confidence", 2)
        self._last_seen = {
            "casualty_wearable": None,
            "helper_wearable": None,
            "audio": None,
            "visual": None,
        }

    def ingest(self, raw: Dict[str, Any]):
        """
        Push raw sensor data from all sources.
        raw keys: casualty_wearable, helper_wearable, audio, visual
        """
        now = time.time()

        if self.casualty_wearable and raw.get("casualty_wearable"):
            self.casualty_wearable.ingest(raw["casualty_wearable"])
            self.casualty_wearable._connected = True
            self._last_seen["casualty_wearable"] = now

        if self.helper_wearable and raw.get("helper_wearable"):
            self.helper_wearable.ingest(raw["helper_wearable"])
            self.helper_wearable._connected = True
            self._last_seen["helper_wearable"] = now

        if self.audio and raw.get("audio"):
            self.audio.analyze_threat(raw["audio"])
            self._last_seen["audio"] = now

        if self.video and raw.get("visual"):
            self.video.ingest_analysis(raw["visual"])
            self._last_seen["visual"] = now

    def read(self) -> Dict[str, Any]:
        """
        Returns unified context dict for injection into pipeline.
        """
        ctx: Dict[str, Any] = {
            "sensor_type": "battlefield",
            "casualty": None,
            "helper": None,
            "threat": None,
            "visual": None,
            "recommended_output_mode": OutputMode.VERBAL.value,
            "critical_alert": False,
            "alert_message": None,
            "uncertainty": {
                "source_status": {},
                "overall_confidence": 0.0,
                "is_low_confidence": True,
                "missing_inputs": [],
                "stale_inputs": [],
                "known": [],
                "inferred": [],
                "unknown": [],
                "advisory_messages": [],
            },
        }

        # Casualty vitals
        if self.casualty_wearable:
            reading = self.casualty_wearable.read()
            if reading and reading.data:
                d = reading.data
                casualty_conf = self._casualty_confidence(d)
                ctx["casualty"] = {
                    "vitals_summary": d.to_clinical_summary(),
                    "is_critical": d.is_casualty_critical(),
                    "responsiveness": d.responsiveness,
                    "confidence": casualty_conf,
                }
                if d.is_casualty_critical():
                    ctx["critical_alert"] = True
                    ctx["alert_message"] = "CASUALTY CRITICAL — " + d.to_clinical_summary()

        # Helper state
        if self.helper_wearable:
            reading = self.helper_wearable.read()
            if reading and reading.data:
                d = reading.data
                helper_conf = self._helper_confidence(d)
                ctx["helper"] = {
                    "stress_label": d.helper_stress_label(),
                    "cognitive_load_score": d.helper_cognitive_load(),
                    "confidence": helper_conf,
                }

        # Threat assessment
        if self.audio:
            reading = self.audio.read()
            if reading and reading.data:
                a = reading.data
                threat_conf = max(0.25, float(a.drone_confidence or 0.0)) if a.drone_detected else 0.7
                ctx["threat"] = {
                    "level": a.threat_level.value,
                    "drone_detected": a.drone_detected,
                    "drone_type": a.drone_type,
                    "safe_to_speak": a.safe_to_speak,
                    "safe_to_move": a.safe_to_move,
                    "recommended_output_mode": a.recommended_output_mode.value,
                    "confidence": threat_conf,
                }
                ctx["recommended_output_mode"] = a.recommended_output_mode.value

        # Visual assessment
        if self.video:
            reading = self.video.read()
            if reading and reading.data:
                v = reading.data
                visual_conf = self._visual_confidence(v)
                ctx["visual"] = {
                    "summary": v.to_summary(),
                    "wound_visible": v.wound_visible,
                    "bleeding_severity": v.bleeding_severity,
                    "tourniquet_applied": v.tourniquet_applied,
                    "available_materials": v.available_materials,
                    "helper_hands_occupied": v.helper_hands_occupied,
                    "confidence": visual_conf,
                }

        ctx["uncertainty"] = self._build_uncertainty(ctx)
        return ctx

    def _build_uncertainty(self, ctx: Dict[str, Any]) -> Dict[str, Any]:
        source_status: Dict[str, Any] = {}
        now = time.time()

        configured = {
            "casualty_wearable": self.casualty_wearable is not None,
            "helper_wearable": self.helper_wearable is not None,
            "audio": self.audio is not None,
            "visual": self.video is not None,
        }
        produced = {
            "casualty_wearable": ctx.get("casualty") is not None,
            "helper_wearable": ctx.get("helper") is not None,
            "audio": ctx.get("threat") is not None,
            "visual": ctx.get("visual") is not None,
        }
        confidence_lookup = {
            "casualty_wearable": (ctx.get("casualty") or {}).get("confidence"),
            "helper_wearable": (ctx.get("helper") or {}).get("confidence"),
            "audio": (ctx.get("threat") or {}).get("confidence"),
            "visual": (ctx.get("visual") or {}).get("confidence"),
        }

        missing_inputs = []
        stale_inputs = []
        known = []
        inferred = []
        unknown = []
        confidences = []
        available_sources = 0

        for source_name, is_configured in configured.items():
            if not is_configured:
                continue
            available_sources += 1
            last_seen = self._last_seen.get(source_name)
            stale = False
            age_seconds = None
            if last_seen is not None:
                age_seconds = round(now - last_seen, 2)
                stale = (now - last_seen) > self.stale_after_seconds
            status = {
                "configured": True,
                "present": produced[source_name],
                "stale": stale,
                "age_seconds": age_seconds,
                "confidence": confidence_lookup[source_name],
            }
            source_status[source_name] = status

            if produced[source_name] and not stale:
                conf = confidence_lookup[source_name]
                if conf is not None:
                    confidences.append(conf)
                known.append(source_name)
            elif produced[source_name] and stale:
                stale_inputs.append(source_name)
                inferred.append(source_name)
            else:
                missing_inputs.append(source_name)
                unknown.append(source_name)

        if confidences:
            overall_confidence = sum(confidences) / len(confidences)
            if len(confidences) < self.minimum_sources_for_high_confidence:
                overall_confidence *= 0.85
        else:
            overall_confidence = 0.0

        has_direct_assessment = any(source in known for source in ("casualty_wearable", "visual"))
        active_sources = len(known)
        inferred_sources = len(inferred)

        if active_sources == 0:
            uncertainty_state = "insufficient_data"
        elif (
            overall_confidence >= self.low_confidence_threshold
            and not missing_inputs
            and not stale_inputs
            and active_sources >= self.minimum_sources_for_high_confidence
        ):
            uncertainty_state = "high_confidence"
        elif overall_confidence >= 0.45 and (missing_inputs or stale_inputs or inferred_sources or not has_direct_assessment):
            uncertainty_state = "inferred"
        elif overall_confidence > 0:
            uncertainty_state = "low_confidence"
        else:
            uncertainty_state = "insufficient_data"

        guidance_posture = {
            "high_confidence": "normal_guidance",
            "inferred": "partial_input_guidance",
            "low_confidence": "conservative_only",
            "insufficient_data": "minimal_only",
        }[uncertainty_state]

        advisory_messages = []
        if missing_inputs:
            advisory_messages.append(
                "Missing sensor inputs: " + ", ".join(missing_inputs)
            )
        if stale_inputs:
            advisory_messages.append(
                "Stale sensor inputs: " + ", ".join(stale_inputs)
            )
        if uncertainty_state == "inferred":
            advisory_messages.append(
                "Partial-input state — some guidance is inferred from incomplete sensor coverage; confirm key findings before escalating care."
            )
        elif uncertainty_state == "low_confidence":
            advisory_messages.append(
                "Low-confidence state — limit guidance to conservative actions you can directly confirm."
            )
        elif uncertainty_state == "insufficient_data":
            advisory_messages.append(
                "Insufficient-data state — do not proceed beyond immediate stabilization and scene safety until more is confirmed."
            )

        is_low_confidence = uncertainty_state != "high_confidence"

        return {
            "source_status": source_status,
            "overall_confidence": round(overall_confidence, 3),
            "state": uncertainty_state,
            "guidance_posture": guidance_posture,
            "is_low_confidence": is_low_confidence,
            "needs_input_confirmation": uncertainty_state != "high_confidence",
            "missing_inputs": missing_inputs,
            "stale_inputs": stale_inputs,
            "known": known,
            "inferred": inferred,
            "unknown": unknown,
            "advisory_messages": advisory_messages,
        }

    @staticmethod
    def _casualty_confidence(data: Any) -> float:
        present = [
            data.heart_rate is not None,
            data.spo2 is not None,
            data.systolic_bp is not None,
            data.respiratory_rate is not None,
            bool(data.responsiveness and data.responsiveness != "unknown"),
        ]
        return round(sum(1 for item in present if item) / len(present), 3)

    @staticmethod
    def _helper_confidence(data: Any) -> float:
        present = [
            data.heart_rate is not None,
            data.voice_stress_score is not None,
            data.response_latency_ms is not None,
            data.skin_conductance is not None,
        ]
        base = sum(1 for item in present if item) / len(present)
        return round(max(0.35, base), 3)

    @staticmethod
    def _visual_confidence(data: Any) -> float:
        present = [
            data.wound_visible,
            data.wound_location is not None,
            data.bleeding_severity is not None,
            bool(data.available_materials),
        ]
        return round(max(0.25, sum(1 for item in present if item) / len(present)), 3)
