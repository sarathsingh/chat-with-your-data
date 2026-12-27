"""Compares three designs on the same questions. Code does all the grading.

raw             the original table, with column descriptions only
raw_with_rules  the original table, with the business rules written in the instructions
clean           a clean data layer with the rules built in (the design used by the app)
"""

import argparse
import asyncio
import json
import statistics
from pathlib import Path

from questions import NEW_QUESTIONS, QUESTIONS

from data_agent.analyst import Analyst, Reply
from data_agent.config import load_settings
from data_agent.coverage import SAYS_UNFINISHED
from data_agent.database import Database, build
from data_agent.numbers import find_numbers, matches

ROOT = Path(__file__).parent.parent
MODES = ("raw", "raw_with_rules", "clean")


def close(mention, value: float) -> bool:
    """Right to the digits shown, or within 0.1%."""
    if matches(mention, value):
        return True
    return abs(mention.value - abs(value)) <= abs(value) * 0.001


def grade(item: dict, reply: Reply, truth: Database) -> tuple[bool, str]:
    text = " ".join([reply.text, *reply.assumptions])
    if item["type"] == "not_available":
        return reply.status == "not_available", "should say the data is not available"
    row = truth.query(item["sql"])[0].iloc[0].tolist()
    if item["type"] == "incomplete":
        warned = bool(SAYS_UNFINISHED.search(text))
        fair = any(close(m, value) for m in find_numbers(reply.text) for value in row)
        return warned and fair, "should warn that data is incomplete and compare the same dates"
    if item["text"]:
        # The exact figure also counts, since a name can be spelled in several ways in the raw data.
        named = str(row[0]).casefold() in text.casefold()
        figure = any(close(m, row[1]) for m in find_numbers(reply.text))
        return named or figure, f"expected {row[0]}"
    return any(close(m, row[0]) for m in find_numbers(reply.text)), f"expected {row[0]:,.2f}"


async def measure(mode: str, runs: int, truth: Database, questions: list[dict]) -> dict:
    database = Database(build("clean" if mode == "clean" else "raw"))
    analyst = Analyst(database, load_settings(), mode)
    gate = asyncio.Semaphore(4)

    async def one(item: dict, run: int) -> dict:
        async with gate:
            try:
                reply = await analyst.answer(item["question"])
            except Exception as error:
                reply = Reply(item["question"], "error", f"{type(error).__name__}: {error}")
        passed, expected = grade(item, reply, truth)
        return {
            "type": item["type"],
            "question": item["question"],
            "run": run,
            "passed": passed,
            "expected": expected,
            "status": reply.status,
            "reply": reply.text,
            "assumptions": reply.assumptions,
            "queries": [query.sql for query in reply.queries],
            "failed_queries": len(reply.failed_queries),
            "retried": reply.retried,
            "unsupported_numbers": reply.unsupported_numbers,
            "cost_usd": round(reply.cost, 6),
            "seconds": round(reply.seconds, 1),
        }

    details = await asyncio.gather(*[one(item, run) for run in range(runs) for item in questions])
    summary = {"mode": mode, "runs": runs}
    for kind in ("fact", "incomplete", "not_available"):
        group = [detail for detail in details if detail["type"] == kind]
        summary[kind] = f"{sum(detail['passed'] for detail in group)} of {len(group)}"
    summary["confident_but_wrong"] = sum(
        not detail["passed"] and detail["status"] == "answered" for detail in details
    )
    summary["number_check_retries"] = sum(detail["retried"] for detail in details)
    summary["replies_with_unsupported_numbers"] = sum(
        bool(detail["unsupported_numbers"]) for detail in details
    )
    summary["median_seconds"] = round(statistics.median(d["seconds"] for d in details), 1)
    summary["cost_usd_per_100"] = round(sum(d["cost_usd"] for d in details) / len(details) * 100, 3)
    summary["details"] = details
    return summary


async def run_all(modes: list[str], runs: int, questions: list[dict]) -> list[dict]:
    truth = Database(build("clean"))
    report = []
    for mode in modes:
        result = await measure(mode, runs, truth, questions)
        report.append(result)
        print("  ".join(f"{key}={value}" for key, value in result.items() if key != "details"))
        for detail in result["details"]:
            if not detail["passed"]:
                print(
                    f"   x {detail['question']} ({detail['expected']})",
                    detail["reply"][:230],
                    sep="\n     ",
                )
    return report


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--mode", choices=MODES, help="measure one design only")
    parser.add_argument("--runs", type=int, default=1, help="how often to ask each question")
    parser.add_argument("--new", action="store_true", help="use the unseen questions")
    args = parser.parse_args()
    questions = NEW_QUESTIONS if args.new else QUESTIONS
    name = "results_new_questions.json" if args.new else "results.json"
    report = asyncio.run(run_all([args.mode] if args.mode else list(MODES), args.runs, questions))
    path = ROOT / ("data/results.log" if args.mode else f"docs/{name}")
    path.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"\nSaved {path}")


if __name__ == "__main__":
    main()
