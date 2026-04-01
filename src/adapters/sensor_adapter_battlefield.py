"""
Battlefield Sensor Adapter — Implements the existing sensor stub interfaces.

Extends VideoAdapter, WearableAdapter, AudioAdapter from the base
sensor_adapter.py with battlefield-specific implementations.

Drop this alongside sensor_adapter.py — it imports and extends the stubs.
"""

import time
import logging
from dataclasses import dataclass, field, asdict
from typing import Optional, Dict, Any, List, Callable
from datetime import datetime
from enum import Enum

# Import base stubs from existing adapter
from .sensor_adapter import (
    SensorAdapter, SensorReading, SensorType,
    VideoAdapter, VideoFrame,
    WearableAdapter, WearableData,
    AudioAdapter, AudioSegment
)

logger = logging.getLogger(__name__)


# ---------------------------------------------------------------------------
# Enums
# ---------------------------------------------------------------------------

class ThreatLevel(Enum):
    CLEAR = "clear"
    POSSIBLE = "possible"
    ACTIVE = "active"
    CRITICAL = "critical"


class OutputMode(Enum):
    VERBAL = "verbal"
    MINIMAL = "minimal"
    SILENT = "silent"
    MONITOR = "monitor"


class ResponsivenessLevel(Enum):
    CONSCIOUS = "conscious"
    SEMI_CONSCIOUS = "semi_conscious"
    UNRESPONSIVE = "unresponsive"
    UNKNOWN = "unknown"


# ---------------------------------------------------------------------------
# Extended data classes
# ---------------------------------------------------------------------------

@dataclass
class BattlefieldWearableData(WearableData):
    """Extends base WearableData with battlefield-specific fields."""
    systolic_bp: Optional[float] = None
    diastolic_bp: Optional[float] = None
    respiratory_rate: Optional[float] = None
    orientation: Optional[str] = None          # prone/supine/sitting/standing
    responsiveness: str = "unknown"
    # Helper-specific
    heart_rate_variability: Optional[float] = None
    skin_conductance: Optional[float] = None
    voice_stress_score: Optional[float] = None
    response_latency_ms: Optional[float] = None

    def is_casualty_critical(self) -> bool:
        if self.heart_rate and (self.heart_rate > 130 or self.heart_rate < 50):
            return True
        if self.spo2 and self.spo2 < 90:
            return True
        if self.systolic_bp and self.systolic_bp < 90:
            return True
        if self.responsiveness == "unresponsive":
            return True
        return False

    def to_clinical_summary(self) -> str:
        parts = []
        if self.heart_rate:
            tag = "tachycardic" if self.heart_rate > 100 else "bradycardic" if self.heart_rate < 60 else "normal"
            parts.append(f"HR {self.heart_rate:.0f}bpm ({tag})")
        if self.spo2:
            tag = "critical" if self.spo2 < 90 else "low" if self.spo2 < 94 else "ok"
            parts.append(f"SpO2 {self.spo2:.0f}% ({tag})")
        if self.systolic_bp:
            tag = "shock" if self.systolic_bp < 90 else "low" if self.systolic_bp < 100 else "ok"
            parts.append(f"BP {self.systolic_bp:.0f}/{self.diastolic_bp or '?'} ({tag})")
        if self.respiratory_rate:
            tag = "agonal" if self.respiratory_rate < 6 else "slow" if self.respiratory_rate < 12 else "rapid" if self.respiratory_rate > 20 else "normal"
            parts.append(f"RR {self.respiratory_rate:.0f}/min ({tag})")
        parts.append(f"Consciousness: {self.responsiveness}")
        return " | ".join(parts) if parts else "No vitals data"

    def helper_cognitive_load(self) -> float:
        """0.0 calm → 1.0 overwhelmed. Used by CLAM."""
        score, weight = 0.0, 0.0
        if self.heart_rate:
            score += min(1.0, max(0.0, (self.heart_rate - 60) / 80)) * 0.3
            weight += 0.3
        if self.voice_stress_score is not None:
            score += self.voice_stress_score * 0.4
            weight += 0.4
        if self.response_latency_ms:
            score += min(1.0, self.response_latency_ms / 10000) * 0.2
            weight += 0.2
        if self.skin_conductance:
            score += min(1.0, self.skin_conductance) * 0.1
            weight += 0.1
        return score / weight if weight > 0 else 0.5

    def helper_stress_label(self) -> str:
        s = self.helper_cognitive_load()
        if s < 0.4: return "calm"
        if s < 0.7: return "stressed"
        if s < 0.9: return "overwhelmed"
        return "incapacitated"


@dataclass
class ThreatAssessment:
    threat_level: ThreatLevel = ThreatLevel.CLEAR
    drone_detected: bool = False
    drone_type: Optional[str] = None
    drone_confidence: float = 0.0
    incoming_detected: bool = False
    ambient_db: Optional[float] = None
    safe_to_speak: bool = True
    safe_to_move: bool = True
    recommended_output_mode: OutputMode = OutputMode.VERBAL


