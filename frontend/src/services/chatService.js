import apiClient from './apiClient';

const chatService = {
  getHealth: () => apiClient.get('/health').then((r) => r.data),
  getCommonQuestions: () => apiClient.get('/common-questions').then((r) => r.data),
  ask: (question) => apiClient.post('/ask', { question }).then((r) => r.data),
  sendFeedback: (id, helpful) => apiClient.post(`/feedback/${id}`, { helpful }).then((r) => r.data),
};

export default chatService;
