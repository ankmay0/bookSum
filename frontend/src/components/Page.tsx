import { useEffect, useRef, type ReactNode } from 'react';
import { useLocation } from 'react-router';

interface Props {
  title: string;
  className?: string;
  children: ReactNode;
}

/** One screen: sets the browser title, and tells screen readers that the page changed. */
export function Page({ title, className, children }: Props) {
  const main = useRef<HTMLElement>(null);
  const { pathname, key } = useLocation();
  const moved = key !== 'default'; // false on the first screen, where the browser starts at the top itself
  useEffect(() => {
    if (moved) main.current?.focus({ preventScroll: true });
  }, [pathname, moved]);
  return (
    <main ref={main} className={className} tabIndex={-1}>
      <title>{`${title} · bookSum`}</title>
      {children}
    </main>
  );
}
