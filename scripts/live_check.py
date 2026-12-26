"""Live check: sign in to a running bookSum and ask it real questions with known answers. Cases for books that are not on its shelves are skipped.

READER_NAME and READER_PASSWORD come from the environment, for example from .env:
    set -a; . ./.env; set +a; uv run python scripts/live_check.py http://127.0.0.1:7861
"""

import html
import os
import re
import sys
import time
from concurrent.futures import ThreadPoolExecutor

import httpx

URL = sys.argv[1].rstrip("/") if len(sys.argv) > 1 else "http://localhost:7861"
HABITS, ALICE, NONE = "Covey", "alice", r"(?i)\b(not|no|n't)\b"
CASES = [  # books to ask ("" means all books), question, patterns the answer must contain
    (HABITS, "can you summarise the habbit 2?", ["(?i)begin with the end in mind", "(?i)mission", r"Page \d"]),
    (HABITS, "What is habit 5 about?", ["(?i)seek(ing)? first to understand", r"Page 1[567]\d"]),
    (HABITS, "Summarise part two", ["(?i)private victory", "(?is)habits? 1.*2.*3|end in mind.*first things first"]),
    (
        HABITS,
        "What are the seven habits?",
        ["(?i)proactive", "(?i)win.win", r"(?is)proactive(?:(?!sharpen).)*synergi.*sharpen the saw"],
    ),
    (HABITS, "What is this book about?", ["(?i)habit", "(?i)character|principle"]),
    (HABITS, "On which page is the goose that laid the golden egg first mentioned?", [r"(?i)page 29\b"]),
    (HABITS, "Where is the story of the battleship and the lighthouse?", [r"Page 1[78]\b"]),
    (HABITS, 'Find the quote "all things are created twice"', [r"Page 55\b"]),
    (HABITS, "What does page 116 say?", ["(?i)emotional bank account", r"Page 116\b"]),
    (HABITS, "Who does the author name as an example of a transition person?", ["Sadat", r"Page 207\b"]),
    (HABITS, "What does green and clean mean?", ["(?i)yard|lawn|garden|stewardship", r"(?i)page 10\d"]),
    (HABITS, "how does covey explain the emotinal bank acount", ["(?i)trust", "(?i)deposit"]),
    (HABITS, "¿De qué trata el hábito 4?", ["(?i)gana|win", "(?i)hábito|beneficio"]),
    (HABITS, "What does the book say about Bitcoin?", [NONE, r"^[^\[]*$"]),
    (ALICE, "Summarise chapter 7", ["(?i)hatter", "(?i)tea"]),
    (ALICE, "What happens in the first chapter?", ["(?i)rabbit", "(?i)hole|well"]),
    (ALICE, "Who stole the tarts according to the rhyme?", ["(?i)knave"]),
    (
        ALICE,
        "Where does the Cheshire Cat first talk to Alice, and what does it say about being mad?",
        ["(?i)mad here|all mad"],
    ),
    (ALICE, "What is habit 2?", [NONE]),
    ("", "Which of my books has a talking rabbit?", ["(?i)alice"]),
    ("", "Summarise habit 7", ["(?i)sharpen the saw", "(?i)habits.*, Page"]),
    ("", "Compare the main message of each of my books", ["(?i)alice", "(?i)habit"]),
    # written after the fixes, to check that they hold for new questions
    (HABITS, "Where is the story about the man and his children on the New York subway?", [r"(?i)page 15\b"]),
    (HABITS, "sumarise the last habbit", ["(?i)sharpen the saw|renewal", r"Page 1[89]\d"]),
    (
        HABITS,
        "What are the four quadrants of the time management matrix?",
        ["(?i)urgent", "(?i)important", r"Page 9\d"],
    ),
    (HABITS, "Who was Viktor Frankl and what did he discover?", ["(?i)psychiatrist", "(?i)camp", "(?i)freedom|choose"]),
    (HABITS, "What is appendix B about?", ["(?i)quadrant II", r"Page 21\d"]),
    (HABITS, "Which habits are about working with other people?", ["(?i)win.win", "(?i)understand", "(?i)synerg"]),
    (ALICE, "Who is Dinah?", ["(?i)cat"]),
    (ALICE, "What is written on the little bottle?", ["(?i)drink me"]),
    (ALICE, "What does the Queen of Hearts keep shouting?", ["(?i)off with"]),
    ("", "In which book does someone play croquet with flamingos?", ["(?i)alice"]),
]


def sign_in() -> httpx.Client:
    """Through the real sign-in page, as a reader does."""
    client = httpx.Client(follow_redirects=True, timeout=300, headers={"Origin": URL})
    page = client.get(URL + "/api/v1/auth/login", headers={"Origin": ""})
    form = re.search(r'<form[^>]*action="([^"]+)"', page.text)
    if not form:
        sys.exit(f"No sign-in page: {page.status_code}")
    fields = {"username": os.environ["READER_NAME"], "password": os.environ["READER_PASSWORD"]}
    client.post(html.unescape(form[1]), data=fields, headers={"Origin": ""})
    if client.get(URL + "/api/v1/auth/me").status_code != 200:
        sys.exit("The sign-in did not work.")
    return client


def call(method, path, **options):
    reply = client.request(method, URL + "/api/v1" + path, **options)
    if reply.status_code == 401:  # the access token lasts five minutes
        client.post(URL + "/api/v1/auth/refresh").raise_for_status()
        reply = client.request(method, URL + "/api/v1" + path, **options)
    return reply.raise_for_status().json()


def check(case):
    name, question, patterns = case
    started = time.monotonic()
    reply = call("POST", "/ai/questions", json={"question": question, **({"book_id": found[name]} if name else {})})
    missing = [p for p in patterns if not re.search(p, reply["answer"])]
    line = f"{'FAIL' if missing else 'ok  '} {time.monotonic() - started:4.1f}s  {name or 'all books'}: {question}  [{reply['route']}]"
    if missing or "-v" in sys.argv:
        line += f"\n      missing {missing}\n      {reply['answer']}\n"
    return not missing, line


client = sign_in()
books = [book for book in call("GET", "/library", params={"limit": 100})["items"] if book["status"] == "ready"]
found = {name: next((b["id"] for b in books if name in b["title"]), None) for name in (HABITS, ALICE)}
cases = [case for case in CASES if found.get(case[0]) or (not case[0] and all(found.values()))]
with ThreadPoolExecutor(4) as pool:  # four at a time, as if several people were asking
    results = list(pool.map(check, cases))
print(*(line for _, line in results), sep="\n")
passed = sum(good for good, _ in results)
print(f"{passed} of {len(cases)} passed")
sys.exit(passed != len(cases))
