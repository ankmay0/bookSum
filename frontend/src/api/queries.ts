import { QueryClient, queryOptions } from '@tanstack/react-query';
import { ApiError } from './client';
import { getBook, getCard, getLibrary, getQuoteOfTheDay } from './endpoints';

const WHILE_PROCESSING = 3000;

export const libraryQuery = queryOptions({
  queryKey: ['library'],
  queryFn: getLibrary,
  refetchInterval: ({ state }) =>
    state.data?.some((book) => book.making?.step) ? WHILE_PROCESSING : false,
});

export const quoteQuery = queryOptions({ queryKey: ['quote'], queryFn: getQuoteOfTheDay });

export const bookQuery = (bookId: string) =>
  queryOptions({
    queryKey: ['book', bookId],
    queryFn: () => getBook(bookId),
    refetchInterval: ({ state }) => (state.data?.making?.step ? WHILE_PROCESSING : false),
  });

export const cardQuery = (bookId: string, number: string) =>
  queryOptions({
    queryKey: ['book', bookId, 'card', number],
    queryFn: () => getCard(bookId, number),
  });

export const createQueryClient = () =>
  new QueryClient({
    defaultOptions: {
      queries: {
        // Try once more when the server is away or fails, not when it says no.
        retry: (failures, error) =>
          failures < 1 && !(error instanceof ApiError && error.status >= 400 && error.status < 500),
      },
    },
  });
