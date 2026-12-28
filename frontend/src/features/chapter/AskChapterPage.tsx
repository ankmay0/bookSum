import { Link } from 'react-router';
import { paths } from '../../app/paths';
import { Page } from '../../components/Page';
import { Talk } from '../ask/Talk';
import { useChapter } from './useChapter';

export function AskChapterPage() {
  const { bookId, number, card } = useChapter();
  return (
    <Page title={`Ask ${card.chapter}`}>
      <Link to={paths.chapter(bookId, number)}>← Back to card</Link>
      <p className="label">Ask this chapter</p>
      <h1>{card.chapter}</h1>
      <Talk
        about={{ book_id: bookId, chapter: card.number }}
        placeholder="What is the main example?"
        sourceLink={(passages) => paths.source(bookId, number, passages)}
      />
    </Page>
  );
}
