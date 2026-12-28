import { http, HttpResponse } from 'msw';
import { expect, test, vi } from 'vitest';
import { refuse, server } from '../test/server';
import { request } from './client';
import * as session from './session';

test('renews an expired sign-in once for requests that arrive together', async () => {
  let signedIn = false;
  let renewals = 0;
  server.use(
    http.get('*/api/v1/thing', () =>
      signedIn ? HttpResponse.json('here') : refuse(401, 'Please sign in.'),
    ),
    http.post('*/api/v1/auth/refresh', () => {
      renewals += 1;
      signedIn = true;
      return new HttpResponse(null, { status: 204 });
    }),
  );
  expect(await Promise.all([request('/thing'), request('/thing')])).toEqual(['here', 'here']);
  expect(renewals).toBe(1);
});

test('goes to the sign-in page when the sign-in is over', async () => {
  const goToSignIn = vi.spyOn(session, 'goToSignIn').mockReturnValue();
  server.use(
    http.get('*/api/v1/thing', () => refuse(401, 'Please sign in.')),
    http.post('*/api/v1/auth/refresh', () => refuse(401, 'Please sign in.')),
  );
  void request('/thing');
  await vi.waitFor(() => expect(goToSignIn).toHaveBeenCalledOnce());
});

test("shows the server's own message, or a plain one when it cannot be reached", async () => {
  server.use(http.get('*/api/v1/thing', () => refuse(404, 'That book is gone.')));
  await expect(request('/thing')).rejects.toThrow('That book is gone.');
  server.use(http.get('*/api/v1/thing', () => HttpResponse.error()));
  await expect(request('/thing')).rejects.toThrow('bookSum is not answering');
  server.use(http.get('*/api/v1/thing', () => new HttpResponse('<html>', { status: 502 })));
  await expect(request('/thing')).rejects.toThrow('Something went wrong');
});
