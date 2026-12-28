import { useSuspenseQueries } from '@tanstack/react-query';
import { useParams } from 'react-router';
import { bookQuery, cardQuery } from '../../api/queries';

/** The book and the chapter named in the address, for the four chapter screens. */
export function useChapter() {
  const { bookId = '', number = '' } = useParams();
  const [{ data: book }, { data: card }] = useSuspenseQueries({
    queries: [bookQuery(bookId), cardQuery(bookId, number)],
  });
  return { bookId, number, book, card };
}
