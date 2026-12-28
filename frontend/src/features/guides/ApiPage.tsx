import { Page } from '../../components/Page';

export function ApiPage() {
  return (
    <Page title="API" className="guide">
      <h1>API</h1>
      <p className="muted">
        The requests bookSum accepts, and what it sends back. You can try them on the{' '}
        <a href="/api/docs">live page</a>.
      </p>

      <section className="card doc">
        <h2>API contract</h2>
        <ul>
          <li>
            Every address starts with <code>/api/v1</code>. Replies are JSON in UTF-8, except
            figures.
          </li>
          <li>
            You must be signed in. The browser uses safe cookies, a program sends{' '}
            <code>Authorization: Bearer …</code> with a Keycloak token.
          </li>
          <li>
            Every error looks like{' '}
            <code>
              {'{'}"code": "not_found", "message": "A plain message", "request_id": "…"{'}'}
            </code>
            . The <code>request_id</code> finds the request in the logs.
          </li>
          <li>
            Lists take <code>limit</code> (1 to 200, default 50) and <code>offset</code>, and reply{' '}
            <code>
              {'{'}"items": […], "total": 6, "limit": 50, "offset": 0{'}'}
            </code>
            .
          </li>
          <li>
            Sending the same request twice does no harm: the same file stays one book, and a book
            never has two jobs at once.
          </li>
          <li>
            <code>
              {'{'}id{'}'}
            </code>{' '}
            is a book id. A book of another reader answers 404.
          </li>
        </ul>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Request</th>
                <th>Does</th>
              </tr>
              <tr>
                <td>
                  <code>GET /library</code>
                </td>
                <td>List your books with their progress</td>
              </tr>
              <tr>
                <td>
                  <code>GET /quote-of-the-day</code>
                </td>
                <td>A checked quote from your cards</td>
              </tr>
              <tr>
                <td>
                  <code>POST /books</code>
                </td>
                <td>Add a book</td>
              </tr>
              <tr>
                <td>
                  <code>
                    GET /books/{'{'}id{'}'}
                  </code>
                </td>
                <td>One book: overview, cards and summaries</td>
              </tr>
              <tr>
                <td>
                  <code>
                    PATCH /books/{'{'}id{'}'}
                  </code>
                </td>
                <td>Move a book</td>
              </tr>
              <tr>
                <td>
                  <code>
                    DELETE /books/{'{'}id{'}'}
                  </code>
                </td>
                <td>Remove a book</td>
              </tr>
              <tr>
                <td>
                  <code>
                    POST /books/{'{'}id{'}'}/jobs
                  </code>
                </td>
                <td>Try again after a failure</td>
              </tr>
              <tr>
                <td>
                  <code>
                    GET /jobs/{'{'}job{'}'}
                  </code>
                </td>
                <td>How far a job is</td>
              </tr>
              <tr>
                <td>
                  <code>
                    GET /books/{'{'}id{'}'}/cards/{'{'}number{'}'}
                  </code>
                </td>
                <td>One chapter: card, condensed, original</td>
              </tr>
              <tr>
                <td>
                  <code>
                    PATCH /books/{'{'}id{'}'}/cards/{'{'}number{'}'}
                  </code>
                </td>
                <td>Save reading progress</td>
              </tr>
              <tr>
                <td>
                  <code>
                    GET /figures/{'{'}figure{'}'}
                  </code>
                </td>
                <td>One picture from a book</td>
              </tr>
              <tr>
                <td>
                  <code>POST /ai/questions</code>
                </td>
                <td>Ask a question</td>
              </tr>
              <tr>
                <td>
                  <code>GET /outbox-events</code>
                </td>
                <td>Failed search-index updates (administrators)</td>
              </tr>
              <tr>
                <td>
                  <code>
                    POST /outbox-events/{'{'}event{'}'}/retry
                  </code>
                </td>
                <td>Try one again (administrators)</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>Errors any request can give</h2>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>401</td>
                <td>Not signed in, or the sign-in is over</td>
              </tr>
              <tr>
                <td>403</td>
                <td>Not allowed, or a change sent from another website</td>
              </tr>
              <tr>
                <td>422</td>
                <td>The input is not valid, or larger than 25 MB</td>
              </tr>
              <tr>
                <td>429</td>
                <td>
                  Too many in a short time: 30 questions a minute, 30 uploads an hour, 20 sign-ins a
                  minute, or the daily model limit
                </td>
              </tr>
              <tr>
                <td>500</td>
                <td>A fault in bookSum</td>
              </tr>
              <tr>
                <td>503</td>
                <td>A database is away</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          <span className="method get">GET</span> <code>/library</code>
        </h2>
        <p>Your books, shelf by shelf.</p>
        <pre>{`{"items": [{"id": "17ff…", "title": "The 7 Habits", "shelf": "My books", "unit": "Page", "pages": 219,
            "status": "ready", "making": null, "author": "Stephen R. Covey",
            "cards_ready": true, "cards": 11, "cards_done": 2, "minutes": 14}],
 "total": 6, "limit": 50, "offset": 0}`}</pre>
        <p className="muted">
          <code>status</code> is <code>building</code>, <code>ready</code> or <code>failed</code>.{' '}
          <code>making</code> has a <code>step</code> while work goes on, an <code>error</code>{' '}
          after a failure, else it is <code>null</code>.
        </p>
      </section>

      <section className="card doc">
        <h2>
          <span className="method get">GET</span> <code>/quote-of-the-day</code>
        </h2>
        <pre>{`{"text": "…", "place": 4, "book_id": "17ff…", "number": 3, "chapter": "Habit 2 …", "title": "…"}`}</pre>
        <p className="muted">
          <code>null</code> until a card has a quote.
        </p>
      </section>

      <section className="card doc">
        <h2>
          <span className="method post">POST</span> <code>/books</code>
        </h2>
        <p>Send a form. The reply comes at once, the reading goes on in the background.</p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Rules</th>
              </tr>
              <tr>
                <td>
                  <code>file</code>
                </td>
                <td>PDF, EPUB, TXT or Markdown, up to 25 MB</td>
              </tr>
              <tr>
                <td>
                  <code>shelf</code>
                </td>
                <td>Optional, up to 60 characters. Default: My books</td>
              </tr>
            </tbody>
          </table>
        </div>
        <pre>{`{"book_id": "9c1f…", "job_id": "44ab…", "status_url": "/api/v1/jobs/44ab…"}`}</pre>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>202</td>
                <td>Accepted. For a file you already have, its existing book</td>
              </tr>
              <tr>
                <td>422</td>
                <td>Empty, too large, an unsupported type, or not really that type</td>
              </tr>
            </tbody>
          </table>
        </div>
        <p className="muted">
          A file that turns out to have no readable text gives a <code>failed</code> job with the
          reason.
        </p>
      </section>

      <section className="card doc">
        <h2>
          <span className="method get">GET</span>{' '}
          <code>
            /jobs/{'{'}job{'}'}
          </code>
        </h2>
        <pre>{`{"id": "44ab…", "owner_id": "…", "book_id": "9c1f…", "kind": "build", "status": "running",
 "step": "Summarising part 3 of 12", "error": null, "created_at": "…", "updated_at": "…"}`}</pre>
        <p className="muted">
          <code>status</code> is <code>queued</code>, <code>running</code>, <code>done</code> or{' '}
          <code>failed</code>. After <code>build</code> comes a second job, <code>cards</code>.
        </p>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>200</td>
                <td>Found</td>
              </tr>
              <tr>
                <td>404</td>
                <td>No such job</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          <span className="method get">GET</span>{' '}
          <code>
            /books/{'{'}id{'}'}
          </code>
        </h2>
        <pre>{`{"id": "…", "title": "…", "shelf": "…", "unit": "Page", "pages": 219, "status": "ready", "making": null,
 "summary": "…", "chapters": [{"chapter": "Part One …", "page": 6, "last_page": 35, "text": "…"}],
 "overview": {"author": "…", "paragraph": "…", "ideas": ["…"]},
 "cards": [{"number": 1, "chapter": "…", "page": 6, "last_page": 35, "minutes": 1, "done": true}]}`}</pre>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>200</td>
                <td>
                  Found, whatever its <code>status</code>
                </td>
              </tr>
              <tr>
                <td>404</td>
                <td>Not in your library</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          <span className="method post">PATCH</span>{' '}
          <code>
            /books/{'{'}id{'}'}
          </code>
        </h2>
        <p>A new shelf name makes a new shelf.</p>
        <pre>{`{"shelf": "Self-help"}`}</pre>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>200</td>
                <td>Moved. The reply is the book</td>
              </tr>
              <tr>
                <td>404</td>
                <td>Not in your library</td>
              </tr>
              <tr>
                <td>422</td>
                <td>The name is empty or over 60 characters</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          <span className="method delete">DELETE</span>{' '}
          <code>
            /books/{'{'}id{'}'}
          </code>
        </h2>
        <p>
          Removes the book with everything made from it, also while it is being read. This cannot be
          undone.
        </p>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>204</td>
                <td>Removed</td>
              </tr>
              <tr>
                <td>404</td>
                <td>Not in your library</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          <span className="method post">POST</span>{' '}
          <code>
            /books/{'{'}id{'}'}/jobs
          </code>
        </h2>
        <p>Goes on after a failure. Finished cards stay.</p>
        <pre>{`{"book_id": "9c1f…", "job_id": "44ab…", "status_url": "/api/v1/jobs/44ab…"}`}</pre>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>202</td>
                <td>Started, or already busy</td>
              </tr>
              <tr>
                <td>404</td>
                <td>Not in your library</td>
              </tr>
              <tr>
                <td>409</td>
                <td>Started by another click at the same moment</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          <span className="method get">GET</span>{' '}
          <code>
            /books/{'{'}id{'}'}/cards/{'{'}number{'}'}
          </code>
        </h2>
        <p>
          One chapter at three depths: the reader card, the condensed text and the original
          passages. §1 is the first item of <code>source</code>.
        </p>
        <pre>{`{"book_id": "…", "number": 3, "chapter": "Habit 2 …", "page": 54, "last_page": 91, "minutes": 1,
 "card": {"one_line": "…", "ideas": ["…"], "quote": {"text": "…", "number": 4, "page": 55},
          "diagram": {"title": "…", "kind": "grid", "items": [{"label": "…", "detail": "…"}]},
          "actions": ["…", "…"], "question": "…", "answer": "…"},
 "condensed": [{"heading": "…", "text": "…", "first": 1, "last": 7}],
 "figures": [{"id": "…", "caption": "…", "page": 60, "number": 5}],
 "source": [{"page": 54, "text": "…"}], "first_position": 210, "last_position": 389,
 "card_words": 210, "condensed_words": 4600, "source_words": 18700, "done": false, "ticked": []}`}</pre>
        <p className="muted">
          <code>quote</code>, <code>diagram</code> and <code>question</code> are <code>null</code>{' '}
          when nothing passed the check. <code>kind</code> is <code>grid</code> or{' '}
          <code>steps</code>.
        </p>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>200</td>
                <td>Ready</td>
              </tr>
              <tr>
                <td>404</td>
                <td>No such card, or it is not ready yet</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          <span className="method post">PATCH</span>{' '}
          <code>
            /books/{'{'}id{'}'}/cards/{'{'}number{'}'}
          </code>
        </h2>
        <p>
          Saves reading progress. <code>ticked</code> lists the actions done, 0 and 1.
        </p>
        <pre>{`{"done": true, "ticked": [0]}`}</pre>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>204</td>
                <td>Saved</td>
              </tr>
              <tr>
                <td>404</td>
                <td>No such book or card</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          <span className="method get">GET</span>{' '}
          <code>
            /figures/{'{'}figure{'}'}
          </code>
        </h2>
        <p>One picture from one of your books, as PNG, JPEG, GIF or WebP.</p>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>200</td>
                <td>Found</td>
              </tr>
              <tr>
                <td>404</td>
                <td>No such figure</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          <span className="method post">POST</span> <code>/ai/questions</code>
        </h2>
        <p>Answers from one chapter, one book, one shelf, or all your books when none is given.</p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Input</th>
                <th>Rules</th>
              </tr>
              <tr>
                <td>
                  <code>question</code>
                </td>
                <td>Required, 1 to 2,000 characters</td>
              </tr>
              <tr>
                <td>
                  <code>book_id</code>
                </td>
                <td>Optional, a book id</td>
              </tr>
              <tr>
                <td>
                  <code>chapter</code>
                </td>
                <td>
                  Optional, a card number. Needs <code>book_id</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>shelf</code>
                </td>
                <td>Optional, a shelf name</td>
              </tr>
            </tbody>
          </table>
        </div>
        <pre>{`{"answer": "…", "route": "semantic_search", "doubts": [],
 "sources": [{"kind": "original", "book_id": "…", "title": "…", "unit": "Page", "chapter": "…",
              "page": 55, "last_page": 55, "number": null, "text": "…"}]}`}</pre>
        <p className="muted">
          <code>route</code> is <code>semantic_search</code>, <code>precision_search</code> or{' '}
          <code>read_chapter</code>. <code>doubts</code> lists sentences the text does not back up,
          or is <code>null</code> when the check did not run.
        </p>
        <div className="scroll">
          <table className="status">
            <tbody>
              <tr>
                <th>Status</th>
                <th>When</th>
              </tr>
              <tr>
                <td>200</td>
                <td>Answered</td>
              </tr>
              <tr>
                <td>404</td>
                <td>No such book, card or shelf</td>
              </tr>
              <tr>
                <td>502</td>
                <td>The model gave no usable answer</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>Sign-in and health</h2>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Request</th>
                <th>Does</th>
              </tr>
              <tr>
                <td>
                  <code>GET /api/v1/auth/login</code>
                </td>
                <td>
                  Opens the Keycloak sign-in page, which sends you back through{' '}
                  <code>/auth/callback</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>POST /api/v1/auth/refresh</code>
                </td>
                <td>A new five-minute token while the sign-in lasts</td>
              </tr>
              <tr>
                <td>
                  <code>POST /api/v1/auth/logout</code>
                </td>
                <td>Ends the sign-in</td>
              </tr>
              <tr>
                <td>
                  <code>GET /api/v1/auth/me</code>
                </td>
                <td>Who is signed in</td>
              </tr>
              <tr>
                <td>
                  <code>GET /health/live</code>
                </td>
                <td>The app runs. No sign-in needed</td>
              </tr>
              <tr>
                <td>
                  <code>GET /health/ready</code>
                </td>
                <td>The databases answer too, else 503. No sign-in needed</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </Page>
  );
}
