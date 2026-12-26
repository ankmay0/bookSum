"""The steps that turn one chapter into a checked reader card."""

from typing import Any

from app.modules.ai.prompts.cards import CARD_PROMPT, CONDENSE_PROMPT, VERSION
from app.modules.ai.state import ChapterState
from app.modules.ai.tools.verify import find_quote, fix_quotes, sentences, unsupported
from app.modules.reader.schemas import CardContent, CondensedPart, Diagram, DiagramItem, Quote
from app.providers.llm import ask, ask_json

PIECE = 6_000  # condensed one piece at a time, so the length stays close to a quarter and each piece knows its source


def text(limit: int) -> dict[str, Any]:
    return {"type": "string", "maxLength": limit}


def items(schema: dict[str, Any], least: int, most: int) -> dict[str, Any]:
    return {"type": "array", "items": schema, "minItems": least, "maxItems": most}


def fields(**properties: dict[str, Any]) -> dict[str, Any]:
    return {"type": "object", "properties": properties, "required": list(properties), "additionalProperties": False}


CARD = fields(
    one_line=text(300),
    ideas=items(text(500), 3, 5),
    diagram=fields(
        title=text(80), kind={"enum": ["grid", "steps"]}, items=items(fields(label=text(60), detail=text(140)), 2, 7)
    ),
    quotes=items(text(400), 1, 3),
    actions=items(text(300), 2, 2),
    question=text(300),
    answer=text(500),
)


def words(content: str) -> int:
    return len(content.split())


def condense(state: ChapterState) -> ChapterState:
    """L2: about a quarter of the chapter, in its own order, piece by piece."""
    rows = state["rows"]
    sections: list[CondensedPart] = []
    count = max(1, round(sum(len(row.text) for row in rows) / PIECE))
    size = -(-len(rows) // count)  # passages per piece, rounded up
    for start in range(0, len(rows), size):
        piece = rows[start : start + size]
        heading, content = condense_piece("\n\n".join(row.text for row in piece))
        sections.append(
            CondensedPart(heading=heading or state["title"], text=content, first=start + 1, last=start + len(piece))
        )
    return {"condensed": sections}


def condense_piece(source: str) -> tuple[str, str]:
    """The heading and text of one piece. A version that is much too long or short is written again once."""
    total, again = words(source), ""
    tries: list[tuple[float, str, str]] = []
    target = max(20, total * 21 // 100)  # the model writes a little more than it is asked to
    for _ in range(2):
        prompt = CONDENSE_PROMPT.format(
            total=total, text=source, words=target, count=max(2, round(target / 17)), again=again
        )
        reply = ask(prompt, "condense-text", VERSION)
        first, _, rest = reply.partition("\n")
        heading, content = (first.strip(), rest.strip()) if rest and words(first) <= 15 else ("", reply)
        share = words(content) / total
        tries.append((abs(share - 0.25), heading, content))
        if 0.19 <= share <= 0.31 or total < 200:
            break
        again = f"\nYour last version had {words(content)} words, which is too {'long' if share > 0.25 else 'short'}. Write {target} words this time."
    _, heading, content = min(tries)
    return heading, content


def write_card(state: ChapterState) -> ChapterState:
    """L1: the reader card."""
    prompt = CARD_PROMPT.format(title=state["title"], text="\n\n".join(row.text for row in state["rows"]))
    return {"draft": ask_json(prompt, "write-card", CARD, VERSION)}


def verify(state: ChapterState) -> ChapterState:
    """Keep only quotes that are in the book and statements that its text backs up."""
    passages = [row.text for row in state["rows"]]
    return {
        "card": _check_card(state, passages),
        "condensed": [part for p in state["condensed"] if (part := _check_part(p, passages))],
    }


def _check_card(state: ChapterState, passages: list[str]) -> CardContent:
    draft = state["draft"]
    places = [find_quote(quote, passages) for quote in draft["quotes"] if words(quote) >= 5]
    found = next((place for place in places if place), None)
    quote = Quote(text=found[1], number=found[0] + 1, page=state["rows"][found[0]].page) if found else None

    ideas, boxes = draft["ideas"], [DiagramItem(**item) for item in draft["diagram"]["items"]]
    claims = [
        draft["one_line"],
        f"{draft['question']} {draft['answer']}",
        *ideas,
        *(f"{box.label}: {box.detail}" for box in boxes),
    ]
    wrong = unsupported("\n\n".join(passages), claims)
    boxes = [box for i, box in enumerate(boxes, 2 + len(ideas)) if i not in wrong]
    ideas = [fix_quotes(idea, passages) for i, idea in enumerate(ideas, 2) if i not in wrong]
    return CardContent(
        one_line=(ideas or [""])[0] if 0 in wrong else fix_quotes(draft["one_line"], passages),
        ideas=ideas,
        quote=quote,
        diagram=Diagram(title=draft["diagram"]["title"], kind=draft["diagram"]["kind"], items=boxes)
        if len(boxes) > 1
        else None,
        actions=draft["actions"],
        question=None if 1 in wrong else draft["question"],
        answer=None if 1 in wrong else draft["answer"],
    )


def _check_part(part: CondensedPart, passages: list[str]) -> CondensedPart | None:
    found = sentences(part.text)
    wrong = unsupported("\n\n".join(passages[part.first - 1 : part.last]), [sentence.strip() for sentence in found])
    kept = "".join(sentence for i, sentence in enumerate(found) if i not in wrong).strip()
    return part.model_copy(update={"text": fix_quotes(kept, passages)}) if kept else None
