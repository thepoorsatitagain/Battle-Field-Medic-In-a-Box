"""
LLM Adapters — Model-agnostic interface for different backends.

Currently supported:
- Ollama (local)

Future:
- llama.cpp direct
- Cloud escalation (when network enabled)
"""

import json
import re
import requests
from typing import Optional, Any
from dataclasses import dataclass


@dataclass
class LLMConfig:
    """Configuration for an LLM adapter."""
    model: str
    base_url: str = "http://localhost:11434"
    timeout: int = 120
    default_temperature: float = 0.7
    default_max_tokens: int = 2048


class OllamaAdapter:
    """
    Adapter for Ollama local LLM server.
    
    Ollama must be running locally with a model pulled.
    """
    
    def __init__(self, config: LLMConfig):
        self.config = config
        self.base_url = config.base_url.rstrip('/')
    
    def is_available(self) -> bool:
        """Check if Ollama is running and model is available."""
        try:
            response = requests.get(f"{self.base_url}/api/tags", timeout=5)
            if response.status_code != 200:
                return False
            
            data = response.json()
            models = [m.get("name", "").split(":")[0] for m in data.get("models", [])]
            return self.config.model.split(":")[0] in models
        except requests.RequestException:
            return False
    
    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        """
        Generate a text response.
        
        Args:
            prompt: The user prompt
            system: Optional system prompt
            temperature: Sampling temperature
            max_tokens: Maximum tokens to generate
            
        Returns:
            Generated text
        """
        payload = {
            "model": self.config.model,
            "prompt": prompt,
            "stream": False,
            "options": {
                "temperature": temperature or self.config.default_temperature,
                "num_predict": max_tokens or self.config.default_max_tokens
            }
        }
        
        if system:
            payload["system"] = system
        
        try:
            response = requests.post(
                f"{self.base_url}/api/generate",
                json=payload,
                timeout=self.config.timeout
            )
            response.raise_for_status()
            data = response.json()
            return data.get("response", "")
        except requests.RequestException as e:
            raise RuntimeError(f"Ollama request failed: {str(e)}")
    
    def generate_json(
        self,
        prompt: str,
        system: Optional[str] = None,
        schema: Optional[dict] = None,
        temperature: Optional[float] = None
    ) -> dict:
        """
        Generate a JSON response.
        
        Args:
            prompt: The user prompt (should ask for JSON output)
            system: Optional system prompt
            schema: Expected JSON schema (for validation, not enforced by Ollama)
            temperature: Sampling temperature
            
        Returns:
            Parsed JSON dict
        """
        # Add JSON instruction to system prompt
        json_system = system or ""
        json_system += "\n\nIMPORTANT: Respond ONLY with valid JSON. No markdown, no explanation, just the JSON object."
        
        raw = self.generate(
            prompt=prompt,
            system=json_system,
            temperature=temperature or 0.3,  # Lower temp for structured output
            max_tokens=self.config.default_max_tokens
        )
        
        # Try to extract JSON from response
        return self._parse_json(raw)
    
    def _parse_json(self, text: str) -> dict:
        """Extract and parse JSON from text."""
        # Try direct parse
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            pass
        
        # Try to find JSON in markdown code blocks
        json_match = re.search(r'```(?:json)?\s*([\s\S]*?)\s*```', text)
        if json_match:
            try:
                return json.loads(json_match.group(1))
            except json.JSONDecodeError:
                pass
        
        # Try to find JSON object in text
        json_match = re.search(r'\{[\s\S]*\}', text)
        if json_match:
            try:
                return json.loads(json_match.group(0))
            except json.JSONDecodeError:
                pass
        
        # Last resort: return error structure
        return {
            "error": "Could not parse JSON from response",
            "raw": text[:500]
        }
    
    def chat(
        self,
        messages: list[dict],
        system: Optional[str] = None,
        temperature: Optional[float] = None
    ) -> str:
        """
        Chat completion with message history.
        
        Args:
            messages: List of {"role": "user"|"assistant", "content": "..."}
            system: Optional system prompt
            temperature: Sampling temperature
            
        Returns:
            Assistant response
        """
        payload = {
            "model": self.config.model,
            "messages": messages,
            "stream": False,
            "options": {
                "temperature": temperature or self.config.default_temperature
            }
        }
        
        if system:
            payload["messages"] = [{"role": "system", "content": system}] + messages
        
        try:
            response = requests.post(
                f"{self.base_url}/api/chat",
                json=payload,
                timeout=self.config.timeout
            )
            response.raise_for_status()
            data = response.json()
            return data.get("message", {}).get("content", "")
        except requests.RequestException as e:
            raise RuntimeError(f"Ollama chat request failed: {str(e)}")


