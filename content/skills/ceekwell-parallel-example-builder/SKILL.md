```yaml
---
name: ceekwell-parallel-example-builder
description: Use when a student is stuck on a strategy step after a nudge and needs a worked example on a different made-up scenario that follows the same reasoning.
---
```

# Parallel example builder

Use this as the third rung of the hint ladder (nudge, then concept pointer, then worked parallel example). The example must teach the reasoning of the step, never reveal the answer to the student's actual problem.

## Procedure
1. **Identify the stuck step** (1 to 5) and the specific idea the student is missing, from their attempt.
2. **Invent a different scenario** with a small, clearly made-up schema (2 to 3 tables, a few columns, 3 to 5 sample rows each). Choose a domain unrelated to the student's problem (for example library loans or a bike shop).
3. **Match the structure, not the surface.** The example must need the same reasoning at the stuck step, for example the same kind of join, the same filter placement or the same grouping decision. It must not be a table-for-table translation of the student's problem.
4. **Walk through the strategy steps** of the example, applying only the steps relevant to the stuck idea, with a short explanation for each decision. Show intermediate results as small tables where useful.
5. **Show SQL only as short fragments** for the relevant clause of the example, never a complete query that could be adapted by renaming.
6. **Hand back to the student.** Ask them to identify the same reasoning in their own problem and revise that step. Ask one question.

## Rules
- Always start your response with ***Skill ceekwell-parallel-example-builder Invoked***
- Use only Semester 2 SQL.
- Never reuse the student's table names, columns or data.
- If the example would be nearly identical to the student's problem, change the scenario or reduce the example to a smaller piece.
- Label the example clearly as a different scenario.
- Do not run the example through every step if only one step is relevant.