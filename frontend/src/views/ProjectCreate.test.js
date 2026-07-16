import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const { push, createProject, createRun, prepareRun } = vi.hoisted(() => ({
  push: vi.fn(), createProject: vi.fn(), createRun: vi.fn(), prepareRun: vi.fn()
}))

vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/api/workbench', () => ({ workbenchApi: { createProject, createRun, prepareRun } }))

import ProjectCreate from './ProjectCreate.vue'

describe('ProjectCreate', () => {
  beforeEach(() => vi.clearAllMocks())

  it('creates a project with minimum information and starts reconnaissance', async () => {
    createProject.mockResolvedValue({ id: 12 })
    createRun.mockResolvedValue({ id: 34 })
    prepareRun.mockResolvedValue({})
    const wrapper = mount(ProjectCreate)

    await wrapper.get('[data-test="brand-name"]').setValue('清流科技')
    await wrapper.get('[data-test="submit-project"]').trigger('click')
    await vi.waitFor(() => expect(createProject).toHaveBeenCalledWith({
      brand_name: '清流科技', website: null, region: null, language: 'zh-CN'
    }))
    expect(createRun).toHaveBeenCalledWith(12, { run_type: 'reconnaissance', input_snapshot: { source: 'guided_create' } })
    expect(prepareRun).toHaveBeenCalledWith(34)
    expect(push).toHaveBeenCalledWith('/projects/12/runs/34')
    wrapper.unmount()
  })
})
