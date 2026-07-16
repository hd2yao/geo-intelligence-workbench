# GEO Diagnostic Intelligence Core Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 构建可读取引用内容、核验声明支持、解释竞品信源优势并输出内容/信源机会的 GEO 深度诊断内核。

**Architecture:** 在现有 CaptureEnvelope 和品牌研究核心之上新增纯函数诊断层；公开网页读取作为独立服务，所有自动语义判断保持待复核。结构化报告通过新 API 输出，前端留到内核稳定后再接入。

**Tech Stack:** Python 3.12、Pydantic 2、FastAPI、httpx、pytest。

---

说明：当前目录不是 Git 仓库，无法创建 worktree 或按任务提交。计划中的提交步骤替换为 RED/GREEN 测试、focused diff review 和批次验证；不使用子 Agent。

### Task 1：诊断合同与来源观察

**Files:**
- Create: `backend/app/core/diagnostic_contracts.py`
- Create: `backend/app/core/source_intelligence.py`
- Test: `backend/tests/unit/diagnostic/test_source_intelligence.py`

**Steps:**
1. 写失败测试：199 次观察可与原始 URL、规范化页面、32 个域名分开统计；重复 URL canonical 后合并。
2. 运行目标测试并确认因模块缺失失败。
3. 实现 SourceDocument、CitationObservation、SourceInfluence 和规范化/聚合函数。
4. 重跑目标测试并检查输入顺序不影响结果。

### Task 2：公开页面读取

**Files:**
- Create: `backend/app/services/public_evidence_fetcher.py`
- Test: `backend/tests/unit/test_public_evidence_fetcher.py`

**Steps:**
1. 写失败测试：拒绝 localhost/私有 IP；成功 HTML 提取正文并保存哈希；受限/超大/不支持格式降级。
2. 运行目标测试确认 RED。
3. 用 httpx transport 注入实现安全限量读取，不递归爬取、不绕过登录。
4. 重跑目标测试确认 GREEN。

### Task 3：断言拆解与引用支持

**Files:**
- Create: `backend/app/core/claim_evidence.py`
- Test: `backend/tests/unit/diagnostic/test_claim_evidence.py`

**Steps:**
1. 写失败测试：回答拆出品牌/竞品/数字断言；正文完整支持、部分支持、明显无关和无法访问分别分类。
2. 运行目标测试确认 RED。
3. 实现中文标点拆句、实体/数字/关键词提取和保守支持度预检。
4. 确认自动评估均为 pending_review，人工输入可升级 reviewed。

### Task 4：六层诊断

**Files:**
- Create: `backend/app/core/diagnosis.py`
- Test: `backend/tests/unit/diagnostic/test_diagnosis.py`

**Steps:**
1. 写失败测试覆盖品牌缺席竞品出现、品牌高提及低前排、引用错配、来源集中、官方来源缺失和重复样本波动。
2. 运行目标测试确认 RED。
3. 实现 observed/inferred 诊断规则和六层分组。
4. 确认每条问题回链 Prompt、Sample、Claim、Source 或竞品。

### Task 5：机会规划

**Files:**
- Create: `backend/app/core/opportunities.py`
- Test: `backend/tests/unit/diagnostic/test_opportunities.py`

**Steps:**
1. 写失败测试：竞品评测信源压制映射为第三方比较证据机会；事实错误映射为官网事实卡/纠偏；弱社区证据不升级为品牌事实。
2. 运行目标测试确认 RED。
3. 实现资产类型、推荐信源类型、证据要求、优先级和锁定复测指标。
4. 确认机会没有“保证被引用”等承诺。

### Task 6：报告与 API

**Files:**
- Create: `backend/app/core/diagnostic_report.py`
- Create: `backend/app/services/geo_diagnostic_pipeline.py`
- Modify: `backend/app/routers/geo_core.py`
- Test: `backend/tests/api/test_geo_diagnostic.py`

**Steps:**
1. 写失败 API 测试，要求返回 claims、assessments、source_influence、issues、opportunities、report 和 markdown。
2. 运行目标测试确认 RED。
3. 实现管线、结构化报告和 `/api/v1/core/diagnose`。
4. 重跑 API 与现有核心测试。

### Task 7：蔚来 Golden Case

**Files:**
- Create: `backend/tests/fixtures/geo_diagnostic/nio_public_case.json`
- Create: `backend/tests/fixtures/geo_diagnostic/unseen_brand_case.json`
- Test: `backend/tests/integration/test_geo_diagnostic_e2e.py`
- Create: `backend/scripts/render_nio_diagnostic_case.py`

**Steps:**
1. 写失败测试验证公开案例的 78 个原始 URL / 76 个规范化页面口径与代表样本声明支持。
2. 运行确认 RED。
3. 加入带 MIT 来源声明的精简 Golden Fixture 和渲染脚本。
4. 生成 `output/diagnostic/nio-source-intelligence.md`，检查内容由数据推导且无品牌硬编码。

### Task 8：收敛验证

**Files:**
- Modify: `docs/specs/geo-diagnostic-intelligence-core/tasks.md`
- Create: `docs/validation/2026-07-16-geo-diagnostic-core-validation.md`
- Modify: `README.md`

**Steps:**
1. 运行诊断单测、API、集成测试和全量 pytest。
2. 检查新增 API schema、无敏感值、无品牌条件和无“引用即有效”表述。
3. 对照 AC-001–AC-014 标记满足/部分满足/未满足。
4. 做 focused diff review；记录当前非 Git 状态和后续数据采集迭代。

### Task 9：桥接前置研究与 AI 诊断

**Files:**
- Create: `backend/app/services/research_diagnostic_bridge.py`
- Create: `backend/scripts/render_nio_end_to_end_audit.py`
- Test: `backend/tests/unit/diagnostic/test_research_diagnostic_bridge.py`
- Test: `backend/tests/integration/test_geo_diagnostic_e2e.py`

**Steps:**
1. 汇总来源、事实、需求、竞品和研究缺口，不让诊断报告从 AI 样本凭空开始。
2. 用保守的显式主题规则检查前置需求是否真正进入采样 Prompt。
3. 将研究台账、覆盖断点、声明级诊断和机会任务合并为端到端 Markdown/JSON 审计。
4. 对照 AC-014 验证宽泛问题不会被自动视为覆盖全部需求。
