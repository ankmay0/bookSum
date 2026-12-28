import { useSuspenseQueries } from '@tanstack/react-query';
import { useState } from 'react';
import { Link } from 'react-router';
import { libraryQuery, quoteQuery } from '../../api/queries';
import { paths } from '../../app/paths';
import { plural } from '../../components/format';
import { Page } from '../../components/Page';
import { AddBookForm } from './AddBookForm';
import { BookTile } from './BookTile';
import { QuoteOfTheDay } from './QuoteOfTheDay';

function greeting() {
  const hour = new Date().getHours();
  if (hour < 12) return 'Good morning';
  return hour < 18 ? 'Good afternoon' : 'Good evening';
}

export function LibraryPage() {
  const [{ data: books }, { data: quote }] = useSuspenseQueries({
    queries: [libraryQuery, quoteQuery],
  });
  const [adding, setAdding] = useState(false);
  const shelves = [...new Set(books.map((book) => book.shelf))];
  const toggleForm = () => setAdding((open) => !open);

  return (
    <Page title="Library" className="wide">
      <p className="muted">{greeting()}</p>
      <div className="row">
        <h1 className="grow">Your library</h1>
        <button type="button" className="button" aria-expanded={adding} onClick={toggleForm}>
          + Add book
        </button>
      </div>
      {adding && <AddBookForm shelves={shelves} onAdded={() => setAdding(false)} />}
      {quote && <QuoteOfTheDay quote={quote} />}
      {shelves.map((shelf) => {
        const onShelf = books.filter((book) => book.shelf === shelf);
        return (
          <section key={shelf}>
            <div className="row shelf">
              <h2 className="grow">{shelf}</h2>
              <span className="muted">{plural(onShelf.length, 'book')}</span>
              <Link to={paths.askShelf(shelf)}>Ask this shelf</Link>
            </div>
            <div className="books">
              {onShelf.map((book) => (
                <BookTile key={book.id} book={book} />
              ))}
            </div>
          </section>
        );
      })}
      <button type="button" className="add-tile" onClick={toggleForm}>
        + {books.length ? 'Add your next book' : 'Add your first book'}
        <small>PDF, EPUB, TXT or Markdown, up to 25 MB</small>
      </button>
    </Page>
  );
}