@dataclass
class VisualAssessment:
    wound_visible: bool = False
    wound_location: Optional[str] = None
    wound_type: Optional[str] = None
    bleeding_severity: Optional[str] = None
    tourniquet_applied: bool = False
    tourniquet_location: Optional[str] = None
    available_materials: List[str] = field(default_factory=list)
    helper_hands_occupied: bool = False

    def to_summary(self) -> str:
        parts = []
        if self.wound_visible:
            parts.append(f"Wound: {self.wound_type or 'visible'} at {self.wound_location or 'unknown'}")
            if self.bleeding_severity:
                parts.append(f"Bleeding: {self.bleeding_severity}")
        if self.tourniquet_applied:
            parts.append(f"Tourniquet: {self.tourniquet_location or 'applied'}")
        if self.available_materials:
            parts.append(f"Materials: {', '.join(self.available_materials)}")
        if self.helper_hands_occupied:
            parts.append("Hands occupied")
        return " | ".join(parts) if parts else "No visual data"


# ---------------------------------------------------------------------------
# Battlefield Wearable Adapter
# ---------------------------------------------------------------------------

class BattlefieldWearableAdapter(WearableAdapter):
    """
    Extends WearableAdapter for battlefield dual-device setup:
    one device on the casualty, one on the helper.

    In production: connect via BLE to standard fitness/medical wearables.
    Data is parsed from the device's characteristic values.
    """

    def __init__(self, role: str = "casualty", config: Optional[dict] = None):
        super().__init__(config)
        self.role = role  # "casualty" or "helper"
        self._last_reading: Optional[BattlefieldWearableData] = None

    def is_available(self) -> bool:
        return self._connected

    def connect_mock(self, device_id: str = "mock") -> bool:
        """Connect with mock data for testing."""
        self._connected = True
        return True

    def ingest(self, raw: Dict[str, Any]) -> BattlefieldWearableData:
        """
        Parse raw device data into BattlefieldWearableData.
        raw keys vary by role:
          casualty: hr, spo2, sys_bp, dia_bp, rr, temp, orientation, responsiveness, moving
          helper:   hr, hrv, gsr, movement, voice_stress, response_latency_ms
        """
        data = BattlefieldWearableData(
            heart_rate=raw.get("hr"),
            spo2=raw.get("spo2"),
            temperature=raw.get("temp"),
            movement=raw.get("orientation") or ("active" if raw.get("moving") else "still"),
            gps=raw.get("gps"),
            battery=raw.get("battery"),
            # Casualty-specific
            systolic_bp=raw.get("sys_bp"),
            diastolic_bp=raw.get("dia_bp"),
            respiratory_rate=raw.get("rr"),
            orientation=raw.get("orientation"),
            responsiveness=raw.get("responsiveness", "unknown"),
            # Helper-specific
            heart_rate_variability=raw.get("hrv"),
            skin_conductance=raw.get("gsr"),
            voice_stress_score=raw.get("voice_stress"),
            response_latency_ms=raw.get("response_latency_ms"),
        )
        self._last_reading = data
        alerts = self.check_alert_conditions(data)
        if alerts:
            logger.warning(f"Wearable alerts [{self.role}]: {alerts}")
        return data

    def read(self) -> Optional[SensorReading]:
        if not self._connected or not self._last_reading:
            return None
        return SensorReading(
            sensor_type=SensorType.WEARABLE,
            timestamp=datetime.now(),
            data=self._last_reading,
            metadata={"role": self.role},
            confidence=0.9
        )

    def check_alert_conditions(self, data) -> list:
        alerts = super().check_alert_conditions(data)
        if hasattr(data, 'systolic_bp') and data.systolic_bp and data.systolic_bp < 90:
            alerts.append("hypotension_shock")
        if hasattr(data, 'respiratory_rate') and data.respiratory_rate and data.respiratory_rate < 8:
            alerts.append("respiratory_failure")
        if hasattr(data, 'responsiveness') and data.responsiveness == "unresponsive":
            alerts.append("unresponsive")
        return alerts


# ---------------------------------------------------------------------------
# Battlefield Audio Adapter — Drone Detection
# ---------------------------------------------------------------------------

