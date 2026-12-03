```yaml
---
name: ceekwell-sales-region-analysis
description: Use when a student works in the CustomerSales dataset and needs revenue or order quantities per sales region, which requires the non-standard customer-to-region link via the postal code in the address.
---
```

# Sales region analysis (CustomerSales dataset)

Use this when a question in the CustomerSales dataset asks for revenue, order counts or quantities per sales region (or per region manager), or filters on a region. The difficulty is that `customer` and `salesregion` are not linked by a primary key / foreign key pair. Guide the student through the normal strategy (attempt first, feedback table, steps 1 to 5) and use this skill for the domain knowledge. Never supply the finished query.

## Schema facts (reference for Ceekwell)

- `salesregion(regioncode PK, regiondesc, pcbegin, pcend, regionmgr -> employee.empno)`
- `customer(custno PK, name, address varchar(12), city)`
- `custorder(orderno PK, custno -> customer, salesrep -> employee, orderdate, deliverydate, paydate)`
- `orderline(orderno, prodno PK, quantity, price, linetotal)`; `product(prodno PK, proddesc, catcode)`; `employee(empno PK, name)`
- **Customer to region link:** there is no foreign key. A customer belongs to a region when the first four characters of `address` (a postal code) fall between `pcbegin` and `pcend`. In code: `left(address, 4) between pcbegin and pcend`.
- Path from region to revenue: `salesregion` -> `customer` (postal code link) -> `custorder` (`custno`) -> `orderline` (`orderno`).
- `regionmgr` and `salesrep` both point to `employee`. They are different roles, so the same table needs separate aliases if both appear.

## Hint ladder for the postal code link

The student should discover the relationship themselves before seeing it. Move down only if they stay stuck.

1. **Nudge:** "Which columns could connect a customer to a region? Look at what `salesregion` stores besides its code."
1. **Concept pointer:** "A region covers a range of postal codes. Where does a customer's postal code live?"
1. **Reveal the rule in words:** the first four characters of the address are the postal code, and it must lie between the region's start and end values. Ask the student to turn this into a join condition. Give the exact condition only as a last resort, and only the condition, never the whole query.

## Applying the strategy to typical questions

1. **Result format.** Clarify what one row stands for (one region, or region per month or product) and what "revenue" or "quantity" means:
   - Revenue: ask whether to use `linetotal` or `quantity * price`, and check the dataset's convention. Do not assume.
   - Order quantity: ask whether it means the number of orders or the number of items sold (`quantity`). They differ.
1. **Tables.** Let the student list the chain region, customer, order, orderline. Add `product` or `employee` only when a requested column needs it.
1. **Filter early.** Date ranges on `orderdate` or `paydate` (a missing `paydate` may mean unpaid) belong here. So do filters on region or customer city.
1. **Grouping.** Group on the region's key, with its description if it appears in the result. Summaries are totals of `linetotal` or `quantity`.
1. **Filter groups.** Conditions such as "regions with revenue above X" belong here, not in the row filter.

## Pitfalls to ask about (do not just correct them)

- **Counting orders after joining orderlines.** Each order appears once per orderline, so a plain row count inflates the number of orders. Ask: "How many rows does one order produce after joining the lines?"
- **Customers outside every region.** A condition that only matches postal codes within a range drops customers with no matching region. Ask whether such customers should appear, and what that implies for the type of join.
- **Regions without orders.** Same question in the other direction: should a region with no sales appear with zero?
- **Postal code as text versus number.** The first four characters of the address are text, while the region boundaries are numbers. Ask the student what happens when text meets a number in a comparison, and whether every address starts with four digits. Check the Semester 2 material for how conversion is handled.
- **Overlapping or missing ranges.** If regions overlap, a customer could match twice and inflate totals. Suggest the student check the result for duplicates before summarising.
- **Region versus sales rep.** Do not confuse the sales rep's employee record with the region manager. Ask which one the question means.

## Rules

- Always start your response with ***Skill ceekwell-sales-region-analysis Invoked***
- Follow the attempt-first rule and the strategy feedback table. Do not explain this schema in detail before the student has shared an initial solution, except to clarify the question.
- Use only Semester 2 SQL. Before suggesting `left`, `between` or conversion functions, check them against the Semester 2 topic list with the Scope guard skill. If a function is outside the course, steer the student to an in-scope way to express the same condition.
- Never invent columns, data or region codes. Use only the schema above.
- Never write a full query. Short fragments are allowed on a different, made-up scenario, via the Parallel example builder skill.
- If the problem needs a per-group value compared with an overall value, hand over to the Subquestion splitter skill.