import { useState } from 'react';
import { API } from '../../api/client';
import { checkSession } from '../../api/endpoints';
import type { CardFigure } from '../../api/types';
import { dotted, pages } from '../../components/format';

/** A picture from the book. */
export function BookFigure({ figure, unit }: { figure: CardFigure; unit: string }) {
  const [attempt, setAttempt] = useState<'first' | 'renewing' | 'second'>('first');
  const address = `${API}/figures/${figure.id}`;

  // A picture loaded late can find the sign-in expired. Renew it, then try once more.
  async function retry() {
    if (attempt !== 'first') return;
    setAttempt('renewing');
    await checkSession().catch(() => undefined);
    setAttempt('second');
  }

  return (
    <figure>
      <img
        src={attempt === 'second' ? `${address}?again` : address}
        alt={figure.caption || 'Figure from the book'}
        loading="lazy"
        onError={() => void retry()}
      />
      <figcaption>{dotted(figure.caption, pages(unit, figure.page))}</figcaption>
    </figure>
  );
}
