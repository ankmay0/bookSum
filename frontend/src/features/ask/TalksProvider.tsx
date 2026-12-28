import { useRef, useState, type ReactNode } from 'react';
import { askQuestion } from '../../api/endpoints';
import { TalksContext, type About, type Exchange } from './talks';

const keyOf = ({ book_id, shelf, chapter }: About) => JSON.stringify([book_id, shelf, chapter]);

/** Keeps questions and answers while the reader moves between screens. A reload clears them. */
export function TalksProvider({ children }: { children: ReactNode }) {
  const [talks, setTalks] = useState<Record<string, Exchange[]>>({});
  const lastId = useRef(0);

  async function ask(question: string, about: About) {
    const key = keyOf(about);
    const id = ++lastId.current;
    const finish = (result: Partial<Exchange>) =>
      setTalks((all) => ({
        ...all,
        [key]: (all[key] ?? []).map((item) => (item.id === id ? { ...item, ...result } : item)),
      }));

    setTalks((all) => ({ ...all, [key]: [{ id, question }, ...(all[key] ?? [])] }));
    try {
      finish({ answer: await askQuestion({ question, ...about }) });
      return true;
    } catch (error) {
      finish({ error: error as Error });
      return false;
    }
  }

  return (
    <TalksContext value={{ exchanges: (about) => talks[keyOf(about)] ?? [], ask }}>
      {children}
    </TalksContext>
  );
}
