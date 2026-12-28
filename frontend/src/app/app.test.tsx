import { fireEvent, screen, waitFor, within } from '@testing-library/react';
import { http, HttpResponse } from 'msw';
import { expect, test } from 'vitest';
import type { AskQuestion, Progress } from '../api/types';
import { book, card, library } from '../test/data';
import { open } from '../test/open';
import { refuse, server } from '../test/server';

const CHAPTER = `/books/${book.id}/chapters/1`;
const noContent = () => new HttpResponse(null, { status: 204 });

test('the library shows the shelves, progress and books being read in', async () => {
  open('/');
  expect(await screen.findByRole('heading', { name: 'Sea stories' })).toBeVisible();
  expect(screen.getByText('1 of 2 cards read')).toBeVisible();
  expect(screen.getByText('Summarising')).toBeVisible();
  expect(document.title).toBe('Library · bookSum');
  expect(screen.getByRole('link', { name: 'Library' })).toHaveAttribute('aria-current', 'page');
});

test('adding a book shows a refusal, then closes the form when it works', async () => {
  let uploads = 0;
  server.use(
    http.post('*/api/v1/books', () => {
      uploads += 1;
      return uploads === 1
        ? refuse(422, 'This file is empty.')
        : HttpResponse.json({}, { status: 202 });
    }),
  );
  const { user } = open('/');
  await user.click(await screen.findByRole('button', { name: '+ Add book' }));
  await user.upload(screen.getByLabelText('Book file'), new File(['text'], 'book.txt'));
  // jsdom does not count a file chosen by a test as filling a required field, so skip that check.
  const form = screen.getByRole('form', { name: 'Add a book' });
  fireEvent.submit(form);
  expect(await screen.findByRole('alert')).toHaveTextContent('This file is empty.');
  fireEvent.submit(form);
  await waitFor(() => expect(screen.queryByLabelText('Book file')).not.toBeInTheDocument());
  expect(screen.getByRole('heading', { name: 'Your library' })).toBeInTheDocument();
});

test('a book leads to its next unread chapter', async () => {
  const { user, place } = open(`/books/${book.id}`);
  await user.click(await screen.findByRole('link', { name: 'Continue reading' }));
  await waitFor(() => expect(place()).toBe(`/books/${book.id}/chapters/2`));
});

test('removing a book asks first', async () => {
  let removed = 0;
  server.use(
    http.delete('*/api/v1/books/:id', () => {
      removed += 1;
      return noContent();
    }),
  );
  const { user, place } = open(`/books/${book.id}`);
  await user.click(await screen.findByText('Manage book'));
  await user.click(screen.getByRole('button', { name: 'Remove book' }));
  expect(removed).toBe(0);
  await user.click(screen.getByRole('button', { name: 'Click again to remove for good' }));
  await waitFor(() => expect(place()).toBe('/'));
  expect(removed).toBe(1);
});

test('progress is saved, and quick clicks do not undo each other', async () => {
  const saved: Progress[] = [];
  server.use(
    http.patch('*/api/v1/books/:id/cards/:number', async ({ request }) => {
      saved.push((await request.json()) as Progress);
      return noContent();
    }),
  );
  const { user } = open(CHAPTER);
  await user.click(await screen.findByLabelText('Keep a log'));
  await user.click(screen.getByRole('button', { name: '✓ Mark done' }));
  expect(await screen.findByRole('button', { name: '✓ Read' })).toBeVisible();
  await waitFor(() =>
    expect(saved).toEqual([
      { done: false, ticked: [1, 0] },
      { done: true, ticked: [1, 0] },
    ]),
  );
});

test('progress that could not be saved is taken back', async () => {
  server.use(
    http.patch('*/api/v1/books/:id/cards/:number', () => refuse(503, 'The database is away.')),
  );
  const { user } = open(CHAPTER);
  await user.click(await screen.findByRole('button', { name: '✓ Mark done' }));
  expect(await screen.findByRole('alert')).toHaveTextContent('The database is away.');
  expect(await screen.findByRole('button', { name: '✓ Mark done' })).toBeVisible();
});

