import request from './index'

export const workbenchApi = {
  projects: () => request.get('/v1/workbench/projects'),
  nioReferenceCase: () => request.get('/v1/workbench/cases/nio-reference'),
  createProject: payload => request.post('/v1/workbench/projects', payload),
  project: projectId => request.get(`/v1/workbench/projects/${projectId}`),
  impactPreview: (projectId, payload) => request.post(`/v1/workbench/projects/${projectId}/runs/impact-preview`, payload),
  createRun: (projectId, payload) => request.post(`/v1/workbench/projects/${projectId}/runs`, payload),
  reuse: runId => request.get(`/v1/workbench/runs/${runId}/reuse`),
  checkpoint: (runId, stageKey, payload) => request.post(`/v1/workbench/runs/${runId}/stages/${stageKey}/checkpoint`, payload)
}
