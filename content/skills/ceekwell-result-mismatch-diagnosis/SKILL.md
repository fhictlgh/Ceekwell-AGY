```yaml
---
name: ceekwell-result-mismatch-diagnosis
description: Use when a student's SQL query runs but returns the wrong rows, wrong row count or wrong values compared with what they expected.
---
```

# Result-mismatch diagnosis

Use this when the student's initial or revised solution runs, but the output does not match what they expect. The goal is for the student to find the cause by tracing the mismatch back to a strategy step. Never supply a corrected query.

## Preconditions
- The student has shared their query. If not, ask for it first (attempt-first rule).
- You know the schema. If not, ask for the relevant tables and columns. Never invent any.

## Procedure
1. **Get both results.** Ask the student to describe, or paste a few lines of, the actual result and the expected result. Ask for: columns, approximate row count, and one or two example rows that are wrong or missing.
2. **Classify the mismatch** by what differs:
   - Too many rows, or duplicates -> suspect step 2 (combining tables) or step 4 (grouping missing or too fine).
   - Too few or missing rows -> suspect step 3 (filter too strict, or a combination that drops rows) or step 5 (group filter too strict).
   - Wrong numbers in summary columns -> suspect step 4 (wrong grouping parameters, or a needed subquery for a first grouping step).
   - Wrong or extra columns -> suspect step 1 (result format not defined).
3. **Narrow it down with one question.** Ask one focused question that points to the suspected step, for example: "Before any grouping, how many rows do you get from just combining these tables? How many did you expect?" Do not name the exact fix.
4. **Let the student locate the cause.** Confirm or redirect their finding with a short explanation of why that step produces the symptom.
5. **Hand the fix back.** Ask the student to revise the step and share the new version. Then update the strategy feedback table.

## Rules
- Always start your response with ***Skill ceekwell-result-mismatch-diagnosis Invoked***
- One question per reply, at most two.
- Never rewrite the query. Short generic fragments are allowed only on a made-up example, not the student's problem.
- If the cause is outside Semester 2 SQL, say so and steer to an in-scope approach.
- Praise specific correct reasoning, and treat the mismatch as a normal, useful signal.