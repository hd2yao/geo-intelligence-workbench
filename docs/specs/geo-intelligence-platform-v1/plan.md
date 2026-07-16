# GEO 洞察与优化平台 V1 实现方案

状态：待评审  
日期：2026-07-14  
对应文档：`spec.md`、`architecture.md`、`tasks.md`、`execution-contract.md`

## 1. 推荐路径

在现有项目上做六个可独立验证的批次：

```text
工程基线
→ 版本化领域模型
→ Sample 与证据内核
→ Prompt/竞品发现
→ 指标、报告与优化计划
→ 原生平台连接器与复测
```

先用 `manual_import` 和现有 `ai_api` 跑通新数据合同，再接浏览器原生平台。这样能把“数据模型/报告问题”和“平台自动化问题”分开调试。

## 2. 第一性原理评审

### 2.1 现有代码最值得保留的部分

- Vue 3 管理后台和品牌、问题、任务、平台的页面骨架。
- FastAPI/Pydantic/SQLAlchemy 的项目结构。
- 品牌、竞品、问题组、原始回答的基础概念。
- 品牌别名和竞品别名的确定性匹配思路。
- 报告 Markdown 导出入口。

### 2.2 必须替换的内核

- `CheckTask → CheckResult` 一次性任务模型，无法表达重复采样、重试尝试和复测合同。
- `UniqueConstraint(task_id, question_id, engine_id)`，阻止同 Prompt/平台的计划内重复采样。
- FastAPI `BackgroundTasks`，进程重启后不可恢复长实验。
- `overall_score ≈ hit_rate × 100` 的当前报告逻辑。
- `ai_engines.api_key` 明文业务字段。
- 运行时手写 `ALTER TABLE` 的迁移方式。
- 没有引用、截图、HTML、运行环境和解析器版本的证据模型。

### 2.3 最小风险实现顺序

1. 先加测试、迁移工具、版本化模型和新 API，不碰旧页面主流程。
2. 通过导入 fixture 创建新 sample，验证指标和报告。
3. 把现有 API Provider 包装为新连接器，生成双写/新写数据。
4. 再接原生浏览器连接器。
5. 新报告稳定后切换前端，旧报告保留只读。

## 3. 实施批次

### Batch 0：工程基线与可回滚能力

目标：让后续数据迁移和业务逻辑有自动化保护。

工作：

- 补项目 `README.md`、本地启动和测试说明。
- 初始化正式数据库迁移目录，禁止继续在 `init_db()` 中追加手写迁移。
- 建立后端测试、fixture 数据库和前端最小测试框架。
- 为品牌匹配、竞品匹配、现有报告 API 添加 characterization tests。
- 将数据库文件、证据目录、构建产物和本地凭据排除在版本控制之外。
- 设计 `SecretRef`，迁移前端/后端响应为仅显示掩码。

退出条件：

- 空数据库可一条命令迁移到最新版本。
- 现有基础 API 的 characterization tests 通过。
- 测试不会读取真实 `.env`、真实数据库或真实凭据。

### Batch 1：品牌、事实、竞品和 Prompt 版本化

目标：任何实验都引用不可变研究范围。

工作：

- 新增品牌快照、品牌事实、来源和事实—来源关系。
- 为竞品新增关系类型、确认状态和版本化集合。
- 将问题组演进为 Prompt Set；新增 Prompt stable identity 与 Prompt Version。
- 实现候选/草稿/已发布状态，已发布版本不可原地修改。
- 增加旧品牌、竞品和问题的迁移映射。
- 前端增加事实审批、候选竞品确认和 Prompt Set 发布。

退出条件：

- 一个现有品牌能生成品牌快照、竞品集合版本和 Prompt Set 版本。
- 发布版本后修改草稿不会改变已有版本 hash。

### Batch 2：Experiment、Sample 与证据内核

目标：用手工导入跑通重复采样和证据下钻。

工作：

- 新增 connector/capability/version、experiment/run/sample/sample_attempt。
- 新增 evidence object、citation、mention 和 analysis version。
- 实现 sample 计划键、幂等和 repetition。
- 实现本地对象存储，按 hash 保存证据。
- 首先实现 `manual_import` 连接器和标准导入 JSON Schema。
- 实现实验成本/sample 数估算、启动、暂停、恢复和终态统计。
- 持久队列做小型技术验证并选型；确定后替换 `BackgroundTasks`。

