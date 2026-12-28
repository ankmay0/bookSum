import { Fragment, useEffect } from 'react';
import { Link, useSearchParams } from 'react-router';
import { paths } from '../../app/paths';
import { pages } from '../../components/format';
import { Page } from '../../components/Page';
import { BookFigure } from './BookFigure';
import { parsePassages, unwrap } from './text';
import { useChapter } from './useChapter';

export function SourcePage() {
  const { bookId, number, book, card } = useChapter();
  const [params] = useSearchParams();
  const marked = parsePassages(params.get('passages'));
  const first = marked?.first;

  useEffect(() => {
    if (first) document.getElementById(`p${first}`)?.scrollIntoView({ block: 'center' });
  }, [first]);

  return (
    <Page title={card.chapter}>
      <Link to={paths.chapter(bookId, number)}>← Back to card</Link>
      <p className="label">Original text · {pages(book.unit, card.page, card.last_page)}</p>
      <h1>{card.chapter}</h1>
      <article className="card reading">
        {card.source.map((passage, i) => {
          const n = i + 1;
          const isMarked = marked && n >= marked.first && n <= marked.last;
          return (
            <Fragment key={n}>
              <div id={`p${n}`} className={isMarked ? 'passage marked' : 'passage'}>
                <span className="muted">
                  §{n} · {pages(book.unit, passage.page)}
                </span>
                <p className="text">{unwrap(passage.text)}</p>
              </div>
              {card.figures
                .filter((figure) => figure.number === n)
                .map((figure) => (
                  <BookFigure key={figure.id} figure={figure} unit={book.unit} />
                ))}
            </Fragment>
          );
        })}
      </article>
    </Page>
  );
}
