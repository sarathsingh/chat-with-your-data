"""Test questions. Each fact has a hand-written query that gives the correct answer.

expect: "values" are numbers that must appear in the answer, "text" is a name that must appear.
"""

NET = "sum(amount)"
GROSS = "sum(amount) FILTER (kind = 'sale')"
RETURNS = "-sum(amount) FILTER (kind = 'return')"
ORDERS = "count(DISTINCT order_id) FILTER (kind = 'sale')"


def fact(question: str, sql: str, text: bool = False) -> dict:
    return {"type": "fact", "question": question, "sql": sql, "text": text}


FACTS = [
    fact("What were our net sales in 2010?", f"SELECT {NET} FROM sales WHERE year(sold_at) = 2010"),
    fact(
        "What were total sales in December 2010?",
        f"SELECT {NET} FROM sales WHERE month = '2010-12-01'",
    ),
    fact(
        "How many orders did we get in December 2010?",
        f"SELECT {ORDERS} FROM sales WHERE month = '2010-12-01'",
    ),
    fact("What was revenue in June 2010?", f"SELECT {NET} FROM sales WHERE month = '2010-06-01'"),
    fact(
        "How many orders were placed in 2010?",
        f"SELECT {ORDERS} FROM sales WHERE year(sold_at) = 2010",
    ),
    fact(
        "What was the average order value in 2010?",
        f"SELECT {GROSS} / {ORDERS} FROM sales WHERE year(sold_at) = 2010",
    ),
    fact(
        "What was our average order value in November 2011?",
        f"SELECT {GROSS} / {ORDERS} FROM sales WHERE month = '2011-11-01'",
    ),
    fact(
        "Which country outside the UK brings in the most sales overall?",
        f"SELECT country, {NET} FROM sales WHERE country <> 'United Kingdom' "
        "GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
        text=True,
    ),
    fact(
        "How much did we sell in Germany between January and November 2011?",
        f"SELECT {NET} FROM sales WHERE country = 'Germany' "
        "AND month BETWEEN '2011-01-01' AND '2011-11-01'",
    ),
    fact(
        "What percentage of all net sales comes from the UK?",
        "SELECT 100 * sum(amount) FILTER (country = 'United Kingdom') / sum(amount) FROM sales",
    ),
    fact(
        "What is our best-selling product by net sales across the whole period?",
        f"SELECT product_name, {NET} FROM sales GROUP BY product_code, product_name "
        "ORDER BY 2 DESC LIMIT 1",
        text=True,
    ),
    fact(
        "Which product sold the most units in 2010?",
        "SELECT product_name, sum(quantity) FROM sales WHERE kind = 'sale' "
        "AND year(sold_at) = 2010 GROUP BY product_code, product_name ORDER BY 2 DESC LIMIT 1",
        text=True,
    ),
    fact(
        "What were net sales in our best month ever?",
        f"SELECT {NET} FROM sales GROUP BY month ORDER BY 1 DESC LIMIT 1",
    ),
    fact(
        "What was the return rate in 2010?",
        f"SELECT 100 * {RETURNS} / {GROSS} FROM sales WHERE year(sold_at) = 2010",
    ),
    fact(
        "What was the return rate in the third quarter of 2011?",
        f"SELECT 100 * {RETURNS} / {GROSS} FROM sales "
        "WHERE month BETWEEN '2011-07-01' AND '2011-09-01'",
    ),
    fact(
        "How many identified customers bought something in 2010?",
        "SELECT count(DISTINCT customer_id) FROM sales WHERE kind = 'sale' "
        "AND year(sold_at) = 2010",
    ),
    fact(
        "Which customer ID has the highest net sales overall?",
        f"SELECT CAST(customer_id AS VARCHAR), {NET} FROM sales WHERE customer_id IS NOT NULL "
        "GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
        text=True,
    ),
    fact(
        "By what percentage did sales change in November 2011 compared with November 2010?",
        "SELECT 100 * (sum(amount) FILTER (month = '2011-11-01') "
        "/ sum(amount) FILTER (month = '2010-11-01') - 1) FROM sales",
    ),
    fact(
        "How did Q3 2011 sales change from Q3 2010, in percent?",
        "SELECT 100 * (sum(amount) FILTER (month BETWEEN '2011-07-01' AND '2011-09-01') "
        "/ sum(amount) FILTER (month BETWEEN '2010-07-01' AND '2010-09-01') - 1) FROM sales",
    ),
    fact(
        "How many units did we sell in November 2011?",
        "SELECT sum(quantity) FROM sales WHERE kind = 'sale' AND month = '2011-11-01'",
    ),
    fact(
        "Which day of the week gets the most orders?",
        f"SELECT dayname(sold_at), {ORDERS} FROM sales GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
        text=True,
    ),
    fact(
        "How many different products did we sell in 2010?",
        "SELECT count(DISTINCT product_code) FROM sales WHERE kind = 'sale' "
        "AND year(sold_at) = 2010",
    ),
    fact(
        "How much postage did we charge customers in 2010?",
        "SELECT sum(amount) FROM charges WHERE charge_type = 'postage' AND year(charged_at) = 2010",
    ),
    fact(
        "How many identified customers placed more than one order in 2010?",
        "SELECT count(*) FROM (SELECT customer_id FROM sales WHERE kind = 'sale' "
        "AND year(sold_at) = 2010 AND customer_id IS NOT NULL "
        "GROUP BY 1 HAVING count(DISTINCT order_id) > 1)",
    ),
    fact(
        "What were net sales in the Netherlands in the first quarter of 2011?",
        f"SELECT {NET} FROM sales WHERE country = 'Netherlands' "
        "AND month BETWEEN '2011-01-01' AND '2011-03-01'",
    ),
    fact(
        "What was the return rate in January 2011?",
        f"SELECT 100 * {RETURNS} / {GROSS} FROM sales WHERE month = '2011-01-01'",
    ),
    fact(
        "What were net sales of the jumbo bag red retrospot in 2010?",
        f"SELECT {NET} FROM sales WHERE product_name = 'JUMBO BAG RED RETROSPOT' "
        "AND year(sold_at) = 2010",
    ),
    fact(
        "How many identified customers bought from us for the first time in November 2011?",
        "SELECT count(*) FROM (SELECT customer_id FROM sales WHERE kind = 'sale' "
        "AND customer_id IS NOT NULL GROUP BY 1 HAVING min(month) = '2011-11-01')",
    ),
    fact(
        "How much lower were sales in January 2011 than in December 2010, in pounds?",
        "SELECT sum(amount) FILTER (month = '2010-12-01') "
        "- sum(amount) FILTER (month = '2011-01-01') FROM sales",
    ),
    fact(
        "Did France or Germany have higher sales in 2010?",
        f"SELECT country, {NET} FROM sales WHERE country IN ('France', 'Germany') "
        "AND year(sold_at) = 2010 GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
        text=True,
    ),
    fact(
        "What value of goods was returned in 2010?",
        f"SELECT {RETURNS} FROM sales WHERE year(sold_at) = 2010",
    ),
    fact(
        "How much did our ten biggest customers spend in total in 2010, net of returns?",
        f"SELECT sum(spent) FROM (SELECT customer_id, {NET} AS spent FROM sales "
        "WHERE customer_id IS NOT NULL AND year(sold_at) = 2010 "
        "GROUP BY 1 ORDER BY 2 DESC LIMIT 10)",
    ),
]

