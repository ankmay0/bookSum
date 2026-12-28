import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useState, type SubmitEvent } from 'react';
import { useNavigate } from 'react-router';
import { moveBook, removeBook } from '../../api/endpoints';
import { bookQuery, libraryQuery, quoteQuery } from '../../api/queries';
import type { BookDetail } from '../../api/types';
import { paths } from '../../app/paths';
import { ErrorMessage } from '../../components/ErrorMessage';

export function ManageBook({ book }: { book: BookDetail }) {
  const [shelf, setShelf] = useState(book.shelf);
  const [confirming, setConfirming] = useState(false);
  const navigate = useNavigate();
  const queryClient = useQueryClient();

  const backToLibrary = async () => {
    await Promise.all([
      queryClient.invalidateQueries({ queryKey: libraryQuery.queryKey }),
      queryClient.invalidateQueries({ queryKey: quoteQuery.queryKey }),
    ]);
    await navigate(paths.library);
    queryClient.removeQueries({ queryKey: bookQuery(book.id).queryKey });
  };
  const move = useMutation({
    mutationFn: () => moveBook(book.id, shelf),
    onSuccess: backToLibrary,
  });
  const remove = useMutation({ mutationFn: () => removeBook(book.id), onSuccess: backToLibrary });
  const busy = move.isPending || remove.isPending;

  function submit(event: SubmitEvent) {
    event.preventDefault();
    move.mutate();
  }

  return (
    <details className="card">
      <summary>Manage book</summary>
      <form className="row" onSubmit={submit}>
        <label className="grow">
          Shelf
          <input
            type="text"
            maxLength={60}
            required
            value={shelf}
            onChange={(event) => setShelf(event.target.value)}
          />
        </label>
        <button className="button quiet" disabled={busy}>
          Move
        </button>
        <button
          type="button"
          className="button quiet danger"
          disabled={busy}
          onClick={() => (confirming ? remove.mutate() : setConfirming(true))}
        >
          {confirming ? 'Click again to remove for good' : 'Remove book'}
        </button>
      </form>
      <ErrorMessage error={move.error ?? remove.error} />
    </details>
  );
}
