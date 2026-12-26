# bookSum

Get a book's key ideas in short reader cards, open a condensed chapter (about 25%) or the original text where you want more, and ask one chapter, one book, one shelf or all of them. Quotes are checked word for word, and answers cite the source pages. It runs on LangGraph and a local Qwen 3.6 35B model, so the book text stays on the Mac. The Qwen server must be running on port 8000.

## Run

```sh
cd ~/Desktop/projects/bookSum
.venv/bin/python app.py                                  # http://127.0.0.1:7860
HOST=100.114.221.14 PORT=7860 .venv/bin/python app.py    # reachable on your tailnet only
```

Open the address, press **+ Add book**, choose a file and a shelf. You can ask the book as soon as it is on the shelf. Its cards appear one by one.

Books live in `data/` and stay there after a restart. Back up that folder to back up the library.

## How it works

```mermaid
flowchart TD
    U[1. Upload] --> D[2. process_document: text, chapters, page boundaries]
    D --> A1[chunk_document] --> A2[summarize_chunks] --> A3[combine_summaries] --> A4[store_embeddings: Chroma]
    D --> B1[detect_structure] --> B2[map_pages] --> B3[index_paragraphs] --> B4[build_page_index: SQLite]
    A4 --> L[(data/: the library)]
    B4 --> L
    L --> Q[3. Question to a book, a shelf or all books]
    Q --> R{4. route_question: Qwen reads the contents list}
    R -->|general| S[semantic_search]
    R -->|exact| P[precision_search]
    S --> W[5. write_answer with page references]
    P --> W
    L --> RC[read_chapter: one chapter asked] --> W
    W --> CA[check_answer: is every sentence backed by the text?]
    L --> C1[condense: L2, about 25%] --> C2[write_card: L1] --> C3[verify: quotes and statements] --> C4[write_overview] --> L
```

- `build.py`: the first LangGraph, boxes 1 and 2 plus both pipelines. Each box is one function.
- `cards.py`: the second LangGraph. Four chapters at a time: condense, write the card, verify. Then the book in one paragraph.
- `verify.py`: finds quotes in the book word for word, and asks the model which statements the text does not support.
- `question.py`: the third LangGraph, boxes 3 to 5.
- `library.py`: the books on disk. Embeddings in Chroma; shelves, cards, figures, summaries and the word index in SQLite.
- `books.py`: reads PDF, EPUB, TXT and Markdown into pages and figures, finds headings, cuts passages that know their page.
- `llm.py`: `ask(prompt, task)` sends one request to the local Qwen server. No tools are offered to the model, because book text is untrusted.
- `tracing.py`: records the build steps in Langfuse.
- `app.py`: standard-library server.
- `static/`: the reader (`index.html` and `reader.js`, one function per screen), the guides (`how-it-works`, `architecture`, `data-flow`, `data-models`, `api`) and their shared look (`style.css`). Update the guides when the code changes.
- Embeddings are made on this Mac by Chroma's built-in model (79 MB, downloaded once).

| Request | What it does |
| --- | --- |
| `GET /api/library` | the books, the ones being read now and the quote of the day |
| `POST /api/books` | add a file (headers `X-Filename`, `X-Shelf`) |
| `GET` or `DELETE /api/books/<id>` | summary and chapters, or remove the book |
| `POST /api/books/<id>/shelf` | `{"shelf": "Work"}` moves it |
| `GET` or `POST /api/books/<id>/cards/<n>` | one chapter at three depths, or save `{"done": true, "ticked": [0]}` |
| `POST /api/books/<id>/cards` | make the missing cards |
| `GET /api/figures/<n>` | a picture from a book |
| `POST /api/ask` | `{"question": "..."}` plus `book` (id), `book` and `chapter` (card number) or `shelf` (name), or none for all books |

## Langfuse

Set these before starting. Without the keys the app works the same and records nothing.

```sh
export LANGFUSE_PUBLIC_KEY=... LANGFUSE_SECRET_KEY=... LANGFUSE_BASE_URL=http://100.114.221.14:3000
export LANGFUSE_TRACING_ENVIRONMENT=production
```

Every question is one `answer-question` trace: `choose-search`, then `semantic-search` or `precision-search`, then `write-answer` and `check-answer`. Every new book is one `build-book` trace and one `make-cards` trace. Questions, answers and the passages used are recorded.

## Test

```sh
.venv/bin/python -m unittest discover -s tests -t .                 # no model calls
.venv/bin/python scripts/live_check.py http://100.114.221.14:7860   # real questions through Qwen
```

The cases and results are in `TESTS.md`.

## Limits and shortcuts

- Up to 25 MB per upload and 4 million extracted characters. Scanned image-only PDFs need OCR first; password-protected PDFs and DRM EPUBs are refused with a clear message.
- DOCX is not supported. Save as PDF or TXT first.
- The app has no login of its own. Anyone who can open it can add and remove books, so bind it to `127.0.0.1` or a Tailscale address, not a public interface.
- The same file is stored once. Another edition of the same book counts as another book.
- One model call per chapter (more for very long ones), so a long book takes a few minutes. A restart while a book is being read means adding it again; its cards go on where they stopped.
- Page numbers count from the first page of the PDF file, so they can differ from the numbers printed in the book. EPUB answers cite sections and TXT answers cite parts, because those files have no pages.
- The check of statements is done by the same model, so it can miss a mistake. Quotes are compared by code, not by the model.
- Figures are pictures inside the PDF or EPUB. Diagrams drawn with lines, and SVG pictures, are not picked up. Books added before the cards existed have no figures until they are removed and added again.
- Chapters come from PDF bookmarks, or from lines such as "Chapter 3" or "Habit 2". Without either, the book is treated as one piece.
