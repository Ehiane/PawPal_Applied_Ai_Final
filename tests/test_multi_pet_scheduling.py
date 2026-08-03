"""
Comprehensive tests for multi-pet scheduling and weighted prioritization.

Tests complex scenarios with 3+ pets and cascading conflicts.
"""

import pytest
from datetime import datetime, timedelta
from pawpal_system import Owner, Pet, Schedule, Task, PriorityLevel, Frequency, Scheduler
from agent import ConflictResolutionAgent


@pytest.fixture
def multi_pet_owner():
    """Create an owner with 3 pets for testing."""
    owner = Owner(name="Multi-Pet Owner")

    fluffy = Pet(name="Fluffy", breed="Golden Retriever", age=3, owner=owner)
    whiskers = Pet(name="Whiskers", breed="Tabby Cat", age=2, owner=owner)
    rex = Pet(name="Rex", breed="German Shepherd", age=5, owner=owner)

    owner.add_pet(fluffy)
    owner.add_pet(whiskers)
    owner.add_pet(rex)

    fluffy_schedule = Schedule(pet=fluffy)
    whiskers_schedule = Schedule(pet=whiskers)
    rex_schedule = Schedule(pet=rex)

    owner.add_schedule(fluffy_schedule)
    owner.add_schedule(whiskers_schedule)
    owner.add_schedule(rex_schedule)

    return owner, fluffy, whiskers, rex


class TestMultiplePetsSimultaneous:
    """Test scenarios with multiple pets at the same time."""

    def test_three_pets_same_time_all_owner_level_conflicts(self, multi_pet_owner):
        """All three pets need attention at 8am → 3 owner-level conflicts."""
        owner, fluffy, whiskers, rex = multi_pet_owner
        scheduler = Scheduler()
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 8, 0, 0)

        # All at 8am
        task_fluffy = Task(
            description="Walk Fluffy",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.DAILY,
            duration=30,
            pet=fluffy,
        )
        task_whiskers = Task(
            description="Feed Whiskers",
            time=base_time + timedelta(minutes=5),
            priority=PriorityLevel.HIGH,
            frequency=Frequency.DAILY,
            duration=10,
            pet=whiskers,
        )
        task_rex = Task(
            description="Play with Rex",
            time=base_time + timedelta(minutes=10),
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.DAILY,
            duration=20,
            pet=rex,
        )

        owner.schedules[0].add_task(task_fluffy)
        owner.schedules[1].add_task(task_whiskers)
        owner.schedules[2].add_task(task_rex)

        # Find owner-level conflicts
        conflicts = scheduler.find_owner_level_conflicts_for_owner(owner)

        # Should detect overlaps: Fluffy-Whiskers, Fluffy-Rex, Whiskers-Rex
        assert len(conflicts) >= 2, "Should detect multiple owner-level conflicts"

    def test_weighted_priority_three_pets(self, multi_pet_owner):
        """Test weighted decision with 3 pets of different importance."""
        owner, fluffy, whiskers, rex = multi_pet_owner
        scheduler = Scheduler()
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 9, 0, 0)

        # HIGH priority, DAILY, 30 min - high weight
        critical_task = Task(
            description="Critical medication",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.DAILY,
            duration=30,
            pet=fluffy,
        )

        # MEDIUM priority, DAILY, 15 min - medium weight
        regular_task = Task(
            description="Regular feeding",
            time=base_time,
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.DAILY,
            duration=15,
            pet=whiskers,
        )

        # LOW priority, ONCE, 5 min - low weight (should be moved)
        optional_task = Task(
            description="Playtime",
            time=base_time,
            priority=PriorityLevel.LOW,
            frequency=Frequency.ONCE,
            duration=5,
            pet=rex,
        )

        owner.schedules[0].add_task(critical_task)
        owner.schedules[1].add_task(regular_task)
        owner.schedules[2].add_task(optional_task)

        # Get weights
        weight_critical = critical_task.calculate_weight()
        weight_regular = regular_task.calculate_weight()
        weight_optional = optional_task.calculate_weight()

        # Verify weight ordering
        assert weight_critical > weight_regular, "Critical should have higher weight than regular"
        assert weight_regular > weight_optional, "Regular should have higher weight than optional"
        assert weight_critical > 2.0, "Critical task should have high weight (>2.0)"
        assert weight_optional < 1.0, "Optional task should have low weight (<1.0)"

    def test_cascading_conflicts_three_pets(self, multi_pet_owner):
        """Fixing one conflict creates another (cascading)."""
        owner, fluffy, whiskers, rex = multi_pet_owner
        scheduler = Scheduler()
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 9, 0, 0)

        # Fluffy at 9:00
        task_fluffy = Task(
            description="Walk",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.DAILY,
            duration=30,
            pet=fluffy,
        )

        # Whiskers at 9:15 (overlaps with Fluffy)
        task_whiskers = Task(
            description="Feed",
            time=base_time + timedelta(minutes=15),
            priority=PriorityLevel.HIGH,
            frequency=Frequency.DAILY,
            duration=10,
            pet=whiskers,
        )

        # Rex at 9:25 (will overlap if we move Whiskers)
        task_rex = Task(
            description="Play",
            time=base_time + timedelta(minutes=25),
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.DAILY,
            duration=15,
            pet=rex,
        )

        owner.schedules[0].add_task(task_fluffy)
        owner.schedules[1].add_task(task_whiskers)
        owner.schedules[2].add_task(task_rex)

        # Initial conflict: Fluffy vs Whiskers
        conflicts_initial = scheduler.find_owner_level_conflicts_for_owner(owner)
        assert len(conflicts_initial) >= 1, "Should have initial conflict"

        # Simulate fix: move Whiskers to 9:30 (end of Fluffy's task)
        task_whiskers.reschedule(base_time + timedelta(minutes=30))

        # New conflicts should be: Whiskers vs Rex
        conflicts_after = scheduler.find_owner_level_conflicts_for_owner(owner)
        assert len(conflicts_after) >= 1, "Should detect new cascading conflict"


