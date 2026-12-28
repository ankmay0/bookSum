import { json, request } from './client';
import type {
  Answer,
  AskQuestion,
  BookDetail,
  CardDetail,
  LibraryBook,
  LibraryPage,
  Progress,
  QuoteOfTheDay,
} from './types';

/** Every book, collected page by page. */
export async function getLibrary(): Promise<LibraryBook[]> {
  const books: LibraryBook[] = [];
  let page: LibraryPage;
  do {
    page = await request<LibraryPage>(`/library?limit=100&offset=${books.length}`);
    books.push(...page.items);
  } while (page.items.length > 0 && books.length < page.total);
  return books;
}

export const getQuoteOfTheDay = () => request<QuoteOfTheDay | null>('/quote-of-the-day');

export const getBook = (bookId: string) =>
  request<BookDetail>(`/books/${encodeURIComponent(bookId)}`);

export const getCard = (bookId: string, number: string) =>
  request<CardDetail>(`/books/${encodeURIComponent(bookId)}/cards/${encodeURIComponent(number)}`);

export function addBook({ file, shelf }: { file: File; shelf: string }) {
  const body = new FormData();
  body.append('file', file);
  body.append('shelf', shelf);
  return request('/books', { method: 'POST', body });
}

export const retryBook = (bookId: string) => request(`/books/${bookId}/jobs`, { method: 'POST' });

export const moveBook = (bookId: string, shelf: string) =>
  request(`/books/${bookId}`, json('PATCH', { shelf }));

export const removeBook = (bookId: string) => request(`/books/${bookId}`, { method: 'DELETE' });

export const saveProgress = (bookId: string, number: string, progress: Progress) =>
  request(`/books/${bookId}/cards/${number}`, json('PATCH', progress));

export const askQuestion = (question: AskQuestion) =>
  request<Answer>('/ai/questions', json('POST', question));

export const checkSession = () => request('/auth/me');

export const signOut = () => request('/auth/logout', { method: 'POST' });
