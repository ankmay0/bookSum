export const plural = (n: number, word: string) => `${n} ${word}${n === 1 ? '' : 's'}`;

/** "Page 4" or "Page 4-7". The unit is Page, Section or Part, depending on the file. */
export const pages = (unit: string, first: number, last = first) =>
  `${unit} ${first === last ? first : `${first}-${last}`}`;

export const readingMinutes = (words: number) => Math.max(1, Math.round(words / 200));

/** Parts of one line with dots between them. Empty parts are left out. */
export const dotted = (...parts: (string | false | null | undefined)[]) =>
  parts.filter(Boolean).join(' · ');
