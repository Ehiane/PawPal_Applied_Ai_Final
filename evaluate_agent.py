#!/usr/bin/env python3
"""
Evaluation script for ConflictResolutionAgent.

Runs the agent against a fixed set of predefined conflict scenarios,
prints a pass/fail table with confidence scores and source (api/fallback),
and provides a final reliability summary.

Usage:
    python evaluate_agent.py

The scenarios cover:
- Same-pet conflicts with priority differences
- Same-pet conflicts with duration differences
- Owner-level (cross-pet) conflicts
- Tasks with equal priority/duration/frequency (tiebreaker scenarios)
"""

from datetime import datetime, timedelta
from pawpal_system import Owner, Pet, Schedule, Task, PriorityLevel, Frequency, Scheduler
from agent import ConflictResolutionAgent


def create_test_owner():
    """Create an owner with two pets for testing."""
    owner = Owner(name="Test Owner")
    fluffy = Pet(name="Fluffy", breed="Cat", age=2, owner=owner)
    whiskers = Pet(name="Whiskers", breed="Dog", age=3, owner=owner)
    owner.add_pet(fluffy)
    owner.add_pet(whiskers)

    schedule_fluffy = Schedule(pet=fluffy)
    schedule_whiskers = Schedule(pet=whiskers)
    owner.add_schedule(schedule_fluffy)
    owner.add_schedule(schedule_whiskers)

    return owner, fluffy, whiskers, schedule_fluffy, schedule_whiskers


def scenario_1_same_pet_priority_conflict():
    """Same-pet conflict: HIGH vs LOW priority → should move LOW."""
    owner, fluffy, whiskers, sched_f, sched_w = create_test_owner()
    scheduler = Scheduler()
    scheduler.add_owner(owner)

    base_time = datetime(2026, 8, 2, 10, 0, 0)
    task1 = Task(
        description="Vet appointment (HIGH)",
        time=base_time,
        priority=PriorityLevel.HIGH,
        frequency=Frequency.ONCE,
        duration=60,
        pet=fluffy
    )
    task2 = Task(
        description="Play time (LOW)",
        time=base_time + timedelta(minutes=30),
        priority=PriorityLevel.LOW,
        frequency=Frequency.ONCE,
        duration=30,
        pet=fluffy
    )
    sched_f.add_task(task1)
    sched_f.add_task(task2)

    agent = ConflictResolutionAgent(scheduler, client=None)
    suggestions = agent.resolve_conflicts_for_owner(owner)

    return {
        "name": "Same-pet priority conflict",
        "expected_action": "reschedule_task_b",
        "expected_confidence_min": 0.85,
        "suggestions": suggestions,
        "passed": (len(suggestions) == 1 and
                  suggestions[0].recommended_action == "reschedule_task_b" and
                  suggestions[0].confidence >= 0.85)
    }


def scenario_2_same_pet_duration_conflict():
    """Same-pet conflict: SHORT vs LONG duration → should move SHORT."""
    owner, fluffy, whiskers, sched_f, sched_w = create_test_owner()
    scheduler = Scheduler()
    scheduler.add_owner(owner)

    base_time = datetime(2026, 8, 2, 10, 0, 0)
    task1 = Task(
        description="Bath (long, 60 min)",
        time=base_time,
        priority=PriorityLevel.MEDIUM,
        frequency=Frequency.ONCE,
        duration=60,
        pet=fluffy
    )
    task2 = Task(
        description="Quick treat (short, 20 min)",
        time=base_time + timedelta(minutes=30),
        priority=PriorityLevel.MEDIUM,
        frequency=Frequency.ONCE,
        duration=20,
        pet=fluffy
    )
    sched_f.add_task(task1)
    sched_f.add_task(task2)

    agent = ConflictResolutionAgent(scheduler, client=None)
    suggestions = agent.resolve_conflicts_for_owner(owner)

    return {
        "name": "Same-pet duration conflict",
        "expected_action": "reschedule_task_b",
        "expected_confidence_min": 0.65,
        "suggestions": suggestions,
        "passed": (len(suggestions) == 1 and
                  suggestions[0].recommended_action == "reschedule_task_b" and
                  suggestions[0].confidence >= 0.65)
    }


