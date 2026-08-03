# PawPal+ (Module 2 Project)

You are building **PawPal+**, a Streamlit app that helps a pet owner plan care tasks for their pet.

## 🎉 Final Project Updates

This project has been significantly enhanced with AI-powered features, intelligent scheduling, and comprehensive testing:

### Core Features Added

#### 1. **AI-Powered Conflict Resolution Agent** 🤖
- Hybrid API + Fallback design using Claude Haiku
- Smart detection of scheduling conflicts:
  - **Same-pet conflicts:** Two tasks for the same pet at overlapping times
  - **Owner-level conflicts:** Owner double-booked with multiple pets simultaneously
- Intelligent resolution suggestions with reasoning
- Works 100% offline with deterministic fallback rules
- Audit trail: All resolutions logged to `agent_log.jsonl` with confidence scores

#### 2. **Weighted Prioritization** ⚖️
- Tasks weighted by importance: `(Priority × 0.4) + (Frequency × 0.3) + (Duration × 0.2)`
- Examples:
  - Daily medication (HIGH priority, 30 min) → weight ~2.4 (keep)
  - One-time playtime (LOW priority, 5 min) → weight ~0.7 (reschedule)
- Smarter conflict resolution: moves less important tasks first
- Used in both API and fallback paths

#### 3. **Natural Language Task Input** 💬
- Type natural language instead of form filling
- Examples:
  - "Walk Fluffy tomorrow at 9am for 30 minutes"
  - "Feed Whiskers in 15 minutes"
  - "Play with Rex next week at 3pm for an hour"
- Intelligent parsing using Claude Haiku (or regex fallback)
- Extracts: pet, date, time, duration, priority, frequency

#### 4. **Enhanced Streamlit UI** 🎨
- **Date picker:** Schedule tasks for any date (not just today)
- **Time input:** Direct text entry (type HH:MM or use picker)
- **Manual conflict fixing:** 
  - Accept AI suggestion with one click
  - Or manually reschedule with date + time picker
- **Conflict resolution:**
  - Shows AI recommendations with source badge (🤖 API or ⚙️ Fallback)
  - Displays confidence scores and detailed rationales
  - No refresh on form input (batched submission)

#### 5. **Comprehensive Testing** 🧪
- **32 tests total** (up from 24):
  - 19 core scheduling logic tests
  - 5 AI agent tests
  - 8 multi-pet conflict tests
- Multi-pet scenarios (3-4 pets with cascading conflicts)
- Weighted prioritization verification
- Edge cases: same-pet + owner-level conflicts simultaneously

#### 6. **Evaluation & Benchmarking** 📊
- `evaluate_agent.py` with interactive mode selection:
  - Mode 1: Fallback (deterministic, reproducible)
  - Mode 2: API (Claude Haiku, detailed reasoning)
  - Mode 3: Both (side-by-side comparison)
- Shows clear differences between API and fallback quality

### Technical Improvements

- **Agent logging:** Every conflict resolution attempt logged with source, confidence, and rationale
- **Hybrid graceful degradation:** System works with or without API key
- **Form batching:** Streamlit forms prevent refresh-per-selection
- **Cache clearing:** Fresh conflict detection after manual reschedules
- **Type safety:** Better error handling and validation

### Files Added/Modified

**New Files:**
- `nl_parser.py` — Natural language task parsing
- `tests/test_multi_pet_scheduling.py` — Multi-pet test suite
- `API_SETUP_GUIDE.md` — API key setup instructions
- `API_VERIFICATION_SUMMARY.md` — Verification results
- `EVALUATE_AGENT_GUIDE.md` — Agent evaluation usage guide

**Modified Files:**
- `app.py` — Added NL input, conflict resolution UI, improved forms
- `agent.py` — Weighted prioritization in fallback rules
- `pawpal_system.py` — Task.calculate_weight(), Task.reschedule()
- `tests/test_agent.py` — Updated confidence levels for weighted rules

### Key Metrics

| Metric | Value |
|--------|-------|
| Total Tests | 32 ✓ |
| Test Coverage | Core logic + agent + multi-pet scenarios |
| Conflict Detection | Same-pet + owner-level + cascading |
| AI Paths | API (Claude Haiku) + Fallback rules |
| Task Input Methods | Form + Natural language |
| Supported Pets per Schedule | 3+ (tested with 4 pets) |

---

## Scenario

A busy pet owner needs help staying consistent with pet care. They want an assistant that can:

- Track pet care tasks (walks, feeding, meds, enrichment, grooming, etc.)
- Consider constraints (time available, priority, owner preferences)
- Produce a daily plan and explain why it chose that plan

Your job is to design the system first (UML), then implement the logic in Python, then connect it to the Streamlit UI.

## What you will build

Your final app should:

