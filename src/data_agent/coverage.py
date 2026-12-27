"""Makes sure the unfinished last month is mentioned, and never compared with a full one."""

import re

# Parts of 2011 that are complete. Anything else about 2011 includes the unfinished December.
COMPLETE_PARTS = re.compile(
    r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov)[a-z]*\.?(?: of)?,? 2011\b|"
    r"\bq[1-3](?: of)? 2011\b|\b(?:first|second|third) quarter(?: of)? 2011\b|"
    r"\bfirst half(?: of)? 2011\b|\b2011-(?:0\d|1[01])\b",
    re.IGNORECASE,
)
# January to November 2010, or a complete quarter. What is left is the year or December 2010.
EARLIER_PARTS = re.compile(COMPLETE_PARTS.pattern.replace("2011", "2010"), re.IGNORECASE)
YEAR_ON_YEAR = re.compile(
    r"year.(?:on|over).year|\byoy\b|(?:last|previous|prior) year|annual growth", re.IGNORECASE
)
SAYS_UNFINISHED = re.compile(
    r"incomplete|partial|not (?:a )?(?:full|complete)|"
    r"only (?:covers?|includes?|runs|through|up to|has|contains)|covers only|"
    r"(?:through|to|until|ends?(?: on)?|up to) (?:the )?(?:9(?:th)?(?: of)? dec|dec(?:ember)? 9)|"
    r"first nine days|year.to.date",
    re.IGNORECASE,
)


def needs_warning(question: str, answer: str) -> bool:
    remaining = COMPLETE_PARTS.sub(" ", f"{question}\n{answer}")
    return "2011" in remaining and not SAYS_UNFINISHED.search(answer)


def needs_same_dates(question: str, answer: str, queries: list[str]) -> bool:
    """True if the user compares 2011 with 2010, but no query limited both to the same dates.

    This checks the queries, because an answer can claim a fair comparison it did not make. It looks
    for the comparison in the question only: a monthly trend that mentions both years must keep its
    full months.
    """

    def leftover(text: str) -> str:
        return EARLIER_PARTS.sub(" ", COMPLETE_PARTS.sub(" ", text))

    asked = leftover(question)
    year_on_year = YEAR_ON_YEAR.search(question) and "2011" in leftover(answer)
    compares = ("2011" in asked and "2010" in asked) or bool(year_on_year)
    return compares and not any("comparable" in query.lower() for query in queries)
