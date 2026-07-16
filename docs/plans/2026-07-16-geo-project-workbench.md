# GEO 项目工作台与真实任务闭环 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 构建可从最低品牌信息启动、执行真实快速摸底、升级深度诊断并支持增量版本的 GEO 项目工作台。

**Architecture:** 在现有 V1 研究对象外增加项目、分析运行、阶段和证据复用状态机，并用外键把研究、Prompt、实验和报告统一归属到运行。后端编排复用现有公开研究、网页端采样和诊断核心；前端用项目首页与运行工作台承载进度、检查点、真实性和报告。

**Tech Stack:** FastAPI、Pydantic、SQLAlchemy async、Alembic、SQLite、Vue 3、Pinia、Vue Router、Element Plus、Vitest、Vue Test Utils、Playwright。

---

### Task 1：建立项目与分析运行领域合同

**Files:**
- Create: `backend/app/models/workbench.py`
- Create: `backend/app/schemas/workbench.py`
- Modify: `backend/app/models/__init__.py`
- Test: `backend/tests/unit/workbench/test_contracts.py`

**Steps:**

1. 先写失败测试，覆盖最低项目输入、三种运行类型、八种阶段状态、父运行版本和非法状态拒绝。
2. 运行 `.venv/bin/python -m pytest tests/unit/workbench/test_contracts.py -q`，确认因合同缺失失败。
3. 最小实现 `GEOProject`、`AnalysisRun`、`AnalysisStage`、`EvidenceReuse` 模型和 Pydantic 合同；使用显式枚举与 UTC 时间。
4. 重跑目标测试，确认通过。
5. 运行 `.venv/bin/python -m pytest tests/unit/workbench tests/api/test_geo_v1.py -q`，确认既有 V1 合同未回归。

### Task 2：增加可回滚数据库迁移

**Files:**
- Create: `backend/alembic/versions/<revision>_add_geo_workbench_runs.py`
- Modify: `backend/app/models/geo_v1.py`
- Test: `backend/tests/integration/test_workbench_migration.py`

**Steps:**

1. 先写迁移往返测试：空库升级、新表字段和索引、V1 子对象 `analysis_run_id`、降级恢复。
2. 运行 `.venv/bin/python -m pytest tests/integration/test_workbench_migration.py -q`，确认失败。
3. 新增表和可空外键；为旧数据保留兼容性，不自动把演示/参考案例伪装为新运行。
4. 运行目标迁移测试并确认通过。
5. 在临时数据库执行 `.venv/bin/alembic upgrade head`、`.venv/bin/alembic downgrade -1`、再次升级，确认往返成功。

### Task 3：实现运行状态机和人工检查点

**Files:**
- Create: `backend/app/services/workbench/__init__.py`
- Create: `backend/app/services/workbench/state_machine.py`
- Create: `backend/app/services/workbench/checkpoints.py`
- Test: `backend/tests/unit/workbench/test_state_machine.py`
- Test: `backend/tests/unit/workbench/test_checkpoints.py`

**Steps:**

1. 写失败测试，覆盖合法迁移、非法跳跃、部分完成、等待授权、验证码暂停、失败重试和完成运行不可原地改写。
2. 运行目标测试，确认失败原因来自实现缺失。
3. 实现纯函数状态迁移与结构化检查点；检查点至少支持实体确认、范围确认、平台授权、挑战处理和关键声明复核。
4. 重跑目标测试，确认通过。
5. 增加幂等键测试，确保重复继续操作不会重复生成阶段或输出。

### Task 4：实现项目与运行 API

**Files:**
- Create: `backend/app/routers/workbench.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/api/test_workbench.py`

**Steps:**

1. 写失败 API 测试：创建最低信息项目、更新可选信息、创建快速摸底、读取运行详情、提交检查点、列出历史版本。
2. 运行 `.venv/bin/python -m pytest tests/api/test_workbench.py -q` 并确认失败。
3. 实现 `/api/v1/workbench/projects` 与嵌套运行接口，所有错误响应保留 Request ID。
4. 重跑 API 测试并确认通过。
5. 增加真实性字段断言，确保数据来源、采集时间、完整度和复核状态不为空或有明确未知状态。

### Task 5：实现快速摸底编排

**Files:**
- Create: `backend/app/services/workbench/orchestrator.py`
- Create: `backend/app/services/workbench/reconnaissance.py`
- Modify: `backend/app/services/geo_brand_research.py`
- Modify: `backend/app/services/geo_platforms.py`
- Test: `backend/tests/unit/workbench/test_reconnaissance.py`
- Test: `backend/tests/integration/test_workbench_reconnaissance.py`

**Steps:**

1. 写失败测试：最低品牌信息产生研究运行、范围草案和 3–5 个探索 Prompt。
2. 写失败测试：智能平台只从已授权且预检成功的平台选择，并返回推荐理由。
3. 写失败测试：无可用平台时研究完成、采样阶段 `waiting_for_user`，且没有样本或演示替代结果。
4. 实现最小编排，复用现有研究服务和平台合同；探索 Prompt 显式标记，不进入正式基线。
5. 运行单元与集成测试，确认通过。

### Task 6：实现增量影响与证据复用

**Files:**
- Create: `backend/app/services/workbench/impact_analysis.py`
- Create: `backend/app/services/workbench/reuse.py`
- Test: `backend/tests/unit/workbench/test_impact_analysis.py`
- Test: `backend/tests/integration/test_workbench_incremental.py`

**Steps:**

1. 写表驱动失败测试，覆盖新增竞品、地区变化、平台变化、Prompt 修改、来源范围变化和仅备注变化。
2. 实现输入指纹、影响阶段集合和证据新鲜度规则；输出必须解释为什么复用或失效。
3. 写集成测试，确认增量更新创建新运行且旧运行保持只读。
4. 实现父运行关联、复用记录和受影响阶段初始化。
5. 运行目标测试并确认通过。

