import { defineStore } from 'pinia'
import { computed, ref } from 'vue'
import { geoApi } from '@/api/geo'

export const useAppStore = defineStore('app', () => {
  const token = ref(localStorage.getItem('geo_token') || '')
  const projects = ref([])
  const activeBrandId = ref(Number(localStorage.getItem('geo_active_brand_id')) || null)
  const contextVersion = ref(0)
  let initializePromise = null

  const activeProject = computed(() => projects.value.find(item => item.brand_id === activeBrandId.value) || projects.value[0] || null)

  const setToken = (t) => {
    token.value = t
    localStorage.setItem('geo_token', t)
  }

  const clearToken = () => {
    token.value = ''
    localStorage.removeItem('geo_token')
  }

  const initProjects = async () => {
    if (projects.value.length) return activeProject.value
    if (!initializePromise) {
      initializePromise = (async () => {
        await geoApi.bootstrapDemo()
        await geoApi.bootstrapNioResearch()
        const result = await geoApi.projects()
        projects.value = result.items
        if (!projects.value.some(item => item.brand_id === activeBrandId.value)) {
          activeBrandId.value = projects.value[0]?.brand_id || null
        }
        if (activeBrandId.value) localStorage.setItem('geo_active_brand_id', String(activeBrandId.value))
        return activeProject.value
      })().finally(() => { initializePromise = null })
    }
    return initializePromise
  }

  const setActiveProject = brandId => {
    const parsed = Number(brandId)
    if (!projects.value.some(item => item.brand_id === parsed) || parsed === activeBrandId.value) return
    activeBrandId.value = parsed
    localStorage.setItem('geo_active_brand_id', String(parsed))
    contextVersion.value += 1
  }

  return { token, projects, activeBrandId, activeProject, contextVersion, setToken, clearToken, initProjects, setActiveProject }
})
