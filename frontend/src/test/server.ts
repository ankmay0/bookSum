import { http, HttpResponse } from 'msw';
import { setupServer } from 'msw/node';
import { book, card, library, quote } from './data';

/** A stand-in for the backend. A test can replace any answer with `server.use(...)`. */
export const server = setupServer(
  http.get('*/api/v1/library', () =>
    HttpResponse.json({ items: library, total: library.length, limit: 100, offset: 0 }),
  ),
  http.get('*/api/v1/quote-of-the-day', () => HttpResponse.json(quote)),
  http.get('*/api/v1/books/:id', () => HttpResponse.json(book)),
  http.get('*/api/v1/books/:id/cards/:number', () => HttpResponse.json(card)),
);

export const refuse = (status: number, message: string) =>
  HttpResponse.json({ code: 'error', message, request_id: 'test' }, { status });
