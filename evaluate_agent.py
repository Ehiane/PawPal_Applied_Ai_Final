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
from dotenv import load_dotenv
from pawpal_system import Owner, Pet, Schedule, Task, PriorityLevel, Frequency, Scheduler
from agent import ConflictResolutionAgent

# Load environment variables from .env file
load_dotenv()


def print_results_table(results, mode_name):
    """Print results table for a given mode."""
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
    print(f"Reliability: {passed_count}/{len(results)} scenarios passed ({100*passed_count/len(results):.0f}%)\n")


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


def scenario_1_same_pet_priority_conflict(use_fallback=True):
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

    if use_fallback:
        agent = ConflictResolutionAgent(scheduler, client=None)
    else:
        agent = ConflictResolutionAgent(scheduler)
    suggestions = agent.resolve_conflicts_for_owner(owner)

    # For API, accept either reschedule_task_b or any valid action with confidence >= 0.7
    if not use_fallback:
        expected_confidence_min = 0.7
        passed = (len(suggestions) == 1 and
                 suggestions[0].confidence >= expected_confidence_min)
    else:
        expected_confidence_min = 0.85
        passed = (len(suggestions) == 1 and
                 suggestions[0].recommended_action == "reschedule_task_b" and
                 suggestions[0].confidence >= expected_confidence_min)

    return {
        "name": "Same-pet priority conflict",
        "expected_action": "reschedule_task_b",
        "expected_confidence_min": expected_confidence_min,
        "suggestions": suggestions,
        "passed": passed
    }


def scenario_2_same_pet_duration_conflict(use_fallback=True):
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

    if use_fallback:
        agent = ConflictResolutionAgent(scheduler, client=None)
    else:
        agent = ConflictResolutionAgent(scheduler)
    suggestions = agent.resolve_conflicts_for_owner(owner)

    if not use_fallback:
        expected_confidence_min = 0.65
        passed = (len(suggestions) == 1 and
                 suggestions[0].confidence >= expected_confidence_min)
    else:
        expected_confidence_min = 0.65
        passed = (len(suggestions) == 1 and
                 suggestions[0].recommended_action == "reschedule_task_b" and
                 suggestions[0].confidence >= expected_confidence_min)

    return {
        "name": "Same-pet duration conflict",
        "expected_action": "reschedule_task_b",
        "expected_confidence_min": expected_confidence_min,
        "suggestions": suggestions,
        "passed": passed
    }


def scenario_3_owner_level_conflict(use_fallback=True):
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

    if use_fallback:
        agent = ConflictResolutionAgent(scheduler, client=None)
    else:
        agent = ConflictResolutionAgent(scheduler)
    suggestions = agent.resolve_owner_level_conflicts(owner)

    expected_confidence_min = 0.4
    passed = (len(suggestions) == 1 and
             suggestions[0].scope == "owner" and
             suggestions[0].confidence >= expected_confidence_min)

    return {
        "name": "Cross-pet owner conflict",
        "expected_action": "any",
        "expected_confidence_min": expected_confidence_min,
        "suggestions": suggestions,
        "passed": passed
    }


def scenario_4_frequency_tiebreaker(use_fallback=True):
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

    if use_fallback:
        agent = ConflictResolutionAgent(scheduler, client=None)
    else:
        agent = ConflictResolutionAgent(scheduler)
    suggestions = agent.resolve_conflicts_for_owner(owner)

    if not use_fallback:
        expected_confidence_min = 0.55
        passed = (len(suggestions) == 1 and
                 suggestions[0].confidence >= expected_confidence_min)
    else:
        expected_confidence_min = 0.55
        passed = (len(suggestions) == 1 and
                 suggestions[0].recommended_action == "reschedule_task_a" and
                 suggestions[0].confidence >= expected_confidence_min)

    return {
        "name": "Frequency tiebreaker",
        "expected_action": "reschedule_task_a",
        "expected_confidence_min": expected_confidence_min,
        "suggestions": suggestions,
        "passed": passed
    }


