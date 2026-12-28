import { Link } from 'react-router';
import type { QuoteOfTheDay as Quote } from '../../api/types';
import { paths } from '../../app/paths';
import { dotted } from '../../components/format';

export function QuoteOfTheDay({ quote }: { quote: Quote }) {
  return (
    <section className="card day">
      <h2 className="label">Quote of the day</h2>
      <blockquote>“{quote.text}”</blockquote>
      <Link to={paths.source(quote.book_id, quote.number, quote.place)}>
        {dotted(quote.title, quote.chapter)}
      </Link>
    </section>
  );
}
