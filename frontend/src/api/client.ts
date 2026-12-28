import { goToSignIn } from './session';

export const API = '/api/v1';

export class ApiError extends Error {
  readonly status: number;

  constructor(message: string, status: number) {
    super(message);
    this.name = 'ApiError';
    this.status = status;
  }
}

async function send(path: string, init?: RequestInit): Promise<Response> {
  try {
    return await fetch(API + path, init);
  } catch {
    throw new ApiError('bookSum is not answering. Check that it is running, then try again.', 0);
  }
}

// Several requests can find the sign-in expired at once. They share one renewal.
let renewal: Promise<boolean> | null = null;
function renewSession(): Promise<boolean> {
  renewal ??= send('/auth/refresh', { method: 'POST' })
    .then((response) => response.ok)
    .finally(() => {
      renewal = null;
    });
  return renewal;
}

/** Call the API. Renews an expired sign-in once, and throws an ApiError with a message for the reader. */
export async function request<T = void>(path: string, init?: RequestInit): Promise<T> {
  let response = await send(path, init);
  if (response.status === 401 && (await renewSession())) response = await send(path, init);
  if (response.status === 401) {
    goToSignIn();
    return new Promise<T>(() => {}); // the browser is leaving this page
  }
  if (response.status === 204) return undefined as T;
  const data: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const message = (data as { message?: string } | null)?.message;
    throw new ApiError(message ?? 'Something went wrong. Please try again.', response.status);
  }
  return data as T;
}

export const json = (method: string, body: unknown): RequestInit => ({
  method,
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify(body),
});
