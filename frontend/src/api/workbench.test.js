import { beforeEach, describe, expect, it, vi } from 'vitest'

vi.mock('./index', () => ({
  default: { post: vi.fn(), get: vi.fn() }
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
})
