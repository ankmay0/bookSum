import { Page } from '../../components/Page';
import { Arrow } from './Arrow';

export function ArchitecturePage() {
  return (
    <Page title="Architecture" className="guide">
      <h1>Architecture</h1>
      <p className="muted">The parts of bookSum and how they connect.</p>

      <section className="card doc">
        <h2>Architecture</h2>
        <p className="muted">
          A request goes down from your browser. The answer comes back up the same way.
        </p>
        <h3 className="layer">Your browser</h3>
        <div className="tiles">
          <div className="node blue">
            <b>Web pages</b>
            <small>
              <code>frontend/</code>: a React app with the reader and these guides
            </small>
          </div>
          <div className="node amber">
            <b>Sign-in page</b>
            <small>Keycloak asks for your name and password. bookSum never sees the password</small>
          </div>
        </div>
        <Arrow />
        <h3 className="layer">
          The API, <code>app/main.py</code>
        </h3>
        <div className="tiles">
          <div className="node blue">
            <b>
              <code>routers/</code>
            </b>
            <small>
              One place for every address under <code>/api/v1</code>, plus the health checks
            </small>
          </div>
          <div className="node blue">
            <b>
              <code>core/</code>
            </b>
            <small>Settings, errors, logs, limits and safe headers around every request</small>
          </div>
        </div>
        <Arrow />
        <h3 className="layer">
          Five modules, <code>app/modules/</code>
        </h3>
        <div className="tiles">
          <div className="node amber">
            <b>
              <code>auth</code>
            </b>
            <small>Sign-in, and who may do what</small>
          </div>
          <div className="node green">
            <b>
              <code>books</code>
            </b>
            <small>Files, texts, pictures, search and shelves</small>
          </div>
          <div className="node blue">
            <b>
              <code>reader</code>
            </b>
            <small>Cards, overviews and your reading progress</small>
          </div>
          <div className="node amber">
            <b>
              <code>jobs</code>
            </b>
            <small>What the background work is doing</small>
          </div>
          <div className="node purple">
            <b>
              <code>ai</code>
            </b>
            <small>The LangGraph flows: read a book, make its cards, answer a question</small>
          </div>
        </div>
        <Arrow />
        <h3 className="layer">
          Background, <code>app/workers/</code>
        </h3>
        <div className="tiles">
          <div className="node green">
            <b>Worker</b>
            <small>Reads books and makes cards, up to two jobs at a time</small>
          </div>
          <div className="node amber">
            <b>Timetable</b>
            <small>
              Every minute it updates the search index and looks for jobs that lost their worker
            </small>
          </div>
        </div>
        <Arrow />
        <h3 className="layer">Services and storage</h3>
        <div className="tiles">
          <div className="node blue">
            <b>PostgreSQL</b>
            <small>
              The truth: books, texts, cards, progress and jobs. Also the search by words
            </small>
          </div>
          <div className="node green">
            <b>Qdrant</b>
            <small>Embeddings, for the search by meaning. Can always be built again</small>
          </div>
          <div className="node amber">
            <b>File storage</b>
            <small>S3-compatible: the original files and the pictures</small>
          </div>
          <div className="node amber">
            <b>Redis, twice</b>
            <small>
              One remembers for a moment (limits, sign-ins), one keeps the queue of jobs
            </small>
          </div>
          <div className="node purple">
            <b>Qwen 3.6</b>
            <small>Local AI model on the Mac, port 8000</small>
          </div>
          <div className="node blue">
            <b>Langfuse</b>
            <small>Optional: a log of each AI step</small>
          </div>
        </div>
      </section>

      <section className="card doc">
        <h2>Inside a module</h2>
        <p className="muted">A module has only the files it needs.</p>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>File</th>
                <th>Job</th>
              </tr>
              <tr>
                <td>
                  <code>router.py</code>
                </td>
                <td>Reads the request, calls the service, sends the reply. No decisions here</td>
              </tr>
              <tr>
                <td>
                  <code>schemas.py</code>
                </td>
                <td>The shape of what comes in and goes out</td>
              </tr>
              <tr>
                <td>
                  <code>services.py</code>
                </td>
                <td>The rules. The only file other modules may call</td>
              </tr>
              <tr>
                <td>
                  <code>repository.py</code>
                </td>
                <td>The database queries</td>
              </tr>
              <tr>
                <td>
                  <code>models.py</code>
                </td>
                <td>The tables</td>
              </tr>
              <tr>
                <td>
                  <code>dependencies.py</code>
                </td>
                <td>Puts the parts together</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>
          Inside the <code>ai</code> module
        </h2>
        <div className="scroll">
          <table>
            <tbody>
              <tr>
                <th>Folder</th>
                <th>What is in it</th>
              </tr>
              <tr>
                <td>
                  <code>graphs/</code>
                </td>
                <td>
                  The three flows, each drawn as steps: <code>build</code>, <code>cards</code> (with{' '}
                  <code>chapter</code> for one chapter) and <code>question</code>
                </td>
              </tr>
              <tr>
                <td>
                  <code>nodes/</code>
                </td>
                <td>The steps. Each box of the diagrams is one function</td>
              </tr>
              <tr>
                <td>
                  <code>tools/</code>
                </td>
                <td>
                  The library the steps read and write, the chapter splitter and the quote check
                </td>
              </tr>
              <tr>
                <td>
                  <code>prompts/</code>
                </td>
                <td>Every text sent to the model</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section className="card doc">
        <h2>Good to know</h2>
        <ul>
          <li>Every book belongs to one reader. Another reader's book answers "not found".</li>
          <li>
            The books, the AI model and the embeddings stay on the Mac. If Langfuse is connected,
            questions and the text used are logged there. Without all three Langfuse settings
            nothing is traced or sent.
          </li>
          <li>
            If the app stops while a book is read or cards are made, the work goes on by itself a
            few minutes after the start.
          </li>
          <li>
            If Qdrant is away for a while, nothing is lost. The changes wait in PostgreSQL and are
            tried again.
          </li>
        </ul>
      </section>
    </Page>
  );
}
