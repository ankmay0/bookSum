/** Every address inside the app, in one place. */
export const paths = {
  library: '/',
  ask: '/ask',
  askBook: (bookId: string) => `/ask?${new URLSearchParams({ book: bookId })}`,
  askShelf: (shelf: string) => `/ask?${new URLSearchParams({ shelf })}`,
  book: (bookId: string) => `/books/${bookId}`,
  chapter: (bookId: string, number: number | string) => `/books/${bookId}/chapters/${number}`,
  condensed: (bookId: string, number: number | string) =>
    `/books/${bookId}/chapters/${number}/condensed`,
  askChapter: (bookId: string, number: number | string) =>
    `/books/${bookId}/chapters/${number}/ask`,
  /** `passages` is one passage ("4") or a range ("4-7") to mark in the text. */
  source: (bookId: string, number: number | string, passages?: number | string) =>
    `/books/${bookId}/chapters/${number}/source${passages ? `?passages=${passages}` : ''}`,
};
