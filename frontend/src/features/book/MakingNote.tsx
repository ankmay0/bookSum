import { useMutation, useQueryClient } from '@tanstack/react-query';
import { retryBook } from '../../api/endpoints';
import { bookQuery } from '../../api/queries';
import type { BookDetail } from '../../api/types';
import { Badge } from '../../components/Badge';
import { ErrorMessage } from '../../components/ErrorMessage';

/** How far the work on a book is, or why it stopped. */
export function MakingNote({ book }: { book: BookDetail }) {
  const queryClient = useQueryClient();
  const retry = useMutation({
    mutationFn: () => retryBook(book.id),
    onSuccess: () => queryClient.invalidateQueries({ queryKey: bookQuery(book.id).queryKey }),
  });

  if (!book.making) return null;
  if (!book.making.error) {
    return (
      <p className="note">
        <Badge colour="amber">Processing</Badge> {book.making.step}.
        {book.status === 'ready' && ' You can already ask this book.'}
      </p>
    );
  }
  return (
    <>
      <div className="error">
        <p>{book.making.error}</p>
        <button
          type="button"
          className="button quiet"
          disabled={retry.isPending}
          onClick={() => retry.mutate()}
        >
          Try again
        </button>
      </div>
      <ErrorMessage error={retry.error} />
    </>
  );
}
