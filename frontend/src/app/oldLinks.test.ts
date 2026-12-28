import { expect, test } from 'vitest';
import { fromOldLink } from './oldLinks';

test.each([
  ['/', '#/', '/'],
  ['/', '#/ask', '/ask'],
  ['/', '#/ask/book:17ff', '/ask?book=17ff'],
  ['/', '#/ask/shelf:Sea%20%26%20sky', '/ask?shelf=Sea+%26+sky'],
  ['/', '#/book/17ff', '/books/17ff'],
  ['/', '#/book/17ff/3', '/books/17ff/chapters/3'],
  ['/', '#/book/17ff/3/condensed', '/books/17ff/chapters/3/condensed'],
  ['/', '#/book/17ff/3/ask', '/books/17ff/chapters/3/ask'],
  ['/', '#/book/17ff/3/source/1', '/books/17ff/chapters/3/source'],
  ['/', '#/book/17ff/3/source/4-7', '/books/17ff/chapters/3/source?passages=4-7'],
  ['/api.html', '', '/api'],
  ['/books/17ff', '', null],
])('%s%s opens %s', (pathname, hash, expected) => {
  expect(fromOldLink(pathname, hash)).toBe(expected);
});
