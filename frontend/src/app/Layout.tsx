import { Suspense } from 'react';
import { Link, NavLink, Outlet, ScrollRestoration, useLocation } from 'react-router';
import { signOut } from '../api/endpoints';
import { goToSignIn } from '../api/session';
import { TalksProvider } from '../features/ask/TalksProvider';
import { guides } from '../features/guides/guides';
import { paths } from './paths';

export function Layout() {
  const { pathname } = useLocation();
  const inLibrary = pathname === paths.library || pathname.startsWith('/books/');
  return (
    <TalksProvider>
      <header>
        <Link className="brand" to={paths.library}>
          <svg
            viewBox="0 0 24 24"
            fill="none"
            stroke="currentColor"
            strokeWidth="1.8"
            strokeLinejoin="round"
            aria-hidden="true"
          >
            <path d="M12 6c-2-1.6-5-2-9-2v14c4 0 7 .4 9 2 2-1.6 5-2 9-2V4c-4 0-7 .4-9 2zM12 6v14" />
          </svg>
          bookSum
        </Link>
        <nav>
          <Link to={paths.library} aria-current={inLibrary ? 'page' : undefined}>
            Library
          </Link>
          <NavLink to={paths.ask}>Ask</NavLink>
          {guides.map(({ path, name }) => (
            <NavLink key={path} to={path}>
              {name}
            </NavLink>
          ))}
          <button type="button" onClick={() => void signOut().finally(goToSignIn)}>
            Sign out
          </button>
        </nav>
      </header>
      <Suspense fallback={<main className="muted">Loading…</main>}>
        <Outlet />
      </Suspense>
      <footer className="muted">
        Books are read by your own Qwen model. Questions and the text used to answer them are logged
        in your own Langfuse, if it is connected.
      </footer>
      <ScrollRestoration />
    </TalksProvider>
  );
}
