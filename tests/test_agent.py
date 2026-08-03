import pytest
import json
from datetime import datetime, timedelta
from unittest.mock import MagicMock, patch
from pathlib import Path
from pawpal_system import (
    Owner, Pet, Schedule, Task, PriorityLevel, Frequency, Scheduler,
    find_owner_level_conflicts
)
from agent import ConflictResolutionAgent, ConflictSuggestion


class TestOwnerLevelConflictDetection:
    """Test detection of cross-pet, same-owner time overlaps (owner-availability conflicts)"""

    def test_find_owner_level_conflicts_detects_cross_pet_overlap(self):
        """Verify that overlapping tasks for different pets are detected"""
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        whiskers = Pet(name="Whiskers", breed="Dog", age=3, owner=owner)
        owner.add_pet(fluffy)
        owner.add_pet(whiskers)

        schedule_fluffy = Schedule(pet=fluffy)
        schedule_whiskers = Schedule(pet=whiskers)
        owner.add_schedule(schedule_fluffy)
        owner.add_schedule(schedule_whiskers)

        base_time = datetime(2026, 8, 2, 10, 0, 0)

        # Task for Fluffy: 10:00-11:00
        task_fluffy = Task(
            description="Feed Fluffy",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=60,
            pet=fluffy
        )

        # Task for Whiskers: 10:30-11:30 (overlaps with Fluffy's task)
        task_whiskers = Task(
            description="Walk Whiskers",
            time=base_time + timedelta(minutes=30),
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=60,
            pet=whiskers
        )

        schedule_fluffy.add_task(task_fluffy)
        schedule_whiskers.add_task(task_whiskers)

        conflicts = find_owner_level_conflicts(owner.get_tasks())

        assert len(conflicts) == 1, "Should detect one cross-pet conflict"
        assert (task_fluffy, task_whiskers) == conflicts[0] or (task_whiskers, task_fluffy) == conflicts[0], \
            "Conflict should involve Fluffy and Whiskers tasks"

    def test_find_owner_level_conflicts_no_conflict_when_sequential(self):
        """Verify that sequential tasks for different pets do not conflict"""
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        whiskers = Pet(name="Whiskers", breed="Dog", age=3, owner=owner)
        owner.add_pet(fluffy)
        owner.add_pet(whiskers)

        schedule_fluffy = Schedule(pet=fluffy)
        schedule_whiskers = Schedule(pet=whiskers)
        owner.add_schedule(schedule_fluffy)
        owner.add_schedule(schedule_whiskers)

        base_time = datetime(2026, 8, 2, 10, 0, 0)

        # Task for Fluffy: 10:00-11:00
        task_fluffy = Task(
            description="Feed Fluffy",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=60,
            pet=fluffy
        )

        # Task for Whiskers: 11:00-12:00 (starts after Fluffy ends, no overlap)
        task_whiskers = Task(
            description="Walk Whiskers",
            time=base_time + timedelta(hours=1),
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=60,
            pet=whiskers
        )

        schedule_fluffy.add_task(task_fluffy)
        schedule_whiskers.add_task(task_whiskers)

        conflicts = find_owner_level_conflicts(owner.get_tasks())

        assert len(conflicts) == 0, "Should not detect conflicts for sequential tasks"

    def test_scheduler_find_owner_level_conflicts_for_owner(self):
        """Verify that Scheduler method correctly finds cross-pet conflicts"""
        scheduler = Scheduler()
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        whiskers = Pet(name="Whiskers", breed="Dog", age=3, owner=owner)
        owner.add_pet(fluffy)
        owner.add_pet(whiskers)

        schedule_fluffy = Schedule(pet=fluffy)
        schedule_whiskers = Schedule(pet=whiskers)
        owner.add_schedule(schedule_fluffy)
        owner.add_schedule(schedule_whiskers)

        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 14, 0, 0)

        # Overlapping tasks
        task_fluffy = Task(
            description="Feed Fluffy",
            time=base_time,
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.ONCE,
            duration=45,
            pet=fluffy
        )

        task_whiskers = Task(
            description="Play with Whiskers",
            time=base_time + timedelta(minutes=15),
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.ONCE,
            duration=45,
            pet=whiskers
        )

        schedule_fluffy.add_task(task_fluffy)
        schedule_whiskers.add_task(task_whiskers)

        conflicts = scheduler.find_owner_level_conflicts_for_owner(owner)

        assert len(conflicts) == 1, "Scheduler should find one cross-pet conflict"
        conflict_pair = conflicts[0]
        assert (task_fluffy in conflict_pair and task_whiskers in conflict_pair), \
            "Conflict should involve both tasks"

    def test_owner_level_conflicts_with_same_pet_not_included(self):
        """Verify that same-pet conflicts are NOT included in owner-level conflicts"""
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        owner.add_pet(fluffy)

        schedule_fluffy = Schedule(pet=fluffy)
        owner.add_schedule(schedule_fluffy)

        base_time = datetime(2026, 8, 2, 10, 0, 0)

        # Two overlapping tasks for the SAME pet
        task1 = Task(
            description="Feed Fluffy morning",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )

        task2 = Task(
            description="Feed Fluffy evening",
            time=base_time + timedelta(minutes=15),
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )

        schedule_fluffy.add_task(task1)
        schedule_fluffy.add_task(task2)

        # Owner-level conflicts should be empty (these are same-pet conflicts)
        conflicts = find_owner_level_conflicts(owner.get_tasks())

        assert len(conflicts) == 0, \
            "Owner-level conflicts should not include same-pet conflicts"

    def test_three_pets_multiple_overlaps(self):
        """Verify correct detection with three pets and multiple overlaps"""
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        whiskers = Pet(name="Whiskers", breed="Dog", age=3, owner=owner)
        max = Pet(name="Max", breed="Rabbit", age=1, owner=owner)
        owner.add_pet(fluffy)
        owner.add_pet(whiskers)
        owner.add_pet(max)

        schedule_fluffy = Schedule(pet=fluffy)
        schedule_whiskers = Schedule(pet=whiskers)
        schedule_max = Schedule(pet=max)
        owner.add_schedule(schedule_fluffy)
        owner.add_schedule(schedule_whiskers)
        owner.add_schedule(schedule_max)

        base_time = datetime(2026, 8, 2, 10, 0, 0)

        # All three tasks overlap: 10:00-11:00, 10:15-11:15, 10:30-11:30
        task_fluffy = Task(
            description="Fluffy task",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=60,
            pet=fluffy
        )

        task_whiskers = Task(
            description="Whiskers task",
            time=base_time + timedelta(minutes=15),
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=60,
            pet=whiskers
        )

        task_max = Task(
            description="Max task",
            time=base_time + timedelta(minutes=30),
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=60,
            pet=max
        )

        schedule_fluffy.add_task(task_fluffy)
        schedule_whiskers.add_task(task_whiskers)
        schedule_max.add_task(task_max)

        conflicts = find_owner_level_conflicts(owner.get_tasks())

        # Should have 3 conflicts: (fluffy, whiskers), (fluffy, max), (whiskers, max)
        assert len(conflicts) == 3, f"Should detect 3 conflicts, found {len(conflicts)}"