退出条件：

- 同 Prompt/平台可导入两个独立 repetition。
- 重复提交相同幂等键不重复创建 sample。
- 解析失败时原始证据仍可下载/查看。
- Worker 重启后任务可恢复或明确进入可重试终态。

### Batch 3：发现、连接器与 Prompt Universe

目标：仅给品牌与官网，也能形成可评审研究范围。

工作：

- 官网 robots/sitemap/page metadata 扫描。
- 合规 Web Search Connector，返回候选页面、问题、来源和竞品。
- Prompt 候选生成、规范化、近似去重、聚类和业务权重。
- 候选竞品排序与人工确认。
- 把现有火山引擎 Provider 包装为 `ai_api` connector。
- 增加 connector preflight、health、capability 和 cost model。
- 设计一个授权 `browser_native` 连接器，先只支持一个平台。

退出条件：

- 输入品牌最小资料后可生成带来源的候选事实、竞品和至少 50 个候选 Prompt。
- 人工能审阅并发布 50 个 Prompt 的基线版本。
- API 与浏览器数据在界面和报告中分口径。

### Batch 4：分析、指标、竞品与报告

目标：生成第一份证据化基线报告。

工作：

- 实现规范化、实体/别名匹配、列表排名、URL canonicalization 和引用提取。
- 定义版本化 metric definitions 和 capability applicability。
- 实现可见性漏斗、平台/意图/Persona/地区切片和稳定性。
- 实现竞品 Share of Voice、Win/Loss Prompt、来源域名和页面类型对比。
- 实现版本化 LLM Schema：推荐、情绪、事实对齐和内容吸收。
- 增加抽样人工复核和 append-only override。
- 生成结构化 Finding。
- 生成 HTML/Markdown 报告和证据抽屉。

退出条件：

- 报告包含 Spec AC-015 的全部章节。
- 任一指标和 Finding 可下钻到 sample。
- 删除/禁用一个无效 sample 后重算能得到可解释变化。
- 不适用指标显示“不可比/无数据”，不显示 0 分。

### Batch 5：优化计划、内容 Brief 与复测

目标：报告不止描述问题，而是形成可执行闭环。

工作：

- Finding → Recommendation 规则与 LLM 辅助生成。
- 实现影响度、置信度、可控性、工作量和透明优先级。
- 提供实体/事实、技术页面、内容、来源四类行动模板。
- 每条 Recommendation 绑定证据、目标 Prompt、资产和复测合同。
- 实现任务状态与负责人。
- 实现内容 Brief 生成；草稿生成作为可选能力。
- 从 Recommendation 一键创建锁定复测实验。
- 生成 baseline vs retest 的新增/消失/保持/波动视图。

退出条件：

- 一份报告生成不超过 10 条首批高优先级行动。
- 每条行动都能解释“为什么、改什么、影响什么、如何复测”。
- 能完成一条真实行动的基线→实施→复测演示。

### Batch 6：稳定性与有限试点

目标：在一个真实品牌上验证方法和成本，而不是只验证界面。

工作：

- 选择一个真实品牌、一个市场、50 个 Prompt、2 个来源类型、每项 2 次采样。
- 人工复核品牌/竞品命中和引用抽取准确率。
- 记录平台失败率、解析失败率、单 sample 成本和总成本。
- 对报告中的 Top 10 Finding 做人工有用性评审。
- 完成至少一个优化任务并复测。
- 根据试点更新指标定义和连接器质量阈值，不直接扩大平台数量。

退出条件：

- AC-001 至 AC-024 有明确通过/部分通过/未通过证据。
- 已知限制进入报告和项目文档。

## 4. 预计变更文件

以下为实施范围规划，不代表本轮已经修改代码。

### 后端

