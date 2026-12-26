"""One chapter: condense it, write its card, check both."""

from langgraph.graph import END, START, StateGraph

from app.modules.ai.nodes.chapter import condense, verify, write_card
from app.modules.ai.state import ChapterState
from app.providers.tracing import traced

_builder = StateGraph(ChapterState)
_builder.add_sequence([traced(condense), traced(write_card), traced(verify)])
_builder.add_edge(START, "condense")
_builder.add_edge("verify", END)
CHAPTER_GRAPH = _builder.compile()
