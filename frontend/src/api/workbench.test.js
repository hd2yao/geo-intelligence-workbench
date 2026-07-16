import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('./index', () => ({
  default: { post: vi.fn(), get: vi.fn(), patch: vi.fn() }
}))

import request from './index'
import { workbenchApi } from './workbench'

describe('workbenchApi', () => {
  beforeEach(() => vi.clearAllMocks())

  it('creates a minimum brand project through the workbench endpoint', () => {
    const payload = { brand_name: '清流科技' }
    workbenchApi.createProject(payload)
    expect(request.post).toHaveBeenCalledWith('/v1/workbench/projects', payload)
  })

  it('creates a versioned analysis run', () => {
    const payload = { run_type: 'reconnaissance' }
    workbenchApi.createRun(12, payload)
    expect(request.post).toHaveBeenCalledWith('/v1/workbench/projects/12/runs', payload)
  })

  it('reads persisted evidence reuse decisions', () => {
    workbenchApi.reuse(34)
    expect(request.get).toHaveBeenCalledWith('/v1/workbench/runs/34/reuse')
  })

  it('updates expert settings without overwriting an old run', () => {
    const payload = { competitors: ['竞品甲'] }
    workbenchApi.updateProject(12, payload)
    expect(request.patch).toHaveBeenCalledWith('/v1/workbench/projects/12', payload)
  })

  it('imports a traceable research package into a run', () => {
    const payload = { version: 'live-v1', acquisition_source: 'live_web_research' }
    workbenchApi.importResearch(34, payload)
    expect(request.post).toHaveBeenCalledWith('/v1/workbench/runs/34/research-import', payload)
  })
})
