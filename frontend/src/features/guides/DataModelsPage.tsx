import { Page } from '../../components/Page';
import { Arrow } from './Arrow';

export function DataModelsPage() {
  return (
    <Page title="Data models" className="guide">
      <h1>Data models</h1>
      <p className="muted">What bookSum stores about each book.</p>

      <section className="card doc">
        <h2>How they connect</h2>
        <p className="muted">
          PostgreSQL holds the truth and enforces the links. Removing a book removes everything
          below it.
        </p>
        <div className="node blue">
          <b>
            <code>books</code>
          </b>
          <small>One row per book, with its owner</small>
        </div>
        <Arrow />
        <div className="tiles">
          <div className="node blue">
            <b>
              <code>cards</code>
            </b>
            <small>
              One per chapter, plus one <code>overviews</code> row per book
            </small>
          </div>
          <div className="node blue">
            <b>
              <code>figures</code>
            </b>
            <small>The book's own pictures</small>
          </div>
          <div className="node green">
            <b>
              <code>summaries</code>
            </b>
            <small>Many per book: whole book, chapters, chunks</small>
          </div>
          <div className="node amber">
            <b>
              <code>passages</code>
            </b>
            <small>Many per book: the original text</small>
          </div>
          <div className="node amber">
            <b>
              <code>jobs</code>
            </b>
            <small>The background work on the book</small>
          </div>
          <div className="node purple">
            <b>
              Qdrant <code>library</code>
            </b>
            <small>One entry per summary and per passage</small>
          </div>
        </div>
      </section>

      <section className="card doc">
        <h2>In every table</h2>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>id</code>
                </td>
                <td>uuid, key</td>
                <td>Made by the app</td>
              </tr>
              <tr>
                <td>
                  <code>created_at</code>, <code>updated_at</code>
                </td>
                <td>time</td>
                <td>Both in UTC</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>books</h2>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>owner_id</code>
                </td>
                <td>uuid</td>
                <td>The reader, as Keycloak knows them</td>
              </tr>
              <tr>
                <td>
                  <code>file_hash</code>
                </td>
                <td>text</td>
                <td>The file's SHA-256 fingerprint. One reader never has the same file twice</td>
              </tr>
              <tr>
                <td>
                  <code>filename</code>, <code>title</code>
                </td>
                <td>text</td>
                <td>The file name, and the same name tidied</td>
              </tr>
              <tr>
                <td>
                  <code>storage_key</code>
                </td>
                <td>text</td>
                <td>Where the original file is stored. Empty for books from the first version</td>
              </tr>
              <tr>
                <td>
                  <code>shelf</code>
                </td>
                <td>text</td>
                <td>Up to 60 characters. Default: My books</td>
              </tr>
              <tr>
                <td>
                  <code>unit</code>
                </td>
                <td>text</td>
                <td>
                  <code>Page</code> for PDF, <code>Section</code> for EPUB, <code>Part</code> for
                  text and Markdown
                </td>
              </tr>
              <tr>
                <td>
                  <code>pages</code>
                </td>
                <td>integer</td>
                <td>How many of those units</td>
              </tr>
              <tr>
                <td>
                  <code>seconds</code>
                </td>
                <td>number</td>
                <td>How long reading the book took</td>
              </tr>
              <tr>
                <td>
                  <code>ready</code>
                </td>
                <td>yes or no</td>
                <td>Whether it can be asked</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>summaries</h2>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>book_id</code>
                </td>
                <td>uuid</td>
                <td>The book. Goes when the book goes</td>
              </tr>
              <tr>
                <td>
                  <code>position</code>
                </td>
                <td>integer</td>
                <td>Order in the book</td>
              </tr>
              <tr>
                <td>
                  <code>level</code>
                </td>
                <td>text</td>
                <td>
                  <code>book</code>, <code>chapter</code> or <code>chunk</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>chapter</code>
                </td>
                <td>text</td>
                <td>
                  Chapter title. <code>Whole book</code> for the book summary, empty for text before
                  the first chapter
                </td>
              </tr>
              <tr>
                <td>
                  <code>page</code>, <code>last_page</code>
                </td>
                <td>integer</td>
                <td>First and last page covered</td>
              </tr>
              <tr>
                <td>
                  <code>text</code>
                </td>
                <td>text</td>
                <td>The summary</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>passages</h2>
        <p className="muted">The original text (L3).</p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>book_id</code>
                </td>
                <td>uuid</td>
                <td>The book. Goes when the book goes</td>
              </tr>
              <tr>
                <td>
                  <code>position</code>
                </td>
                <td>integer</td>
                <td>Reading order, from 1</td>
              </tr>
              <tr>
                <td>
                  <code>page</code>
                </td>
                <td>integer</td>
                <td>Page it is on, counted from the start of the file</td>
              </tr>
              <tr>
                <td>
                  <code>offset</code>
                </td>
                <td>integer</td>
                <td>Where it starts on that page, in characters</td>
              </tr>
              <tr>
                <td>
                  <code>chapter</code>, <code>section</code>
                </td>
                <td>text</td>
                <td>Where it belongs. Empty when none was found</td>
              </tr>
              <tr>
                <td>
                  <code>text</code>
                </td>
                <td>text</td>
                <td>Original words, up to 1,000 characters</td>
              </tr>
              <tr>
                <td>
                  <code>words</code>
                </td>
                <td>search index</td>
                <td>
                  Made by PostgreSQL from the text. It also matches word forms, such as habit and
                  habits
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>cards</h2>
        <p className="muted">One row per chapter.</p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>owner_id</code>, <code>book_id</code>
                </td>
                <td>uuid</td>
                <td>The reader and the book</td>
              </tr>
              <tr>
                <td>
                  <code>number</code>
                </td>
                <td>integer</td>
                <td>The place of the chapter. Once per book</td>
              </tr>
              <tr>
                <td>
                  <code>chapter</code>
                </td>
                <td>text</td>
                <td>Chapter title</td>
              </tr>
              <tr>
                <td>
                  <code>first_position</code>, <code>last_position</code>
                </td>
                <td>integer</td>
                <td>Its passages, numbered §1, §2 and so on in the reader</td>
              </tr>
              <tr>
                <td>
                  <code>page</code>, <code>last_page</code>
                </td>
                <td>integer</td>
                <td>First and last page covered</td>
              </tr>
              <tr>
                <td>
                  <code>card</code>
                </td>
                <td>JSON</td>
                <td>
                  L1: <code>one_line</code>, <code>ideas</code>, <code>diagram</code>,{' '}
                  <code>quote</code>, <code>actions</code>, <code>question</code>,{' '}
                  <code>answer</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>condensed</code>
                </td>
                <td>JSON</td>
                <td>
                  L2: a list of <code>heading</code>, <code>text</code>, <code>first</code> and{' '}
                  <code>last</code> §
                </td>
              </tr>
              <tr>
                <td>
                  <code>card_words</code>, <code>condensed_words</code>, <code>source_words</code>
                </td>
                <td>integer</td>
                <td>Lengths, for reading time and the condensed share</td>
              </tr>
              <tr>
                <td>
                  <code>done</code>, <code>ticked</code>
                </td>
                <td>yes or no, list</td>
                <td>Read or not, and which actions are ticked</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>overviews</h2>
        <p className="muted">A book has all its cards once this row exists.</p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>book_id</code>
                </td>
                <td>uuid</td>
                <td>The book. Goes when the book goes</td>
              </tr>
              <tr>
                <td>
                  <code>author</code>
                </td>
                <td>text</td>
                <td>As printed in the book, or empty</td>
              </tr>
              <tr>
                <td>
                  <code>paragraph</code>
                </td>
                <td>text</td>
                <td>The book in one paragraph</td>
              </tr>
              <tr>
                <td>
                  <code>ideas</code>
                </td>
                <td>list</td>
                <td>Its five big ideas</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>figures</h2>
        <p className="muted">The pictures themselves are in the file storage.</p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>book_id</code>
                </td>
                <td>uuid</td>
                <td>The book. Goes when the book goes</td>
              </tr>
              <tr>
                <td>
                  <code>page</code>, <code>offset</code>
                </td>
                <td>integer</td>
                <td>Where it stands in the book</td>
              </tr>
              <tr>
                <td>
                  <code>caption</code>
                </td>
                <td>text</td>
                <td>The book's own caption, or empty</td>
              </tr>
              <tr>
                <td>
                  <code>mime</code>, <code>storage_key</code>
                </td>
                <td>text</td>
                <td>PNG, JPEG, GIF or WebP, and where it is stored</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>jobs</h2>
        <p className="muted">A book never has two unfinished jobs.</p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>owner_id</code>, <code>book_id</code>
                </td>
                <td>uuid</td>
                <td>The reader and the book</td>
              </tr>
              <tr>
                <td>
                  <code>kind</code>
                </td>
                <td>text</td>
                <td>
                  <code>build</code> or <code>cards</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>status</code>
                </td>
                <td>text</td>
                <td>
                  <code>queued</code>, <code>running</code>, <code>done</code> or{' '}
                  <code>failed</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>step</code>, <code>error</code>
                </td>
                <td>text</td>
                <td>What it does now, or why it stopped</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>outbox_events</h2>
        <p className="muted">
          Changes that Qdrant and the file storage still have to follow. Finished ones are forgotten
          after 30 days.
        </p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>kind</code>
                </td>
                <td>text</td>
                <td>
                  <code>index_summaries</code>, <code>index_passages</code> or{' '}
                  <code>delete_book</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>book_id</code>
                </td>
                <td>uuid</td>
                <td>The book, which may be gone already</td>
              </tr>
              <tr>
                <td>
                  <code>status</code>, <code>attempts</code>, <code>next_try_at</code>
                </td>
                <td>text, integer, time</td>
                <td>
                  <code>waiting</code>, <code>done</code> or <code>failed</code>, and when it is
                  tried again
                </td>
              </tr>
              <tr>
                <td>
                  <code>error</code>
                </td>
                <td>text</td>
                <td>What went wrong the last time</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>Embeddings</h2>
        <p className="muted">
          Qdrant collection called library. The texts are not in it, only their ids.
        </p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Field</th>
                <th>Type</th>
                <th>Meaning</th>
              </tr>
              <tr>
                <td>
                  <code>id</code>
                </td>
                <td>uuid</td>
                <td>The same id as the summary or passage</td>
              </tr>
              <tr>
                <td>
                  <code>vector</code>
                </td>
                <td>384 numbers</td>
                <td>The meaning, made on the Mac by the small MiniLM model</td>
              </tr>
              <tr>
                <td>
                  <code>owner_id</code>, <code>book_id</code>
                </td>
                <td>text</td>
                <td>Every search is limited to these</td>
              </tr>
              <tr>
                <td>
                  <code>kind</code>
                </td>
                <td>text</td>
                <td>
                  <code>summary</code> or <code>original</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>chapter</code>
                </td>
                <td>text</td>
                <td>Chapter title</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </Page>
  );
}
