# 8. The frontend is a React app

Accepted, 28 December 2026

**Why it came up:** The reader was one JavaScript file that built the page from text. It had no types and no tests, and every new screen made it harder to change safely.

**Decision:** React with TypeScript and Vite. React Router gives every screen its own address, TanStack Query keeps server data, and the types come from the API contract, so a changed API breaks the build and not the page. No state library, no component library and no CSS framework: the app does not need them.

**What follows:** Changing the page needs Node, running it does not. The image builds the page, and FastAPI serves the result from the same address, so sign-in cookies and the security rules stay as they were. Old bookmarks still open the right screen.
