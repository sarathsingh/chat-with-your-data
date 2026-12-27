"""These tests use small made-up data and a scripted model, so they need no API key."""

import asyncio
import json
from datetime import datetime

import pandas as pd
import pytest
from agents import Model, ModelResponse, Usage
from openai.types.responses import (
    ResponseFunctionToolCall,
    ResponseOutputMessage,
    ResponseOutputText,
)

from data_agent.analyst import Analyst, Chart, valid_chart
from data_agent.config import Settings
from data_agent.coverage import needs_same_dates, needs_warning
from data_agent.database import MAX_ROWS, Database, QueryError, QueryResult, build
from data_agent.numbers import unsupported

SETTINGS = Settings(None, "unused", "model")
OLD, NEW = "Year 2009-2010", "Year 2010-2011"


@pytest.fixture(scope="module")
def database(tmp_path_factory) -> Database:
    folder = tmp_path_factory.mktemp("data")
    day = datetime(2010, 12, 1, 9)
    rows = [
        # invoice, code, description, quantity, date, price, customer, country, file
        ("1", "85123A", "WHITE HEART", 10, day, 2.5, 1, "United Kingdom", OLD),
        ("1", "85123A", "WHITE HEART", 10, day, 2.5, 1, "United Kingdom", NEW),  # same invoice
        ("2", "85123a", "WHITE HEART", 4, datetime(2011, 1, 5), 2.5, 2, "EIRE", NEW),
        ("C3", "85123A", "white heart?", -2, datetime(2011, 1, 6), 2.5, 2, "EIRE", NEW),
        ("4", "POST", "POSTAGE", 1, datetime(2011, 1, 7), 18.0, 2, "EIRE", NEW),
        ("5", "85123A", "damaged", -50, datetime(2011, 1, 8), 0.0, None, "United Kingdom", NEW),
        ("6", "TEST001", "This is a test", 5, datetime(2011, 1, 9), 4.5, 1, "France", NEW),
    ]
    names = (
        "invoice stock_code description quantity invoice_date price customer_id country source_file"
    )
    table = pd.DataFrame(rows, columns=names.split())
    table["customer_id"] = table["customer_id"].astype("Int64")
    source = folder / "source.parquet"
    table.to_parquet(source)
    return Database(build("clean", folder, source))


def one(database, sql):
    return database.query(sql)[0].iloc[0].tolist()


def test_clean_layer_applies_every_rule(database):
    # The repeated invoice counts once; postage, the write-off and the test product are not sales.
    totals = "SELECT sum(amount), count(*), count(DISTINCT product_name) FROM sales"
    assert one(database, totals) == [30.0, 3, 1]
    assert one(database, "SELECT sum(amount) FROM sales WHERE country = 'Ireland'") == [5.0]
    assert one(database, "SELECT charge_type, amount FROM charges") == ["postage", 18.0]


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE sales",
        "SELECT 1; DROP TABLE sales",
        "COPY sales TO 'out.csv'",
        "ATTACH 'other.db'",
        "SET memory_limit = '9GB'",
        "SELECT * FROM read_text('pyproject.toml')",
        "SELECT * FROM 'pyproject.toml'",
        "not sql",
        "SELECT 1 AS a, 2 AS a",
    ],
)
def test_unsafe_or_broken_queries_are_refused(database, sql):
    with pytest.raises(QueryError):
        database.query(sql)
    assert one(database, "SELECT count(*) FROM sales") == [3]


def test_results_are_complete_and_limited(database):
    # Grouped results once came back with rows silently missing.
    sql = "SELECT i % 1500 AS g, count(*) AS n FROM range(300000) t(i) GROUP BY 1"
    rows, truncated = database.query(sql)
    assert (len(rows), rows["n"].sum(), truncated) == (1500, 300000, False)
    rows, truncated = database.query("SELECT * FROM range(5000)")
    assert (len(rows), truncated) == (MAX_ROWS, True)


TABLE = pd.DataFrame({"name": ["PACK OF 72 CASES"], "total": [1234567.89], "change": [-0.0147]})


@pytest.mark.parametrize(
    "answer",
    [
        "Sales were £1,234,567.89.",
        "Sales were about £1.2 million, or £1,235k.",
        "Sales fell by 1.5% (1.47%) in November 2010.",
        "PACK OF 72 CASES was one of the top 5 on 9 December 2011.",
        "From 2010-12-01 to the 23rd.",
        "You asked about £500.",
    ],
)
def test_numbers_from_results_are_accepted(answer):
    assert unsupported(answer, "Is it over £500?", [TABLE]) == []


@pytest.mark.parametrize(
    ("answer", "found"),
    [
        ("Sales were £1,234,999.", ["£1,234,999"]),
        ("Sales were £1.3 million.", ["£1.3 million"]),
        ("Sales fell by 2.5%.", ["2.5%"]),
        ("There were 847 orders.", ["847"]),
    ],
)
def test_invented_numbers_are_caught(answer, found):
    assert unsupported(answer, "How are sales?", [TABLE]) == found


