import { Page } from '../../components/Page';
import { Arrow } from './Arrow';

export function DataFlowPage() {
  return (
    <Page title="Data flow" className="guide">
      <h1>Data flow</h1>
      <p className="muted">What goes in, what comes out, and where it is saved.</p>

      <section className="card doc">
        <h2>Adding a book</h2>
        <p className="muted">
          Pipelines A and B both start after process_document. The upload answers at once and a
          worker does the rest. The book is on its shelf from the start and can be asked when both
          are done. After a failure, Try again starts from the stored file.
        </p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Step</th>
                <th>Takes</th>
                <th>Makes</th>
                <th>Saved in</th>
              </tr>
              <tr>
                <td>Upload</td>
                <td>The file, its name and a shelf</td>
                <td>A book and a job</td>
                <td>
                  File storage, PostgreSQL <code>books</code> and <code>jobs</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>process_document</code>
                </td>
                <td>The file</td>
                <td>Pages of text, a list of chapters and the pictures</td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  A1 <code>chunk_document</code>
                </td>
                <td>Pages and chapters</td>
                <td>Chunks of up to 60,000 characters, never across chapters</td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  A2 <code>summarize_chunks</code>
                </td>
                <td>Chunks</td>
                <td>One summary per chunk, by Qwen. Very short chapters are kept as they are</td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  A3 <code>combine_summaries</code>
                </td>
                <td>Chunk summaries</td>
                <td>Chapter summaries, then one book summary</td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  A4 <code>store_embeddings</code>
                </td>
                <td>All summaries and the original passages</td>
                <td>Embeddings: numbers that stand for meaning</td>
                <td>
                  PostgreSQL <code>summaries</code>, then Qdrant
                </td>
              </tr>
              <tr>
                <td>
                  B1 <code>detect_structure</code>
                </td>
                <td>Pages</td>
                <td>Sections inside the chapters</td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  B2 <code>map_pages</code>
                </td>
                <td>Chapters and sections</td>
                <td>Which chapter and section each part of a page belongs to</td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  B3 <code>index_paragraphs</code>
                </td>
                <td>The page map</td>
                <td>Passages of up to 1,000 characters with page and position</td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  B4 <code>build_page_index</code>
                </td>
                <td>Passages</td>
                <td>A word index, and the book's own figures</td>
                <td>
                  PostgreSQL <code>passages</code>, <code>figures</code>, file storage, then Qdrant
                </td>
              </tr>
              <tr>
                <td>Finish</td>
                <td>Page count</td>
                <td>The book is ready, and the job for its cards starts</td>
                <td>
                  PostgreSQL <code>books</code>, <code>jobs</code>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>Making the reader cards</h2>
        <p className="muted">
          Starts when the book is ready, up to four chapters at once. The book can be asked
          meanwhile. Finished chapters are kept if the app stops.
        </p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Step</th>
                <th>Takes</th>
                <th>Makes</th>
                <th>Saved in</th>
              </tr>
              <tr>
                <td>
                  <code>split_chapters</code>
                </td>
                <td>The saved passages</td>
                <td>
                  The chapters that get a card. Contents, copyright, notes and the like are left
                  out, very long chapters are cut by section
                </td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  <code>condense</code>
                </td>
                <td>One chapter, about 6,000 characters at a time</td>
                <td>
                  L2: about a quarter of the words, in the book's order. A version of the wrong
                  length is written again once
                </td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  <code>write_card</code>
                </td>
                <td>The same chapter</td>
                <td>L1: one line, key ideas, diagram, three quotes, two actions, one question</td>
                <td>-</td>
              </tr>
              <tr>
                <td>
                  <code>verify</code>
                </td>
                <td>Card, condensed text and the original</td>
                <td>
                  Keeps the first quote that is in the book word for word. Removes statements the
                  original does not support
                </td>
                <td>
                  PostgreSQL <code>cards</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>write_overview</code>
                </td>
                <td>All checked cards and the opening pages</td>
                <td>
                  The book in one paragraph, five big ideas, the author's name if it is printed
                  there
                </td>
                <td>
                  PostgreSQL <code>overviews</code>
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>Asking a question</h2>
        <p className="muted">
          Questions and answers are not saved in the library. They are logged in Langfuse only if it
          is connected.
        </p>
        <div className="steps">
          <div className="node blue">
            <b>Question</b>
            <small>
              Your words, plus one chapter, one book, one shelf or all books. For one chapter,{' '}
              <code>read_chapter</code> takes its full text and the next two steps are skipped
            </small>
          </div>
          <Arrow />
          <div className="node purple">
            <b>
              <code>route_question</code>
            </b>
            <small>
              Qwen sees the question and the contents list. It returns the route, the chapters
              named, a page number and corrected key words
            </small>
          </div>
          <Arrow />
          <div className="branches">
            <div className="node green">
              <b>
                <code>semantic_search</code>
              </b>
              <small>
                General questions: summaries and passages from Qdrant, plus word matches from
                PostgreSQL
              </small>
            </div>
            <div className="node amber">
              <b>
                <code>precision_search</code>
              </b>
              <small>
                Exact questions: the named page, or word matches from PostgreSQL plus close passages
                from Qdrant
              </small>
            </div>
          </div>
          <Arrow />
          <div className="node blue">
            <b>
              <code>write_answer</code>
            </b>
            <small>
              Qwen gets the question, the chapter names and the text found. It writes the answer
              with page labels, or § numbers for one chapter
            </small>
          </div>
          <Arrow />
          <div className="node purple">
            <b>
              <code>check_answer</code>
            </b>
            <small>
              Qwen compares each sentence with the same text and lists the ones it does not back up
            </small>
          </div>
          <Arrow />
          <div className="node green">
            <b>Answer</b>
            <small>The answer, the result of the check, the route and the sources</small>
          </div>
        </div>
      </section>

      <section className="card doc">
        <h2>Keeping the search index right</h2>
        <p className="muted">
          PostgreSQL and Qdrant cannot be saved in one step, so nothing depends on both working at
          the same moment.
        </p>
        <div className="steps">
          <div className="node blue">
            <b>1. Save</b>
            <small>
              The texts and a note, "index this book", go into PostgreSQL together: both or neither
            </small>
          </div>
          <Arrow />
          <div className="node amber">
            <b>2. Every minute</b>
            <small>A worker takes the waiting notes, one at a time</small>
          </div>
          <Arrow />
          <div className="node green">
            <b>3. Update Qdrant</b>
            <small>The old entries of the book are replaced, so doing it twice does no harm</small>
          </div>
          <Arrow />
          <div className="node purple">
            <b>4. If it fails</b>
            <small>
              It is tried again, eight times over about four hours. After that an administrator can
              see it and start it again
            </small>
          </div>
        </div>
      </section>

      <section className="card doc">
        <h2>Moving and removing</h2>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Action</th>
                <th>What changes</th>
              </tr>
              <tr>
                <td>Move to another shelf</td>
                <td>
                  Only the <code>shelf</code> value in PostgreSQL <code>books</code>
                </td>
              </tr>
              <tr>
                <td>Remove a book</td>
                <td>
                  Its rows in every table at once. Its embeddings and stored files within about a
                  minute
                </td>
              </tr>
              <tr>
                <td>Mark a card as read, tick an action</td>
                <td>
                  <code>done</code> and <code>ticked</code> in PostgreSQL <code>cards</code>
                </td>
              </tr>
              <tr>
                <td>Add the same file again</td>
                <td>Nothing. The same contents are recognised, so the book is stored once</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </Page>
  );
}
