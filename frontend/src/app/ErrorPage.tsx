import { useQueryErrorResetBoundary } from '@tanstack/react-query';
import { useEffect } from 'react';
import { Link, useLocation, useNavigate, useRouteError } from 'react-router';
import { Page } from '../components/Page';
import { paths } from './paths';

export function ErrorPage() {
  const error = useRouteError();
  const { reset } = useQueryErrorResetBoundary();
  const { pathname, search } = useLocation();
  const navigate = useNavigate();
  useEffect(() => reset(), [reset]); // the next screen loads its data again
  return (
    <Page title="Something went wrong">
      <Link to={paths.library}>← Library</Link>
      <p className="error" role="alert">
        {error instanceof Error ? error.message : 'Something went wrong. Please try again.'}
      </p>
      <button
        type="button"
        className="button quiet"
        onClick={() => void navigate(pathname + search, { replace: true })}
      >
        Try again
      </button>
    </Page>
  );
}

export function NotFoundPage() {
  return (
    <Page title="Not found">
      <h1>This page does not exist</h1>
      <p>
        <Link to={paths.library}>Open the library</Link>
      </p>
    </Page>
  );
}