class TestWeightedPrioritization:
    """Test weight-based conflict resolution."""

    def test_weight_calculation_low_priority(self, multi_pet_owner):
        """LOW priority, ONCE, short task should have low weight."""
        owner, fluffy, _, _ = multi_pet_owner

        task = Task(
            description="Playtime",
            time=datetime.now(),
            priority=PriorityLevel.LOW,
            frequency=Frequency.ONCE,
            duration=5,
            pet=fluffy,
        )

        weight = task.calculate_weight()
        assert 0.5 < weight < 1.2, f"Low priority weight should be ~0.7, got {weight}"

    def test_weight_calculation_high_priority_daily(self, multi_pet_owner):
        """HIGH priority, DAILY, long task should have high weight."""
        owner, fluffy, _, _ = multi_pet_owner

        task = Task(
            description="Medication",
            time=datetime.now(),
            priority=PriorityLevel.HIGH,
            frequency=Frequency.DAILY,
            duration=30,
            pet=fluffy,
        )

        weight = task.calculate_weight()
        assert weight > 2.0, f"High priority daily should have weight > 2.0, got {weight}"

    def test_weight_based_resolution(self, multi_pet_owner):
        """Agent should use weights to decide which task to move."""
        owner, fluffy, whiskers, _ = multi_pet_owner
        scheduler = Scheduler()
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 9, 0, 0)

        # High weight task (should NOT be moved)
        high_weight_task = Task(
            description="Daily medication",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.DAILY,
            duration=30,
            pet=fluffy,
        )

        # Low weight task (should be moved)
        low_weight_task = Task(
            description="Optional playtime",
            time=base_time + timedelta(minutes=10),
            priority=PriorityLevel.LOW,
            frequency=Frequency.ONCE,
            duration=5,
            pet=whiskers,
        )

        owner.schedules[0].add_task(high_weight_task)
        owner.schedules[1].add_task(low_weight_task)

        # Get resolution from agent (using fallback)
        agent = ConflictResolutionAgent(scheduler, client=None)
        suggestions = agent.resolve_owner_level_conflicts(owner)

        assert len(suggestions) > 0, "Should have resolution"
        suggestion = suggestions[0]

        # Low weight task should be moved
        assert suggestion.recommended_action == "reschedule_task_b", \
            "Should recommend moving the low-weight task (task_b)"
        assert suggestion.confidence >= 0.8, "Weight-based decision should have high confidence"


