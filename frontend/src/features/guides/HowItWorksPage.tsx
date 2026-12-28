import { Page } from '../../components/Page';
import { Arrow } from './Arrow';

export function HowItWorksPage() {
  return (
    <Page title="How it works" className="guide">
      <h1>How it works</h1>
      <p className="muted">From your book to an answer, step by step.</p>

      <section className="card" id="how" aria-labelledby="how-title">
        <h2 id="how-title">How it works</h2>
        <p className="muted sub">Two retrieval paths · One query router · One final answer</p>

        <div className="node blue">
          <b>1. Upload PDF</b>
          <small>User uploads a book</small>
        </div>
        <Arrow />
        <div className="node blue">
          <b>2. Document Processing</b>
          <small>Extract text · detect chapters · preserve page boundaries</small>
        </div>
        <Arrow />

        <div className="branches">
          <section className="branch a">
            <h3>Pipeline A — Summarization</h3>
            <p>For general questions</p>
            <div className="node">
              <b>Chunk the document</b>
              <small>Split text into manageable chunks</small>
            </div>
            <Arrow />
            <div className="node">
              <b>Summarize each chunk</b>
            </div>
            <Arrow />
            <div className="node">
              <b>Combine summaries</b>
              <small>Chapter summaries → book summary</small>
            </div>
            <Arrow />
            <div className="node">
              <b>Generate embeddings</b>
            </div>
            <Arrow />
            <div className="node green">
              <b>Vector Database</b>
              <small>Store embeddings + source references</small>
            </div>
          </section>

          <section className="branch b">
            <h3>Pipeline B — Page Index</h3>
            <p>For precise questions</p>
            <div className="node">
              <b>Detect document structure</b>
              <small>Chapters and sections</small>
            </div>
            <Arrow />
            <div className="node">
              <b>Map pages to chapters</b>
            </div>
            <Arrow />
            <div className="node">
              <b>Index paragraphs / text offsets</b>
            </div>
            <Arrow />
            <div className="node">
              <b>Build page index</b>
            </div>
            <Arrow />
            <div className="node amber">
              <b>Precision Index</b>
              <small>Exact page and passage lookup</small>
            </div>
          </section>
        </div>

        <Arrow />
        <div className="node purple">
          <b>3. User Asks a Question</b>
          <small>Ask anything about the uploaded book</small>
        </div>
        <Arrow />
        <div className="node purple">
          <b>4. Hybrid Query Router</b>
          <small>Rules first · LLM classifies ambiguous intent</small>
        </div>
        <Arrow />
        <div className="route-label">
          <div className="a">General / conceptual question</div>
          <div className="b">Exact / location-specific question</div>
        </div>
        <div className="branches" style={{ marginTop: 8 }}>
          <div className="node green">
            <b>Semantic Search</b>
            <small>Search vector DB → retrieve summaries and supporting original chunks</small>
          </div>
          <div className="node amber">
            <b>Precision Search</b>
            <small>Search page index → retrieve exact original passage</small>
          </div>
        </div>
        <Arrow />
        <div className="node blue">
          <b>5. LLM Answer Generation</b>
          <small>Use retrieved source text · explain · include page references</small>
        </div>
        <Arrow />
        <div className="node green">
          <b>Final Answer to User</b>
        </div>
        <p className="muted note">
          Important: keep original PDF text and links to source pages. Summaries are useful for
          retrieval, but the original text remains the source of truth.
        </p>
      </section>

      <section className="card" style={{ textAlign: 'center' }} aria-labelledby="cards-title">
        <h2 id="cards-title">How the reader cards are made</h2>
        <p className="muted sub">After the upload, for every chapter</p>
        <div className="node blue">
          <b>Take the original text of one chapter</b>
          <small>Contents, copyright and notes pages are left out</small>
        </div>
        <Arrow />
        <div className="node green">
          <b>Condense it</b>
          <small>
            About a quarter of the words, in the book's own order, with the book's figures
          </small>
        </div>
        <Arrow />
        <div className="node purple">
          <b>Write the reader card</b>
          <small>One line, key ideas, diagram, quote, things to try, a quick check</small>
        </div>
        <Arrow />
        <div className="node amber">
          <b>Verify</b>
          <small>
            Quotes must match the book word for word. Statements the text does not support are
            removed
          </small>
        </div>
        <Arrow />
        <div className="node blue">
          <b>The book in one paragraph and five big ideas</b>
          <small>Written from the checked cards</small>
        </div>
        <p className="muted note">
          Every condensed section and every quote links back to the original text.
        </p>
      </section>
    </Page>
  );
}
