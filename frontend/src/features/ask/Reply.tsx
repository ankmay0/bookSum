import { Link } from 'react-router';
import type { Answer } from '../../api/types';
import { Badge } from '../../components/Badge';
import { dotted, pages } from '../../components/format';

interface Props {
  answer: Answer;
  sourceLink?: (passages: string) => string;
}

export function Reply({ answer, sourceLink }: Props) {
  const { doubts, sources } = answer;
  return (
    <>
      <div className="text">
        {sourceLink ? <LinkedText text={answer.answer} sourceLink={sourceLink} /> : answer.answer}
      </div>
      {doubts?.length === 0 && (
        <p>
          <Badge colour="green">✓ Checked against the book</Badge>
        </p>
      )}
      {doubts && doubts.length > 0 && (
        <p className="note">
          <Badge colour="amber">Check this</Badge> The text found does not clearly back up:{' '}
          {doubts.map((doubt) => `“${doubt}”`).join(' ')}
        </p>
      )}
      {sources.length > 0 && (
        <details>
          <summary>See the text used ({sources.length})</summary>
          {sources.map((source, i) => (
            <div key={i}>
              <strong>
                {dotted(
                  source.number !== null && `§${source.number}`,
                  source.title,
                  pages(source.unit, source.page, source.last_page),
                  source.chapter,
                  source.kind === 'summary' && 'summary',
                )}
              </strong>
              <blockquote>{source.text}</blockquote>
            </div>
          ))}
        </details>
      )}
    </>
  );
}

/** Turns "§4" and "§4-7" in an answer into links to the original text. */
function LinkedText({ text, sourceLink }: { text: string; sourceLink: (p: string) => string }) {
  const parts = text.split(/(§\s*\d+(?:\s*[-–]\s*§?\s*\d+)?)/); // every second part is a § number
  return parts.map((part, i) =>
    i % 2 ? (
      <Link key={i} to={sourceLink((part.match(/\d+/g) ?? []).join('-'))}>
        {part}
      </Link>
    ) : (
      part
    ),
  );
}
