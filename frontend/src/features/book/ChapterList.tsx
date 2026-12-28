import { Link } from 'react-router';
import type { BookDetail } from '../../api/types';
import { paths } from '../../app/paths';
import { Badge } from '../../components/Badge';
import { ProgressBar } from '../../components/ProgressBar';

type CardLine = BookDetail['cards'][number];

interface Props {
  bookId: string;
  cards: CardLine[];
  next?: CardLine;
}

export function ChapterList({ bookId, cards, next }: Props) {
  const done = cards.filter((card) => card.done).length;
  return (
    <section className="card">
      <div className="row">
        <h2 className="grow">Chapters</h2>
        <span className="muted">
          {done} of {cards.length} read
        </span>
      </div>
      <ProgressBar done={done} total={cards.length} />
      <ol className="chapters">
        {cards.map((card) => (
          <li key={card.number}>
            <Link to={paths.chapter(bookId, card.number)}>
              <span className="count">{card.number}</span>
              <span className="grow">{card.chapter}</span>
              <CardState card={card} isNext={card === next} />
            </Link>
          </li>
        ))}
      </ol>
    </section>
  );
}

function CardState({ card, isNext }: { card: CardLine; isNext: boolean }) {
  if (card.done) return <Badge colour="green">✓ Read</Badge>;
  if (isNext) return <Badge colour="blue">Next</Badge>;
  return <Badge>{card.minutes} min</Badge>;
}
