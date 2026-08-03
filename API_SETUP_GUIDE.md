# PawPal AI Agent - API Setup & Testing Guide

## Problem Identified and Fixed

The system was designed with a **hybrid API + fallback** approach, but the API wasn't being used even when the key was available. The issue was:

**Root Cause:** The `anthropic` Python package was not installed, even though it was in requirements.txt.

## What You Need

### 1. Install Python Packages
```bash
pip install -r requirements.txt
```

This installs:
- `anthropic>=0.40` - Claude Haiku API client
- `python-dotenv>=1.0` - Environment variable loader
- `streamlit>=1.30` - Web UI
- `pytest>=7.0` - Testing

### 2. Set Up Your API Key

Create a `.env` file in the project root (or verify existing one):
```
ANTHROPIC_API_KEY=sk-ant-...your-actual-key...
```

**Important:** No spaces after the `=` sign.

Alternatively, set environment variable directly:
```bash
# On Linux/Mac
export ANTHROPIC_API_KEY=sk-ant-...your-key...
python main.py

# On Windows
set ANTHROPIC_API_KEY=sk-ant-...your-key...
python main.py

# Or one-liner
ANTHROPIC_API_KEY=sk-ant-...your-key... python main.py
```

## How to Test

### Test 1: Verify API Usage
```bash
python main.py
```

Look for:
- `[INFO] Using Claude Haiku with API integration` ✓ (API working)
- OR `[INFO] ANTHROPIC_API_KEY not set - using deterministic fallback` (API not configured)

### Test 2: View API vs Fallback Difference
The app will show `[API]` or `[Fallback]` next to each conflict resolution:

**API Output (Claude Haiku):**
```
[Same-pet] [API] Confidence: 85.0%
Recommendation: reschedule_task_b
Rationale: Both tasks have equal Medium priority and are daily 
recurring activities for the same pet (Whiskers). Interactive 
playtime is slightly longer (20 min vs 15 min) and typically 
benefits from dedicated, uninterrupted attention...
```

**Fallback Output (Deterministic Rules):**
```
[Same-pet] [Fallback] Confidence: 70.0%
Recommendation: reschedule_task_b
Rationale: Task B is shorter; easier to reslot
```

### Test 3: Check Audit Log
```bash
python -c "import json; lines=open('agent_log.jsonl').readlines(); \
[print(json.dumps(json.loads(l),indent=2)) for l in lines[-3:]]"
```

Each entry shows:
- `source: "api"` or `"fallback"` - which path was used
- `confidence: 0.85` - LLM confidence score
- `rationale` - detailed explanation from Claude or fallback rules

### Test 4: Run Full Test Suite
```bash
pytest tests/ -v
```

Expected: 24 tests pass (5 agent tests + 19 core logic tests)

### Test 5: Try Streamlit UI
```bash
streamlit run app.py
```

Then navigate to http://localhost:8501 and add conflicts to see live resolutions.

## Troubleshooting

**Problem:** Still seeing "ANTHROPIC_API_KEY not set"

**Check 1:** Verify .env file format
```bash
cat .env
# Should show: ANTHROPIC_API_KEY=sk-ant-...
# NOT:         ANTHROPIC_API_KEY= sk-ant-... (with space)
```

**Check 2:** Verify package installed
```bash
pip list | grep anthropic
# Should show: anthropic    0.120.2 (or similar)
```

**Check 3:** Try setting env var directly
```bash
ANTHROPIC_API_KEY=sk-ant-...your-key... python main.py
```

If this works but `python main.py` doesn't, the .env file isn't being loaded properly.

## What the Hybrid Design Does

1. **On startup:**
   - Checks for `ANTHROPIC_API_KEY` environment variable
   - If found, creates Anthropic client → uses Claude Haiku API
   - If not found or import fails → falls back to deterministic rules

2. **For each conflict:**
   - Logs the result to `agent_log.jsonl` with source field
   - Same output format either way (ConflictSuggestion dataclass)
   - Confidence scores differ: API ≈ 0.85, Fallback ≈ 0.6-0.9

3. **Benefits:**
   - Works 100% offline without API key
   - Gracefully degrades if API unavailable
   - Audit trail shows which path was used
   - Easy to add new fallback rules

## Files Modified

- `main.py` - Added `load_dotenv()` to load environment variables
- `agent.py` - Hybrid API + fallback implementation
- `requirements.txt` - Added `anthropic>=0.40` and `python-dotenv>=1.0`
- `.env` - Created with your API key