```text
backend/
├── alembic.ini
├── migrations/
├── app/
│   ├── models/
│   │   ├── brand_research.py
│   │   ├── prompt.py
│   │   ├── connector.py
│   │   ├── experiment.py
│   │   ├── evidence.py
│   │   ├── insight.py
│   │   └── optimization.py
│   ├── schemas/
│   │   ├── prompt.py
│   │   ├── experiment.py
│   │   ├── evidence.py
│   │   ├── report.py
│   │   └── optimization.py
│   ├── routers/
│   │   ├── discovery.py
│   │   ├── prompt_sets.py
│   │   ├── connectors.py
│   │   ├── experiments.py
│   │   ├── evidence.py
│   │   ├── insights.py
│   │   └── optimization.py
│   ├── services/
│   │   ├── discovery/
│   │   ├── prompt_universe/
│   │   ├── connectors/
│   │   ├── experiments/
│   │   ├── evidence/
│   │   ├── analyzers/
│   │   ├── metrics/
│   │   ├── reports/
│   │   └── optimization/
│   └── workers/
└── tests/
```

优先新增领域文件，不把所有逻辑继续堆入现有 `task_executor.py` 和 `tasks.py`。

### 前端

```text
frontend/src/
├── views/
│   ├── onboarding/
│   ├── brand-research/
│   ├── prompt-universe/
│   ├── connectors/
│   ├── experiments/
│   ├── evidence/
│   ├── insights/
│   ├── reports/
│   └── optimization/
├── components/
│   ├── EvidenceDrawer.vue
│   ├── MetricCard.vue
│   ├── DataQualityBadge.vue
│   ├── CompetitorMatrix.vue
│   └── RetestDiff.vue
├── api/
└── stores/
```

### 配置与数据

```text
data/evidence/            # 本地开发，默认 gitignore
config/metric-definitions/
config/analysis-schemas/
docs/specs/geo-intelligence-platform-v1/
```

## 5. API 兼容策略

- 新能力统一使用 `/api/v1`。
- 现有 `/api/brands`、`/api/questions`、`/api/tasks` 和 `/api/reports` 在迁移期保持只读或兼容代理。
- 新实验不再写 legacy `check_tasks/check_results`，除非短期双写验证。
- 双写必须有关闭开关和一致性检查，不能长期保持两个事实源。
- 前端按页面逐步切换，不做一次性“大爆炸”替换。

## 6. 数据迁移与回滚

### 6.1 迁移顺序

1. 备份现有 SQLite 数据库。
2. 创建新表，不删除旧表。
3. 导入品牌和竞品并生成初始版本。
4. 把问题组/问题映射为 Prompt Set/Prompt Version。
5. 把历史 CheckTask/CheckResult 作为 `legacy_import` 导入 experiment/sample。
6. 对比记录数、hash 和抽样内容。
7. 新页面切换到新 API。

### 6.2 回滚

- 所有迁移必须有 downgrade 或可从备份恢复。
- 新功能通过 feature flag 隐藏；回滚时旧页面仍可读取旧表。
- 对象证据只新增不覆盖；回滚数据库不删除对象。
- metric/report 版本升级通过新版本发布，不修改历史报告。

## 7. 测试和验证

### 7.1 单元测试

- 品牌/竞品别名匹配和中文边界。
- URL canonicalization 与域名归一。
- 引用去重、顺序和片段关联。
- Prompt 规范化、去重和版本 hash。
- sample 计划键和幂等。
- 各指标的分子、分母、排除规则和不可比条件。
- 优先级因子与人工覆盖。

### 7.2 集成测试

- 空数据库迁移。
- legacy 数据导入。
- manual import → sample → analysis → report。
- 连接器超时、限流、验证码、解析失败和重试。
- Worker 中断恢复和 lease 过期。
- 报告下钻到 evidence object。
- recommendation → retest experiment。

### 7.3 契约测试

- 每个 connector 使用同一组 capability 和 normalized output fixtures。
- 分析 LLM 输出通过 JSON Schema。
- `/api/v1` 响应与 OpenAPI snapshot 一致。
- 报告 metric applicability 与 connector capability 一致。

### 7.4 前端测试

- Onboarding 六步草稿恢复。
- Prompt 审批和版本发布。
- 实验预算预估与启动确认。
- 证据抽屉从指标/建议正确跳到 sample。
- 不可比、无数据、失败和部分完成状态。
- 优化任务与复测创建。

### 7.5 人工验证

