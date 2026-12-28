import type { BookDetail, CardDetail, LibraryBook, QuoteOfTheDay } from '../api/types';

const ID = '17ff0000-0000-4000-8000-000000000001';

const base: LibraryBook = {
  id: ID,
  title: 'The Lighthouse Ledger',
  shelf: 'Sea stories',
  unit: 'Page',
  pages: 40,
  status: 'ready',
  making: null,
  author: 'A. Writer',
  cards_ready: true,
  cards: 2,
  cards_done: 1,
  minutes: 6,
};

export const library: LibraryBook[] = [
  base,
  {
    ...base,
    id: '2a000000-0000-4000-8000-000000000002',
    title: 'Quiet Habits',
    shelf: 'My books',
    status: 'building',
    making: { step: 'Summarising', error: null },
  },
];

export const quote: QuoteOfTheDay = {
  text: 'The lamp was lit at dusk.',
  place: 2,
  book_id: ID,
  number: 1,
  chapter: 'The keeper',
  title: base.title,
};

export const book: BookDetail = {
  id: ID,
  title: base.title,
  shelf: base.shelf,
  unit: 'Page',
  pages: 40,
  status: 'ready',
  making: null,
  summary: 'A keeper writes down every ship.',
  chapters: [{ chapter: 'The keeper', page: 1, last_page: 20, text: 'He arrives.' }],
  overview: { author: 'A. Writer', paragraph: 'One paragraph.', ideas: ['Write it down'] },
  cards: [
    { number: 1, chapter: 'The keeper', page: 1, last_page: 20, minutes: 3, done: true },
    { number: 2, chapter: 'The storm', page: 21, last_page: 40, minutes: 3, done: false },
  ],
};

export const card: CardDetail = {
  book_id: ID,
  number: 1,
  chapter: 'The keeper',
  first_position: 0,
  last_position: 2,
  page: 1,
  last_page: 20,
  card: {
    one_line: 'A keeper starts a ledger.',
    ideas: ['Small notes add up'],
    quote: { text: 'The lamp was lit at dusk.', number: 2, page: 3 },
    diagram: {
      title: 'A night',
      kind: 'steps',
      items: [{ label: 'Light', detail: 'At dusk' }],
    },
    actions: ['Keep a log', 'Walk at dusk'],
    question: 'When was the lamp lit?',
    answer: 'At dusk.',
  },
  condensed: [
    { heading: 'Arrival', text: 'He arrives by boat.', first: 1, last: 1 },
    { heading: 'First night', text: 'He lights the lamp.', first: 2, last: 3 },
  ],
  card_words: 50,
  condensed_words: 250,
  source_words: 1000,
  minutes: 3,
  done: false,
  ticked: [1],
  figures: [{ id: 'f1', caption: 'The tower', page: 3, number: 2 }],
  source: [
    { page: 1, text: 'He came by boat.' },
    { page: 3, text: 'The lamp was lit at dusk.' },
    { page: 4, text: 'He slept.' },
  ],
};
