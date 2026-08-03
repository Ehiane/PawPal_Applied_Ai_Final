# Evaluate Agent Guide

The `evaluate_agent.py` script tests the conflict resolution agent with **5 predefined scenarios** and lets you choose whether to evaluate with **API, Fallback, or Both modes**.

## Quick Start

```bash
python evaluate_agent.py
```

You'll be prompted:
```
Choose evaluation mode:
  [1] Fallback (Deterministic rules - consistent results)
  [2] API (Claude Haiku - more detailed reasoning)
  [3] Both (Run both modes for comparison)
```

## Evaluation Modes

### Mode 1: Fallback (Deterministic Rules)

Tests the **fallback path** with pure rule-based logic:
- No API calls (always works offline)
- Deterministic (same input = same output every time)
- Confidence scores: 0.4 - 0.9
- Good for testing consistency

**Example output:**
```
Same-pet priority conflict          | PASS    | reschedule_task_b    | 0.90       | fallback
Same-pet duration conflict          | PASS    | reschedule_task_b    | 0.70       | fallback
```

### Mode 2: API (Claude Haiku)

Tests the **API path** using your `ANTHROPIC_API_KEY`:
- Requires API key in `.env` file
- Non-deterministic (Claude may vary responses slightly)
- Confidence scores: ~0.82 - 0.98 (typically higher)
- More detailed, nuanced reasoning

**Example output:**
```
Same-pet priority conflict          | PASS    | reschedule_task_b    | 0.95       | api
Same-pet duration conflict          | PASS    | reschedule_task_b    | 0.92       | api
```

### Mode 3: Both (Comparison)

Runs **both modes back-to-back** and shows a comparison table:
- Fallback results with deterministic rules
- API results with Claude Haiku
- Side-by-side action comparison

**Example output:**
```
--- Running Fallback Mode ---
Same-pet priority conflict          | PASS    | reschedule_task_b    | 0.90       | fallback
Cross-pet owner conflict            | PASS    | keep_both            | 0.40       | fallback
...

--- Running API Mode ---
Same-pet priority conflict          | PASS    | reschedule_task_b    | 0.95       | api
Cross-pet owner conflict            | PASS    | reschedule_task_b    | 0.92       | api
...

COMPARISON: API vs Fallback
Scenario                            | Fallback             | API
Cross-pet owner conflict            | keep_both            | reschedule_task_b
Complete tiebreak                   | keep_both            | reschedule_task_b
```

## The 5 Test Scenarios

| # | Scenario | Tests | Expected Behavior |
|---|----------|-------|-------------------|
| 1 | **Same-pet priority conflict** | HIGH vs LOW priority | Move the LOW priority task |
| 2 | **Same-pet duration conflict** | 60 min vs 20 min | Move the SHORTER task |
| 3 | **Cross-pet owner conflict** | Owner busy with 2 pets at same time | Either move a task or keep both |
| 4 | **Frequency tiebreaker** | ONCE vs DAILY at same time | Move the less frequent task (ONCE) |
| 5 | **Complete tiebreak** | All attributes equal (priority, duration, frequency) | Handle gracefully |

## Understanding the Results

### Pass/Fail Criteria

**Fallback Mode:**
- Must choose the exact expected action
- Must have confidence >= threshold
- Example: scenario 1 must recommend `reschedule_task_b` with confidence >= 0.85

**API Mode:**
- Just needs to make a valid decision (any action is acceptable)
- Confidence must be >= threshold
- Why? Claude may reasonably choose different actions for the same conflict

Example:
```
Scenario 1 (Fallback):
  PASS: action == "reschedule_task_b" AND confidence >= 0.85

Scenario 1 (API):
  PASS: confidence >= 0.70 (any action is valid)
```

### Confidence Scores

| Source | Typical Range | Reason |
|--------|---------------|--------|
| Fallback | 0.4 - 0.9 | Based on rule specificity (priority=0.9, duration=0.7, freq=0.6, tiebreak=0.4) |
| API | 0.82 - 0.98 | Claude's confidence in its reasoning |

Higher ≠ better. Both are valid—just different metrics.

### Rationale Differences

**Fallback example:**
```
Task B has lower priority than Task A (HIGH priority tasks rarely move)
```

**API example:**
```
Both tasks have equal Medium priority and are daily recurring activities for 
the same pet (Whiskers). Interactive playtime is slightly longer (20 min vs 
15 min) and typically benefits from dedicated, uninterrupted attention...
```

## Troubleshooting

### API mode shows "ANTHROPIC_API_KEY not set"

**Solution:** Verify your `.env` file:
```bash
cat .env
# Should show: ANTHROPIC_API_KEY=sk-ant-...
```

If using fallback mode intentionally, this is expected.

### API mode gives different results each run

**Expected behavior!** Claude may phrase things slightly differently. The test passes as long as confidence is high enough.

If you want reproducible results, use **Mode 1 (Fallback)**.

### All tests show "FAIL"

**Check:**
1. Is the scenario function correct?
2. Is the `use_fallback` parameter being respected?
3. Are the confidence thresholds too high?

Run with fallback mode first to see baseline results.

## Use Cases

**I want to:**

- **Test that fallback rules work consistently** → Choose Mode 1
- **Verify Claude Haiku quality** → Choose Mode 2
- **Show the difference between them** → Choose Mode 3
- **Run in production (no API)** → Mode 1 always works
- **Benchmark API improvements** → Compare Mode 2 vs Mode 1

## Integration with Testing

The script logs all results to `agent_log.jsonl`:
```bash
# View latest evaluation
tail -5 agent_log.jsonl | python -m json.tool
```

Each entry contains:
- `source`: "api" or "fallback"
- `recommended_action`: what the agent decided
- `confidence`: how confident the agent is
- `rationale`: explanation for the decision
- Full task details for audit trail

## Next Steps

1. **Run Mode 1** to verify fallback consistency
2. **Run Mode 2** to see Claude Haiku in action (if API key is set)
3. **Run Mode 3** to understand the differences
4. **Check agent_log.jsonl** to see the full audit trail

## Key Insight

This script demonstrates the **hybrid API + fallback design**:
- **Fallback:** Always available, consistent, simple reasoning
- **API:** When available, more sophisticated decision-making
- **Both:** Automatic graceful degradation—works with or without an API key
