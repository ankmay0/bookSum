import type { components } from './schema';

// The shapes come from the backend's own contract: run `npm run api-types` after it changes.
type Schemas = components['schemas'];

export type Answer = Schemas['Answer'];
export type AskQuestion = Schemas['AskQuestion'];
export type BookDetail = Schemas['BookDetail'];
export type CardDetail = Schemas['CardDetail'];
export type CardFigure = Schemas['CardFigure'];
export type CondensedPart = Schemas['CondensedPart'];
export type Diagram = Schemas['Diagram'];
export type LibraryBook = Schemas['LibraryBook'];
export type LibraryPage = Schemas['Page_LibraryBook_'];
export type Progress = Schemas['Progress'];
export type QuoteOfTheDay = Schemas['QuoteOfTheDay'];