def scenario_3_owner_level_conflict():
    """Cross-pet (owner-level) conflict → should resolve."""
    owner, fluffy, whiskers, sched_f, sched_w = create_test_owner()
    scheduler = Scheduler()
    scheduler.add_owner(owner)

    base_time = datetime(2026, 8, 2, 10, 0, 0)
    task_f = Task(
        description="Feed Fluffy",
        time=base_time,
        priority=PriorityLevel.HIGH,
        frequency=Frequency.DAILY,
        duration=30,
        pet=fluffy
    )
    task_w = Task(
        description="Walk Whiskers",
        time=base_time + timedelta(minutes=15),
        priority=PriorityLevel.HIGH,
        frequency=Frequency.DAILY,
        duration=30,
        pet=whiskers
    )
    sched_f.add_task(task_f)
    sched_w.add_task(task_w)

    agent = ConflictResolutionAgent(scheduler, client=None)
    suggestions = agent.resolve_owner_level_conflicts(owner)

    return {
        "name": "Cross-pet owner conflict",
        "expected_action": "any",
        "expected_confidence_min": 0.4,
        "suggestions": suggestions,
        "passed": (len(suggestions) == 1 and
                  suggestions[0].scope == "owner" and
                  suggestions[0].confidence >= 0.4)
    }


def scenario_4_frequency_tiebreaker():
    """Frequency tiebreaker: ONCE vs DAILY → should move ONCE."""
    owner, fluffy, whiskers, sched_f, sched_w = create_test_owner()
    scheduler = Scheduler()
    scheduler.add_owner(owner)

    base_time = datetime(2026, 8, 2, 10, 0, 0)
    task1 = Task(
        description="One-time event",
        time=base_time,
        priority=PriorityLevel.MEDIUM,
        frequency=Frequency.ONCE,
        duration=30,
        pet=fluffy
    )
    task2 = Task(
        description="Daily routine",
        time=base_time + timedelta(minutes=15),
        priority=PriorityLevel.MEDIUM,
        frequency=Frequency.DAILY,
        duration=30,
        pet=fluffy
    )
    sched_f.add_task(task1)
    sched_f.add_task(task2)

    agent = ConflictResolutionAgent(scheduler, client=None)
    suggestions = agent.resolve_conflicts_for_owner(owner)

    return {
        "name": "Frequency tiebreaker",
        "expected_action": "reschedule_task_a",
        "expected_confidence_min": 0.55,
        "suggestions": suggestions,
        "passed": (len(suggestions) == 1 and
                  suggestions[0].recommended_action == "reschedule_task_a" and
                  suggestions[0].confidence >= 0.55)
    }


def scenario_5_complete_tiebreak():
    """Complete tiebreak: equal priority, duration, frequency → keep_both."""
    owner, fluffy, whiskers, sched_f, sched_w = create_test_owner()
    scheduler = Scheduler()
    scheduler.add_owner(owner)

    base_time = datetime(2026, 8, 2, 10, 0, 0)
    task1 = Task(
        description="Task A",
        time=base_time,
        priority=PriorityLevel.MEDIUM,
        frequency=Frequency.DAILY,
        duration=30,
        pet=fluffy
    )
    task2 = Task(
        description="Task B",
        time=base_time + timedelta(minutes=15),
        priority=PriorityLevel.MEDIUM,
        frequency=Frequency.DAILY,
        duration=30,
        pet=fluffy
    )
    sched_f.add_task(task1)
    sched_f.add_task(task2)

    agent = ConflictResolutionAgent(scheduler, client=None)
    suggestions = agent.resolve_conflicts_for_owner(owner)

    return {
        "name": "Complete tiebreak",
        "expected_action": "keep_both",
        "expected_confidence_min": 0.3,
        "suggestions": suggestions,
        "passed": (len(suggestions) == 1 and
                  suggestions[0].recommended_action == "keep_both" and
                  suggestions[0].confidence >= 0.3)
    }


def main():
    """Run evaluation scenarios and print results."""
    print("\n" + "="*80)
    print("CONFLICT RESOLUTION AGENT EVALUATION")
    print("="*80 + "\n")

    scenarios = [
        scenario_1_same_pet_priority_conflict,
        scenario_2_same_pet_duration_conflict,
        scenario_3_owner_level_conflict,
        scenario_4_frequency_tiebreaker,
        scenario_5_complete_tiebreak,
    ]

    results = []
    for scenario_func in scenarios:
        result = scenario_func()
        results.append(result)

    print(f"{'Scenario':<35} | {'Status':<7} | {'Action':<20} | {'Confidence':<10} | {'Source':<8}")
    print("-" * 95)

    passed_count = 0
    for result in results:
        status = "PASS" if result["passed"] else "FAIL"
        if result["passed"]:
            passed_count += 1

        if result["suggestions"]:
            action = result["suggestions"][0].recommended_action
            confidence = f"{result['suggestions'][0].confidence:.2f}"
            source = result["suggestions"][0].source
        else:
            action = "N/A"
            confidence = "N/A"
            source = "N/A"

        print(f"{result['name']:<35} | {status:<7} | {action:<20} | {confidence:<10} | {source:<8}")

    print("-" * 95)
    print(f"\nReliability Summary: {passed_count}/{len(results)} scenarios passed ({100*passed_count/len(results):.0f}%)")
    print("\nLog file: agent_log.jsonl (if created)")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()