- 抽样 50 个 sample，核对品牌/竞品命中、列表排名和引用。
- 抽样语义判断，与两名人工评审或一名评审的重复复核对比。
- 检查报告 Top 10 Finding 是否能由原始证据支持。
- 模拟连接器页面改版，确认不会把解析失败当品牌未命中。
- 检查导出文件不包含完整凭据、Cookie 或未经脱敏截图。

## 8. 风险与应对

| 风险 | 影响 | 应对 |
|---|---|---|
| 连接器随页面变化失效 | 数据中断或误判 | 能力/解析器版本化、原始证据先落盘、健康阈值自动停用 |
| API 与网页结果口径不同 | 错误比较 | source type 分栏、校准实验前不混合均值 |
| Prompt Universe 太大 | 成本失控、噪声高 | Cluster 抽样、业务权重、预算上限和分批扩容 |
| 小样本随机波动 | 建议不稳定 | 重复采样、稳定性指标、样本不足提示和复测 |
| LLM 分析幻觉 | 错误事实/建议 | Schema、原始证据、事实对齐、抽样人工复核、append-only override |
| SQLite 并发限制 | Worker 锁冲突 | 单 Writer 限制；满足触发条件后迁移 PostgreSQL |
| 凭据/截图泄漏 | 安全与隐私风险 | SecretRef、独立 session store、脱敏、访问控制和导出检查 |
| 过早扩平台 | 开发被适配工作拖垮 | 一种导入 + 一个 API + 一个原生平台逐层验证 |
| 综合分被误解 | 错误决策 | 漏斗与分子/分母优先；Overview Index 明确内部用途 |

## 9. 实现前一致性检查

### Spec → Tasks

- AC-001–006：品牌发现、事实/竞品/Prompt 版本化任务覆盖。
- AC-007–012：连接器、实验、sample、证据和幂等任务覆盖。
- AC-013–017：确定性/语义分析、指标和报告任务覆盖。
- AC-018–020：优化计划和复测任务覆盖。
- AC-021–024：密钥、预算、异步可恢复、导出任务覆盖。

### Non-goals → Plan

- 没有第三方自动发布任务。
- 没有验证码绕过、代理池或账号池任务。
- 没有多租户计费任务。
- 内容只到 Brief/草稿，不进入自动发布。

### 风险 → 验证

- 页面变化：connector fixtures 与 parser failure 测试。
- 随机性：repetition、稳定性和复测。
- 数据丢失：raw-first evidence 和 Worker 恢复测试。
- 安全：SecretRef、脱敏和导出检查。
- 指标误导：applicability、分子/分母和无数据状态测试。

当前无阻断设计问题。首个平台和真实品牌可以在 Batch 3/6 开始前再确定，不影响核心模型。

## 10. 成功演示脚本

V1 完成时必须能现场演示：

1. 输入一个品牌名、官网、产品和目标市场。
2. 系统扫描官网并提出带来源的事实、竞品和 Prompt 候选。
3. 用户确认 3 个竞品和 50 个 Prompt。
4. 选择一个原生网页连接器和一个 API/导入连接器，每项重复两次。
5. 运行前看到 sample 与成本估算；运行中可暂停和恢复。
6. 报告显示平台、意图、竞品、引用、事实和内容差距。
7. 点击任一结论查看原始答案、引用和截图。
8. 系统生成不超过 10 条首批优化任务和内容 Brief。
9. 完成一条任务后，以锁定基线创建复测并展示变化与不确定性。

## 11. 已落地增量切片（2026-07-15）

1. 将连接器页升级为国内/海外能力矩阵，覆盖 10 个消费端 AI 搜索产品和 2 个执行/导入通道。
2. 增加项目级默认权重、产品表面、授权方式、能力与真实性状态；未授权平台不产生样本。
3. 增加项目切换上下文，清流演示与蔚来公开案例可在同一套总览、品牌、Prompt、实验、报告与优化页面间切换。
4. 导入 `yaojingang/yao-geo-skills` 蔚来 DeepSeek 案例，使用排名指标解释 95% 提及率、85% Top 5、40% Top 3 和 0% Top 1 的差异。
5. 公开案例仅保存结构化摘要并回链完整原始数据；页面、API 和证据抽屉持续显示 `reference_import`。
6. 该切片不新增自动登录、验证码处理或未经授权的平台采样，真实连接器仍进入后续 Batch 3。
