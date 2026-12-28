import { useSuspenseQuery } from '@tanstack/react-query';
import { Link, useNavigate, useSearchParams } from 'react-router';
import { libraryQuery } from '../../api/queries';
import { paths } from '../../app/paths';
import { Page } from '../../components/Page';
import { Talk } from './Talk';
import type { About } from './talks';

export function AskPage() {
  const { data } = useSuspenseQuery(libraryQuery);
  const [params] = useSearchParams();
  const navigate = useNavigate();
  const books = data.filter((book) => book.status === 'ready');
  const shelves = [...new Set(books.map((book) => book.shelf))];

  if (!books.length) {
    return (
      <Page title="Ask">
        <h1>Ask your books</h1>
        <p>
          Add a book first. <Link to={paths.library}>Open the library</Link>
        </p>
      </Page>
    );
  }

  const book = books.find(({ id }) => id === params.get('book'));
  const shelf = shelves.find((name) => name === params.get('shelf'));
  let about: About = {};
  let address = paths.ask;
  if (book) {
    about = { book_id: book.id };
    address = paths.askBook(book.id);
  } else if (shelf !== undefined) {
    about = { shelf };
    address = paths.askShelf(shelf);
  }

  return (
    <Page title="Ask">
      <h1>Ask your books</h1>
      <label>
        Answer from
        <select
          value={address}
          onChange={(event) => void navigate(event.target.value, { preventScrollReset: true })}
        >
          <option value={paths.ask}>All books</option>
          <optgroup label="One shelf">
            {shelves.map((name) => (
              <option key={name} value={paths.askShelf(name)}>
                {name}
              </option>
            ))}
          </optgroup>
          <optgroup label="One book">
            {books.map(({ id, title }) => (
              <option key={id} value={paths.askBook(id)}>
                {title}
              </option>
            ))}
          </optgroup>
        </select>
      </label>
      <Talk
        key={address}
        about={about}
        placeholder="Summarise chapter 2, or: where is the lighthouse mentioned?"
      />
    </Page>
  );
}