- Let a user enter basic owner + pet info
- Let a user add/edit tasks (duration + priority at minimum)
- Generate a daily schedule/plan based on constraints and priorities
- Display the plan clearly (and ideally explain the reasoning)
- Include tests for the most important scheduling behaviors

## Getting started

### Setup

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

### Suggested workflow

1. Read the scenario carefully and identify requirements and edge cases.
2. Draft a UML diagram (classes, attributes, methods, relationships).
3. Convert UML into Python class stubs (no logic yet).
4. Implement scheduling logic in small increments.
5. Add tests to verify key behaviors.
6. Connect your logic to the Streamlit UI in `app.py`.
7. Refine UML so it matches what you actually built.

## 🖥️ Sample Output

Run `python main.py` to see a sample schedule generated by the backend logic:

```
================================================================================

    +===============================================================+
    |                   TODAY'S PET SCHEDULE                         |
    +===============================================================+
    
================================================================================

+----------------+---------------------+------------------------------+------------+----------+
|     TIME       |    PET NAME         |      TASK DESCRIPTION        |  PRIORITY  | DURATION |
+----------------+---------------------+------------------------------+------------+----------+
| 08:00 AM     | Fluffy            | Morning walk in the park     | High       | 30 min   |
| 09:00 AM     | Whiskers          | Breakfast meal               | High       | 10 min   |
| 12:00 PM     | Fluffy            | Lunch feeding                | High       | 15 min   |
| 03:00 PM     | Whiskers          | Interactive playtime         | Medium     | 20 min   |
| 05:00 PM     | Whiskers          | Clean litter box             | Medium     | 10 min   |
| 06:00 PM     | Fluffy            | Evening walk and bathroom br | High       | 30 min   |
+----------------+---------------------+------------------------------+------------+----------+

+------------------------------------------------------------------------------+
|                                 PET SUMMARY                                  |
+------------------------------------------------------------------------------+
| * Fluffy (Golden Retriever, 3 years old)   Pending: 2 | Completed: 1 | Total: 3 |
| * Whiskers (Tabby Cat, 2 years old)      Pending: 2 | Completed: 1 | Total: 3 |
+------------------------------------------------------------------------------+

+------------------------------------------------------------------------------+
|                                OVERDUE TASKS                                 |
+------------------------------------------------------------------------------+
| [!] Fluffy: Lunch feeding                                                      |
| [!] Fluffy: Evening walk and bathroom break                                    |
| [!] Whiskers: Interactive playtime                                               |
| [!] Whiskers: Clean litter box                                                   |
+------------------------------------------------------------------------------+

+------------------------------------------------------------------------------+
|                                UPCOMING TASKS                                |
+------------------------------------------------------------------------------+
|                         No upcoming tasks for today!                         |
+------------------------------------------------------------------------------+
```

This output demonstrates:
- **Today's Schedule** — All tasks sorted chronologically with pet name, duration, and priority
- **Pet Summary** — Task status for each pet (pending vs. completed)
- **Overdue Tasks** — Alerts for tasks that have passed their scheduled time
- **Upcoming Tasks** — Preview of tasks coming up next

## 🧪 Testing PawPal+

```bash
# Run the full test suite:
python -m pytest tests/test_pawpal.py -v

# Run with coverage:
python -m pytest tests/test_pawpal.py --cov=pawpal_system --cov-report=term-missing
```

### Test Coverage

The test suite covers three critical behaviors:

1. **Sorting Correctness** — Verify tasks are returned in chronological order with today's tasks first
2. **Recurring Task Expansion** — Confirm that DAILY/WEEKLY/MONTHLY patterns expand correctly into individual instances
3. **Conflict Detection** — Identify overlapping time slots for the same pet and prevent scheduling conflicts

### Test Results

```
============================= tests coverage ================================
_______________ coverage: platform win32, python 3.13.5-final-0 _______________

Name               Stmts   Miss  Cover   Missing
------------------------------------------------
pawpal_system.py     241     73    70%   [non-critical getter methods and edge cases]
------------------------------------------------
TOTAL                241     73    70%
============================= 14 passed in 0.15s ==============================
```

**All 14 tests pass** with 70% coverage of the main scheduling logic.

## 📐 Smarter Scheduling

Your PawPal+ scheduler implements intelligent task management with sorting, filtering, conflict detection, and recurring task support:

| Feature | Method(s) | Notes |
|---------|-----------|-------|
| **Task Sorting** | `Scheduler.get_tasks_sorted_by_time()` | Sorts chronologically with today's tasks first (most relevant first) |
| **Filtering** | `TaskQuery.filter_by_pet()`, `filter_by_status()`, `filter_by_priority()` | Composable filters to find specific tasks (e.g., pending tasks for Fluffy) |
| **Conflict Detection** | `has_conflict()`, `find_all_conflicts()`, `Scheduler.find_conflicts_for_owner()` | Detects overlapping time slots for same pet; prevents scheduling conflicts |
| **Recurring Tasks** | `expand_recurring_task()`, `Scheduler.get_upcoming_tasks()` | Expands DAILY/WEEKLY/MONTHLY patterns into individual task instances |

