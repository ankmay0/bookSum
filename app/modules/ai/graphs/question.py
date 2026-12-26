"""One question: choose the search, search, answer, check the answer. A question about one chapter reads that chapter."""

from langgraph.graph import END, START, StateGraph

from app.modules.ai.nodes.question import (
    check_answer,
    precision_search,
    read_chapter,
    route_question,
    semantic_search,
    write_answer,
)
from app.modules.ai.state import Context, QuestionState


def first_step(state: QuestionState) -> str:
    return "read_chapter" if state.get("chapter") else "route_question"


def chosen_search(state: QuestionState) -> str:
    return state["route"]


_builder = StateGraph(QuestionState, context_schema=Context)
for node in (route_question, semantic_search, precision_search, read_chapter, write_answer, check_answer):
    _builder.add_node(node.__name__, node)
_builder.add_conditional_edges(START, first_step, ["read_chapter", "route_question"])
_builder.add_conditional_edges("route_question", chosen_search, ["semantic_search", "precision_search"])
for step in ("semantic_search", "precision_search", "read_chapter"):
    _builder.add_edge(step, "write_answer")
_builder.add_edge("write_answer", "check_answer")
_builder.add_edge("check_answer", END)
QUESTION_GRAPH = _builder.compile()
