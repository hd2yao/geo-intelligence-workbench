import { createRouter, createWebHistory } from 'vue-router'

const routes = [
  {
    path: '/login',
    name: 'Login',
    component: () => import('@/views/Login.vue'),
    meta: { title: '登录' }
  },
  {
    path: '/',
    component: () => import('@/views/Layout.vue'),
    redirect: '/dashboard',
    children: [
      { path: 'projects', name: 'Projects', component: () => import('@/views/ProjectList.vue'), meta: { title: '品牌项目' } },
      { path: 'projects/create', name: 'ProjectCreate', component: () => import('@/views/ProjectCreate.vue'), meta: { title: '新建品牌项目' } },
      { path: 'projects/:projectId', name: 'ProjectHome', component: () => import('@/views/ProjectHome.vue'), meta: { title: '品牌项目' } },
      { path: 'projects/:projectId/runs/:runId', name: 'AnalysisRun', component: () => import('@/views/AnalysisRun.vue'), meta: { title: '分析运行' } },
      { path: 'projects/:projectId/runs/:runId/research-import', name: 'ResearchImport', component: () => import('@/views/ResearchImport.vue'), meta: { title: '导入真实研究' } },
      { path: 'projects/:projectId/compare/:leftRunId/:rightRunId', name: 'RunCompare', component: () => import('@/views/RunCompare.vue'), meta: { title: '版本对比' } },
      { path: 'cases/nio-reference', name: 'NioReferenceCase', component: () => import('@/views/CaseReport.vue'), meta: { title: '实际案例报告' } },
      {
        path: 'dashboard',
        name: 'Dashboard',
        component: () => import('@/views/Dashboard.vue'),
        meta: { title: '洞察总览' }
      },
      {
        path: 'workspace',
        name: 'Workspace',
        component: () => import('@/views/BrandWorkspace.vue'),
        meta: { title: '品牌工作区' }
      },
      {
        path: 'prompts',
        name: 'PromptUniverse',
        component: () => import('@/views/PromptUniverse.vue'),
        meta: { title: '检索问题库' }
      },
      {
        path: 'experiments',
        name: 'ExperimentCenter',
        component: () => import('@/views/ExperimentCenter.vue'),
        meta: { title: '实验中心' }
      },
      {
        path: 'reports',
        name: 'InsightReport',
        component: () => import('@/views/InsightReport.vue'),
        meta: { title: '证据报告' }
      },
      {
        path: 'optimization',
        name: 'OptimizationPlan',
        component: () => import('@/views/OptimizationPlan.vue'),
        meta: { title: '优化路线' }
      },
      {
        path: 'connectors',
        name: 'Connectors',
        component: () => import('@/views/Connectors.vue'),
        meta: { title: '平台连接' }
      },
      {
        path: 'brands',
        name: 'Brands',
        component: () => import('@/views/BrandList.vue'),
        meta: { title: '品牌档案' }
      },
      {
        path: 'brands/:id',
        name: 'BrandDetail',
        component: () => import('@/views/BrandDetail.vue'),
        meta: { title: '品牌详情' }
      },
      {
        path: 'questions',
        name: 'Questions',
        component: () => import('@/views/QuestionManage.vue'),
        meta: { title: '问题库' }
      },
      {
        path: 'tasks',
        name: 'Tasks',
        component: () => import('@/views/TaskList.vue'),
        meta: { title: '检测任务' }
      },
      {
        path: 'tasks/create',
        name: 'TaskCreate',
        component: () => import('@/views/TaskCreate.vue'),
        meta: { title: '新建检测' }
      },
      {
        path: 'tasks/:id',
        name: 'TaskDetail',
        component: () => import('@/views/TaskDetail.vue'),
        meta: { title: '任务详情' }
      },
      {
        path: 'engines',
        name: 'Engines',
        component: () => import('@/views/EngineConfig.vue'),
        meta: { title: 'AI 平台配置' }
      }
    ]
  }
]

const router = createRouter({
  history: createWebHistory(),
  routes
})

router.beforeEach((to, from, next) => {
  document.title = `${to.meta.title || 'GEO'} · GEO Lens`
  next()
})

export default router
