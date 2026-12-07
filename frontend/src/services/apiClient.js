import axios from 'axios';

// In dev, Vite proxies /api to the FastAPI server (see vite.config.js).
// In production, set VITE_API_URL to the deployed backend, e.g. https://<your-service>.onrender.com
const apiClient = axios.create({
  baseURL: `${import.meta.env.VITE_API_URL || ''}/api`,
  timeout: 150000, // a sleeping free-tier backend can take 1-2 minutes to wake up
});

export const getErrorMessage = (error) =>
  error?.response?.data?.detail || error?.message || 'Something went wrong.';

export default apiClient;
