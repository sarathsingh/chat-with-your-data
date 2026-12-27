"""The chat screen."""

import asyncio

import streamlit as st

from data_agent.analyst import Analyst, Reply
from data_agent.config import load_settings
from data_agent.database import Database, build

EXAMPLES = (
    "How did net sales change month by month?",
    "Why were sales lower in January 2011 than in November 2010?",
    "Which five countries outside the UK sell the most?",
    "Did annual sales grow in 2011 compared with 2010?",
    "What was our profit margin in 2010?",
)

st.set_page_config(page_title="Chat with your data")


@st.cache_resource(show_spinner="Preparing the data")
def get_analyst() -> Analyst:
    return Analyst(Database(build()), load_settings())


def safe(text: str) -> str:
    """Stops Streamlit showing amounts such as $5 to $9 as a maths formula."""
    return text.replace("$", "\\$")


def draw_chart(reply: Reply) -> None:
    if reply.chart is None:
        return
    query = next(query for query in reply.queries if query.id == reply.chart.query_id)
    labels = {
        "x_label": reply.chart.x.replace("_", " ").capitalize(),
        "y_label": reply.chart.y.replace("_", " ").capitalize(),
    }
    if reply.chart.kind == "line":
        st.line_chart(query.rows, x=reply.chart.x, y=reply.chart.y, **labels)
    else:
        st.bar_chart(query.rows, x=reply.chart.x, y=reply.chart.y, sort=False, **labels)


def show(reply: Reply) -> None:
    st.markdown(safe(reply.text))
    if reply.unsupported_numbers:
        numbers = ", ".join(reply.unsupported_numbers)
        st.warning(safe(f"Please check these numbers. No query result supports them: {numbers}"))
    draw_chart(reply)
    for assumption in reply.assumptions:
        st.caption(safe(f"Note: {assumption}"))
    if reply.queries:
        with st.expander(f"How this was worked out (queries: {len(reply.queries)})"):
            for query in reply.queries:
                st.markdown(f"**{query.id}. {safe(query.purpose)}**")
                st.code(query.sql, language="sql")
                height = 250 if len(query.rows) > 9 else "content"
                st.dataframe(query.rows, hide_index=True, height=height)
    st.caption(f"{reply.seconds:.0f} seconds, about \\${reply.cost:.4f}")


st.title("Chat with your data")
st.write("Ask about two years of sales from a UK online gift shop, December 2009 to December 2011.")
st.session_state.setdefault("chat", [])

with st.sidebar:
    st.header("Try a question")
    # Draw every button first; stopping at the clicked one would hide those below it.
    pressed = [st.button(text, width="stretch") for text in EXAMPLES]
    clicked = EXAMPLES[pressed.index(True)] if any(pressed) else None
    if st.button("Start a new chat", type="primary", width="stretch"):
        st.session_state.chat = []

for asked, reply in st.session_state.chat:
    st.chat_message("user").write(safe(asked))
    with st.chat_message("assistant"):
        show(reply)

asked = st.chat_input("Ask a question") or clicked
if asked:
    st.chat_message("user").write(safe(asked))
    with st.chat_message("assistant"):
        history = [(question, reply.text) for question, reply in st.session_state.chat]
        try:
            with st.spinner("Querying the data"):
                reply = asyncio.run(get_analyst().answer(asked, history))
        except Exception as error:
            st.error(f"Something went wrong ({type(error).__name__}). Please try again.")
        else:
            show(reply)
            st.session_state.chat.append((asked, reply))
