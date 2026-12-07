import axios from 'axios';

// In dev, Vite proxies /api to the FastAPI server (see vite.config.js).
// In production, set VITE_API_URL to the deployed backend, e.g. https://you-aiddesk.hf.space
const apiClient = axios.create({
  baseURL: `${import.meta.env.VITE_API_URL || ''}/api`,
  timeout: 60000,
});

export const getErrorMessage = (error) =>
  error?.response?.data?.detail || error?.message || 'Something went wrong.';

export default apiClient;
