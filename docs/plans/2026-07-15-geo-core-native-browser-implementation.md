# GEO 核心分析与网页原生采样 Implementation Plan

> **For Claude:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task.

**Goal:** 构建一个不依赖品牌专用代码的 GEO 核心引擎，并通过持久化浏览器 Profile 在国内消费端 AI 网页产品上采集可审计样本；国外平台待访问条件稳定后独立扩展。

**Architecture:** 核心采用纯 Python 模块处理品牌研究输入、Prompt、样本、指标、Finding、建议和报告；所有采集方式统一输出 `CaptureEnvelope`。网页采样由独立 Browser Native Worker 执行，FastAPI 只管理合同和结果，不在请求进程中长期占用浏览器。

**Tech Stack:** Python 3.12、FastAPI、Pydantic 2、SQLAlchemy async、pytest、Playwright/CDP、Vue 3（仅在核心 API 稳定后接入）。

---

说明：当前目录不是 Git 仓库。计划中的“提交”步骤替换为最快测试、focused diff review 和批次检查点；若之后初始化 Git，再按批次提交。

### Task 1：建立核心领域合同与 Golden Fixture

**Files:**
- Create: `backend/app/core/__init__.py`
- Create: `backend/app/core/contracts.py`
- Create: `backend/tests/fixtures/geo_core/unseen_brand.json`
- Create: `backend/tests/fixtures/geo_core/nio_reference.json`
- Test: `backend/tests/unit/core/test_contracts.py`

**Steps:**
1. 写失败测试，验证品牌、来源、事实、Prompt、Capture、Finding 和 Recommendation 的最小字段及来源枚举。
2. 运行 `PYTHONPATH=. .venv/bin/pytest tests/unit/core/test_contracts.py -q`，确认因模块不存在失败。
3. 用 Pydantic `BaseModel`、`Literal` 和显式校验实现最小合同；禁止把 Cookie、密码或真实 Secret 放入模型。
4. 加入一个未预置品牌 fixture 和蔚来结构化 fixture。
5. 重跑单测并 focused diff review。

### Task 2：实现来源账本、事实候选与竞品候选

**Files:**
- Create: `backend/app/core/research.py`
- Test: `backend/tests/unit/core/test_research.py`

**Steps:**
1. 写失败测试：无来源事实不能批准；冲突事实产生 `ResearchGap`；观察竞品不进入正式比较集合。
2. 实现来源去重、事实合并、冲突检测和竞品候选排序因素。
3. 保留 seeded/discovered/observed，排序值仅用于人工确认队列。
4. 运行单测并检查不存在品牌名称硬编码。

### Task 3：实现 Prompt Universe Engine

**Files:**
- Create: `backend/app/core/prompts.py`
- Test: `backend/tests/unit/core/test_prompts.py`

**Steps:**
1. 写失败测试：未预置品牌生成不少于 24 个候选，覆盖至少 6 个意图簇，所有候选有来源或生成理由。
2. 实现基于品牌、产品、Persona、场景、竞品、事实缺口的模板生成。
3. 实现 Unicode 规范化、stable key、精确去重和轻量近似去重。
4. 实现覆盖检查和可解释业务排序，不伪造搜索量。
5. 运行 fixture 单测，人工抽样问题自然度。

### Task 4：实现样本规范化与确定性分析

**Files:**
- Create: `backend/app/core/normalize.py`
- Create: `backend/app/core/analyze.py`
- Test: `backend/tests/unit/core/test_analyze.py`

**Steps:**
1. 写失败测试：品牌/别名边界、竞品、列表排名、Top 1/3/5、URL canonical 和失败状态。
2. 实现 answer state、search observed、citation 去重和域名归一。
3. 实现品牌/竞品匹配和列表候选顺序提取；不把全文字符位置当列表排名。
4. 确认 `auth_required`、`parser_failure` 等失败不会进入品牌未命中分母。
5. 运行 golden fixtures 并与人工标注对照。

### Task 5：实现 Metrics 与 Finding Engine

**Files:**
- Create: `backend/app/core/metrics.py`
- Create: `backend/app/core/findings.py`
- Test: `backend/tests/unit/core/test_metrics.py`
- Test: `backend/tests/unit/core/test_findings.py`

**Steps:**
1. 写手算 fixture，覆盖回答率、提及、推荐、Top 3/5、引用、平均排名、稳定性和竞品对比。
2. 每个指标返回分子、分母、排除数、样本数、版本和质量标记。
3. 为所有标准 Finding 类型写正例和反例。
4. 实现“没有搜到”的分类决策树，区分需求未验证、品类空白、竞品占位、来源差距、技术差距和采集失败。
5. 运行单测并禁止生成无证据 Finding。

### Task 6：实现 Recommendation Planner 与 Report Builder

**Files:**
- Create: `backend/app/core/recommend.py`
- Create: `backend/app/core/report.py`
- Test: `backend/tests/unit/core/test_recommend.py`
- Test: `backend/tests/unit/core/test_report.py`

**Steps:**
1. 写失败测试：每条行动必须引用 Finding、Prompt 和 Sample，并包含成功指标与复测合同。
2. 实现透明优先级及四类行动路由。
3. 报告输出执行摘要、合同、质量、漏斗、竞品、来源、事实、Finding、行动和证据索引。
4. 对相同锁定输入生成稳定结构化结果。
5. 使用蔚来 fixture 验证“高提及但低 Top 3”能够由规则自动推导。

### Task 7：提供核心编排 API

