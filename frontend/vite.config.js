import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In dev, /api calls go to the FastAPI backend, so no CORS setup is needed locally.
export default defineConfig({
  plugins: [react()],
  server: {
    port: 5173,
    proxy: { '/api': 'http://localhost:8000' },
  },
  // MUI + React make up most of the main chunk; ~220 kB gzipped is fine for this app.
  build: { chunkSizeWarningLimit: 800 },
});
