import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const { push, createProject, createRun } = vi.hoisted(() => ({
  push: vi.fn(), createProject: vi.fn(), createRun: vi.fn()
}))

vi.mock('vue-router', () => ({ useRouter: () => ({ push }) }))
vi.mock('@/api/workbench', () => ({ workbenchApi: { createProject, createRun } }))

import ProjectCreate from './ProjectCreate.vue'

describe('ProjectCreate', () => {
  beforeEach(() => vi.clearAllMocks())

  it('creates a project with minimum information and starts reconnaissance', async () => {
    createProject.mockResolvedValue({ id: 12 })
    createRun.mockResolvedValue({ id: 34 })
    const wrapper = mount(ProjectCreate)

    await wrapper.get('[data-test="brand-name"]').setValue('清流科技')
    await wrapper.get('[data-test="submit-project"]').trigger('click')
    await vi.waitFor(() => expect(createProject).toHaveBeenCalledWith({
      brand_name: '清流科技', website: null, region: null, language: 'zh-CN'
    }))
    expect(createRun).toHaveBeenCalledWith(12, { run_type: 'reconnaissance', input_snapshot: { source: 'guided_create' } })
    expect(push).toHaveBeenCalledWith('/projects/12/runs/34')
    wrapper.unmount()
  })
})
