import { useSuspenseQuery } from '@tanstack/react-query';
import { Link, useParams } from 'react-router';
import { bookQuery } from '../../api/queries';
import { paths } from '../../app/paths';
import { Cover } from '../../components/Cover';
import { dotted, pages, plural } from '../../components/format';
import { Page } from '../../components/Page';
import { ChapterList } from './ChapterList';
import { LongSummary } from './LongSummary';
import { MakingNote } from './MakingNote';
import { ManageBook } from './ManageBook';

export function BookPage() {
  const { bookId = '' } = useParams();
  const { data: book } = useSuspenseQuery(bookQuery(bookId));
  const { overview, cards } = book;

  if (book.status !== 'ready') {
    return (
      <Page title={book.title}>
        <Link to={paths.library}>← Library</Link>
        <h1>{book.title}</h1>
        <MakingNote book={book} />
        <ManageBook key={book.id} book={book} />
      </Page>
    );
  }

  const next = cards.find((card) => !card.done);
  const started = cards.some((card) => card.done);
  const minutes = cards.reduce((sum, card) => sum + card.minutes, 0);
  return (
    <Page title={book.title}>
      <Link to={paths.library}>← Library</Link>
      <div className="book-head">
        <Cover book={book} big />
        <div>
          <h1>{book.title}</h1>
          {overview?.author && <p>{overview.author}</p>}
          <p className="muted">
            {overview
              ? dotted(plural(cards.length, 'reader card'), `~${minutes} min total`)
              : pages(`${book.unit}s`, 1, book.pages)}
          </p>
        </div>
      </div>
      <MakingNote book={book} />
      <div className="row">
        {next && (
          <Link className="button" to={paths.chapter(book.id, next.number)}>
            {started ? 'Continue reading' : 'Start reading'}
          </Link>
        )}
        <Link className="button quiet" to={paths.askBook(book.id)}>
          Ask this book
        </Link>
      </div>
      {overview && (
        <>
          <section className="card">
            <h2>The book in one paragraph</h2>
            <p className="text">{overview.paragraph}</p>
          </section>
          <section className="card">
            <h2>Big {overview.ideas.length} ideas</h2>
            <ol className="ideas">
              {overview.ideas.map((idea) => (
                <li key={idea}>{idea}</li>
              ))}
            </ol>
          </section>
        </>
      )}
      {cards.length > 0 && <ChapterList bookId={book.id} cards={cards} next={next} />}
      <LongSummary book={book} />
      <ManageBook key={book.id} book={book} />
    </Page>
  );
}
