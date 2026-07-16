import request from './index'

export const taskApi = {
  list: () => request.get('/tasks'),
  get: (id) => request.get(`/tasks/${id}`),
  create: (data) => request.post('/tasks', data),
  delete: (id) => request.delete(`/tasks/${id}`),
  getResults: (id) => request.get(`/tasks/${id}/results`),
  getReport: (id) => request.get(`/tasks/${id}/report`),
  exportReport: (id) => `/api/tasks/${id}/report/export`
}
