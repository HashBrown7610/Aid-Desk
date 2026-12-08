import axios from 'axios';

// In dev, Vite proxies /api to the FastAPI server (see vite.config.js).
// In production, set VITE_API_URL to the deployed backend, e.g. https://<your-service>.onrender.com
// Trim stray whitespace/newlines (easy to paste into a host's env var form) and trailing slashes.
const API_ROOT = (import.meta.env.VITE_API_URL || '').trim().replace(/\/+$/, '');

const apiClient = axios.create({
  baseURL: `${API_ROOT}/api`,
  timeout: 150000, // a sleeping free-tier backend can take 1-2 minutes to wake up
});

export const getErrorMessage = (error) =>
  error?.response?.data?.detail || error?.message || 'Something went wrong.';

export default apiClient;
