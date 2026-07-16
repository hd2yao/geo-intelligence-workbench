import request from './index'

export const engineApi = {
  list: () => request.get('/engines'),
  create: (data) => request.post('/engines', data),
  update: (id, data) => request.put(`/engines/${id}`, data),
  delete: (id) => request.delete(`/engines/${id}`),
  test: (id) => request.post(`/engines/${id}/test`)
}
