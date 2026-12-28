import { expect, test } from 'vitest';
import type { CardFigure, CondensedPart } from '../../api/types';
import { figuresByPart, parsePassages, unwrap } from './text';

const part = (first: number, last: number): CondensedPart => ({
  heading: '',
  text: '',
  first,
  last,
});
const figure = (number: number): CardFigure => ({ id: `${number}`, caption: '', page: 1, number });

test('every figure is shown once, beside the part that covers it', () => {
  const shown = figuresByPart([part(1, 3), part(4, 6)], [figure(2), figure(5), figure(9)]);
  expect(shown.map((figures) => figures.map(({ id }) => id))).toEqual([['2'], ['5', '9']]);
});

test('printed line ends are joined, headings and paragraphs are kept', () => {
  const line = 'This printed line of the book is long enough to go on';
  expect(unwrap(`Heading\n${line}\nand on.\n\nNew`)).toBe(`Heading\n${line} and on.\n\nNew`);
});

test('reads which passages to mark', () => {
  expect(parsePassages('4-7')).toEqual({ first: 4, last: 7 });
  expect(parsePassages('4')).toEqual({ first: 4, last: 4 });
  expect(parsePassages(null)).toBeNull();
  expect(parsePassages('x')).toBeNull();
});
