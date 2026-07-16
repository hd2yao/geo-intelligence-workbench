import { mount } from '@vue/test-utils'
import { describe, expect, it, vi } from 'vitest'

const { project, reuse } = vi.hoisted(() => ({ project: vi.fn(), reuse: vi.fn() }))
vi.mock('vue-router', () => ({ useRoute: () => ({ params: { projectId: '12', leftRunId: '34', rightRunId: '35' } }) }))
vi.mock('@/api/workbench', () => ({ workbenchApi: { project, reuse } }))

import RunCompare from './RunCompare.vue'

describe('RunCompare', () => {
  it('explains reused and invalidated stages between immutable versions', async () => {
    project.mockResolvedValue({ brand_name: '清流科技', runs: [
      { id: 35, version: 2, input_snapshot: { platforms: ['doubao'] } },
      { id: 34, version: 1, input_snapshot: { platforms: ['deepseek'] } }
    ] })
    reuse.mockResolvedValue({ items: [
      { evidence_key: 'public_research', decision: 'reused', reason: '输入未变化' },
      { evidence_key: 'ai_sampling', decision: 'invalidated', reason: 'platforms 发生变化' }
    ] })
    const wrapper = mount(RunCompare)
    await vi.waitFor(() => expect(wrapper.text()).toContain('公开研究'))
    expect(wrapper.text()).toContain('已复用')
    expect(wrapper.text()).toContain('需重跑')
    wrapper.unmount()
  })
})
