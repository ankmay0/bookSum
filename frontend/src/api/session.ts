const PLACE = 'place';

/** Leave for the sign-in page, and remember this screen to come back to. */
export function goToSignIn(): void {
  sessionStorage.setItem(PLACE, location.pathname + location.search);
  location.assign('/api/v1/auth/login');
}

/** The screen that was open before signing in, given once. */
export function takeSavedPlace(): string | null {
  const place = sessionStorage.getItem(PLACE);
  sessionStorage.removeItem(PLACE);
  return place;
}
