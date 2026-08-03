# PawPal AI Extension: Model Card & Reflection

## Summary

PawPal+ extends a pet-care task management system with an agentic conflict-resolution engine. The system uses a hybrid design: attempting Claude Haiku API calls for intelligent LLM-based suggestions, then gracefully falling back to deterministic rule-based heuristics if the API is unavailable. This reflects a deliberate **reliability tradeoff**: LLM reasoning for quality, deterministic rules for guaranteed availability.

---

## 1. Limitations & Biases

### API vs Fallback Quality Gap
- **API Path (Claude Haiku)**: Provides nuanced, context-aware reasoning. Considers subtle task attributes (owner notes, pet temperament preferences) encoded in `owner_preferences` dict.
- **Fallback Path**: Applies simple priority → duration → frequency rule chain. Cannot reason about custom constraints or domain subtleties.
- **Impact**: Users without an API key receive less sophisticated suggestions, but the system remains fully functional.

### English-Only Task Descriptions
The agent was trained on English-language pet-care examples. Task descriptions in other languages may receive lower-quality suggestions, particularly:
- Non-Latin scripts (Chinese, Arabic, etc.) may be tokenized poorly
- Domain-specific terminology in non-English (e.g., Brazilian-Portuguese pet breeds) could be misunderstood

### Deterministic Rule Bias
The fallback rule chain inherently prefers moving short, infrequent tasks. This may not reflect the true cost of rescheduling a one-time vet appointment vs. a daily feeding. The bias is **conservative** but not always optimal.

### Limited Conflict Scope
- **Same-pet conflicts**: Detected via pairwise O(n²) algorithm with deterministic rules
- **Cross-pet (owner-level) conflicts**: Detected via O(n log n) sweep algorithm
- **No cross-owner conflicts**: PawPal assumes a single owner per session, so conflicts across owners are not considered

---

## 2. Misuse Prevention

### Intended Use
- **Personal pet-care planning**: Alice manages her own pets' schedules
- **Conflict awareness**: System alerts to double-bookings and suggests resolutions
- **Scheduling optimization**: Helps users prioritize tasks intelligently

### Potential Misuse
1. **Automated farm/kennel scheduling**: Large-scale animal operations may assume the agent is more robust than it is. Fallback mode provides no liability. *Mitigation*: Documentation clearly states API-optional architecture.

2. **Veterinary medical decisions**: If a user misinterprets "reschedule_task_b" as "deprioritize the grooming" (when grooming was actually a medical necessity), harm could occur. *Mitigation*: Agent output is strictly advisory; UI shows rationale; high-stakes tasks remain user-controlled.

3. **Sensitive animal welfare scenarios**: The system does not know if a task represents emergency care vs. routine play. *Mitigation*: Agent confidently suggests only when priority/duration clearly differentiate; "keep_both" recommendation (confidence 0.4) surfaces ambiguous cases for human review.

---

## 3. Testing Surprises

### Finding 1: Frequency Rule Fragility
Initially, the frequency tiebreaker rule was inverted: "move the LESS frequent task" was coded as rescheduling the MORE frequent one. Fallback mode ran silently with wrong recommendations for ~5 hours of development. **Surprise**: Lack of API feedback masked a logic error.

**Solution**: (1) Added comprehensive unit tests for each rule, (2) Mocked the API to ensure fallback path is tested thoroughly, (3) Evaluation script runs 5 end-to-end scenarios so misrule pops out immediately.

### Finding 2: API Exception Handling Too Permissive
The first version caught only anthropic-specific exceptions, missing generic network errors and timeout exceptions. Test with a mocked client raising `Exception("timeout")` failed to fall back.

**Solution**: Widened exception handling to `(json.JSONDecodeError, KeyError, Exception)`, ensuring any API call failure triggers fallback. Trade-off: Generic `Exception` catch could hide bugs. Mitigation: explicit logging of fallback trigger in agent_log.jsonl.

### Finding 3: Confidence Scores Don't Correlate Perfectly with Quality
Agent was given confidence 0.9 for priority-based decisions and 0.4 for ties. Testing revealed that a "tie" scenario (equal priority, duration, frequency) can sometimes have a clear winner based on other factors (e.g., task description semantics). API produces confidence 0.6–0.8 even for heuristic ties; deterministic rules always hit 0.4.

**Insight**: Confidence score is a proxy for "how constrained was the decision", not "how likely is this right". Users should not rank suggestions by confidence alone.

---

## 4. AI Contributions: Helpful & Flawed

### Helpful: Claude Suggested the Hybrid Design

**Initial plan**: Implement only deterministic rules, claim "offline agent" as the stretch feature.

**Claude's suggestion** (after reviewing the rubric):
> "You need both algorithmic distinctiveness AND agentic reasoning. The hybrid design gives you both: the deterministic owner-level detection is pure algorithm (closing the documented gap), and the API path shows agentic loop (API → structured output → logging → fallback). If the API key is missing, you still have a fully functional offline agent."

**Outcome**: This reframe solved two problems at once—satisfying rubric requirements (3rd algorithmic feature, agentic loop, graceful failure) while keeping the system reliable. Confidence in this decision: **High**.

### Flawed: Over-Engineered Logging Format

**Claude's suggestion**: "Store conflict_id, source, recommendation, confidence, and raw_model_text in JSONL for full auditability."

**Reality**: The raw_model_text field adds 200+ bytes per entry and is rarely read. For a production system resolving thousands of conflicts daily, this bloats the log by 20%.

**What went right**: The `source` field was a great addition—it lets us track which path produced each suggestion, proving the hybrid design works.

**What went wrong**: `raw_model_text` was overkill. A simpler schema (timestamp, conflict_id, decision, confidence) would have sufficed. The full response is available in the model's output anyway.

**Lesson**: Not every suggested feature adds value; filtering by "what would a user actually use" helps.

---

## 5. Conclusion

PawPal+ demonstrates a **pragmatic AI extension**: it uses Claude for quality but fallback for reliability. The deterministic owner-level detection closes a real gap (per the existing reflection.md). Testing revealed that hybrid systems are trickier to validate than pure-API or pure-rule-based systems, but the payoff is a scheduler that works whether the user has an API key or not.

**Recommendation**: Treat this as a template for products that need AI-powered features but must degrade gracefully in offline or cost-constrained scenarios.