### Implementation Details

**Sorting:** Uses `sort_by_time()` function that creates a sort key tuple `(days_from_today, time_of_day)`, ensuring today's tasks appear first regardless of insertion order.

**Filtering:** TaskQuery class provides a composable pipeline pattern:
```python
results = (scheduler.query_tasks(all_tasks)
    .filter_by_pet(fluffy)
    .filter_by_status('pending')
    .sort_by('time')
    .get_results())
```

**Conflict Detection:** Checks if two tasks for the same pet have overlapping time windows. Optimized by grouping tasks by pet ID first to avoid unnecessary cross-pet comparisons (~50% fewer comparisons).

**Recurring Task Expansion:** Maps frequency enums (DAILY → 1 day, WEEKLY → 7 days, MONTHLY → 30 days) to generate task instances across a time window.

## 🎯 Features

PawPal+ provides intelligent pet care scheduling with these key features:

| Feature | Description | Benefit |
|---------|-------------|---------|
| **Smart Sorting** | Tasks auto-sorted chronologically with today's tasks appearing first | Users see most relevant tasks immediately |
| **Priority-Based Planning** | HIGH → MEDIUM → LOW task ordering | Helps owners focus on critical care needs first |
| **Recurring Task Expansion** | DAILY/WEEKLY/MONTHLY patterns generate individual instances | No need to manually enter repetitive tasks |
| **Conflict Detection** | Identifies overlapping time slots for same pet | Prevents impossible schedules and shows overlap duration |
| **Task Completion Tracking** | Mark tasks done/pending with status indicators | Monitor progress toward daily pet care goals |
| **Composable Filtering** | Chain filters (.filter_by_pet().filter_by_status().sort_by()) | Flexible querying without complex code |

## 📸 Demo Walkthrough

### Main UI Features

The PawPal+ app provides an intuitive interface for managing multiple pets and their care schedules:

1. **Owner & Pet Setup (Sidebar)**
   - Create or load an owner account
   - Add pets with name, breed, and age
   - Quick access to all pets (shows pet name, breed, age, task count)

2. **Task Management**
   - Select a pet from the sidebar
   - Create tasks with description, time, duration, priority (HIGH/MEDIUM/LOW), frequency (ONCE/DAILY/WEEKLY/MONTHLY)
   - Add owner notes for context (e.g., "use hypoallergenic shampoo")

3. **Schedule Visualization**
   - View all tasks sorted chronologically
   - See pet name, task description, duration, priority, and completion status
   - Visual conflict warnings show overlapping tasks with overlap duration

4. **Task Management Controls**
   - Mark tasks complete with ✓ button
   - Restore pending tasks with ↩ button
   - Instant status updates and schedule refresh

5. **Analytics Dashboard**
   - Total tasks, pending, and completed counts
   - Priority breakdown (HIGH/MEDIUM/LOW metrics)
   - Real-time updates as tasks are added or completed

### Example Workflow

```
Step 1: Create Owner
  → Click "Create/Load Owner" with name "Jordan"
  → Owner account created in session

Step 2: Add Pets
  → Click "Add a new pet"
  → Add "Fluffy" (Golden Retriever, 3 years old)
  → Add "Whiskers" (Tabby Cat, 2 years old)
  → Both pets appear in sidebar

Step 3: Add Tasks
  → Select "Fluffy" from sidebar
  → Add "Morning walk" @ 8:00 AM, 30 min, HIGH priority, DAILY
  → Add "Lunch feeding" @ 12:00 PM, 15 min, HIGH priority, ONCE
  → Select "Whiskers"
  → Add "Playtime" @ 3:00 PM, 20 min, MEDIUM priority, DAILY
  → Add "Grooming" @ 3:00 PM, 15 min, MEDIUM priority, ONCE
  → ⚠️ Conflict detected! (Playtime and Grooming overlap)

Step 4: View Schedule
  → Today's schedule shows all tasks sorted by time
  → Conflict section expands to show overlapping tasks
  → Metrics show: 4 total tasks, 4 pending, 0 completed

Step 5: Manage Tasks
  → Mark "Morning walk" complete
  → Pending count decreases to 3, completed increases to 1
  → "Morning walk" moves to completed section
```

### Key Scheduler Behaviors Demonstrated

**Sorting by Time:**
- Tasks displayed in chronological order (8:00 AM before 3:00 PM)
- Even if added out of order, scheduler sorts correctly

