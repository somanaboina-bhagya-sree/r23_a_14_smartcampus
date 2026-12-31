import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// In development the browser talks to Vite (5173) and Vite forwards API calls to FastAPI (8000),
// so there are no CORS problems. Change the target if your backend runs elsewhere.
const API = process.env.VITE_PROXY_TARGET || 'http://localhost:8000';

export default defineConfig({
  plugins: [react()],
  server: { port: 5173, proxy: { '/api': API, '/health': API } },
});