test('the original text marks the passages of a quote', async () => {
  const { user } = open(CHAPTER);
  await user.click(await screen.findByRole('link', { name: 'See in context' }));
  await screen.findByText('He slept.');
  expect(document.querySelectorAll('.marked')).toHaveLength(1);
  expect(document.getElementById('p2')).toHaveClass('marked');
});

test('the condensed chapter has its figures and links to the source', async () => {
  open(`${CHAPTER}/condensed`);
  expect(await screen.findByAltText('The tower')).toHaveAttribute('src', '/api/v1/figures/f1');
  expect(screen.getByRole('link', { name: 'Source §2-3' })).toHaveAttribute(
    'href',
    `${CHAPTER}/source?passages=2-3`,
  );
});

test('a question about a shelf is sent, and its answer is kept between screens', async () => {
  let asked: AskQuestion | undefined;
  server.use(
    http.post('*/api/v1/ai/questions', async ({ request }) => {
      asked = (await request.json()) as AskQuestion;
      return HttpResponse.json({ answer: 'At dusk.', route: 'exact', doubts: [], sources: [] });
    }),
  );
  const { user } = open('/ask');
  await user.selectOptions(await screen.findByLabelText('Answer from'), 'Sea stories');
  await user.type(screen.getByLabelText('Question'), 'When?{Enter}');
  expect(await screen.findByText('At dusk.')).toBeVisible();
  expect(screen.getByText('✓ Checked against the book')).toBeVisible();
  expect(asked).toEqual({ question: 'When?', shelf: 'Sea stories' });

  await user.click(screen.getByRole('link', { name: 'Library' }));
  await user.click(
    await screen.findAllByRole('link', { name: 'Ask this shelf' }).then((all) => all[0]!),
  );
  expect(await screen.findByText('At dusk.')).toBeVisible();
});

test('an answer about a chapter links its § numbers, and doubts are shown', async () => {
  server.use(
    http.post('*/api/v1/ai/questions', () =>
      HttpResponse.json({
        answer: 'He lit it (§2 – §3).',
        route: 'chapter',
        doubts: ['He lit it'],
        sources: [
          {
            kind: 'passage',
            book_id: book.id,
            title: book.title,
            unit: 'Page',
            chapter: card.chapter,
            page: 3,
            last_page: 3,
            number: 2,
            text: 'The lamp was lit at dusk.',
          },
        ],
      }),
    ),
  );
  const { user } = open(`${CHAPTER}/ask`);
  await user.type(await screen.findByLabelText('Question'), 'Who?{Enter}');
  const answer = (await screen.findByRole('heading', { name: 'Who?' })).parentElement!;
  expect(await within(answer).findByRole('link', { name: '§2 – §3' })).toHaveAttribute(
    'href',
    `${CHAPTER}/source?passages=2-3`,
  );
  expect(within(answer).getByText('Check this')).toBeVisible();
  expect(within(answer).getByText('See the text used (1)')).toBeVisible();
});

test('a failed question keeps the words, so it can be sent again', async () => {
  server.use(http.post('*/api/v1/ai/questions', () => refuse(429, 'Too many questions.')));
  const { user } = open('/ask');
  await user.type(await screen.findByLabelText('Question'), 'When?{Enter}');
  expect(await screen.findByRole('alert')).toHaveTextContent('Too many questions.');
  expect(screen.getByLabelText('Question')).toHaveValue('When?');
});

test('a screen that cannot load says why, and can be tried again', async () => {
  server.use(http.get('*/api/v1/books/:id', () => refuse(404, 'That book is not here.')));
  const { user } = open(`/books/${library[0]!.id}`);
  expect(await screen.findByRole('alert')).toHaveTextContent('That book is not here.');
  server.resetHandlers();
  await user.click(screen.getByRole('button', { name: 'Try again' }));
  expect(await screen.findByRole('heading', { name: book.title })).toBeVisible();
});

test.each(['how-it-works', 'architecture', 'data-flow', 'data-models', 'api'])(
  'the guide %s opens',
  async (guide) => {
    open(`/${guide}`);
    expect(await screen.findByRole('heading', { level: 1 })).toBeVisible();
  },
);

test('an unknown address says so', async () => {
  open('/nowhere');
  expect(await screen.findByText('This page does not exist')).toBeVisible();
});
