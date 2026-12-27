# Chat with your data

Ask a business question in plain English and get an answer, a chart and the exact queries behind it.

![A question about monthly sales, answered with figures and a chart](docs/screenshot.png)

The data is real: about a million rows from a UK online gift shop, December 2009 to December 2011.

## The problem

With this kind of tool, the usual failure isn't a broken query. It's a query that runs perfectly and gives a **confident wrong number**. This dataset has several traps:

| Trap | What goes wrong |
|---|---|
| Two source files both contain 1 to 9 December 2010 | £377,488 of transactions are counted twice |
| Postage, bank charges and Amazon fees look like products | Revenue and product rankings are distorted |
| Returns and stock write-offs sit among the sales | Orders and quantities are wrong |
| The data stops on 9 December 2011 | December, and the whole year, look like a collapse |

## The question I tested

**Where should the business rules live: in the AI's instructions, or in the data?**

I compared three designs using the same low-cost model. Every answer was graded by code against a hand-written query, with each question asked three times.

| Design | 40 questions x 3 | 12 unseen questions x 3 | Median time | Cost per 100 questions |
|---|---|---|---|---|
| Original table only | 32 of 120 | 15 of 36 | 4.3 s | $0.034 |
| Original table, rules written in the instructions | 98 of 120 | 30 of 36 | 4.8 s | $0.045 |
| **Clean data layer with the rules built in** | **120 of 120** | **36 of 36** | **3.8 s** | **$0.036** |

**The decision:** put the rules in the data. With rules in the instructions, the model had to rebuild them in every query, and often forgot one. The same question could even get different answers on different runs.

## How it works

```mermaid
flowchart LR
    R[(Original data)] --> M[Clean data layer<br/>rules in SQL]
    Q[Question] --> A[Agent]
    A -- writes a query --> D[Read-only query tool]
    M --> D
    D -- rows or an error --> A
    A --> C{Code checks}
    C -- pass --> F[Answer, chart and queries]
    C -- fail --> A
```

This is a true agent. It decides which queries to run, reads the results, fixes its own mistakes and stops when it can answer. It uses the [OpenAI Agents SDK](https://github.com/openai/openai-agents-python).

Before an answer is shown, code checks that:

1. **Every number came from a query result.** Otherwise the agent must try again, and any that remain are flagged.
2. **Unfinished periods are mentioned.**
3. **2011 is compared with 2010 over the same dates.** This looks at the query itself, not the wording.

The third check exists because of this reply from an earlier version:

> Because 2011 is incomplete, this compares 1 January–9 December in both years... down 1.5%.

It hadn't compared the same dates. Every number was real, but the claim about the method was false. On matching dates, sales **grew 2.5%**.

### Safety

The database is opened read-only. Only a single `SELECT` is accepted, access to other files and the internet is off, and queries have time, memory and row limits.

## Run it

You need Python 3.12 or later and an OpenAI or Azure OpenAI key. The data is included.

```bash
python -m venv .venv
.venv\Scripts\activate          # Windows
source .venv/bin/activate       # macOS or Linux
pip install -e .
```

Copy `.env.example` to `.env`, add your key, then:

```bash
streamlit run app.py
```

To run the tests, which need no key, or repeat the measurements, which make real model calls:

```bash
pip install -e . --group dev    # needs pip 25.1 or later
pytest
python scripts/evaluate.py --runs 3
python scripts/evaluate.py --runs 3 --new
```

## How far to trust these numbers

- I wrote the clean data layer, the definitions and the test questions, so the clean design has a home advantage. The original-table design wasn't told the definitions at all.
- I improved the design using the 40 questions. The 12 unseen ones were written afterwards. One check was later narrowed because it spoiled a chart, and the clean design was then rerun on both sets.
- A perfect score on 52 questions doesn't mean it is always right.

Every question, answer and query is in [docs/](docs).

## Known limits

- **The wording can still be wrong when every number is right.** In testing, it once said sales were higher "in May to November" when its own table showed October slightly lower. The checks cover numbers, not every sentence.
- The rules about unfinished periods are specific to this dataset.
- One £38,970 order from June 2011 was cancelled through a manual entry that isn't linked to its product, so sales for that month are overstated.
- "Why" answers describe what changed, not the cause.
- There are no user accounts or permissions.

## Where things are

| Path | Purpose |
|---|---|
| `data/model.sql` | The business rules |
| `src/data_agent/guide.py` | Definitions given to the agent |
| `src/data_agent/analyst.py` | The agent |
| `src/data_agent/numbers.py`, `coverage.py` | The checks |
| `src/data_agent/database.py` | The read-only query tool |

## Credits

Data: Chen, D. (2012). [Online Retail II](https://doi.org/10.24432/C5CG6D). UCI Machine Learning Repository. Licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Converted to Parquet with renamed columns; `data/model.sql` describes the further cleaning.

Code is under the MIT licence. Built with AI coding assistance.
