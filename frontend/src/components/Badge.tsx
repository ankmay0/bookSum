import type { ReactNode } from 'react';

interface Props {
  colour?: 'green' | 'amber' | 'blue';
  children: ReactNode;
}

export function Badge({ colour, children }: Props) {
  return <span className={colour ? `badge ${colour}` : 'badge'}>{children}</span>;
}
