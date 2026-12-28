import { paths } from './paths';

/** Bookmarks from before the React version: `/#/book/<id>/3` and `/api.html`. Null if it is not one. */
export function fromOldLink(pathname: string, hash: string): string | null {
  const guide = /^\/([\w-]+)\.html$/.exec(pathname)?.[1];
  if (guide && guide !== 'index') return `/${guide}`;
  if (!hash.startsWith('#/')) return null;

  const [screen, id, number, part, place] = hash.slice(2).split('/');
  if (screen === 'ask') {
    const [kind, name] = decodeURIComponent(id ?? '').split(/:(.*)/);
    if (kind === 'book' && name) return paths.askBook(name);
    if (kind === 'shelf' && name) return paths.askShelf(name);
    return paths.ask;
  }
  if (screen !== 'book' || !id) return paths.library;
  if (!number) return paths.book(id);
  if (part === 'condensed') return paths.condensed(id, number);
  if (part === 'ask') return paths.askChapter(id, number);
  if (part === 'source') return paths.source(id, number, place === '1' ? undefined : place);
  return paths.chapter(id, number);
}
