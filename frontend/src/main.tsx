import { QueryClientProvider } from '@tanstack/react-query';
import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import { createBrowserRouter, RouterProvider } from 'react-router';
import { createQueryClient } from './api/queries';
import { takeSavedPlace } from './api/session';
import { fromOldLink } from './app/oldLinks';
import { routes } from './app/routes';
import './styles/index.css';

// Open the right screen after signing in, or from an old bookmark.
const saved = takeSavedPlace();
const start = fromOldLink(location.pathname, location.hash) ?? (location.pathname === '/' && saved);
if (start) history.replaceState(null, '', start);

const queryClient = createQueryClient();
const router = createBrowserRouter(routes);

// An old bookmark opened in this tab changes only the part after the #, without a new page load.
window.addEventListener('hashchange', () => {
  const screen = fromOldLink(location.pathname, location.hash);
  if (screen) void router.navigate(screen, { replace: true });
});

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
);
