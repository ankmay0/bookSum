import { createContext, useContext } from 'react';
import type { Answer, AskQuestion } from '../../api/types';

/** What a question is about: one chapter, one book, one shelf, or everything. */
export type About = Omit<AskQuestion, 'question'>;

export interface Exchange {
  id: number;
  question: string;
  answer?: Answer;
  error?: Error;
}

interface Talks {
  /** Questions of this visit about one thing, newest first. */
  exchanges: (about: About) => Exchange[];
  /** True once answered, false if it failed. The reason is then in the exchange. */
  ask: (question: string, about: About) => Promise<boolean>;
}

export const TalksContext = createContext<Talks | null>(null);

export function useTalks(): Talks {
  const talks = useContext(TalksContext);
  if (!talks) throw new Error('useTalks needs a TalksProvider around it.');
  return talks;
}