@pytest.mark.parametrize(
    ("question", "answer", "expected"),
    [
        ("Did sales grow in 2011?", "Yes.", True),
        ("Sales in the latest month?", "In December 2011, £5.", True),
        ("Q4 2011 sales?", "£5.", True),
        ("Did sales grow in 2011?", "2011 is incomplete, so I compared the same dates.", False),
        ("Q3 2011 and November 2011?", "£5 in the first half of 2011.", False),
        ("Sales in 2010?", "£5.", False),
    ],
)
def test_unfinished_month_warning(question, answer, expected):
    assert needs_warning(question, answer) is expected


@pytest.mark.parametrize(
    ("question", "query", "expected"),
    [
        ("Did sales grow in 2011 compared with 2010?", "WHERE year(sold_at) = 2011", True),
        ("December 2011 against December 2010?", "WHERE month = '2010-12-01'", True),
        ("Did sales grow in 2011 compared with 2010?", "WHERE comparable", False),
        ("November 2011 against November 2010?", "WHERE month = '2010-11-01'", False),
        ("Sales in 2010?", "WHERE year(sold_at) = 2010", False),
        ("What was year on year growth?", "WHERE year(sold_at) = 2011", True),
        ("How did sales change month by month?", "GROUP BY month", False),
    ],
)
def test_unfair_comparison_is_found_in_the_query_not_the_wording(question, query, expected):
    claim = "This compares the same dates in 2010 and 2011."
    assert needs_same_dates(question, claim, [query]) is expected


def test_chart_must_use_a_real_numeric_column():
    query = QueryResult("Q1", "", "", pd.DataFrame({"month": ["a", "b"], "amount": [1.0, 2.0]}))
    good = Chart(query_id="Q1", kind="bar", x="month", y="amount")
    assert valid_chart(good, [query]) == good
    assert valid_chart(good.model_copy(update={"y": "month"}), [query]) is None
    assert valid_chart(good.model_copy(update={"query_id": "Q9"}), [query]) is None


class ScriptedModel(Model):
    """Plays back prepared steps: a query to run, or a final answer."""

    def __init__(self, *steps):
        self.steps, self.inputs = list(steps), []

    async def get_response(self, system_instructions, input, *args, **kwargs):
        self.inputs.append(json.dumps(input, default=str))
        kind, content = self.steps.pop(0)
        if kind == "sql":
            item = ResponseFunctionToolCall(
                type="function_call",
                call_id=f"call{len(self.inputs)}",
                name="run_query",
                arguments=json.dumps({"sql": content, "purpose": "test"}),
            )
        else:
            body = {"status": "answered", "answer": content, "assumptions": [], "chart": None}
            text = ResponseOutputText(type="output_text", text=json.dumps(body), annotations=[])
            item = ResponseOutputMessage(
                id="m", type="message", role="assistant", status="completed", content=[text]
            )
        return ModelResponse(output=[item], usage=Usage(), response_id=None)

    def stream_response(self, *args, **kwargs):
        raise NotImplementedError


def ask(database, question, *steps):
    model = ScriptedModel(*steps)
    reply = asyncio.run(Analyst(database, SETTINGS, model=model).answer(question))
    return reply, model


TOTAL = ("sql", "SELECT sum(amount) AS total FROM sales")


def test_agent_recovers_from_a_failed_query(database):
    wrong = ("sql", "SELECT sum(amout) FROM sales")
    reply, model = ask(database, "Total sales?", wrong, TOTAL, ("answer", "Sales were £30.00."))
    assert (reply.text, reply.retried, len(reply.failed_queries)) == (
        "Sales were £30.00.",
        False,
        1,
    )
    assert "Query failed" in model.inputs[1]


def test_invented_number_triggers_a_retry_then_a_warning(database):
    bad = ("answer", "Sales were £99.00.")
    fixed, model = ask(database, "Total sales?", TOTAL, bad, ("answer", "Sales were £30.00."))
    assert (fixed.text, fixed.retried, fixed.unsupported_numbers) == (
        "Sales were £30.00.",
        True,
        [],
    )
    assert "£99.00" in json.loads(model.inputs[2])[-1]["content"]
    stuck, _ = ask(database, "Total sales?", TOTAL, bad, bad)
    assert stuck.unsupported_numbers == ["£99.00"]


def test_unfinished_year_is_always_flagged(database):
    silent = ("answer", "Sales were £30.00.")
    reply, _ = ask(database, "What were sales in 2011?", TOTAL, silent, silent)
    assert len(reply.assumptions) == 1
    assert "December 2011 covers only the 1st to the 9th" in reply.assumptions[0]


def test_unfair_comparison_triggers_a_new_query(database):
    fair = ("sql", "SELECT sum(amount) AS total FROM sales WHERE comparable")
    first = ("answer", "2011 is incomplete, but sales were £30.00 on the same dates in 2010.")
    question = "How does 2011 compare with 2010?"
    reply, model = ask(database, question, TOTAL, first, fair, first)
    assert "WHERE comparable" in json.loads(model.inputs[2])[-1]["content"]
    assert (reply.retried, len(reply.queries), reply.assumptions) == (True, 2, [])
