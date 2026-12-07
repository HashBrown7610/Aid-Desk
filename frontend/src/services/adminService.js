import apiClient from './apiClient';

const auth = (password) => ({ headers: password ? { 'X-Admin-Password': password } : {} });

const adminService = {
  check: (password) => apiClient.get('/admin/check', auth(password)).then((r) => r.data),
  getInteractions: (password) => apiClient.get('/admin/interactions', auth(password)).then((r) => r.data),
  updateInteraction: (password, id, payload) =>
    apiClient.patch(`/admin/interactions/${id}`, payload, auth(password)).then((r) => r.data),
};

export default adminService;
