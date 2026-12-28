# bookSum

Get a book's key ideas in short reader cards, open a condensed chapter (about 25%) or the original text where you want more, and ask one chapter, one book, one shelf or all of them. Quotes are checked word for word, and answers cite the source pages. It runs on LangGraph and a local Qwen 3.6 35B model, so the book text stays on your computer.

## Run

You need Docker with 8 GB of memory for its containers, and an OpenAI-compatible model server on port 8000 (`LLM_URL` and `LLM_MODEL` in `.env` change that).

```sh
scripts/make_env.sh            # once: writes .env with random passwords
docker compose up -d --build   # prepares the databases, then starts everything
```

Open http://localhost:7861 and sign in as `reader`. The password is in `.env`:

```sh
grep READER_PASSWORD .env
```

To use it from your other devices, give both addresses to `make_env.sh`: the one readers open and the one of the sign-in page (port 7870). Both ports listen on this computer only, so put a private network such as Tailscale, or a proxy with HTTPS, in front of them.

## How it works

```mermaid
flowchart TD
    B[Browser] --> A[API: FastAPI]
    B --> K[Keycloak: sign-in]
    A --> P[(PostgreSQL: books, cards, jobs)]
    A --> Q[(Qdrant: search by meaning)]
    A -->|question| G[LangGraph]
    A -->|upload| R[Redis queue] --> W[Celery worker] --> G
    W --> P & Q & S[(S3 storage: files, pictures)]
    G --> M[Qwen, on your computer]
```

| Folder | What is in it |
| --- | --- |
| `app/modules/` | `auth`, `books`, `reader`, `jobs` and `ai`. Modules call each other only through `services.py` |
| `app/modules/ai/` | the LangGraph flows (`graphs`), their steps (`nodes`), the texts for the model (`prompts`) |
| `app/core`, `databases`, `providers`, `workers`, `shared`, `routers` | settings and errors, connections, outside services, background work, common parts, all addresses |
| `frontend/` | the reader and the guides: React, TypeScript and Vite |
| `migrations/`, `docker/`, `scripts/`, `tests/` | database changes, container settings, helpers, checks |
| `docs/` | decisions, and links to the guides |

The app explains itself in its menu: *How it works*, *Architecture*, *Data flow*, *Data models* and *API*. Update those pages when the code changes. The live API page is at `/api/docs`.

## Work on it

```sh
uv sync
uv run ruff check . && uv run ruff format . && uv run mypy
uv run pytest tests/unit                                  # no containers, no model
docker compose -f docker/test.yml up -d --wait            # empty test databases
uv run pytest tests/integration
uv run python scripts/save_api_contract.py                # after changing the API
uv run alembic revision --autogenerate -m "what changes"  # after changing a table
```

The frontend needs Node 22.18 or newer, and a running bookSum behind it:

```sh
cd frontend
npm ci
npm run dev                                               # http://localhost:5173, updates as you type
npm run format:check && npm run lint && npm test && npm run build
npm run api-types                                         # after changing the API
```

`npm run dev` sends API calls to http://localhost:7861, or to `BOOKSUM_URL`. Signing in ends on that address, so open port 5173 again afterwards.

| Folder in `frontend/src/` | What is in it |
| --- | --- |
| `app/` | the frame around every screen, and the address of each one |
| `features/` | one folder per part: `library`, `book`, `chapter`, `ask`, `guides` |
| `components/` | small parts that several features use |
| `api/` | all calls to the backend, with types made from the API contract |
| `styles/`, `test/` | the look, and helpers for the tests |

Real questions through the real sign-in and model:

```sh
set -a; . ./.env; set +a
uv run python scripts/live_check.py http://localhost:7861
```

Branches are named `feature/…`, `fix/…` or `refactor/…` and reach `main` through a reviewed pull request. Results are in [TESTS.md](TESTS.md).

## Back up and restore

```sh
scripts/backup.sh                     # writes backups/<time>/
scripts/restore.sh backups/<time>     # replaces the current library with that copy
```

Keep a copy of `.env` in another safe place. The search index is not in the backup, because it is built again from the texts.

## Coming from the first version

`scripts/import_library.py` copies the old `library.db` with its cards and progress. Its first lines show the command. The first version did not keep the original files, so for those books:

- there are no pictures until the book is removed and added again
- adding the file again makes a second copy, because the old version kept only a part of the fingerprint

## Langfuse

Optional. Set `LANGFUSE_PUBLIC_KEY`, `LANGFUSE_SECRET_KEY` and `LANGFUSE_BASE_URL` in `.env`. If one is missing, nothing is traced or sent. With all three, questions, answers and the passages used are recorded there.

## Limits and shortcuts

- Up to 25 MB per upload and 4 million characters. Scanned PDFs need OCR first. Password-protected PDFs and DRM EPUBs are refused with a clear message. DOCX is not supported.
- Per person: 30 questions a minute, 30 uploads an hour and a daily model limit.
- One or more model calls per chapter, so a long book takes a few minutes. The work goes on after a restart.
- Page numbers count from the first page of the PDF file, so they can differ from the printed ones. EPUB answers cite sections and TXT answers cite parts.
- The check of statements is done by the same model, so it can miss a mistake. Quotes are compared by code.
- Figures are pictures inside the PDF or EPUB. Diagrams drawn with lines, and SVG pictures, are not picked up.
- Chapters come from PDF bookmarks, or from lines such as "Chapter 3". Without either, the book is one piece. An EPUB that packs all chapters into one file gets cards for stretches of text, not for its chapters.
