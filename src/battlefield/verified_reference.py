"""
Verified battlefield reference cards.

This module adds a deterministic, source-linked reference layer for a few
high-value emergency topics that may arise inside a battlefield scenario.
It is intentionally narrow. It does not try to diagnose. It selects from a
small approved card set and renders those cards in a stress-tolerant format.
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Optional


@dataclass
class ReferenceSource:
    label: str
    url: str
    notes: str = ""


@dataclass
class ReferenceCard:
    id: str
    title: str
    summary: str
    topic: str
    keywords: list[str] = field(default_factory=list)
    aliases: list[str] = field(default_factory=list)
    steps: list[str] = field(default_factory=list)
    cautions: list[str] = field(default_factory=list)
    sources: list[ReferenceSource] = field(default_factory=list)
    battlefield_only: bool = True

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "ReferenceCard":
        return cls(
            id=data["id"],
            title=data["title"],
            summary=data.get("summary", ""),
            topic=data.get("topic", data["id"]),
            keywords=data.get("keywords", []),
            aliases=data.get("aliases", []),
            steps=data.get("steps", []),
            cautions=data.get("cautions", []),
            sources=[ReferenceSource(**source) for source in data.get("sources", [])],
            battlefield_only=data.get("battlefield_only", True),
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "id": self.id,
            "title": self.title,
            "summary": self.summary,
            "topic": self.topic,
            "keywords": self.keywords,
            "aliases": self.aliases,
            "steps": self.steps,
            "cautions": self.cautions,
            "sources": [source.__dict__ for source in self.sources],
            "battlefield_only": self.battlefield_only,
        }


class BattlefieldVerifiedReferenceLibrary:
    """Loads and matches narrow, source-linked reference cards."""

    def __init__(self, directory: Path):
        self.directory = Path(directory)
        self.cards: dict[str, ReferenceCard] = {}

    def load(self) -> dict[str, ReferenceCard]:
        self.cards = {}
        if not self.directory.exists():
            return self.cards

        for path in sorted(self.directory.glob("*.json")):
            try:
                data = json.loads(path.read_text())
                card = ReferenceCard.from_dict(data)
                self.cards[card.id] = card
            except Exception:
                continue
        return self.cards

    def list_cards(self) -> list[dict[str, Any]]:
        return [card.to_dict() for card in self.cards.values()]

    @staticmethod
    def _normalize(text: str) -> str:
        normalized = text.lower()
        normalized = normalized.replace("heimlick", "heimlich")
        normalized = normalized.replace("narkan", "narcan")
        normalized = normalized.replace("difibulator", "defibrillator")
        normalized = normalized.replace("defibulator", "defibrillator")
        normalized = normalized.replace("cpr ", " cpr ")
        normalized = re.sub(r"[^a-z0-9\s]", " ", normalized)
        normalized = re.sub(r"\s+", " ", normalized)
        return normalized.strip()

    def match(self, query: str) -> Optional[ReferenceCard]:
        text = self._normalize(query)
        if not text:
            return None

        best_card: Optional[ReferenceCard] = None
        best_score = 0

        for card in self.cards.values():
            score = 0
            for term in card.keywords + card.aliases + [card.topic, card.title.lower()]:
                term_norm = self._normalize(term)
                if not term_norm:
                    continue
                if term_norm in text:
                    score += max(2, len(term_norm.split()))
                elif all(word in text.split() for word in term_norm.split()):
                    score += 1

            # small intent boost for instruction-seeking phrases
            if score and any(phrase in text for phrase in ["what do i do", "how do i", "instructions", "steps", "use "]):
                score += 1

            if score > best_score:
                best_card = card
                best_score = score

        return best_card if best_score >= 2 else None

    def render_card(
        self,
        card: ReferenceCard,
        output_mode: str = "verbal",
        battlefield_context: Optional[dict[str, Any]] = None,
    ) -> dict[str, Any]:
        ctx = battlefield_context or {}
        threat = ctx.get("threat") or {}
        casualty = ctx.get("casualty") or {}
        uncertainty = ctx.get("uncertainty") or {}

        intro_bits = [f"Verified battlefield reference: {card.title}."]
        if threat.get("drone_detected") and not threat.get("safe_to_speak", True):
            intro_bits.append("Silent-mode friendly output.")
        if casualty.get("is_critical"):
            intro_bits.append("Casualty appears critical.")

        if output_mode == "silent":
            step_prefix = ""
            separator = " | "
        else:
            step_prefix = "- "
            separator = "\n"

        step_lines = [f"{step_prefix}{idx + 1}. {step}" for idx, step in enumerate(card.steps[:5])]
        response = " ".join(intro_bits).strip() + "\n" + separator.join(step_lines)

        caveats = list(card.cautions)
        if uncertainty.get("is_low_confidence"):
            caveats.append("Low-confidence battlefield state; confirm responsiveness, breathing, and immediate scene threats directly if possible.")
        if threat.get("drone_detected"):
            caveats.append("Threat environment is active; balance treatment with cover, concealment, and movement risk.")

        citations = [
            {
                "source": source.label,
                "quote": source.notes,
                "relevance": f"Basis for verified reference card: {card.title}",
                "url": source.url,
            }
            for source in card.sources
        ]

        return {
            "response": response,
            "caveats": caveats,
            "citations": citations,
            "confidence": 0.9,
            "reasoning": "Matched query to a deterministic verified battlefield reference card instead of freeform model generation.",
            "reference_card": {
                "id": card.id,
                "title": card.title,
                "topic": card.topic,
                "summary": card.summary,
                "source_count": len(card.sources),
                "steps": list(card.steps),
                "cautions": list(card.cautions),
            },
        }
