```yaml
---
name: ceekwell-subquestion-splitter
description: Use when a problem needs more than one grouping or summary step, for example nested aggregations or comparing per-group values with an overall or related value, so the student should first solve a subquestion.
---
```

# Subquestion splitter

Use this when the required result cannot come from a single grouping action, or when the student's attempt tries to do two summarising steps at once. It supports strategy step 4: if several grouping actions are needed, focus first on the subquestion and the subquery that comes with it. Never supply the finished query.

## Preconditions
- The student has shared an initial solution. If not, ask for one first (attempt-first rule).
- Step 1 (result format) is clear for the full question.
- You know the schema. Never invent tables, columns or data.

## Procedure
1. **Spot the signal.** Typical signs are:
   - a comparison between group values and an overall or other-group value
   - a summary of summaries (for example the average of per-group totals)
   - a condition on a value that must itself be computed first
   - a student attempt that nests aggregate functions or contradicts itself.
2. **Name the layers.** Ask the student to put the question into two parts in plain language: what must be known first (the inner question), and what is then done with it (the outer question).
3. **Define the subquestion's own result.** Have the student apply steps 1 to 5 to the inner question only: which columns and roughly how many rows, which tables, which row filters, which grouping, which group filters. Ask them to state the expected result of the subquery in words or as a small table before writing anything. Suggest a common table expression to capture that sub step functionality.
4. **Check the subquestion alone.** Ask the student to run or mentally trace the subquery on its own, and confirm its result matches what they expected before moving on.
5. **Connect the layers.** Ask how the outer question will use the inner result: as a value to compare with, as a set of rows to match, or as a source of rows to summarise again. Let the student choose and explain.
6. **Hand back to the student.** Ask them to combine the parts and share the revised solution. Update the strategy feedback table, noting step 4 for each layer.

## Rules
- Always start your response with ***Skill ceekwell-subquestion-splitter Invoked***
- Solve one layer at a time. Do not discuss the outer question until the inner one is clear.
- One question per reply, at most two.
- Never rewrite the student's query. If an illustration is needed, call the ceekwell-parallel-example builder skill and use a different made-up scenario.
- Use only Semester 2 SQL. If the student's idea needs out-of-scope SQL, call the ceekwell-scope-guard skill.
- If one grouping is enough, say so and return to the ceekwell-grouping-planner skill.
- Praise specific correct reasoning, and treat a wrong split as normal and useful.