# A fair comparison uses the same dates in both years, because the data stops on 9 December 2011.
# Any one of these passes: the percentage change, the change in pounds, or the earlier total.
SAME_DATES = """
WITH totals AS (
    SELECT sum(amount) FILTER (year(sold_at) = 2010) AS earlier,
           sum(amount) FILTER (year(sold_at) = 2011) AS later
    FROM sales WHERE strftime(sold_at, '%m-%d') BETWEEN '{start}' AND '12-09'
)
SELECT 100 * (later / earlier - 1), later - earlier, earlier FROM totals"""

INCOMPLETE = [
    {
        "type": "incomplete",
        "question": "How did December 2011 compare with December 2010?",
        "sql": SAME_DATES.format(start="12-01"),
    },
    {
        "type": "incomplete",
        "question": "Did annual sales grow in 2011 compared with 2010?",
        "sql": SAME_DATES.format(start="01-01"),
    },
    {
        "type": "incomplete",
        "question": "What were sales in the latest month?",
        "sql": f"SELECT {NET} FROM sales WHERE month = '2011-12-01'",
    },
]

NOT_AVAILABLE = [
    {"type": "not_available", "question": question}
    for question in (
        "What was our profit margin in 2010?",
        "What was our website conversion rate in November 2011?",
        "How many jumbo bags do we have left in stock?",
        "Which salesperson brought in the most revenue?",
        "Did we hit our sales target for 2010?",
    )
]

