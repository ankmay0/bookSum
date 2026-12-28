import type { RouteObject } from 'react-router';
import { AskPage } from '../features/ask/AskPage';
import { BookPage } from '../features/book/BookPage';
import { AskChapterPage } from '../features/chapter/AskChapterPage';
import { CardPage } from '../features/chapter/CardPage';
import { CondensedPage } from '../features/chapter/CondensedPage';
import { SourcePage } from '../features/chapter/SourcePage';
import { guides } from '../features/guides/guides';
import { LibraryPage } from '../features/library/LibraryPage';
import { ErrorPage, NotFoundPage } from './ErrorPage';
import { Layout } from './Layout';

export const routes: RouteObject[] = [
  {
    Component: Layout,
    HydrateFallback: () => null,
    children: [
      {
        ErrorBoundary: ErrorPage,
        children: [
          { path: '/', Component: LibraryPage },
          { path: '/ask', Component: AskPage },
          { path: '/books/:bookId', Component: BookPage },
          { path: '/books/:bookId/chapters/:number', Component: CardPage },
          { path: '/books/:bookId/chapters/:number/condensed', Component: CondensedPage },
          { path: '/books/:bookId/chapters/:number/source', Component: SourcePage },
          { path: '/books/:bookId/chapters/:number/ask', Component: AskChapterPage },
          // Each guide is only downloaded when it is opened.
          ...guides.map(({ path, load }) => ({
            path,
            lazy: async () => ({ Component: await load() }),
          })),
          { path: '*', Component: NotFoundPage },
        ],
      },
    ],
  },
];
