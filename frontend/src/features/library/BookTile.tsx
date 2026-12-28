import { Link } from 'react-router';
import type { LibraryBook } from '../../api/types';
import { paths } from '../../app/paths';
import { Badge } from '../../components/Badge';
import { Cover } from '../../components/Cover';
import { dotted, pages, plural } from '../../components/format';
import { ProgressBar } from '../../components/ProgressBar';

export function BookTile({ book }: { book: LibraryBook }) {
  const size = book.cards_ready
    ? dotted(plural(book.cards, 'reader card'), `~${book.minutes} min`)
    : book.pages > 0 && pages(`${book.unit}s`, 1, book.pages);
  return (
    <Link className="card book" to={paths.book(book.id)}>
      <Cover book={book} />
      <div>
        <h3>{book.title}</h3>
        <p className="muted">{dotted(book.author, size)}</p>
        <BookState book={book} />
      </div>
    </Link>
  );
}

function BookState({ book }: { book: LibraryBook }) {
  if (book.making?.error) {
    return <Badge>{book.status === 'failed' ? 'Could not be read' : 'Cards not finished'}</Badge>;
  }
  if (book.making) {
    return (
      <>
        <Badge colour="amber">Processing</Badge>
        <p className="muted">{book.making.step}</p>
      </>
    );
  }
  return (
    <>
      <ProgressBar done={book.cards_done} total={book.cards} />
      <p className="muted">
        {book.cards_done} of {book.cards} cards read
      </p>
    </>
  );
}
