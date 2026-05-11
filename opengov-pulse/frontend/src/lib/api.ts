import axios from 'axios';

const api = axios.create({
  baseURL: process.env.NEXT_PUBLIC_API_URL || '',
  headers: {
    'Content-Type': 'application/json',
  },
});

api.interceptors.request.use((config) => {
  const token = typeof window !== 'undefined' ? localStorage.getItem('token') : null;
  if (token) {
    config.headers.Authorization = `Bearer ${token}`;
  }
  return config;
});

export const budgetApi = {
  getBudgets: (params?: Record<string, any>) =>
    api.get('/api/budget/budgets', { params }),
  getBudget: (id: string) => api.get(`/api/budget/budgets/${id}`),
  getBudgetSummary: (fiscalYear: number) =>
    api.get('/api/budget/budgets/summary', { params: { fiscal_year: fiscalYear } }),
  getSpending: (params?: Record<string, any>) =>
    api.get('/api/budget/spending', { params }),
  getSpendingTrends: (fiscalYear: number) =>
    api.get('/api/budget/spending/trends', { params: { fiscal_year: fiscalYear } }),
  getProcurements: (params?: Record<string, any>) =>
    api.get('/api/budget/procurement', { params }),
  getProcurement: (id: string) => api.get(`/api/budget/procurement/${id}`),
  getProcurementStats: (params?: Record<string, any>) =>
    api.get('/api/budget/procurement/stats', { params }),
  getVendors: (params?: Record<string, any>) =>
    api.get('/api/budget/procurement/vendors/', { params }),
};

export const legislativeApi = {
  getBills: (params?: Record<string, any>) =>
    api.get('/api/legislative/bills', { params }),
  getBill: (id: string) => api.get(`/api/legislative/bills/${id}`),
  getBillStats: (params?: Record<string, any>) =>
    api.get('/api/legislative/bills/stats', { params }),
  getMembers: (params?: Record<string, any>) =>
    api.get('/api/legislative/members', { params }),
  getMember: (id: string) => api.get(`/api/legislative/members/${id}`),
  getVotes: (params?: Record<string, any>) =>
    api.get('/api/legislative/votes', { params }),
  getVoteAnalytics: (params?: Record<string, any>) =>
    api.get('/api/legislative/votes/analytics', { params }),
};

export const judicialApi = {
  getCourts: (params?: Record<string, any>) =>
    api.get('/api/judicial/courts', { params }),
  getCourt: (id: string) => api.get(`/api/judicial/courts/${id}`),
  getCourtMetrics: (id: string) => api.get(`/api/judicial/courts/${id}/metrics`),
  getCases: (params?: Record<string, any>) =>
    api.get('/api/judicial/cases', { params }),
  getCase: (id: string) => api.get(`/api/judicial/cases/${id}`),
  getCaseStats: (params?: Record<string, any>) =>
    api.get('/api/judicial/cases/stats', { params }),
  getRulings: (params?: Record<string, any>) =>
    api.get('/api/judicial/rulings', { params }),
};

export const citizenApi = {
  submitGrievance: (data: any) => api.post('/api/citizen/grievances', data),
  trackGrievance: (trackingNumber: string) =>
    api.get(`/api/citizen/grievances/track/${trackingNumber}`),
  getGrievanceStats: () => api.get('/api/citizen/grievances/stats'),
  submitFeedback: (data: any) => api.post('/api/citizen/feedback', data),
  getFeedbackSummary: () => api.get('/api/citizen/feedback/summary'),
  getWhistleblowerPublicKey: () => api.get('/api/citizen/whistleblower/public-key'),
  submitWhistleblowerReport: (data: any) => api.post('/api/citizen/whistleblower', data),
};

export const anomalyApi = {
  getAlerts: (params?: Record<string, any>) =>
    api.get('/api/anomaly/alerts', { params }),
  getAlert: (id: string) => api.get(`/api/anomaly/alerts/${id}`),
  getAlertStats: () => api.get('/api/anomaly/alerts/stats'),
  getAlertTrends: (days?: number) =>
    api.get('/api/anomaly/alerts/trends', { params: { days } }),
  reviewAlert: (id: string, data: any) =>
    api.post(`/api/anomaly/alerts/${id}/review`, data),
};

export const dataApi = {
  getDatasets: (params?: Record<string, any>) =>
    api.get('/api/data/datasets', { params }),
  getDataset: (id: string) => api.get(`/api/data/datasets/${id}`),
  previewDataset: (id: string, limit?: number) =>
    api.get(`/api/data/datasets/${id}/preview`, { params: { limit } }),
  downloadDataset: (id: string, format: string) =>
    api.get(`/api/data/datasets/${id}/download`, {
      params: { format },
      responseType: 'blob',
    }),
  search: (query: string, params?: Record<string, any>) =>
    api.get('/api/data/search', { params: { q: query, ...params } }),
};

export default api;
