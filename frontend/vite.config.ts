import react from '@vitejs/plugin-react';
import { defineConfig } from 'vitest/config';

// While developing, requests to the API go on to a running bookSum.
const backend = process.env.BOOKSUM_URL ?? 'http://localhost:7861';

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api/': { target: backend, headers: { origin: backend } } } },
  test: { environment: 'jsdom', setupFiles: './src/test/setup.ts', restoreMocks: true },
});
