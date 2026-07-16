import { mount } from '@vue/test-utils'
import { beforeEach, describe, expect, it, vi } from 'vitest'

const { push, project, createRun } = vi.hoisted(() => ({
  push: vi.fn(), project: vi.fn(), createRun: vi.fn()
}))

vi.mock('vue-router', () => ({
  useRoute: () => ({ params: { projectId: '12' } }),
  useRouter: () => ({ push })
}))
vi.mock('@/api/workbench', () => ({ workbenchApi: { project, createRun } }))

import ProjectHome from './ProjectHome.vue'

describe('ProjectHome', () => {
  beforeEach(() => vi.clearAllMocks())

  it('shows version history and creates a deeper immutable run', async () => {
    project.mockResolvedValue({
      id: 12, brand_name: '清流科技', data_source: 'live_web_research', runs: [
        { id: 34, version: 1, run_type: 'reconnaissance', status: 'partial', created_at: '2026-07-16T09:00:00Z' }
      ]
    })
    createRun.mockResolvedValue({ id: 35 })
    const wrapper = mount(ProjectHome, {
      global: { stubs: { 'el-button': { template: '<button><slot /></button>' } } }
    })
    await vi.waitFor(() => expect(wrapper.text()).toContain('v1'))

    await wrapper.get('[data-test="start-diagnostic"]').trigger('click')

    expect(createRun).toHaveBeenCalledWith(12, {
      run_type: 'diagnostic', parent_run_id: 34, input_snapshot: { source: 'project_home' }
    })
    expect(push).toHaveBeenCalledWith('/projects/12/runs/35')
    wrapper.unmount()
  })
})
