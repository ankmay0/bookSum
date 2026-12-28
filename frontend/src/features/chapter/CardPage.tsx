import { Link } from 'react-router';
import { paths } from '../../app/paths';
import { Badge } from '../../components/Badge';
import { ErrorMessage } from '../../components/ErrorMessage';
import { pages } from '../../components/format';
import { Page } from '../../components/Page';
import { ConceptDiagram } from './ConceptDiagram';
import { condensedShare } from './text';
import { useChapter } from './useChapter';
import { useSaveProgress } from './useSaveProgress';

export function CardPage() {
  const { bookId, number, book, card } = useChapter();
  const save = useSaveProgress(bookId, number);
  const { one_line, diagram, ideas, quote, actions, question, answer } = card.card;
  const { done, ticked } = card;
  const next = book.cards[book.cards.findIndex((other) => other.number === card.number) + 1];
  const place = `Ch. ${card.number}${book.overview ? ` of ${book.cards.length}` : ''}`;

  const toggleAction = (i: number) =>
    save.mutate({
      done,
      ticked: ticked.includes(i) ? ticked.filter((j) => j !== i) : [...ticked, i],
    });

  return (
    <Page title={card.chapter}>
      <div className="row">
        <Link className="grow" to={paths.book(bookId)}>
          ← {book.title}
        </Link>
        <span className="muted">
          {place} · {card.minutes}-min read
        </span>
      </div>
      <p className="label">{pages(book.unit, card.page, card.last_page)}</p>
      <h1>{card.chapter}</h1>
      <p className="one-line">{one_line}</p>

      {diagram && <ConceptDiagram diagram={diagram} />}
      {ideas.length > 0 && (
        <section className="card">
          <h2>Key ideas</h2>
          <ol className="ideas">
            {ideas.map((idea) => (
              <li key={idea}>{idea}</li>
            ))}
          </ol>
        </section>
      )}
      {quote && (
        <section className="card quote">
          <blockquote>“{quote.text}”</blockquote>
          <p className="row">
            <Badge colour="green">✓ Word for word</Badge>
            <Link to={paths.source(bookId, number, quote.number)}>See in context</Link>
          </p>
        </section>
      )}
      <section className="card">
        <h2>Try this week</h2>
        {actions.map((action, i) => (
          <label key={action} className="tick">
            <input type="checkbox" checked={ticked.includes(i)} onChange={() => toggleAction(i)} />
            <span>{action}</span>
          </label>
        ))}
      </section>
      {question && (
        <section className="card">
          <h2>Quick check</h2>
          <p>{question}</p>
          <details key={question}>
            <summary>Show answer</summary>
            <p>{answer}</p>
          </details>
        </section>
      )}

      <ErrorMessage error={save.error} />
      <div className="actions">
        <Link className="button" to={paths.condensed(bookId, number)}>
          View more · condensed chapter (~{condensedShare(card)}%)
        </Link>
        <Link className="button quiet" to={paths.askChapter(bookId, number)}>
          Ask this chapter
        </Link>
        <Link className="button quiet" to={paths.source(bookId, number)}>
          Read source
        </Link>
        <button
          type="button"
          className="button quiet"
          aria-pressed={done}
          onClick={() => save.mutate({ done: !done, ticked })}
        >
          {done ? '✓ Read' : '✓ Mark done'}
        </button>
        {next && (
          <Link className="button quiet" to={paths.chapter(bookId, next.number)}>
            Next: Ch. {next.number} →
          </Link>
        )}
      </div>
    </Page>
  );
}
