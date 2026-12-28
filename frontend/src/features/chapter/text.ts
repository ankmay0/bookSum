import type { CardDetail, CardFigure, CondensedPart } from '../../api/types';

export const condensedShare = (card: CardDetail) =>
  Math.round((card.condensed_words / card.source_words) * 100);

/** Join the printed line ends of the book, but keep short lines such as headings. */
export const unwrap = (text: string) => text.replace(/([^\n]{45,})\n(?!\n)/g, '$1 ');

/** Each figure goes to the condensed part that covers its passage. The last part takes what is left. */
export function figuresByPart(parts: CondensedPart[], figures: CardFigure[]): CardFigure[][] {
  let used = 0;
  return parts.map((part, i) => {
    const isLast = i === parts.length - 1;
    const end = figures.findLastIndex((figure) => isLast || figure.number <= part.last) + 1;
    const mine = figures.slice(used, end);
    used = Math.max(used, end);
    return mine;
  });
}

/** "4-7" means passages 4 to 7, "4" only passage 4. Null if nothing should be marked. */
export function parsePassages(range: string | null): { first: number; last: number } | null {
  const [, first, last = first] = /^(\d+)(?:-(\d+))?$/.exec(range ?? '') ?? [];
  return first ? { first: Number(first), last: Number(last) } : null;
}