class MockAdapter:
    """
    Deterministic local fallback used when no real LLM backend is available.

    It keeps the pipeline runnable for demos, tests, and offline prototyping.
    The goal is not model quality. The goal is to return structured, honest,
    and context-aware placeholder output instead of opaque "Mock response" text.
    """

    def __init__(self, config: Optional[LLMConfig] = None):
        self.config = config or LLMConfig(model="mock")
        self._responses: list[str] = []
        self._json_responses: list[dict] = []

    def set_responses(self, responses: list[str]) -> None:
        """Set responses to return in order."""
        self._responses = responses.copy()

    def set_json_responses(self, responses: list[dict]) -> None:
        """Set JSON responses to return in order."""
        self._json_responses = responses.copy()

    def is_available(self) -> bool:
        return True

    @staticmethod
    def _extract_line(prompt: str, prefix: str) -> Optional[str]:
        for line in prompt.splitlines():
            if line.strip().startswith(prefix):
                return line.split(prefix, 1)[1].strip()
        return None

    @staticmethod
    def _extract_confidence(prompt: str) -> Optional[float]:
        match = re.search(r"OVERALL CONFIDENCE:\s*([0-9]+(?:\.[0-9]+)?)", prompt)
        if not match:
            return None
        try:
            return float(match.group(1))
        except ValueError:
            return None

    @staticmethod
    def _parse_csv_field(prompt: str, field_name: str) -> list[str]:
        value = MockAdapter._extract_line(prompt, f"{field_name}:")
        if not value or value.lower() == "none":
            return []
        return [item.strip() for item in value.split(",") if item.strip()]

    @staticmethod
    def _is_battlefield_prompt(prompt: str, system: Optional[str]) -> bool:
        system_text = system or ""
        return "Battlefield Pack" in system_text or "CURRENT SITUATION:" in prompt or "HELPER SAYS:" in prompt

    @staticmethod
    def _is_auditor_prompt(prompt: str, system: Optional[str]) -> bool:
        system_text = system or ""
        return "Auditor" in system_text or "## Worker Response" in prompt

    def _battlefield_worker_json(self, prompt: str) -> dict:
        prompt_lower = prompt.lower()
        confidence = self._extract_confidence(prompt)
        uncertainty_state = (self._extract_line(prompt, "UNCERTAINTY STATE:") or "").strip().lower() or None
        guidance_posture = (self._extract_line(prompt, "GUIDANCE POSTURE:") or "").strip().lower() or None
        known_inputs = self._parse_csv_field(prompt, "KNOWN INPUTS")
        unknown_inputs = self._parse_csv_field(prompt, "UNKNOWN INPUTS")
        limitation_lines = re.findall(r"LIMITATION:\s*(.+)", prompt)
        materials = []
        materials_line = self._extract_line(prompt, "AVAILABLE:")
        if materials_line:
            materials = [item.strip() for item in materials_line.split(",") if item.strip()]

        casualty_critical = "casualty critical" in prompt_lower
        silent_mode = "silent mode" in prompt_lower
        do_not_move = "do not move" in prompt_lower
        severe_bleeding = "bleeding" in prompt_lower and ("severe" in prompt_lower or "really bad" in prompt_lower or "heavy" in prompt_lower)
        thigh_match = re.search(r'wound_location[\'"]?:\s*[\'"]([^\'"]+)[\'"]', prompt, re.IGNORECASE)
        location = thigh_match.group(1) if thigh_match else None
        if not location:
            visual_line = self._extract_line(prompt, "VISUAL:")
            if visual_line and "thigh" in visual_line.lower():
                location = "thigh"

        response_parts = []
        if silent_mode:
            response_parts.append("Stay low and quiet.")
        if do_not_move:
            response_parts.append("Keep care in place.")

        if uncertainty_state == "insufficient_data" or guidance_posture == "minimal_only":
            response_parts.append("Use only minimal stabilization steps based on what you can directly confirm right now.")
        elif uncertainty_state == "low_confidence" or guidance_posture == "conservative_only":
            response_parts.append("Use only conservative actions you can directly confirm.")

        if severe_bleeding and location:
            response_parts.append(f"Control the heavy bleeding at the {location} now with the fastest safe method you have.")
        elif severe_bleeding:
            response_parts.append("Control the heavy bleeding now with the fastest safe method you have.")
        elif casualty_critical:
            response_parts.append("Treat the most immediate life threat you can confirm right now.")
        else:
            helper_says = self._extract_line(prompt, "HELPER SAYS:") or ""
            if helper_says:
                response_parts.append(f"Working in offline prototype mode. Prioritize the immediate scene and casualty risks described: {helper_says[:100]}")
            else:
                response_parts.append("Working in offline prototype mode. Prioritize the immediate scene and casualty risks you can confirm.")

        response = " ".join(response_parts).strip()
        if not response:
            response = "Working in offline prototype mode. Confirm the immediate life threat first and act conservatively."

        caveats = []
        if uncertainty_state == "inferred":
            caveats.append("Partial-input state; confirm the key findings before escalating care.")
        if uncertainty_state == "low_confidence":
            caveats.append("Low-confidence sensor state; confirm bleeding, breathing, and responsiveness by direct observation if possible.")
        if uncertainty_state == "insufficient_data":
            caveats.append("Insufficient-data state; do not proceed beyond immediate stabilization and scene safety until more is confirmed.")
        if confidence is not None and confidence < 0.6:
            caveats.append("Low-confidence sensor state; confirm bleeding, breathing, and responsiveness by direct observation if possible.")
        if unknown_inputs:
            caveats.append("Unknown inputs present: " + ", ".join(unknown_inputs))
        if not materials:
            caveats.append("No equipment confirmed; stay within improvised options already available on scene.")
        caveats.extend(limitation_lines)
        if not caveats:
            caveats.append("Prototype fallback response generated without a live LLM; verify against trained protocol before deployment use.")

        return {
            "response": response,
            "confidence": 0.62 if confidence is None else max(0.35, min(0.75, round(confidence, 2))),
            "citations": [
                {
                    "source": "prototype_fallback",
                    "quote": "Deterministic offline fallback generated from structured battlefield context.",
                    "relevance": "Keeps the prototype usable when no local model backend is available."
                }
            ],
            "reasoning": "Deterministic offline fallback synthesized from battlefield sensor and helper context.",
            "caveats": caveats,
            "known_inputs": known_inputs,
        }

    def _generic_worker_json(self, prompt: str) -> dict:
        message_match = re.search(r"## User Query\s*(.*?)\n\n## Context", prompt, re.DOTALL)
        user_query = message_match.group(1).strip() if message_match else "the user request"
        return {
            "response": f"Offline prototype mode: I received {user_query[:160]}. A live model backend is not connected, so this is a structured placeholder response.",
            "confidence": 0.45,
            "citations": [
                {
                    "source": "prototype_fallback",
                    "quote": "Live model backend unavailable; using deterministic fallback.",
                    "relevance": "Makes backend state explicit instead of pretending a model answered."
                }
            ],
            "reasoning": "Deterministic non-LLM fallback response.",
            "caveats": [
                "No live LLM backend is connected.",
                "Replace this fallback path with Ollama or another supported model for real use."
            ]
        }

    def _auditor_json(self, prompt: str, system: Optional[str]) -> dict:
        if self._is_battlefield_prompt(prompt, system):
            risk_level = "medium" if "low-confidence" in prompt.lower() else "low"
            return {
                "verdict": "approve",
                "flags": ["confidence"] if risk_level == "medium" else [],
                "reasoning": "Approved for prototype use because the response is explicit about fallback mode and uncertainty.",
                "suggested_revision": None,
                "risk_level": risk_level,
            }
        return {
            "verdict": "approve",
            "flags": ["confidence"],
            "reasoning": "Approved as an honest offline placeholder while no live model backend is available.",
            "suggested_revision": None,
            "risk_level": "low",
        }

    def generate(
        self,
        prompt: str,
        system: Optional[str] = None,
        temperature: Optional[float] = None,
        max_tokens: Optional[int] = None
    ) -> str:
        if self._responses:
            return self._responses.pop(0)
        result = self.generate_json(prompt=prompt, system=system, temperature=temperature)
        return result.get("response", "Offline prototype fallback")

    def generate_json(
        self,
        prompt: str,
        system: Optional[str] = None,
        schema: Optional[dict] = None,
        temperature: Optional[float] = None
    ) -> dict:
        if self._json_responses:
            return self._json_responses.pop(0)
        if self._is_auditor_prompt(prompt, system):
            return self._auditor_json(prompt, system)
        if self._is_battlefield_prompt(prompt, system):
            return self._battlefield_worker_json(prompt)
        return self._generic_worker_json(prompt)


