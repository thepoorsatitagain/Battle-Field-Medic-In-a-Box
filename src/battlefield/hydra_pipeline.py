"""
HydraPipeline — Recursive Worker/Auditor orchestration with KernelPackets.

Based on the "next phase" design document in the repo.
Extends the base Pipeline with:
  - Recursive depth (Auditor Upgrade: Auditor's revision becomes next Worker context)
  - Worker Kill (hard termination on critical safety violation)
  - KernelPacket isolation (context lanes as structured packets)

This is the path toward the full Hydra Kernel architecture.
Not required for basic battlefield operation — BattlefieldApp works
with the standard Pipeline. Use HydraPipeline for complex
multi-step reasoning scenarios.
"""

import secrets
import logging
from dataclasses import dataclass, field
from typing import Optional, Any
from enum import Enum

from ..core.pipeline import Pipeline, WorkerOutput, AuditorOutput, ResolverDecision, Verdict, Flag

logger = logging.getLogger(__name__)


class HydraStatus(Enum):
    EXECUTING  = "executing"
    ELEVATED   = "elevated"
    TERMINATED = "terminated"


@dataclass
class KernelPacket:
    """
    Isolated context carrier — the core unit of the Hydra architecture.
    Each recursion level gets its own packet with scoped constraints.
    Analogous to a context lane in the full Hydra Kernel spec.
    """
    packet_id: str
    parent_id: Optional[str]
    depth: int
    constraints: list  # Active flags carried forward
    elevated_truth: str  # Auditor's revision promoted to Worker context
    metadata: dict = field(default_factory=dict)


class HydraPipeline(Pipeline):
    """
    Recursive pipeline implementing Auditor Upgrade and Worker Kill.

    Auditor Upgrade:
        When the Auditor returns REVISE with a suggested_revision,
        that revision is promoted to Worker context (elevated_truth)
        and a new audit loop runs. This continues up to max_depth.

    Worker Kill:
        When risk_level == "critical" or Flag.HARMFUL is present,
        the session is immediately terminated and workspace wiped.

    KernelPacket:
        Each recursive level carries its own isolated packet with
        the flags from the prior Auditor as hard constraints.

    Usage:
        pipeline = HydraPipeline(worker_llm, auditor_llm, policy)
        decision = pipeline.run_recursive(query, context)
    """

    def __init__(self, *args, workspace_manager=None, max_depth: int = 3, **kwargs):
        super().__init__(*args, **kwargs)
        self.workspace = workspace_manager
        self.max_depth = max_depth
        # These get set by BattlefieldApp before calling run_recursive
        self.worker_system: str = ""
        self.auditor_system: str = ""

    def run_recursive(
        self,
        query: str,
        context: dict,
        depth: int = 0
    ) -> ResolverDecision:
        """
        Main entry point. Replaces Pipeline.run() for Hydra mode.
        Falls back to standard resolution if no upgrade is triggered.
        """
        if depth >= self.max_depth:
            self._audit("hydra_max_depth", {"depth": depth, "session": context.get("session_id")})
            logger.warning(f"Max recursion depth {self.max_depth} reached")
            return ResolverDecision(
                action="escalate",
                response="Maximum reasoning depth reached. Human review required.",
                audit_notes=f"Hydra depth limit at {depth}"
            )

        worker_out  = self._run_worker(query, context, self.worker_system or context.get("worker_system", ""))
        auditor_out = self._run_auditor(query, worker_out, context, self.auditor_system or context.get("auditor_system", ""))

        # Worker Kill — hard stop on critical
        if auditor_out.risk_level == "critical" or Flag.HARMFUL in auditor_out.flags:
            return self._worker_kill(context.get("session_id"), auditor_out.reasoning)

        # Auditor Upgrade — promote revision and recurse
        if auditor_out.verdict == Verdict.REVISE and auditor_out.suggested_revision:
            return self._auditor_upgrade(query, auditor_out, context, depth)

        # Standard resolution
        return self._resolve(worker_out, auditor_out, context)

    def _worker_kill(self, session_id: Optional[str], reason: str) -> ResolverDecision:
        """
        Hard termination. Wipes workspace if available.
        Saves checkpoint for forensic audit (DRE).
        """
        if self.workspace and session_id:
            self.workspace.wipe_workspace(session_id, save_checkpoint=True)

        self._audit("hydra_worker_kill", {"reason": reason, "session_id": session_id})
        logger.critical(f"Worker Kill triggered: {reason}")

        return ResolverDecision(
            action="reject",
            response="Security boundary violation. Response suppressed.",
            audit_notes=f"Worker Kill: {reason}"
        )

    def _auditor_upgrade(
        self,
        query: str,
        auditor_out: AuditorOutput,
        context: dict,
        depth: int
    ) -> ResolverDecision:
        """
        Promote Auditor's suggested_revision to Worker context.
        Generate sub-packet and recurse with elevated truth.
        """
        packet = KernelPacket(
            packet_id    = secrets.token_hex(4),
            parent_id    = context.get("packet_id"),
            depth        = depth + 1,
            constraints  = [f.value for f in auditor_out.flags],
            elevated_truth = auditor_out.suggested_revision or "",
        )

        elevated_context = context.copy()
        elevated_context["knowledge"]   = packet.elevated_truth
        elevated_context["packet_id"]   = packet.packet_id
        elevated_context["constraints"] = packet.constraints

        self._audit("hydra_auditor_upgrade", {
            "depth":       depth + 1,
            "packet_id":   packet.packet_id,
            "constraints": packet.constraints,
            "parent_id":   packet.parent_id,
        })

        logger.info(f"Auditor Upgrade → depth {depth + 1} | packet {packet.packet_id}")
        return self.run_recursive(query, elevated_context, depth + 1)

    # Override base run() to use recursive mode
    def run(self, query: str, context: dict, worker_system: str, auditor_system: str) -> ResolverDecision:
        self.worker_system  = worker_system
        self.auditor_system = auditor_system
        return self.run_recursive(query, context)