**Files:**
- Create: `backend/app/services/geo_core_pipeline.py`
- Create: `backend/app/routers/geo_core.py`
- Modify: `backend/app/main.py`
- Test: `backend/tests/api/test_geo_core.py`

**Steps:**
1. 写失败 API 测试：提交未预置品牌、研究输入和导入样本，返回 Prompt 候选、指标、Finding、行动和报告。
2. 实现 `POST /api/v1/core/plan`、`POST /api/v1/core/analyze` 和 `POST /api/v1/core/retest-contract`。
3. API 不执行长期网页任务，不接收密码/Cookie，不返回伪造实时状态。
4. 运行 API 与全量后端测试。

### Task 8：实现本地不可变证据存储

**Files:**
- Create: `backend/app/services/evidence_store.py`
- Test: `backend/tests/unit/test_evidence_store.py`
- Modify: `backend/.gitignore`

**Steps:**
1. 写失败测试：按 SHA-256 存储文本、JSON、HTML、截图；同内容去重；路径不能逃逸根目录。
2. 实现本地运行目录和 metadata manifest。
3. 默认排除 Cookie、Local Storage、密码字段和授权 header。
4. 验证解析失败后原始证据仍可读取。

### Task 9：定义 Browser Native Connector 与 Worker

**Files:**
- Create: `backend/app/services/browser_native/__init__.py`
- Create: `backend/app/services/browser_native/contracts.py`
- Create: `backend/app/services/browser_native/worker.py`
- Create: `backend/app/services/browser_native/profile_manager.py`
- Test: `backend/tests/unit/browser_native/test_worker.py`

**Steps:**
1. 写 fake connector 测试，覆盖正常、登录失效、验证码、限流、超时和 parser failure。
2. 定义 preflight、fresh conversation、search mode、submit、wait、extract 和 evidence capture 接口。
3. 实现每工作区/平台独立 Profile 路径和人工登录状态机。
4. Worker 顺序执行并显式节流；不在失败时切 API。
5. 输出标准 `CaptureEnvelope` 并写 Evidence Store。

### Task 10：实现 Playwright 持久浏览器驱动

**Files:**
- Create: `backend/app/services/browser_native/playwright_driver.py`
- Create: `backend/scripts/native_browser_login.py`
- Create: `backend/scripts/native_browser_smoke.py`
- Test: `backend/tests/unit/browser_native/test_playwright_driver.py`

**Steps:**
1. 检查并锁定兼容的 Playwright 版本；更新依赖前核对官方发布和本地 Python。
2. 使用依赖注入的 fake page 写 locator、等待和截图测试。
3. 实现 headed 持久 Profile；首次登录只打开平台并等待用户确认，不读取表单密码。
4. 实现单 Prompt smoke，不在自动测试中访问真实平台。
5. 手工验证证据目录不含 Cookie 和敏感值。

### Task 11：实现第一批五平台 Playbook

**Files:**
- Create: `backend/app/services/browser_native/platforms/deepseek.py`
- Create: `backend/app/services/browser_native/platforms/doubao.py`
- Create: `backend/app/services/browser_native/platforms/qwen.py`
- Create: `backend/app/services/browser_native/platforms/chatgpt.py`
- Create: `backend/app/services/browser_native/platforms/gemini.py`
- Create: `backend/app/services/browser_native/platforms/__init__.py`
- Test: `backend/tests/fixtures/browser_native/<platform>/`
- Test: `backend/tests/unit/browser_native/test_platform_playbooks.py`

**Steps per platform:**
1. 用户在专用 Profile 完成登录。
2. 记录平台能力和可见 UI，不记录账号标识和 Cookie。
3. 保存脱敏 DOM/可访问性 fixture，先写解析失败测试。
4. 实现语义 locator、搜索状态识别、回答完成检测、正文和引用提取。
5. 运行单 Prompt headed smoke；人工核对文本、截图和引用。
6. 完成 4 Prompt × 3 repetitions 小批次后再进入全基线。

**2026-07-15 执行收敛：**

1. 本阶段只把 DeepSeek、豆包、千问列为必须交付的国内连接器。
2. DeepSeek、千问的单题真实样本进入校准报告；豆包的图形验证进入失败样本，不计品牌未命中。
3. ChatGPT 因登录人机验证循环暂停；Gemini 不启动。两者不进入国内实验合同、分母或失败率。
4. 登录脚本不能再因单次回车直接写入 `ready`，必须记录用户明确选择的结果。
5. 校准结果通过通用适配层写入报告系统，公开参考实验与真实原生实验保持独立。

### Task 12：端到端盲测与蔚来跨平台实验

**Files:**
- Create: `backend/tests/integration/test_geo_core_e2e.py`
- Create: `docs/validation/2026-07-15-geo-core-validation.md`
- Modify: `README.md`

**Steps:**
1. 使用未预置品牌 fixture 跑核心离线闭环，确认无品牌专用条件。
2. 使用蔚来公开样本跑核心分析，与已知 95% 提及、85% Top 5、40% Top 3 对照。
3. 用户授权后先在国内三个平台运行 12 Prompt × 3 repetitions；若平台阻断，保留失败证据，不降级 API。国外平台另立实验合同。
4. 生成跨平台报告并抽查所有 Finding/行动的证据回链。
5. 运行全量 pytest、前端 build、敏感信息扫描和 focused diff review。

## 执行边界

- 登录、验证码和安全确认由用户完成。
- 任何平台无法合规采样时，记录为阻断，不绕过。
- 在 Task 1–9 完成前不扩展新页面。
- 在至少一个未预置品牌盲测通过前，不把核心称为完成。
- 浏览器真实采样结果和公开参考数据必须建立不同实验。
