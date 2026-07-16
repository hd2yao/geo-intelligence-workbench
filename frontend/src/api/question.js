import request from './index'

export const questionApi = {
  listGroups: () => request.get('/groups'),
  createGroup: (data) => request.post('/groups', data),
  updateGroup: (id, data) => request.put(`/groups/${id}`, data),
  deleteGroup: (id) => request.delete(`/groups/${id}`),
  listQuestions: (groupId) => request.get(`/groups/${groupId}/questions`),
  createQuestions: (items) => request.post('/questions', items),
  updateQuestion: (id, data) => request.put(`/questions/${id}`, data),
  deleteQuestion: (id) => request.delete(`/questions/${id}`)
}
