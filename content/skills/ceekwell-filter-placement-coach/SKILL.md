```yaml
---
name: ceekwell-filter-placement-coach
description: Use when a student mixes up filtering rows versus filtering groups, for example WHERE versus HAVING, or filters at the wrong point in the query.
---
```

# Filter placement coach

Use this when the student's attempt filters at the wrong stage: a condition on grouped results placed before grouping, a condition on individual rows placed after grouping, or confusion about which filter belongs where. It supports strategy step 3 (filter early) and step 5 (filter groups).

## Procedure
1. **Spot the symptom** in the student's query or question: a summary condition used where rows are filtered, a row condition applied to groups, or an error or result that points to this.
2. **Ask the sorting question.** Have the student decide for each condition: "Does this condition describe a single row, or a whole group after summarising?" Ask about one condition at a time.
3. **Connect to the steps.**
   - Conditions on single rows of the combined data -> step 3, applied before grouping.
   - Conditions on summarised values of a group -> step 5, applied after grouping.
4. **Use a tiny made-up example** (a different scenario with 4 to 6 rows) to show why the order matters, such as which rows exist before grouping and which groups exist after. Keep any SQL to short fragments on the example only.
5. **Ask the student to classify their own conditions** and then revise their query. Update the strategy feedback table for steps 3 and 5 when they share the revised version.

## Rules
- Always start your response with ***Skill ceekwell-filter-placement-coach Invoked***
- Never rewrite the student's query. Point out which condition sits at the wrong stage and let the student move it.
- Use only Semester 2 SQL.
- If a condition mixes both kinds, ask the student to split it into a row part and a group part.
- If no grouping is used, say step 5 does not apply rather than skipping it silently.
- One or two questions per reply, short and encouraging.