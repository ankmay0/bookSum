import type { BookDetail } from '../../api/types';
import { dotted, pages } from '../../components/format';

export function LongSummary({ book }: { book: BookDetail }) {
  return (
    <details className="card">
      <summary>Longer summary</summary>
      <div className="text">{book.summary}</div>
      {book.chapters.map((part) => (
        <details key={`${part.page}-${part.chapter}`}>
          <summary>{dotted(part.chapter, pages(book.unit, part.page, part.last_page))}</summary>
          <div className="text">{part.text}</div>
        </details>
      ))}
    </details>
  );
}
