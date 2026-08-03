"""
ConflictResolutionAgent: Agentic conflict resolution with API + fallback hybrid design.

Resolves scheduling conflicts intelligently via two paths:
1. Primary: Claude API (claude-haiku-4-5) with structured JSON output
2. Fallback: Deterministic rule-based reasoning (when API unavailable)

Both paths produce identical output shape (ConflictSuggestion) with source
field indicating which path produced the result (api vs fallback).
"""

import json
import os
from dataclasses import dataclass, asdict
from datetime import datetime, timedelta
from typing import List, Optional, Tuple, Any
from pawpal_system import Task, Owner, Scheduler, PriorityLevel, Frequency


class AgentUnavailableError(Exception):
    """Raised when the agent cannot fulfill a request (API failure, malformed response, etc.)."""
    pass


@dataclass
class ConflictSuggestion:
    """Structured suggestion for resolving a single task conflict."""
    conflict_id: str
    task_a_id: str
    task_b_id: str
    scope: str
    recommended_action: str
    new_time_suggestion: Optional[str]
    rationale: str
    confidence: float
    source: str

    def to_dict(self) -> dict:
        """Convert to dict for JSON serialization."""
        return asdict(self)


class ConflictResolutionAgent:
    """
    Hybrid conflict resolver: tries API first, falls back to deterministic rules.

    Design:
    - Upfront ANTHROPIC_API_KEY check: skip API path entirely if missing
    - Graceful failure: API exceptions trigger fallback, never crash
    - Composable: uses Scheduler.find_conflicts_for_owner() + find_owner_level_conflicts_for_owner()
    - Logged: every conflict attempt written to JSONL for audit trail
    """

    def __init__(self, scheduler: Scheduler, client: Optional[Any] = None,
                 model: str = "claude-haiku-4-5", log_path: str = "agent_log.jsonl"):
        """
        Initialize the agent.

        Args:
            scheduler: Scheduler instance for conflict detection queries
            client: Optional Anthropic client (injected for testing); if None,
                    checks ANTHROPIC_API_KEY upfront and constructs real client if key present
            model: LLM model to use (default: claude-haiku-4-5)
            log_path: Path to write JSONL log file
        """
        self.scheduler = scheduler
        self.model = model
        self.log_path = log_path

        if client is not None:
            self.client = client
        else:
            if os.environ.get("ANTHROPIC_API_KEY"):
                try:
                    import anthropic
                    self.client = anthropic.Anthropic()
                except ImportError:
                    self.client = None
            else:
                self.client = None

    def resolve_conflicts_for_owner(self, owner: Owner) -> List[ConflictSuggestion]:
        """
        Resolve same-pet conflicts for an owner.

        Args:
            owner: Owner to resolve conflicts for

        Returns:
            List of ConflictSuggestion, one per conflict pair
        """
        conflicts = self.scheduler.find_conflicts_for_owner(owner)
        suggestions = []

        for task_a, task_b in conflicts:
            suggestion = self._resolve_one(task_a, task_b, "pet")
            suggestions.append(suggestion)
            self._log_interaction(suggestion, task_a, task_b)

        return suggestions

    def resolve_owner_level_conflicts(self, owner: Owner) -> List[ConflictSuggestion]:
        """
        Resolve cross-pet (owner-availability) conflicts for an owner.

        Args:
            owner: Owner to resolve conflicts for

        Returns:
            List of ConflictSuggestion, one per conflict pair
        """
        conflicts = self.scheduler.find_owner_level_conflicts_for_owner(owner)
        suggestions = []

        for task_a, task_b in conflicts:
            suggestion = self._resolve_one(task_a, task_b, "owner")
            suggestions.append(suggestion)
            self._log_interaction(suggestion, task_a, task_b)

        return suggestions

    def _resolve_one(self, task_a: Task, task_b: Task, scope: str) -> ConflictSuggestion:
        """
        Resolve a single conflict pair via API (if available) or fallback.

        Args:
            task_a: First conflicting task
            task_b: Second conflicting task
            scope: "pet" or "owner"

        Returns:
            ConflictSuggestion with source field indicating api or fallback
        """
        if self.client is not None:
            try:
                return self._call_model(task_a, task_b, scope)
            except AgentUnavailableError:
                pass

        return self._decide_with_rules(task_a, task_b, scope)

    def _call_model(self, task_a: Task, task_b: Task, scope: str) -> ConflictSuggestion:
        """
        Call the Anthropic API for conflict resolution.

        Args:
            task_a: First conflicting task
            task_b: Second conflicting task
            scope: "pet" or "owner"

        Returns:
            ConflictSuggestion parsed from API response

        Raises:
            AgentUnavailableError: On API error, malformed response, or missing client
        """
        if self.client is None:
            raise AgentUnavailableError("No API client available")

        system_prompt, user_prompt = self._build_prompt(task_a, task_b, scope)

        try:
            response = self.client.messages.create(
                model=self.model,
                max_tokens=512,
                output_config={
                    "format": {
                        "type": "json_schema",
                        "schema": {
                            "type": "object",
                            "properties": {
                                "recommended_action": {
                                    "type": "string",
                                    "enum": ["reschedule_task_a", "reschedule_task_b", "keep_both"]
                                },
                                "new_time_suggestion": {"type": ["string", "null"]},
                                "rationale": {"type": "string"},
                                "confidence": {"type": "number"},
                            },
                            "required": ["recommended_action", "new_time_suggestion", "rationale", "confidence"],
                            "additionalProperties": False,
                        },
                    },
                },
                system=system_prompt,
                messages=[{"role": "user", "content": user_prompt}],
            )

            text = next((b.text for b in response.content if b.type == "text"), None)
            if not text:
                raise AgentUnavailableError("No text in API response")

            data = json.loads(text)

            conflict_id = self._conflict_id(task_a, task_b)
            return ConflictSuggestion(
                conflict_id=conflict_id,
                task_a_id=str(task_a.task_id),
                task_b_id=str(task_b.task_id),
                scope=scope,
                recommended_action=data["recommended_action"],
                new_time_suggestion=data.get("new_time_suggestion"),
                rationale=data["rationale"],
                confidence=data["confidence"],
                source="api"
            )

        except (json.JSONDecodeError, KeyError, Exception) as e:
            raise AgentUnavailableError(f"API call failed: {str(e)}")

    def _decide_with_rules(self, task_a: Task, task_b: Task, scope: str) -> ConflictSuggestion:
        """
        Deterministic fallback heuristic for conflict resolution.

        Rule chain:
        1. Compare weighted importance scores (priority + frequency + duration)
           → Move the task with lower weight. Confidence 0.85.
        2. If weights are equal, use priority-based tiebreaker. Confidence 0.7.
        3. If priorities equal, compare duration. Confidence 0.7.
        4. If all equal → flag "keep_both" for manual review. Confidence 0.4.

        Weight formula: (priority × 0.4) + (frequency × 0.3) + (duration × 0.2)
        - HIGH daily 30-min task ≈ 2.4 (keep)
        - LOW once 5-min task ≈ 0.7 (reschedule)

        Args:
            task_a: First conflicting task
            task_b: Second conflicting task
            scope: "pet" or "owner"

        Returns:
            ConflictSuggestion with source="fallback"
        """
        conflict_id = self._conflict_id(task_a, task_b)

        weight_a = task_a.calculate_weight()
        weight_b = task_b.calculate_weight()

        # Rule 1: Compare weighted importance
        if abs(weight_a - weight_b) > 0.2:  # Meaningful difference
            if weight_a < weight_b:
                return ConflictSuggestion(
                    conflict_id=conflict_id,
                    task_a_id=str(task_a.task_id),
                    task_b_id=str(task_b.task_id),
                    scope=scope,
                    recommended_action="reschedule_task_a",
                    new_time_suggestion=task_b.get_end_time().isoformat(),
                    rationale=f"Task A (weight {weight_a:.1f}) is less critical than Task B (weight {weight_b:.1f}). Rescheduling based on importance.",
                    confidence=0.85,
                    source="fallback"
                )
            else:
                return ConflictSuggestion(
                    conflict_id=conflict_id,
                    task_a_id=str(task_a.task_id),
                    task_b_id=str(task_b.task_id),
                    scope=scope,
                    recommended_action="reschedule_task_b",
                    new_time_suggestion=task_a.get_end_time().isoformat(),
                    rationale=f"Task B (weight {weight_b:.1f}) is less critical than Task A (weight {weight_a:.1f}). Rescheduling based on importance.",
                    confidence=0.85,
                    source="fallback"
                )

        priority_a = task_a.priority
        priority_b = task_b.priority
        duration_a = task_a.duration
        duration_b = task_b.duration
        freq_a = task_a.frequency
        freq_b = task_b.frequency

        freq_strictness = {Frequency.ONCE: 0, Frequency.DAILY: 1, Frequency.WEEKLY: 2, Frequency.MONTHLY: 3}

        # Rule 2: Priority tiebreaker (for equal weights)
        if priority_a == PriorityLevel.HIGH and priority_b != PriorityLevel.HIGH:
            return ConflictSuggestion(
                conflict_id=conflict_id,
                task_a_id=str(task_a.task_id),
                task_b_id=str(task_b.task_id),
                scope=scope,
                recommended_action="reschedule_task_b",
                new_time_suggestion=task_a.get_end_time().isoformat(),
                rationale="Task B has lower priority than Task A (HIGH priority tasks rarely move)",
                confidence=0.9,
                source="fallback"
            )

        if priority_b == PriorityLevel.HIGH and priority_a != PriorityLevel.HIGH:
            return ConflictSuggestion(
                conflict_id=conflict_id,
                task_a_id=str(task_a.task_id),
                task_b_id=str(task_b.task_id),
                scope=scope,
                recommended_action="reschedule_task_a",
                new_time_suggestion=task_b.get_end_time().isoformat(),
                rationale="Task A has lower priority than Task B (HIGH priority tasks rarely move)",
                confidence=0.9,
                source="fallback"
            )

        if priority_a == priority_b:
            if duration_a < duration_b:
                return ConflictSuggestion(
                    conflict_id=conflict_id,
                    task_a_id=str(task_a.task_id),
                    task_b_id=str(task_b.task_id),
                    scope=scope,
                    recommended_action="reschedule_task_a",
                    new_time_suggestion=task_b.get_end_time().isoformat(),
                    rationale="Task A is shorter; easier to reslot",
                    confidence=0.7,
                    source="fallback"
                )

            if duration_b < duration_a:
                return ConflictSuggestion(
                    conflict_id=conflict_id,
                    task_a_id=str(task_a.task_id),
                    task_b_id=str(task_b.task_id),
                    scope=scope,
                    recommended_action="reschedule_task_b",
                    new_time_suggestion=task_a.get_end_time().isoformat(),
                    rationale="Task B is shorter; easier to reslot",
                    confidence=0.7,
                    source="fallback"
                )

            if duration_a == duration_b:
                if freq_strictness[freq_a] < freq_strictness[freq_b]:
                    return ConflictSuggestion(
                        conflict_id=conflict_id,
                        task_a_id=str(task_a.task_id),
                        task_b_id=str(task_b.task_id),
                        scope=scope,
                        recommended_action="reschedule_task_a",
                        new_time_suggestion=task_b.get_end_time().isoformat(),
                        rationale="Task A is less frequent; easier to reschedule",
                        confidence=0.6,
                        source="fallback"
                    )

                if freq_strictness[freq_b] < freq_strictness[freq_a]:
                    return ConflictSuggestion(
                        conflict_id=conflict_id,
                        task_a_id=str(task_a.task_id),
                        task_b_id=str(task_b.task_id),
                        scope=scope,
                        recommended_action="reschedule_task_b",
                        new_time_suggestion=task_a.get_end_time().isoformat(),
                        rationale="Task B is less frequent; easier to reschedule",
                        confidence=0.6,
                        source="fallback"
                    )

        return ConflictSuggestion(
            conflict_id=conflict_id,
            task_a_id=str(task_a.task_id),
            task_b_id=str(task_b.task_id),
            scope=scope,
            recommended_action="keep_both",
            new_time_suggestion=None,
            rationale="Tasks are tied on all criteria; manual review needed",
            confidence=0.4,
            source="fallback"
        )

    def _build_prompt(self, task_a: Task, task_b: Task, scope: str) -> Tuple[str, str]:
        """
        Build system and user prompts for the API call.

        Args:
            task_a: First conflicting task
            task_b: Second conflicting task
            scope: "pet" or "owner"

        Returns:
            Tuple of (system_prompt, user_prompt)
        """
        system_prompt = (
            "You are a pet-care scheduling assistant. You will be given two conflicting "
            "tasks and must propose a resolution. Decide which task to move (if any), "
            "suggest a new time for the moved task, and provide a brief rationale. "
            "Consider task priority (HIGH tasks should rarely move), duration, and frequency. "
            "Respond with ONLY valid JSON matching the provided schema."
        )

        task_a_data = {
            "id": str(task_a.task_id),
            "description": task_a.description,
            "time": task_a.time.isoformat(),
            "duration": task_a.duration,
            "priority": task_a.priority.value,
            "frequency": task_a.frequency.value,
            "pet": task_a.pet.get_name(),
        }

        task_b_data = {
            "id": str(task_b.task_id),
            "description": task_b.description,
            "time": task_b.time.isoformat(),
            "duration": task_b.duration,
            "priority": task_b.priority.value,
            "frequency": task_b.frequency.value,
            "pet": task_b.pet.get_name(),
        }

        user_prompt = json.dumps({
            "scope": scope,
            "task_a": task_a_data,
            "task_b": task_b_data,
            "conflict_type": "same_pet_overlap" if scope == "pet" else "owner_double_booking"
        })

        return system_prompt, user_prompt

    def _log_interaction(self, suggestion: ConflictSuggestion, task_a: Task, task_b: Task) -> None:
        """
        Log a conflict resolution attempt to JSONL.

        Args:
            suggestion: The ConflictSuggestion produced
            task_a: First conflicting task
            task_b: Second conflicting task
        """
        entry = {
            "timestamp": datetime.now().isoformat(),
            "conflict_id": suggestion.conflict_id,
            "scope": suggestion.scope,
            "task_a": {
                "id": str(task_a.task_id),
                "description": task_a.description,
                "time": task_a.time.isoformat(),
                "pet": task_a.pet.get_name(),
            },
            "task_b": {
                "id": str(task_b.task_id),
                "description": task_b.description,
                "time": task_b.time.isoformat(),
                "pet": task_b.pet.get_name(),
            },
            "source": suggestion.source,
            "recommended_action": suggestion.recommended_action,
            "new_time_suggestion": suggestion.new_time_suggestion,
            "rationale": suggestion.rationale,
            "confidence": suggestion.confidence,
        }

        try:
            with open(self.log_path, "a") as f:
                f.write(json.dumps(entry) + "\n")
        except Exception:
            pass

    @staticmethod
    def _conflict_id(task_a: Task, task_b: Task) -> str:
        """Generate a stable conflict ID from two task IDs (sorted)."""
        ids = sorted([str(task_a.task_id), str(task_b.task_id)])
        return f"{ids[0][:8]}_{ids[1][:8]}"
