import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development the UI runs on :5173 and proxies /api to the FastAPI backend.
const apiTarget = process.env.VITE_API_URL ?? 'http://localhost:8000';

export default defineConfig({
  plugins: [react()],
  server: { proxy: { '/api': apiTarget } },
  test: { environment: 'node' },
});
