import request from './index'

export const geoApi = {
  bootstrapDemo: () => request.post('/v1/demo/bootstrap'),
  bootstrapNio: () => request.post('/v1/reference-cases/nio/bootstrap'),
  bootstrapNioResearch: () => request.post('/v1/research-cases/nio/bootstrap'),
  projects: () => request.get('/v1/projects'),
  overview: brandId => request.get('/v1/overview', { params: brandId ? { brand_id: brandId } : {} }),
  workspace: brandId => request.get(`/v1/brands/${brandId}/workspace`),
  prompts: brandId => request.get(`/v1/brands/${brandId}/prompts`),
  experiments: brandId => request.get('/v1/experiments', { params: brandId ? { brand_id: brandId } : {} }),
  report: experimentId => request.get(`/v1/experiments/${experimentId}/report`),
  recommendations: brandId => request.get(`/v1/brands/${brandId}/recommendations`),
  updateRecommendation: (id, status) => request.patch(`/v1/recommendations/${id}`, { status }),
  connectors: () => request.get('/v1/connectors'),
  updateSecretRef: (id, secretRef) => request.put(`/v1/connectors/${id}/secret-ref`, { secret_ref: secretRef })
}

export async function ensureDemoContext() {
  const result = await geoApi.bootstrapDemo()
  return {
    brandId: result.brand_id,
    experimentId: result.experiment_id,
    created: result.created
  }
}