class BattlefieldAudioAdapter(AudioAdapter):
    """
    Extends AudioAdapter with drone acoustic signature detection.
    In production: feeds from device microphone via continuous capture.
    """

    DRONE_SIGNATURES = {
        "fpv_racing":   {"freq_range": (7000, 9000), "pattern": "continuous_high"},
        "dji_type":     {"freq_range": (3000, 5000), "pattern": "intermittent_mid"},
        "loitering":    {"freq_range": (1500, 3000), "pattern": "continuous_low"},
        "fixed_wing":   {"freq_range": (800,  1500), "pattern": "continuous_low_doppler"},
    }

    def __init__(self, config: Optional[dict] = None):
        super().__init__(config)
        self._last_assessment: Optional[ThreatAssessment] = None

    def is_available(self) -> bool:
        return True  # Assume mic available; real impl checks hardware

    def analyze_threat(self, raw: Dict[str, Any]) -> ThreatAssessment:
        """
        Analyse audio snapshot for threats.
        raw keys: frequencies (list[float]), amplitude_db, pattern,
                  transient_detected (bool), voice_detected (bool)
        """
        a = ThreatAssessment()
        a.ambient_db = raw.get("amplitude_db", 0)
        freqs = raw.get("frequencies", [])
        pattern = raw.get("pattern", "")

        # Match drone signatures
        best_type, best_conf = None, 0.0
        for dtype, sig in self.DRONE_SIGNATURES.items():
            lo, hi = sig["freq_range"]
            freq_match = any(lo <= f <= hi for f in freqs)
            pat_match = sig["pattern"] in pattern
            conf = (0.6 if freq_match else 0.0) + (0.4 if pat_match else 0.0)
            if conf > best_conf:
                best_conf, best_type = conf, dtype

        if best_conf >= 0.6:
            a.drone_detected = True
            a.drone_type = best_type
            a.drone_confidence = best_conf
            a.threat_level = ThreatLevel.ACTIVE
            a.safe_to_speak = False
            a.safe_to_move = best_type not in ("fpv_racing", "loitering")
            logger.warning(f"Drone detected: {best_type} ({best_conf:.0%})")
        elif best_conf >= 0.3:
            a.drone_detected = True
            a.drone_confidence = best_conf
            a.threat_level = ThreatLevel.POSSIBLE

        # Incoming rounds
        if raw.get("transient_detected") and (a.ambient_db or 0) > 120:
            a.incoming_detected = True
            a.threat_level = ThreatLevel.CRITICAL
            a.safe_to_speak = False
            a.safe_to_move = False
            logger.critical("Incoming rounds detected")

        # Recommend output mode
        if a.threat_level == ThreatLevel.CRITICAL:
            a.recommended_output_mode = OutputMode.SILENT
        elif a.threat_level == ThreatLevel.ACTIVE and not a.safe_to_speak:
            a.recommended_output_mode = OutputMode.SILENT
        elif a.threat_level == ThreatLevel.POSSIBLE:
            a.recommended_output_mode = OutputMode.MINIMAL
        else:
            a.recommended_output_mode = OutputMode.VERBAL

        self._last_assessment = a
        return a

    def read(self) -> Optional[SensorReading]:
        if not self._last_assessment:
            return None
        return SensorReading(
            sensor_type=SensorType.AUDIO,
            timestamp=datetime.now(),
            data=self._last_assessment,
            metadata={"drone_detected": self._last_assessment.drone_detected},
            confidence=self._last_assessment.drone_confidence
        )


# ---------------------------------------------------------------------------
# Battlefield Video Adapter — Wound Assessment
# ---------------------------------------------------------------------------

class BattlefieldVideoAdapter(VideoAdapter):
    """
    Extends VideoAdapter with wound/material assessment.
    In production: vision model analyses camera frame via analyze_frame().
    """

    def __init__(self, config: Optional[dict] = None):
        super().__init__(config)
        self._last_assessment: Optional[VisualAssessment] = None

    def is_available(self) -> bool:
        return True  # Real impl checks camera hardware

    def ingest_analysis(self, vision_model_output: Dict[str, Any]) -> VisualAssessment:
        """
        Parse output from a vision model that analysed a camera frame.
        Expected keys: wound_visible, wound_location, wound_type,
        bleeding_severity, tourniquet_applied, tourniquet_location,
        available_materials (list), helper_hands_occupied
        """
        v = VisualAssessment(
            wound_visible=vision_model_output.get("wound_visible", False),
            wound_location=vision_model_output.get("wound_location"),
            wound_type=vision_model_output.get("wound_type"),
            bleeding_severity=vision_model_output.get("bleeding_severity"),
            tourniquet_applied=vision_model_output.get("tourniquet_applied", False),
            tourniquet_location=vision_model_output.get("tourniquet_location"),
            available_materials=vision_model_output.get("available_materials", []),
            helper_hands_occupied=vision_model_output.get("helper_hands_occupied", False),
        )
        self._last_assessment = v
        return v

    def read(self) -> Optional[SensorReading]:
        if not self._last_assessment:
            return None
        return SensorReading(
            sensor_type=SensorType.VIDEO,
            timestamp=datetime.now(),
            data=self._last_assessment,
            metadata={"wound_visible": self._last_assessment.wound_visible},
            confidence=0.8
        )
