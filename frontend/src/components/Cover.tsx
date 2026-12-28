const COLOURS = ['#3346C9', '#0F766E', '#B45309', '#9D174D', '#4C1D95', '#1F4E79'];

interface Props {
  book: { id: string; title: string };
  big?: boolean;
}

/** A drawn cover. A book always keeps its colour, which comes from its ID. */
export function Cover({ book, big = false }: Props) {
  const background = COLOURS[parseInt(book.id.slice(0, 6), 16) % COLOURS.length];
  const words = book.title.split(/\s+/).slice(0, big ? 8 : 4);
  return (
    <div className={big ? 'cover big' : 'cover'} style={{ background }}>
      {words.join(' ')}
    </div>
  );
}
