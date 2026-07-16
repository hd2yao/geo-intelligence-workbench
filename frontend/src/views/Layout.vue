<template>
  <div class="app-shell">
    <aside class="app-sidebar" aria-label="主导航">
      <div class="brand-lockup">
        <div class="brand-mark">G</div>
        <div>
          <strong>GEO Lens</strong>
          <span>AI 搜索证据工作台</span>
        </div>
      </div>
      <nav class="sidebar-nav">
        <span class="nav-label">研究工作流</span>
        <router-link v-for="item in primaryNav" :key="item.path" :to="item.path" class="nav-item">
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
          <span v-if="item.badge" class="nav-count">{{ item.badge }}</span>
        </router-link>
        <span class="nav-label nav-label-spaced">系统</span>
        <router-link v-for="item in systemNav" :key="item.path" :to="item.path" class="nav-item">
          <el-icon><component :is="item.icon" /></el-icon>
          <span>{{ item.label }}</span>
        </router-link>
      </nav>
      <div class="sidebar-foot">
        <div class="demo-notice">
          <span class="demo-dot" />
          <div><strong>{{ workspaceNotice.title }}</strong><span>{{ workspaceNotice.detail }}</span></div>
        </div>
        <button class="user-chip" type="button">
          <span>研</span>
          <div><strong>研究管理员</strong><small>本地工作区</small></div>
          <el-icon><ArrowRight /></el-icon>
        </button>
      </div>
    </aside>

    <div class="app-stage">
      <header class="context-header">
        <button class="mobile-menu-button" type="button" aria-label="打开导航" @click="drawerOpen = true">
          <el-icon><Menu /></el-icon>
        </button>
        <div class="breadcrumbs">
          <span>{{ isWorkbench ? '品牌项目工作台' : activeProject?.brand_name || '研究项目' }}</span><el-icon><ArrowRight /></el-icon><strong>{{ $route.meta.title }}</strong>
        </div>
        <div class="header-actions">
          <label v-if="!isWorkbench" class="project-switcher">
            <span>当前项目</span>
            <select :value="activeProject?.brand_id || ''" aria-label="切换研究项目" @change="switchProject">
              <option v-for="project in appStore.projects" :key="project.brand_id" :value="project.brand_id">{{ project.brand_name }} · {{ project.platforms.length ? project.platforms.join(' / ') : project.data_source === 'public_web_research' ? '前置研究' : '未采样' }}</option>
            </select>
          </label>
          <span class="sync-state"><span />{{ isWorkbench ? '运行状态来自工作台 API' : workspaceNotice.sync }}</span>
          <el-button v-if="!isWorkbench && activeProject?.data_source === 'public_web_research'" class="header-button" @click="$router.push('/prompts')">
            <el-icon><View /></el-icon>审查问题基线
          </el-button>
          <el-button v-else-if="!isWorkbench" class="header-button" @click="$router.push('/experiments')">
            <el-icon><Plus /></el-icon>新建实验
          </el-button>
        </div>
      </header>
      <main class="app-main">
        <router-view :key="appStore.contextVersion" />
      </main>
    </div>

    <el-drawer v-model="drawerOpen" direction="ltr" size="292px" :with-header="false" class="mobile-nav-drawer">
      <div class="mobile-nav-content">
        <div class="brand-lockup">
          <div class="brand-mark">G</div>
          <div><strong>GEO Lens</strong><span>AI 搜索证据工作台</span></div>
        </div>
        <nav class="sidebar-nav" @click="drawerOpen = false">
          <span class="nav-label">研究工作流</span>
          <router-link v-for="item in primaryNav" :key="item.path" :to="item.path" class="nav-item">
            <el-icon><component :is="item.icon" /></el-icon><span>{{ item.label }}</span>
          </router-link>
          <span class="nav-label nav-label-spaced">系统</span>
          <router-link v-for="item in systemNav" :key="item.path" :to="item.path" class="nav-item">
            <el-icon><component :is="item.icon" /></el-icon><span>{{ item.label }}</span>
          </router-link>
        </nav>
      </div>
    </el-drawer>
  </div>
</template>

<script setup>
import { computed, onMounted, ref } from 'vue'
import { useRoute } from 'vue-router'
import { useAppStore } from '@/stores/app'

const drawerOpen = ref(false)
const appStore = useAppStore()
const route = useRoute()
const activeProject = computed(() => appStore.activeProject)
const isWorkbench = computed(() => route.path.startsWith('/projects') || route.path.startsWith('/cases'))

const workspaceNotice = computed(() => isWorkbench.value ? { title: '真实项目工作台', detail: '等待阶段不会生成结果', sync: '运行状态来自工作台 API' } : ({
  public_web_research: { title: '公开信源研究', detail: '事实、需求与竞品先于 AI 采样', sync: '研究基线已落库' },
  reference_import: { title: '公开参考案例', detail: '保留来源，不冒充实时采样', sync: '来源已校验' },
  browser_native: { title: '真实网页校准', detail: '失败样本不计品牌未命中', sync: '原生证据已同步' },
  demo: { title: '演示工作区', detail: '结果不会混入真实数据', sync: '演示数据已同步' }
}[activeProject.value?.data_source] || { title: '本地研究工作区', detail: '按数据来源分别计算', sync: '数据已同步' }))

const primaryNav = computed(() => [
  { path: '/projects', label: '品牌项目', icon: 'FolderOpened' },
  { path: '/cases/nio-reference', label: '实际案例', icon: 'DocumentChecked' },
  { path: '/dashboard', label: '洞察总览', icon: 'DataAnalysis' },
  { path: '/workspace', label: '品牌工作区', icon: 'OfficeBuilding' },
  { path: '/prompts', label: '检索问题库', icon: 'ChatLineSquare', badge: activeProject.value?.prompt_count || null },
  { path: '/experiments', label: '实验中心', icon: 'Timer' },
  { path: '/reports', label: '证据报告', icon: 'Document' },
  { path: '/optimization', label: '优化路线', icon: 'Guide' }
])

const systemNav = [
  { path: '/connectors', label: '平台连接', icon: 'Connection' }
]

function switchProject(event) { appStore.setActiveProject(event.target.value) }

onMounted(() => appStore.initProjects())
</script>

<style scoped>
.project-switcher { display: grid; grid-template-columns: auto minmax(190px, 260px); align-items: center; gap: 8px; padding: 5px 8px; border: 1px solid var(--border); border-radius: 8px; background: #fff; }
.project-switcher > span { color: var(--text-faint); font-size: 9px; text-transform: uppercase; letter-spacing: .08em; }
.project-switcher select { min-width: 0; border: 0; outline: 0; color: var(--text); background: transparent; font: inherit; font-weight: 650; cursor: pointer; }
@media (max-width: 980px) { .project-switcher { grid-template-columns: minmax(150px, 210px); }.project-switcher > span { display: none; } }
@media (max-width: 620px) { .project-switcher { grid-template-columns: minmax(125px, 1fr); max-width: 165px; }.sync-state { display: none; } }
</style>
