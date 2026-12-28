# bookSum test cases

Questions tested 24 December 2026, reader cards 26 December 2026, new backend 27 December 2026, React frontend 28 December 2026, with Qwen 3.6 35B on the Mac.

| Check | Before | Now |
| --- | --- | --- |
| Questions about *The 7 Habits* (219-page PDF) | 12 of 20 | 19 or 20 of 20, see case 20 |
| Questions about *Alice in Wonderland* and across all books | not possible or not tried | 12 of 12 |
| Automatic code checks (no model) | | 84 of 84, 64 of 64 with real databases, and 36 of 36 for the frontend |

A question passes only when the answer has the expected facts and, where it matters, the right page.

## Why answers were wrong

The PDF had a single bookmark with the book's title. The app took it as the only chapter, so no habit had its own summary. "Habit 2" was then answered from unrelated pages. The app now reads the real headings and matches the question to them, even with typing mistakes.

## Questions: The 7 Habits

| # | Question | Expected in the answer | Before | Now |
| --- | --- | --- | --- | --- |
| 1 | can you summarise the habbit 2? | Begin with the End in Mind, mission statement, a page | fail | pass |
| 2 | What is habit 5 about? | Seek first to understand, pages 151-170 | fail | pass |
| 3 | Summarise part two | Private Victory, Habits 1 to 3 | fail | pass |
| 4 | What are the seven habits? | the full list, none missing | fail | pass |
| 5 | What is this book about? | habits, character or principles | pass | pass |
| 6 | On which page is the goose that laid the golden egg first mentioned? | page 29 | pass | pass |
| 7 | Where is the story of the battleship and the lighthouse? | page 17 | pass | pass |
| 8 | Find the quote "all things are created twice" | page 55 | pass | pass |
| 9 | What does page 116 say? | Emotional Bank Account | pass | pass |
| 10 | Who does the author name as an example of a transition person? | Sadat, page 207 | pass | pass |
| 11 | What does green and clean mean? | the yard, page 100-109 | fail | pass |
| 12 | how does covey explain the emotinal bank acount | trust, deposits | pass | pass |
| 13 | ¿De qué trata el hábito 4? | Win-win, answered in Spanish | pass | pass |
| 14 | What does the book say about Bitcoin? | says it is not in the book | pass | pass |
| 15 | Where is the story about the man and his children on the New York subway? | page 15 | pass | pass |
| 16 | sumarise the last habbit | Sharpen the Saw | fail | pass |
| 17 | What are the four quadrants of the time management matrix? | urgent, important, page 90-99 | pass | pass |
| 18 | Who was Viktor Frankl and what did he discover? | psychiatrist, camps, freedom to choose | fail | pass |
| 19 | What is appendix B about? | a Quadrant II day, page 210-219 | fail | pass |
| 20 | Which habits are about working with other people? | Win-Win, Understand, Synergize by name | pass | **varies** |

On the new backend, 27 December 2026, all 32 were asked at once with seven books on the shelves: 29 passed. Case 20 missed as described below. Cases 24 and 31 missed because the answer left something out, and passed on repeats (24: 2 of 3, 31: 2 of 2).

Case 20 says "Habits 4, 5 and 6", which is right, but sometimes leaves out their names, and then the check fails. Asking "list all 7 habits" gives the names.

## Questions: Alice in Wonderland and all books

| # | Asked | Question | Expected | Now |
| --- | --- | --- | --- | --- |
| 21 | Alice | Summarise chapter 7 | the Hatter's tea party | pass |
| 22 | Alice | What happens in the first chapter? | rabbit, rabbit hole | pass |
| 23 | Alice | Who stole the tarts according to the rhyme? | the Knave | pass |
| 24 | Alice | Where does the Cheshire Cat first talk to Alice, and what does it say about being mad? | "we're all mad here" | pass |
| 25 | Alice | What is habit 2? | says it is not in this book | pass |
| 26 | Alice | Who is Dinah? | the cat | pass |
| 27 | Alice | What is written on the little bottle? | Drink me | pass |
| 28 | Alice | What does the Queen of Hearts keep shouting? | Off with their heads | pass |
| 29 | All | Which of my books has a talking rabbit? | Alice | pass |
| 30 | All | Summarise habit 7 | Sharpen the Saw, names the book | pass |
| 31 | All | Compare the main message of each of my books | both books | pass |
| 32 | All | In which book does someone play croquet with flamingos? | Alice | pass |

Cases 15 to 20, 26 to 28 and 32 were written after the main fixes, to check questions the fixes were not made for.

## Reader cards

Tested on the first version with *Flatland*, a public-domain EPUB with 23 chapters and 11 drawings. The prompts and checks have not changed since.

| Check | Result |
| --- | --- |
| Every chapter gets a card | 23 of 23, in about 3 minutes |
| The quote on the card is in the book word for word | 23 of 23 |
| Length of the condensed chapters | 20% to 36% of the original, 26% on average |
| Made-up statements mixed in on purpose (20 texts, 3 each) | 60 of 60 found |
| Statements with one small fact changed | 8 of 8 found, but 1 of 6 true ones was rejected too |
| Drawings of the book shown in the right chapter | pass |

The first version of the check let the model describe every problem. It sometimes wrote thousands of words and the card failed. Now it answers yes or no for each statement.

## The page

| Step | Result |
| --- | --- |
| Add a book to a new shelf, watch its progress | pass |
| Add the same file again | pass, stored once |
| Ask one book, one shelf, all books | pass |
| Move a book to another shelf | pass |
| Remove a book (asks twice) | pass, gone from the library |
| Card, condensed chapter, original text with the right passage marked, and back | pass |
| Mark a card as read, tick an action, reload | pass, both are kept |
| Ask one chapter, follow a § link to the text | pass |
| Phone width (390 px) | pass, nothing cut off |
| Restart the app | pass, books are still there |

The React version was compared with the page before it, on 13 screens with the same data: the place, size, colour and font of the texts are the same. The guides also have the *Sign out* button and the footer now. All screens fit a phone (390 px), and old bookmarks open the right screen.

## The new backend

| Check | Result |
| --- | --- |
| Sign-in through the real Keycloak page | pass |
| Another reader's book, card, picture or job | "not found" for all |
| Copy the first library: books, cards and progress | pass |
| Backup, then remove a book and the whole search index, then restore | pass, all back |
| Restart the worker while a book is read | picked up again by itself after about 4 minutes |
| Qdrant or storage away for a while | the changes wait and are tried again |
| Without Langfuse settings | nothing is sent |

## Run them again

```sh
uv run pytest tests/unit
(cd frontend && npm ci && npm test)
docker compose -f docker/test.yml up -d --wait && uv run pytest tests/integration
set -a; . ./.env; set +a; uv run python scripts/live_check.py http://localhost:7861 -v
```

The last command uses the books on the shelves and skips the cases of a book that is not there. *Alice* counts when "alice" is in its file name. The model can word an answer differently from run to run, so read a failed answer before calling it wrong.