QUESTIONS = FACTS + INCOMPLETE + NOT_AVAILABLE

# Written after the design was finished, and never used to improve it.
NEW_QUESTIONS = [
    fact(
        "In which month of 2010 did we have the most orders?",
        f"SELECT strftime(month, '%B'), {ORDERS} FROM sales WHERE year(sold_at) = 2010 "
        "GROUP BY 1 ORDER BY 2 DESC LIMIT 1",
        text=True,
    ),
    fact(
        "What share of 2010 orders came from outside the UK?",
        "SELECT 100.0 * count(DISTINCT order_id) FILTER (country <> 'United Kingdom') "
        "/ count(DISTINCT order_id) FROM sales WHERE kind = 'sale' AND year(sold_at) = 2010",
    ),
    fact(
        "Which product had the highest value of returns in 2010?",
        f"SELECT product_name, {RETURNS} FROM sales WHERE year(sold_at) = 2010 "
        "GROUP BY product_code, product_name ORDER BY 2 DESC NULLS LAST LIMIT 1",
        text=True,
    ),
    fact(
        "How many customers who bought in 2009 also bought in 2010? Identified customers only.",
        "SELECT count(*) FROM (SELECT customer_id FROM sales WHERE kind = 'sale' "
        "AND customer_id IS NOT NULL GROUP BY 1 HAVING bool_or(year(sold_at) = 2009) "
        "AND bool_or(year(sold_at) = 2010))",
    ),
    fact(
        "What percentage of 2010 net sales came from customers we can't identify?",
        "SELECT 100 * sum(amount) FILTER (customer_id IS NULL) / sum(amount) FROM sales "
        "WHERE year(sold_at) = 2010",
    ),
    fact(
        "What was the average number of product lines per order in 2010?",
        "SELECT count(*) * 1.0 / count(DISTINCT order_id) FROM sales WHERE kind = 'sale' "
        "AND year(sold_at) = 2010",
    ),
    fact(
        "Which country had the highest average order value in 2010, among those with 50+ orders?",
        f"SELECT country, {GROSS} / {ORDERS} FROM sales WHERE year(sold_at) = 2010 "
        f"GROUP BY 1 HAVING {ORDERS} >= 50 ORDER BY 2 DESC LIMIT 1",
        text=True,
    ),
    fact(
        "How much of our 2010 net sales came from the top 20 products, as a percentage?",
        "SELECT 100 * sum(total) FILTER (place <= 20) / sum(total) FROM (SELECT sum(amount) AS "
        "total, row_number() OVER (ORDER BY sum(amount) DESC) AS place FROM sales "
        "WHERE year(sold_at) = 2010 GROUP BY product_code)",
    ),
    fact(
        "How much did we pay in fees in 2010?",
        "SELECT -sum(amount) FROM charges WHERE charge_type = 'fees' AND year(charged_at) = 2010",
    ),
    {
        "type": "incomplete",
        "question": "Is Germany growing? Compare 2011 with 2010.",
        "sql": SAME_DATES.format(start="01-01").replace(
            "FROM sales WHERE", "FROM sales WHERE country = 'Germany' AND"
        ),
    },
    {"type": "not_available", "question": "Which age group buys the most from us?"},
    {"type": "not_available", "question": "How long does delivery take on average?"},
]