class TestMultiPetEdgeCases:
    """Test edge cases with multiple pets."""

    def test_same_pet_vs_owner_level_conflicts(self, multi_pet_owner):
        """Detect both same-pet and owner-level conflicts simultaneously."""
        owner, fluffy, whiskers, _ = multi_pet_owner
        scheduler = Scheduler()
        scheduler.add_owner(owner)

        base_time = datetime(2026, 8, 2, 9, 0, 0)

        # Fluffy has two tasks at 9am (same-pet conflict)
        task_fluffy_1 = Task(
            description="Walk",
            time=base_time,
            priority=PriorityLevel.HIGH,
            frequency=Frequency.DAILY,
            duration=30,
            pet=fluffy,
        )
        task_fluffy_2 = Task(
            description="Grooming",
            time=base_time + timedelta(minutes=10),
            priority=PriorityLevel.MEDIUM,
            frequency=Frequency.WEEKLY,
            duration=20,
            pet=fluffy,
        )

        # Whiskers also at 9:15 (owner-level conflict with Fluffy)
        task_whiskers = Task(
            description="Feed",
            time=base_time + timedelta(minutes=15),
            priority=PriorityLevel.HIGH,
            frequency=Frequency.DAILY,
            duration=10,
            pet=whiskers,
        )

        owner.schedules[0].add_task(task_fluffy_1)
        owner.schedules[0].add_task(task_fluffy_2)
        owner.schedules[1].add_task(task_whiskers)

        # Detect both types
        same_pet_conflicts = scheduler.find_conflicts_for_owner(owner)
        owner_conflicts = scheduler.find_owner_level_conflicts_for_owner(owner)

        assert len(same_pet_conflicts) > 0, "Should detect same-pet conflicts (Fluffy tasks)"
        assert len(owner_conflicts) > 0, "Should detect owner-level conflicts (Fluffy vs Whiskers)"

    def test_four_pet_complex_schedule(self, multi_pet_owner):
        """Test with 4 pets, various conflicts."""
        owner, fluffy, whiskers, rex = multi_pet_owner
        scheduler = Scheduler()
        scheduler.add_owner(owner)

        # Add 4th pet
        buddy = Pet(name="Buddy", breed="Labrador", age=1, owner=owner)
        owner.add_pet(buddy)
        buddy_schedule = Schedule(pet=buddy)
        owner.add_schedule(buddy_schedule)

        base_time = datetime(2026, 8, 2, 8, 0, 0)

        # Create staggered tasks with some overlaps
        tasks = [
            Task("Walk Fluffy", base_time, PriorityLevel.HIGH, Frequency.DAILY, 30, fluffy),
            Task("Feed Whiskers", base_time + timedelta(minutes=15), PriorityLevel.HIGH, Frequency.DAILY, 10, whiskers),
            Task("Play Rex", base_time + timedelta(minutes=20), PriorityLevel.MEDIUM, Frequency.DAILY, 20, rex),
            Task("Cuddle Buddy", base_time + timedelta(minutes=35), PriorityLevel.LOW, Frequency.ONCE, 10, buddy),
        ]

        for task in tasks:
            for schedule in owner.schedules:
                if schedule.get_pet() == task.pet:
                    schedule.add_task(task)

        conflicts = scheduler.find_owner_level_conflicts_for_owner(owner)
        assert len(conflicts) >= 2, "Complex schedule should have multiple conflicts"
