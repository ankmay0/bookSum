"""The cards of a book: every chapter by itself, then the overview from all of them."""

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from app.modules.ai.nodes.cards import make_chapter, write_overview
from app.modules.ai.state import CardState, Context


def each_chapter(state: CardState) -> list[Send] | str:
    return [Send("make_chapter", chapter) for chapter in state["chapters"]] or "write_overview"


_builder = StateGraph(CardState, context_schema=Context)
_builder.add_node("make_chapter", make_chapter)
_builder.add_node("write_overview", write_overview)
_builder.add_conditional_edges(START, each_chapter, ["make_chapter", "write_overview"])
_builder.add_edge("make_chapter", "write_overview")
_builder.add_edge("write_overview", END)
CARD_GRAPH = _builder.compile()
