# Basic SELECT and SQL Functions

1. [SR] What is the total amount of results?
1. [SR] What is the total amount of sufficient results (result >= 5.5) ?
1. [SR] How many students had a result for course DBS21 in quarter 201901?
1. [SR] What is average result for course DBS21 in quarter 201901? Round the average to 2 decimals
1. [SR] What is the amount of insufficient results for course DBS21 in quarter 201901?
1. [SR] Which students had a result in quarter 201901?
1. [SR] How many students had a result in quarter 201901?
1. [SR] How many students had a result between 5.5 and 6.5 (limits included) for the course DBS21 in quarter 201803 or 201901?
1. [SR] What is the average result for course ICB21 in 2018? Round the average to 1 decimal.
1. [CS] Which orders have been delivered in February 2017?
1. [CS] How many orders from 2018 have been paid within at most 10 days?
1. [CS] What is the largest used pay term?
1. [CS] What is the date of the most recent order? Use the following date format: “Thursday 26 December 2019”
1. [CS] What are the postal codes (without house numbers) of the customers from Eindhoven? 
1. [CS] How many orders from 2019 have been delivered in a weekend?

# Aggregations

16. [SR] How many results are available per quarter from students with a ‘HAVO’ education?
16. [SR] Which quarter(s) have more than 4 results from students with a ‘HAVO’ education?
16. [SR] Which courses have more than 3 insufficient results in quarter 201901?
16. [SR] What is the average result per student in quarter 201901? Only take students into account that have more than one result in quarter 201901
16. [SR] Which students have passed (result >= 5.5) for at least 3 courses? Provide the studentno and the eduction
16. [SR] Which students have more than 2 results for the course DBS21?
16. [SR] Which students have never scored a result of 4.5 or higher for the course DBS21? Also include students that have no results for DBS21
16. **[**SR] Which students have passed for DBS21 in two times? 
16. [SR] How many insufficient results are available per education per course in quarter 201901?
16. [SR] How many students per quarter per education have a result?
16. [SR] What is the average result per course per year of the students with a ‘HAVO’ education, rounded to 1 decimal?
16. [CS] How many orders per year have been delivered within at most 3 days?
16. [CS] In which years have orders on average been delivered within at most 4 days?
16. [CS] Which customers have placed more than 15 orders in 2019?
16. [CS] How many customers per salesrep have placed an order in the third quarter of 2019?

# Joins

31. [CS] Which biological products (catcode = ‘bio’) have been ordered by customer ‘Jansen’ in 2019? Give the product descriptions
31. [CS] What is the average payment term per city?
31. [CS] Give the amount of customers per salesregion
31. [CS] What is the average payment term per salesregion? 
31. [CS] What is the total turnover? Format the result with a €-sign. Assumption: turnover is achieved at payment
31. [CS] What is the total order amount per order?
31. [CS] What is the total turnover per month?
31. [CS] What is the total order amount per customer in August 2019?
31. [PO] Give the department name and the name of the manager of all departments
31. [PO] Give the name of all employees together with the name of the department that the employee is managing and the number of projects that the employee is leading.
31. [PO] Give the project name, the parent project name and the total amount of assigned hours for all projects. 
31. [PO] Which projects have a subproject that ended after the enddate of the (main) project?
31. [PO] For all employees, give the employee name and the name of his/her department manager. 
31. [PO] What is the amount of required hours and the total amount of assigned hours per task?

# Views and Common Table Expressions

45. [SR] Create a view for the complete results table with an additional column ‘gsu’ with the values G (for ‘good’), S (for ‘sufficient’), I (for ‘insufficient’) and NO (for ‘no result), (I: result < 5.5, G: result >= 7.5, NO: no results)
45. [SR] What is the amount of results per G/S/I/NO category?
45. [SR] What is the amount of results per G/S/I/NO category for course DBS21 in quarter 201901?
45. [SR] What is the amount of results per education category per G/S/I/NO category for course DBS21 in quarter 201901?
45. [SR] How many results do students, that have passed for course db21, on average have per education category for course dbs21? Create a solution with CTE and a solution without CTE
45. [SR] How many students per education category have passed for course DBS21 in 1 time?
45. [SR] What is the percentage of insuffcient results for course DBS21 in quarter 201901? (format the output with a ‘%’ sign)
45. [SR] What percentage of results in quarter 201901 is for course DBS21?
45. [SR] What is the percentage of results per G/S/I/NO category for course DBS21 in quarter 201901?
45. [CS] What is the average order amount in August 2018? Create a solution with CTE and a solution without CTE
45. [CS] What is the average order amount of customers from Helmond? 
45. [CS] How many customers per salesregion have placed more than 40 orders in that salesregion? Create a solution with CTE and a solution without CTE
45. [CS] What is the percentage of customers per salesregion? 
45. [CS] What percentage of the orders in Helmond is not paid within at most 10 days?
45. [CS] What percentage of deliveries in August 2019 has not yet been paid?

# (Correlated) subqueries

60. [SR] How many students have a result in quarter 201901 but not in quarter 201803?
60. [SR] How many students have a result for course in DBS21 in quarter 201901 where this result was not their first result for DBS21?
60. [SR] Which students haven’t scored more than one insufficient result in any quarter?
60. [SR] Which students have a result for course ICB21 that is below the average ICB21 result of that quarter?
60. [SR] Which students have passed more courses in quarter 201803 than in 201901?
60. [SR] What are the percentages of G/S/I/NO results per education category for course DBS21 in quarter 201901?
60. [CS] Which customers have a larger total sales amount in August 2019 than in September 2019?
60. [CS] How many sales representatives have sold more products in 2019 than in 2018?
60. [CS] In which year(s) has the sales volume been higher than in the year before? (Give a solution with CTE and a solution without CTE)
60. [CS] Determine for each year the month with the highest sales

# Mixed exercises

70. [SR] How many students have more than 2 results for course DBS21?
70. [SR] How many students per education category have passed for course DBS21 in 1 time?
70. [CS] What percentage of the paid orders has been paid within at most 10 days?
70. [CS] How many customers have a total order amount of at least 1000 Euros in August 2019?
70. [CS] What percentage of the deliveries per city has not been paid within at most 10 days?
70. [CS] What percentage of the deliveries per salesregion per month has not been paid within at most 10 days?
70. [CS] What is the highest order amount per customer?
70. [CS] What is the amount of orders per salesrep per salesregion per month in 2018? Provide the results in descending order of the amount of orders.
70. [CS] What is the achieved turnover per employee per salesregion per month? Sort on descending turnover
70. [CS] Which salesregions achieved a larger turnover in August 2018 than in September 2018?
70. [CS] Which salesreps achieved a turnover of at least 600 Euros in at least two different salesregions during the third quarter of 2018? 
70. [CS] Salesreps, that have achieved a higher turnover in 2019 than in 2018, receive a bonus of 5% of their 2019-turnover. Calculate the bonus amount that needs to be paid per salesrep
70. [CS] How many salesreps have sold more products in 2019 than salesrep ‘Herman’? 
70. [CS] What percentage of the orders only contains products with a price higher than 20 Euro?
70. [CS] Of which productcategories have at least 3 products been delivered in August 2019 to at least 2 different customers from Helmond? 