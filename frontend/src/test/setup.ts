import '@testing-library/jest-dom/vitest';
import { cleanup } from '@testing-library/react';
import { afterAll, afterEach, beforeAll } from 'vitest';
import { server } from './server';

// jsdom has no layout, so it cannot scroll. New browsers return a promise here.
Object.assign(Element.prototype, { scrollIntoView: () => Promise.resolve() });
window.scrollTo = () => {};

// Node's fetch needs the full address, a browser does not.
beforeAll(() => {
  server.listen({ onUnhandledFrame: 'error' });
  const { fetch } = globalThis;
  globalThis.fetch = (input, init) =>
    fetch(typeof input === 'string' ? new URL(input, location.href) : input, init);
});
afterEach(() => {
  cleanup();
  server.resetHandlers();
  sessionStorage.clear();
});
afterAll(() => server.close());
