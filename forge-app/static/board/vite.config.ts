import { defineConfig } from 'vitest/config';
import react from '@vitejs/plugin-react';

export default defineConfig({
  base: './',
  plugins: [react()],
  build: {
    outDir: 'dist',
  },
  server: {
    fs: {
      allow: ['.', '../../../fixtures'],
    },
  },
  test: {
    environment: 'jsdom',
    css: true,
  },
});
