import { Link } from 'react-router';
import { paths } from '../../app/paths';
import { readingMinutes } from '../../components/format';
import { Page } from '../../components/Page';
import { BookFigure } from './BookFigure';
import { condensedShare, figuresByPart } from './text';
import { useChapter } from './useChapter';

export function CondensedPage() {
  const { bookId, number, book, card } = useChapter();
  const figures = figuresByPart(card.condensed, card.figures);
  return (
    <Page title={card.chapter}>
      <Link to={paths.chapter(bookId, number)}>← Back to card</Link>
      <p className="label">
        Condensed · ~{condensedShare(card)}% · {readingMinutes(card.condensed_words)} min
      </p>
      <h1>{card.chapter}</h1>
      <article className="card reading">
        {card.condensed.map((part, i) => {
          const passages =
            part.first === part.last ? `${part.first}` : `${part.first}-${part.last}`;
          return (
            <section key={i}>
              <h2>{part.heading}</h2>
              <p className="text">{part.text}</p>
              {figures[i]?.map((figure) => (
                <BookFigure key={figure.id} figure={figure} unit={book.unit} />
              ))}
              <Link className="source-link" to={paths.source(bookId, number, passages)}>
                Source §{passages}
              </Link>
            </section>
          );
        })}
      </article>
      <div className="actions">
        <Link className="button" to={paths.chapter(bookId, number)}>
          Back to card
        </Link>
        <Link className="button quiet" to={paths.source(bookId, number)}>
          Read full source
        </Link>
        <Link className="button quiet" to={paths.askChapter(bookId, number)}>
          Ask this chapter
        </Link>
      </div>
    </Page>
  );
}
