import request from './index'

export const brandApi = {
  list: () => request.get('/brands'),
  get: (id) => request.get(`/brands/${id}`),
  create: (data) => request.post('/brands', data),
  update: (id, data) => request.put(`/brands/${id}`, data),
  delete: (id) => request.delete(`/brands/${id}`),
  listCompetitors: (brandId) => request.get(`/brands/${brandId}/competitors`),
  addCompetitor: (brandId, data) => request.post(`/brands/${brandId}/competitors`, data),
  updateCompetitor: (brandId, compId, data) => request.put(`/brands/${brandId}/competitors/${compId}`, data),
  deleteCompetitor: (brandId, compId) => request.delete(`/brands/${brandId}/competitors/${compId}`)
}