class TestConflictResolutionAgent:
    """Test the ConflictResolutionAgent with mocked client"""

    def make_mock_client(self, json_text: str):
        """Create a mock Anthropic client that returns a fixed JSON response."""
        mock_client = MagicMock()
        mock_response = MagicMock()
        mock_response.content = [MagicMock(type="text", text=json_text)]
        mock_client.messages.create.return_value = mock_response
        return mock_client

    def test_agent_resolves_conflict_via_mocked_api(self):
        """Verify that agent parses API response and marks source as 'api'"""
        scheduler = Scheduler()
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        owner.add_pet(fluffy)
        schedule = Schedule(pet=fluffy)
        owner.add_schedule(schedule)
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 10, 0, 0)
        task1 = Task(
            description="Task 1",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )
        task2 = Task(
            description="Task 2",
            time=base_time + timedelta(minutes=15),
            priority=PriorityLevel.LOW,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )
        schedule.add_task(task1)
        schedule.add_task(task2)

        api_response = json.dumps({
            "recommended_action": "reschedule_task_b",
            "new_time_suggestion": "2026-08-02T10:30:00",
            "rationale": "Task A is higher priority",
            "confidence": 0.95
        })

        mock_client = self.make_mock_client(api_response)
        agent = ConflictResolutionAgent(scheduler, client=mock_client)

        suggestions = agent.resolve_conflicts_for_owner(owner)

        assert len(suggestions) == 1, "Should have one suggestion"
        assert suggestions[0].source == "api", "Source should be 'api'"
        assert suggestions[0].recommended_action == "reschedule_task_b"
        assert suggestions[0].confidence == 0.95

    def test_agent_falls_back_when_no_client(self, tmp_path):
        """Verify that agent falls back to rules when client is None"""
        scheduler = Scheduler()
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        owner.add_pet(fluffy)
        schedule = Schedule(pet=fluffy)
        owner.add_schedule(schedule)
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 10, 0, 0)
        task1 = Task(
            description="Task 1",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )
        task2 = Task(
            description="Task 2",
            time=base_time + timedelta(minutes=15),
            priority=PriorityLevel.LOW,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )
        schedule.add_task(task1)
        schedule.add_task(task2)

        log_file = tmp_path / "test.jsonl"
        agent = ConflictResolutionAgent(scheduler, client=None, log_path=str(log_file))

        suggestions = agent.resolve_conflicts_for_owner(owner)

        assert len(suggestions) == 1, "Should have one suggestion"
        assert suggestions[0].source == "fallback", "Source should be 'fallback'"
        assert suggestions[0].recommended_action == "reschedule_task_b"
        assert suggestions[0].confidence == 0.85, "Weight-based decision should have 0.85 confidence"

    def test_agent_falls_back_on_api_exception(self, tmp_path):
        """Verify that agent catches API exceptions and falls back gracefully"""
        scheduler = Scheduler()
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        owner.add_pet(fluffy)
        schedule = Schedule(pet=fluffy)
        owner.add_schedule(schedule)
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 10, 0, 0)
        task1 = Task(
            description="Task 1",
            time=base_time,
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )
        task2 = Task(
            description="Task 2",
            time=base_time + timedelta(minutes=20),
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.ONCE,
            duration=25,
            pet=fluffy
        )
        schedule.add_task(task1)
        schedule.add_task(task2)

        mock_client = MagicMock()
        mock_client.messages.create.side_effect = Exception("API connection failed")

        log_file = tmp_path / "test.jsonl"
        agent = ConflictResolutionAgent(scheduler, client=mock_client, log_path=str(log_file))

        suggestions = agent.resolve_conflicts_for_owner(owner)

        assert len(suggestions) == 1, "Should have one suggestion despite API failure"
        assert suggestions[0].source == "fallback", "Should fall back to rules"
        assert suggestions[0].recommended_action == "reschedule_task_b"

    def test_agent_logs_one_jsonl_line_per_conflict(self, tmp_path):
        """Verify that agent writes exactly one JSONL line per conflict"""
        scheduler = Scheduler()
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        owner.add_pet(fluffy)
        schedule = Schedule(pet=fluffy)
        owner.add_schedule(schedule)
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 10, 0, 0)
        task1 = Task(
            description="Task 1",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )
        task2 = Task(
            description="Task 2",
            time=base_time + timedelta(minutes=15),
            priority=PriorityLevel.LOW,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )
        schedule.add_task(task1)
        schedule.add_task(task2)

        log_file = tmp_path / "test.jsonl"
        agent = ConflictResolutionAgent(scheduler, client=None, log_path=str(log_file))

        suggestions = agent.resolve_conflicts_for_owner(owner)

        assert log_file.exists(), "Log file should be created"
        log_lines = log_file.read_text().strip().split("\n")
        assert len(log_lines) == 1, f"Should have exactly 1 log line, found {len(log_lines)}"

        log_entry = json.loads(log_lines[0])
        assert log_entry["source"] == "fallback"
        assert log_entry["recommended_action"] == "reschedule_task_b"
        assert log_entry["conflict_id"] == suggestions[0].conflict_id

    def test_agent_owner_level_conflict_resolution(self, tmp_path):
        """Verify agent resolves cross-pet (owner-level) conflicts"""
        scheduler = Scheduler()
        owner = Owner(name="Test Owner")
        fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
        whiskers = Pet(name="Whiskers", breed="Dog", age=3, owner=owner)
        owner.add_pet(fluffy)
        owner.add_pet(whiskers)

        schedule_fluffy = Schedule(pet=fluffy)
        schedule_whiskers = Schedule(pet=whiskers)
        owner.add_schedule(schedule_fluffy)
        owner.add_schedule(schedule_whiskers)
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 10, 0, 0)
        task_fluffy = Task(
            description="Feed Fluffy",
            time=base_time,
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.ONCE,
            duration=30,
            pet=fluffy
        )
        task_whiskers = Task(
            description="Walk Whiskers",
            time=base_time + timedelta(minutes=15),
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.ONCE,
            duration=30,
            pet=whiskers
        )
        schedule_fluffy.add_task(task_fluffy)
        schedule_whiskers.add_task(task_whiskers)

        log_file = tmp_path / "test.jsonl"
        agent = ConflictResolutionAgent(scheduler, client=None, log_path=str(log_file))

        suggestions = agent.resolve_owner_level_conflicts(owner)

        assert len(suggestions) == 1, "Should have one owner-level conflict"
        assert suggestions[0].scope == "owner", "Scope should be 'owner'"
        assert suggestions[0].source == "fallback"