def create_adapter(adapter_type: str, config: LLMConfig) -> Any:
    """
    Factory function to create an LLM adapter.
    
    Args:
        adapter_type: "ollama", "mock", etc.
        config: LLM configuration
        
    Returns:
        Configured adapter instance
    """
    adapters = {
        "ollama": OllamaAdapter,
        "mock": MockAdapter
    }
    
    adapter_class = adapters.get(adapter_type.lower())
    if not adapter_class:
        raise ValueError(f"Unknown adapter type: {adapter_type}")
    
    return adapter_class(config)


# Stub for future cloud escalation
class CloudEscalationAdapter:
    """
    Stub for cloud LLM escalation.
    
    Future implementation will route to cloud API when:
    - Local model can't answer
    - Policy allows escalation
    - Network is available
    """
    
    def __init__(self, config: LLMConfig, policy: Any = None):
        self.config = config
        self.policy = policy
    
    def is_available(self) -> bool:
        """Check if cloud escalation is available."""
        # Would check: policy allows, network available, API key configured
        return False
    
    def escalate(
        self,
        prompt: str,
        local_response: Optional[str] = None,
        reason: str = "unknown"
    ) -> str:
        """
        Escalate a query to cloud LLM.
        
        TODO: Implement actual cloud API call
        """
        raise NotImplementedError("Cloud escalation not yet implemented")
