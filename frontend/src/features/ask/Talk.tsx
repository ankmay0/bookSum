import { useState, type KeyboardEvent, type SubmitEvent } from 'react';
import { ErrorMessage } from '../../components/ErrorMessage';
import { Reply } from './Reply';
import { useTalks, type About } from './talks';

interface Props {
  about: About;
  placeholder: string;
  /** Where a § number in the answer leads. Only for questions about one chapter. */
  sourceLink?: (passages: string) => string;
}

export function Talk({ about, placeholder, sourceLink }: Props) {
  const talks = useTalks();
  const [text, setText] = useState('');
  const exchanges = talks.exchanges(about);
  const waiting = exchanges.some(({ answer, error }) => !answer && !error);

  async function submit(event: SubmitEvent) {
    event.preventDefault();
    const question = text.trim();
    if (!question || waiting) return;
    if (await talks.ask(question, about)) setText('');
  }

  function sendOnEnter(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key !== 'Enter' || event.shiftKey || event.nativeEvent.isComposing) return;
    event.preventDefault();
    event.currentTarget.form?.requestSubmit();
  }

  return (
    <>
      <form className="card ask" onSubmit={(event) => void submit(event)}>
        <label>
          Question
          <textarea
            rows={2}
            maxLength={2000}
            required
            placeholder={placeholder}
            value={text}
            onChange={(event) => setText(event.target.value)}
            onKeyDown={sendOnEnter}
          />
        </label>
        <button className="button" disabled={waiting}>
          Ask
        </button>
      </form>
      <div aria-live="polite">
        {exchanges.map(({ id, question, answer, error }) => (
          <section key={id} className="card">
            <h2>{question}</h2>
            {answer && <Reply answer={answer} sourceLink={sourceLink} />}
            {!answer && !error && <p className="muted">Looking it up…</p>}
            <ErrorMessage error={error ?? null} />
          </section>
        ))}
      </div>
    </>
  );
}
