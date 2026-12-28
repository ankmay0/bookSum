import { useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useRef, useState, type DragEvent, type SubmitEvent } from 'react';
import { addBook } from '../../api/endpoints';
import { libraryQuery } from '../../api/queries';
import { ErrorMessage } from '../../components/ErrorMessage';

interface Props {
  shelves: string[];
  onAdded: () => void;
}

export function AddBookForm({ shelves, onAdded }: Props) {
  const form = useRef<HTMLFormElement>(null);
  const fileInput = useRef<HTMLInputElement>(null);
  const [shelf, setShelf] = useState('');
  const queryClient = useQueryClient();
  const add = useMutation({
    mutationFn: addBook,
    onSuccess: async () => {
      await queryClient.invalidateQueries({ queryKey: libraryQuery.queryKey });
      onAdded();
    },
  });

  useEffect(() => {
    form.current?.scrollIntoView({ block: 'nearest' });
  }, []);

  function submit(event: SubmitEvent) {
    event.preventDefault();
    const file = fileInput.current?.files?.[0];
    if (file) add.mutate({ file, shelf });
  }

  function drop(event: DragEvent) {
    event.preventDefault();
    if (fileInput.current && event.dataTransfer.files.length) {
      fileInput.current.files = event.dataTransfer.files;
    }
  }

  return (
    <form
      ref={form}
      className="card"
      aria-label="Add a book"
      onSubmit={submit}
      onDragOver={(event) => event.preventDefault()}
      onDrop={drop}
    >
      <div className="row">
        <label className="grow">
          Book file
          <input ref={fileInput} type="file" accept=".pdf,.epub,.txt,.md,.markdown" required />
        </label>
        <label className="grow">
          Shelf
          <input
            type="text"
            list="shelf-names"
            maxLength={60}
            placeholder="My books"
            value={shelf}
            onChange={(event) => setShelf(event.target.value)}
          />
        </label>
        <button className="button" disabled={add.isPending}>
          Add to shelf
        </button>
      </div>
      <p className="muted">Choose or drop a file. Type a new name to start a new shelf.</p>
      <ErrorMessage error={add.error} />
      <datalist id="shelf-names">
        {shelves.map((name) => (
          <option key={name} value={name} />
        ))}
      </datalist>
    </form>
  );
}