### Task 7：接入诊断核心与真实报告

**Files:**
- Create: `backend/app/services/workbench/diagnostic_adapter.py`
- Modify: `backend/app/routers/geo_v1.py`
- Modify: `backend/app/services/research_diagnostic_bridge.py`
- Test: `backend/tests/integration/test_workbench_diagnostic.py`
- Test: `backend/tests/api/test_workbench_reports.py`

**Steps:**

1. 写失败测试，要求运行能调用现有诊断核心并保留 Claim、Source、Sample、Issue 和 Opportunity 回链。
2. 写失败测试，要求全样本失败返回无数据，参考导入不标实时，探索报告不标正式基线。
3. 实现适配层，不修改诊断算法和既有 Golden Case 口径。
4. 将蔚来端到端 JSON/Markdown 以 `reference_import` 运行接入报告读取接口，保留来源 commit、导入时间和正文覆盖限制。
5. 运行目标测试与现有诊断套件，确认全部通过。

### Task 8：建立前端测试基础与工作台 API

**Files:**
- Modify: `frontend/package.json`
- Create: `frontend/vitest.config.js`
- Create: `frontend/src/api/workbench.js`
- Create: `frontend/src/test/setup.js`
- Test: `frontend/src/api/workbench.test.js`

**Steps:**

1. 增加 Vitest、Vue Test Utils 和 jsdom，新增 `npm run test`。
2. 写失败测试，覆盖项目创建、运行创建、检查点、增量预览和报告接口。
3. 实现 API 封装与统一错误对象。
4. 运行 `npm run test -- --run`，确认通过。
5. 运行 `npm run build`，确认测试基础未影响生产构建。

### Task 9：实现项目列表与引导式创建

**Files:**
- Modify: `frontend/src/router/index.js`
- Modify: `frontend/src/views/Layout.vue`
- Create: `frontend/src/views/ProjectList.vue`
- Create: `frontend/src/views/ProjectCreate.vue`
- Create: `frontend/src/components/SourceStatusBadge.vue`
- Test: `frontend/src/views/ProjectCreate.test.js`
- Test: `frontend/src/views/ProjectList.test.js`

**Steps:**

1. 写失败组件测试：品牌名称必填、官网可选、高级字段可展开、提交后可启动快速摸底。
2. 写失败测试：真实项目、公开案例和演示项目必须分区且标签持续可见。
3. 按 `DESIGN.md` 实现项目列表与最低信息引导，不让旧“品牌档案/检测任务”成为主入口。
4. 运行前端目标测试并确认通过。
5. 进行键盘焦点、错误提示和 375px 无横向溢出的组件级检查。

### Task 10：实现项目首页与运行工作台

**Files:**
- Create: `frontend/src/views/ProjectHome.vue`
- Create: `frontend/src/views/AnalysisRun.vue`
- Create: `frontend/src/components/RunStageTimeline.vue`
- Create: `frontend/src/components/CheckpointPanel.vue`
- Create: `frontend/src/components/RunProvenanceStrip.vue`
- Modify: `frontend/src/stores/app.js`
- Test: `frontend/src/views/AnalysisRun.test.js`

**Steps:**

1. 写失败测试，覆盖八阶段进度、`waiting_for_user` 下一动作、部分完成、失败重试和已完成版本只读。
2. 写失败测试，确保来源类型、采集时间、证据完整度和复核状态持续可见。
3. 实现项目上下文、运行时间线、检查点面板和状态轮询；轮询在终态或离开页面时停止。
4. 运行前端目标测试并确认通过。
5. 验证无可用平台时公开研究结果仍可访问，页面不显示伪样本。

### Task 11：实现报告接入与版本对比

**Files:**
- Modify: `frontend/src/views/InsightReport.vue`
- Create: `frontend/src/views/RunCompare.vue`
- Modify: `frontend/src/components/DataSourceBadge.vue`
- Modify: `frontend/src/components/QualityStrip.vue`
- Test: `frontend/src/views/InsightReport.test.js`
- Test: `frontend/src/views/RunCompare.test.js`

**Steps:**

1. 写失败测试，覆盖探索/正式/参考/演示报告标签和未完成阶段。
2. 写失败测试，要求蔚来报告展示 20 样本、199 引用、78 原始 URL、76 规范化页面、32 域名、0 完整正文和待复核声明边。
3. 实现诊断报告、证据抽屉与版本差异，不把首次出现顺序称为推荐排名。
4. 实现输入、研究、Prompt、采样、诊断和机会变化摘要。
5. 运行前端目标测试并确认通过。

### Task 12：全量验证与交付记录

**Files:**
- Modify: `README.md`
- Create: `docs/validation/2026-07-<dd>-geo-project-workbench-validation.md`
- Create/Update: `output/playwright/*`

**Steps:**

1. 运行 `.venv/bin/python -m pytest -q`，期望当前 103 项与新增测试全部通过。
2. 运行 `npm run test -- --run` 与 `npm run build`，期望通过；记录非阻断警告。
3. 启动本地服务，用真实浏览器验收新建项目、快速摸底等待/执行状态、蔚来报告和证据抽屉。
4. 在 1440×1000、768×1024、375×812 保存截图，检查页面级横向溢出、焦点、控制台和关键 API。
5. 做 focused diff/文件清单审阅与敏感信息扫描；当前目录不是 Git 仓库，提交和 PR 标记为不适用。
6. 更新 README 和中文验证报告，明确真实完成项、部分完成项与剩余限制。
