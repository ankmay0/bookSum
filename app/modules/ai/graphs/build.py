"""Reading a book: two pipelines side by side. A writes the summaries, B builds the page index."""

from langgraph.graph import END, START, StateGraph

from app.modules.ai.nodes.build import (
    build_page_index,
    chunk_document,
    combine_summaries,
    detect_structure,
    index_paragraphs,
    map_pages,
    process_document,
    store_embeddings,
    summarize_chunks,
)
from app.modules.ai.state import BuildState, Context
from app.providers.tracing import traced

PIPELINE_A = (chunk_document, summarize_chunks, combine_summaries, store_embeddings)
PIPELINE_B = (detect_structure, map_pages, index_paragraphs, build_page_index)

_builder = StateGraph(BuildState, context_schema=Context)
_builder.add_node(traced(process_document))
_builder.add_edge(START, "process_document")
for pipeline in (PIPELINE_A, PIPELINE_B):
    _builder.add_sequence([traced(step) for step in pipeline])
    _builder.add_edge("process_document", pipeline[0].__name__)
    _builder.add_edge(pipeline[-1].__name__, END)
BUILD_GRAPH = _builder.compile()