**Conflict Detection:**
- Playtime (3:00 PM, 20 min) + Grooming (3:00 PM, 15 min) = conflict
- Overlap shown: 15 minutes
- Warning expands to show both task details

**Recurring Tasks:**
- DAILY "Morning walk" will expand to 7 instances (one per day)
- Accessible via `get_upcoming_tasks(days_ahead=7)`

**Priority Filtering:**
- All HIGH priority tasks (walks, feeding) show first
- MEDIUM priority tasks (playtime, grooming) show below

### Sample CLI Output

Run `python main.py` to see the backend logic in action:

```
================================================================================

    +===============================================================+
    |                   TODAY'S PET SCHEDULE                         |
    +===============================================================+

================================================================================

+----------------+---------------------+------------------------------+------------+----------+
|     TIME       |    PET NAME         |      TASK DESCRIPTION        |  PRIORITY  | DURATION |
+----------------+---------------------+------------------------------+------------+----------+
| 08:00 AM     | Fluffy            | Morning walk in the park     | High       | 30 min   |
| 09:00 AM     | Whiskers          | Breakfast meal               | High       | 10 min   |
| 12:00 PM     | Fluffy            | Lunch feeding                | High       | 15 min   |
| 03:00 PM     | Whiskers          | Interactive playtime         | Medium     | 20 min   |
| 03:00 PM     | Whiskers          | Quick grooming session       | Medium     | 15 min   | ← CONFLICT
| 05:00 PM     | Whiskers          | Clean litter box             | Medium     | 10 min   |
| 06:00 PM     | Fluffy            | Evening walk and bathroom br | High       | 30 min   |
+----------------+---------------------+------------------------------+------------+----------+

================================================================================

    [WARNING] 1 conflict(s) detected - corrective action needed:

      1. WHISKERS - Schedule Conflict
         Task A: Interactive playtime
                 @ 03:00 PM (20 min)
         Task B: Quick grooming session
                 @ 03:00 PM (15 min)
         [CRITICAL] Both tasks scheduled at EXACT SAME TIME!
         Overlap: 15 minutes minimum

================================================================================
```

## AI Agent: Conflict Resolution

PawPal+ now includes a **ConflictResolutionAgent** that intelligently resolves scheduling conflicts using a hybrid approach: Claude API for advanced reasoning, with graceful fallback to deterministic rules when the API is unavailable.

### Features

| Feature | Description |
|---------|-------------|
| **Same-Pet Conflicts** | Detects overlapping tasks for the same pet |
| **Owner-Level Conflicts** | NEW: Detects cross-pet time overlaps (owner double-booking) |
| **Hybrid Resolution** | Primary: Claude Haiku API with structured JSON output; Fallback: Deterministic rule chain |
| **Audit Trail** | All resolutions logged to `agent_log.jsonl` with source (api/fallback) |
| **Graceful Degradation** | Works offline without ANTHROPIC_API_KEY; uses fallback heuristics |

### Setup

**With API Integration (Optional):**

```bash
# 1. Get an API key from https://console.anthropic.com
# 2. Copy .env.example to .env and add your key
cp .env.example .env

# 3. Edit .env and paste your key
# ANTHROPIC_API_KEY=sk-ant-...

# 4. Install dependencies
pip install -r requirements.txt
```

**Without API (Fallback Mode):** No setup needed! The agent works fully offline with deterministic rules.

### Evaluation Results

Run `python evaluate_agent.py` to verify reliability:

```
Scenario                            | Status  | Action               | Confidence | Source  
--------------------------------------|---------|----------------------|------------|---------
Same-pet priority conflict          | PASS    | reschedule_task_b    | 0.90       | fallback
Same-pet duration conflict          | PASS    | reschedule_task_b    | 0.70       | fallback
Cross-pet owner conflict            | PASS    | keep_both            | 0.40       | fallback
Frequency tiebreaker                | PASS    | reschedule_task_a    | 0.60       | fallback
Complete tiebreak                   | PASS    | keep_both            | 0.40       | fallback

Reliability Summary: 5/5 scenarios passed (100%)
```

### Test Coverage

```bash
# Run all tests (14 existing + 10 new agent tests)
python -m pytest tests/ -v

# Run only agent tests
python -m pytest tests/test_agent.py -v
```

Result: **24 tests passing** (14 original + 10 new)

### Owner-Level Conflict Detection (3rd Algorithmic Feature)

Detects cross-pet owner-availability conflicts using O(n log n) sort + sweep algorithm:

```python
find_owner_level_conflicts(owner.get_tasks())
# Returns pairs where owner is double-booked across pets
```

Unlike same-pet conflicts which use O(n²) pairwise comparison, this feature is optimized for scalability.