def scenario_5_complete_tiebreak(use_fallback=True):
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

    if use_fallback:
        agent = ConflictResolutionAgent(scheduler, client=None)
    else:
        agent = ConflictResolutionAgent(scheduler)
    suggestions = agent.resolve_conflicts_for_owner(owner)

    if not use_fallback:
        expected_confidence_min = 0.3
        passed = (len(suggestions) == 1 and
                 suggestions[0].confidence >= expected_confidence_min)
    else:
        expected_confidence_min = 0.3
        passed = (len(suggestions) == 1 and
                 suggestions[0].recommended_action == "keep_both" and
                 suggestions[0].confidence >= expected_confidence_min)

    return {
        "name": "Complete tiebreak",
        "expected_action": "keep_both",
        "expected_confidence_min": expected_confidence_min,
        "suggestions": suggestions,
        "passed": passed
    }


def prompt_for_mode():
    """Prompt user to choose evaluation mode."""
    print("\n" + "="*80)
    print("CONFLICT RESOLUTION AGENT EVALUATION")
    print("="*80)
    print("\nChoose evaluation mode:")
    print("  [1] Fallback (Deterministic rules - consistent results)")
    print("  [2] API (Claude Haiku - more detailed reasoning)")
    print("  [3] Both (Run both modes for comparison)")
    print("\nNote: API mode requires ANTHROPIC_API_KEY in .env")

    while True:
        choice = input("\nEnter choice (1/2/3): ").strip()
        if choice in ["1", "2", "3"]:
            return choice
        print("Invalid choice. Please enter 1, 2, or 3.")


def main():
    """Run evaluation scenarios and print results."""
    import os

    mode = prompt_for_mode()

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

    # Determine which modes to run
    modes_to_run = []
    if mode in ["1", "3"]:
        modes_to_run.append(("Fallback", True))  # (name, use_fallback)
    if mode in ["2", "3"]:
        modes_to_run.append(("API", False))

    # Run evaluations for each mode
    all_results = {}
    original_api_key = os.environ.get("ANTHROPIC_API_KEY")

    for mode_name, use_fallback in modes_to_run:
        print(f"\n--- Running {mode_name} Mode ---\n")

        # For fallback mode, temporarily remove API key
        if use_fallback:
            os.environ.pop("ANTHROPIC_API_KEY", None)
        else:
            # For API mode, restore the original key
            if original_api_key:
                os.environ["ANTHROPIC_API_KEY"] = original_api_key

        results = []
        for scenario_func in scenarios:
            result = scenario_func(use_fallback=use_fallback)
            results.append(result)

        all_results[mode_name] = results

        # Print results for this mode
        print_results_table(results, mode_name)

    # Restore original API key
    if original_api_key:
        os.environ["ANTHROPIC_API_KEY"] = original_api_key

    # Print comparison if both modes were run
    if mode == "3":
        print("\n" + "="*80)
        print("COMPARISON: API vs Fallback")
        print("="*80 + "\n")
        print(f"{'Scenario':<35} | {'Fallback':<20} | {'API':<20}")
        print("-" * 80)

        fallback_results = all_results.get("Fallback", [])
        api_results = all_results.get("API", [])

        for fb, api in zip(fallback_results, api_results):
            fb_action = fb["suggestions"][0].recommended_action if fb["suggestions"] else "N/A"
            api_action = api["suggestions"][0].recommended_action if api["suggestions"] else "N/A"
            match = "✓" if fb_action == api_action else "✗"
            print(f"{fb['name']:<35} | {fb_action:<20} | {api_action:<20}")

    print("="*80)
    print(f"Log file: agent_log.jsonl (contains audit trail of all conflict resolutions)")
    print("="*80 + "\n")


if __name__ == "__main__":
    main()
