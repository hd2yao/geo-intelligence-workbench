# GEO 洞察与优化平台 V1 架构设计

状态：待评审  
日期：2026-07-14  
对应 Spec：`spec.md`

## 1. 推荐方案

在现有 Vue 3 + FastAPI + SQLAlchemy 原型上渐进演进为**模块化单体 + 独立连接器 Worker + 证据对象存储**。

不直接复刻 GEOFlow，也不先拆微服务。当前系统负责品牌、Prompt、实验、证据、指标、报告与优化计划；未来把 GEOFlow 或其他内容系统作为外部执行器接入。

### 1.1 为什么不是重新开发

当前项目已经具备：

- 品牌、别名、官网、竞品和问题组。
- AI Engine 配置。
- 检测任务、原始回答、规则分析、语义分析和基础报告。
- Vue 管理后台的主要导航与页面骨架。

应该保留这些领域入口，替换其中过于简化的任务、sample、证据和报告内核。

### 1.2 为什么不是微服务

V1 的复杂度主要来自数据契约和外部平台不稳定性，而不是内部吞吐。模块化单体可以：

- 保持单次迁移和事务简单。
- 让品牌、Prompt、sample、分析和报告共享一致模型。
- 在需要时只把浏览器连接器和任务 Worker 独立部署。
- 避免早期服务发现、分布式事务和运维成本。

## 2. 系统边界

```mermaid
flowchart LR
    U["研究员 / 品牌负责人"] --> UI["Vue 工作台"]
    UI --> API["FastAPI 模块化单体"]

    subgraph Core["GEO 核心域"]
      B["品牌、事实与竞品"]
      P["Prompt Universe"]
      X["实验与预算"]
      E["证据与 Sample"]
      A["分析与指标"]
      R["报告与优化计划"]
    end

    API --> B
    API --> P
    API --> X
    API --> E
    API --> A
    API --> R

    X --> Q["持久任务队列"]
    Q --> W["连接器 Worker"]
    W --> C1["搜索 API"]
    W --> C2["AI API"]
    W --> C3["授权浏览器"]
    W --> C4["手工导入"]

    W --> O["原始证据对象存储"]
    W --> DB["关系数据库"]
    A --> DB
    R --> DB
    E --> O

    R -. "未来接口" .-> G["GEOFlow / CMS / 内容执行器"]
```

### 范围内

- 公开网站研究和允许的数据源接入。
- AI 回答实验、证据采集、竞品分析和报告。
- 优化任务和内容 Brief。
- 变更后的复测。

### 范围外

- 第三方平台自动发布。
- 绕过平台安全或访问限制。
- 大规模代理、账号池和不可审计抓取。
- 自动修改客户站点。

## 3. 领域模块

### 3.1 Workspace 与品牌模块

职责：

- 品牌、产品、服务、市场、语言、地区和 Persona。
- 品牌别名、歧义词、官网域名和自有域名集合。
- 品牌事实、证据来源、有效期和审批状态。
- 已确认竞品集合和观察竞品集合。

关键规则：

- 品牌事实与来源是多对多关系。
- 每条事实有 `official_claim`、`third_party_evidence`、`user_review`、`inference` 等来源类型。
- 实验引用品牌快照版本，而不是随时读取最新品牌字段。
- 竞品候选只有人工确认后才进入比较分母。

### 3.2 Web Footprint Discovery

职责：

- 读取官网 `robots.txt`、sitemap、页面导航和允许抓取的页面。
- 提取页面标题、正文摘要、Schema 类型、更新时间和 canonical。
- 通过合规搜索 API 研究品牌、品类、竞品和第三方来源。
- 生成候选事实、竞品、来源域名、主题和页面类型。

数据源分层：

| 层 | 用途 | 示例 |
|---|---|---|
| Own | 品牌自有事实与页面 | 官网、帮助中心、产品文档、白皮书 |
| Earned | 外部权威和媒体证据 | 新闻、评测、协会、研究、行业目录 |
| Community | 用户语言与真实问题 | 论坛、问答、视频评论、社区帖子 |
| AI Observed | AI 回答中实际出现的来源 | 引用 URL、来源卡片、正文吸收片段 |

只把页面元数据和必要证据片段进入关系库；完整 HTML、截图和导入文件进入对象存储。

### 3.3 Prompt Universe

职责：

- 从品牌、产品、用户、场景、竞品和网络语料生成候选 Prompt。
- 导入用户自有问题、客服问题、搜索词和销售异议。
- 文本规范化、近似去重、聚类和人工评审。
- 形成不可变 Prompt Set 版本。

生成流程：

```mermaid
flowchart LR
    A["品牌/产品/Persona"] --> G["候选生成"]
    B["官网主题"] --> G
    C["搜索与社区问题"] --> G
    D["竞品覆盖主题"] --> G
    E["用户导入"] --> G
    G --> N["规范化与去重"]
    N --> K["意图与主题聚类"]
    K --> S["业务权重与样本选择"]
    S --> H["人工确认"]
    H --> V["Prompt Set Version"]
```

Prompt 不能只存一段文字，最小字段包括：

```text
stable_key
text
normalized_text
intent
funnel_stage
persona_id
topic_cluster_id
market / region / language
business_weight
source_type / source_ref
status
version
```

候选 Prompt 排序使用业务相关性和覆盖度，不以搜索量作为唯一依据。没有可靠搜索量时显示“未知”，不由 LLM 编造。

### 3.4 竞品发现与比较

竞品来源分三类：

1. `seeded`：用户输入。
2. `discovered`：网络检索中高频出现。
3. `observed`：AI 回答或引用中实际出现。

候选竞品分数仅用于排序人工确认队列：

```text
candidate_score =
  0.35 × AI 回答共现覆盖
+ 0.25 × 搜索结果共现覆盖
+ 0.20 × 类目/产品语义接近度
+ 0.10 × 地区与目标用户重合
+ 0.10 × 来源多样性
```

该分数是内部启发式，不是市场份额。用户确认时可标记：直接竞品、间接替代、生态伙伴、无关实体。

正式报告只把已确认直接竞品计入 Share of Voice 和胜负率；观察竞品单独展示。

### 3.5 Connector Registry

连接器不只定义“平台名”，还要声明能力：

```text
source_type: search_api | ai_api | browser_native | manual_import
supports_search: bool
supports_citations: bool
supports_source_cards: bool
supports_screenshot: bool
supports_locale: bool
supports_account_session: bool
supports_model_selection: bool
supports_repeatability_controls: bool
rate_limit_policy
cost_model
terms_note
parser_version
```

连接器统一接口：

```python
class Connector(Protocol):
    async def preflight(self, context: RunContext) -> CapabilityReport: ...
    async def collect(self, request: SampleRequest) -> RawCapture: ...
    async def normalize(self, capture: RawCapture) -> NormalizedAnswer: ...
    async def healthcheck(self) -> HealthStatus: ...
```

`RawCapture` 必须先落证据存储，再进入解析；解析失败不能导致原始数据丢失。

#### 数据来源口径

| 类型 | 可以回答什么 | 不能冒充什么 |
|---|---|---|
| `ai_api` | 指定模型 API 的回答与 token/成本 | 真实网页产品中的搜索增强体验 |
| `browser_native` | 授权登录态网页中用户可见回答、来源卡片与截图 | 所有用户、所有地区的统一结果 |
| `search_api` | 公开搜索结果、页面和候选来源 | AI 平台最终答案 |
| `manual_import` | 人工导出的真实结果或外部供应商数据 | 自动、实时或完整覆盖 |

报告中不同来源类型默认分栏，不在没有校准实验时混合平均。

#### 平台接入优先级

平台名单是能力候选，不假设存在稳定公开 API；每次接入必须先做 preflight 和合规确认。

| 优先级 | 数据面 | 候选范围 | 建议方式 |
|---|---|---|---|
| P0 | 手工/文件基准 | 任意平台的用户授权导出 | `manual_import`，先验证数据合同和报告 |
| P0 | 公开网络检索 | 获批的 Google/Bing/Brave/Exa 类搜索数据源 | `search_api`，用于足迹、问题和来源发现 |
| P0 | 模型 API | 现有火山引擎兼容模型或其他已授权模型 | `ai_api`，明确标注不是网页原生搜索 |
| P0 | 一个原生 AI 平台 | 在豆包、DeepSeek、通义千问、Kimi、元宝、ChatGPT Search、Perplexity、Gemini 中按账号与目标市场选择一个 | `browser_native`，可见交互、截图和来源卡片 |
| P1 | 其他原生平台 | 由首个平台的稳定性和品牌市场决定 | 逐个实现、逐个契约测试，不批量铺开 |
| P1 | AI 搜索结果形态 | Google AI Overviews 等搜索页面能力 | 独立连接器与指标适用性，不当作普通聊天平台 |

国内品牌优先选择一个国内原生平台；海外品牌优先选择 ChatGPT Search、Perplexity、Gemini 或目标市场实际使用的平台。平台数量不是 V1 成功指标，证据完整性和重复采样成功率才是。

### 3.6 Experiment Orchestrator

实验是一次不可变测量合同，包含：

- 品牌快照版本。
- 已确认竞品集合版本。
- Prompt Set 版本。
- 连接器版本与能力快照。
- 重复次数、市场、地区、语言和 Persona。
- 调度窗口、预算、并发、超时、重试和停止条件。
- 解析器和分析方案版本。

状态机：

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> validated
    validated --> scheduled
    scheduled --> running
    running --> paused
    paused --> running
    running --> completed
    running --> partial
    running --> failed
    partial --> resumed
    resumed --> completed
    completed --> locked
    failed --> [*]
    locked --> [*]
```

sample 计划键：

```text
experiment_id + prompt_version_id + connector_version_id + repetition_index + context_hash
```

同一个计划键保证幂等；不同 `repetition_index` 允许计划内重复采样。

任务执行必须使用持久队列。V1 可在本地开发继续同步/BackgroundTasks 跑最小闭环，但进入重复采样前必须切换到可恢复的 Worker。推荐默认实现为 Redis-backed job queue；具体库在实现前基于现有 async 兼容性做小型技术验证后确定。

### 3.7 Evidence Store

关系数据库存元数据，对象存储存不可变原始证据：

- 原始 JSON/文本响应。
- 页面 HTML 或可见文本快照。
- 截图。
- 导入文件。
- 解析前后的规范化 JSON。

每个对象记录：

```text
sha256
content_type
size
storage_uri
redaction_status
retention_class
captured_at
connector_version
```

本地模式使用项目外独立数据目录；生产模式使用 S3-compatible object storage。数据库不存大体积 base64。

### 3.8 Analyzer Pipeline

```mermaid
flowchart LR
    R["Raw Capture"] --> N["Normalize"]
    N --> D["Deterministic Extractors"]
    D --> M["Mentions / Rankings / Citations"]
    N --> L["Versioned LLM Review"]
    L --> S["Sentiment / Facts / Absorption"]
    M --> Q["Quality Gates"]
    S --> Q
    Q --> H["Human Review Sample"]
    H --> A["Approved Analysis"]
```

确定性分析：

- Unicode/大小写/全半角规范化。
- 品牌和竞品别名边界匹配。
- 列表结构、排序位置和推荐语句解析。
- URL canonicalization、域名归一、引用顺序和重复引用去重。
- 回答是否为空、拒答、超时或未触发搜索。

语义分析：

- 推荐强度与立场。
- 品牌事实抽取与已确认事实对齐。
- 卖点、风险和使用场景覆盖。
- 问题是否被回答。
- 引用片段是否被答案实际吸收。

LLM 输出必须通过 JSON Schema；解析失败保留失败状态并允许重跑。人工覆盖采用 append-only audit，不覆盖原始模型输出。

### 3.9 Metrics Engine

指标计算使用版本化 definition。每个指标结果记录：

```text
metric_key
definition_version
slice_dimensions
numerator
denominator
value
sample_count
excluded_count
quality_flags
computed_at
```

#### 核心漏斗

```text
计划 sample
→ 获得有效回答
→ 触发/展示来源
→ 品牌来源可见
→ 品牌被正文提及
→ 品牌被推荐
→ 品牌内容被引用/吸收
```

#### 竞品权重

基础 Share of Voice 使用可解释权重：

- 列表第 1：1.0
- 列表第 2：0.8
- 列表第 3：0.6
- 其他明确推荐：0.4
- 普通提及：0.2

权重必须版本化并允许报告查看。它只用于内部相对比较，不宣称代表流量或收入。

#### 稳定性

同 Prompt、同平台重复采样计算：

- 品牌提及一致率。
- 推荐一致率。
- 引用域名 Jaccard 相似度。
- 竞品排序 Spearman 相关（存在可比较列表时）。

小样本报告同时展示原始计数和“样本不足”提示，不用伪精确小数掩盖不确定性。

### 3.10 Insight 与 Recommendation Engine

系统先生成结构化 finding，再由规则/LLM 生成可读建议：

```text
Finding
- type
- severity
- affected_prompt_ids
- affected_platforms
- evidence_sample_ids
- competitor_ids
- source_ids
- observed_pattern
- confidence
```

Finding 类型：

- `visibility_gap`
- `competitor_dominance`
- `citation_gap`
- `fact_error`
- `fact_missing`
- `source_authority_gap`
- `content_format_gap`
- `technical_discovery_gap`
- `instability`
- `data_quality_issue`

建议优先级使用透明启发式：

```text
priority_raw = impact × confidence × controllability / effort
```

- `impact`：受影响 Prompt 权重、漏斗阶段和业务重要性，1–5。
- `confidence`：原始证据一致性与样本充分度，0–1。
- `controllability`：自有页面/事实高，外部媒体/黑盒平台低，0–1。
- `effort`：预估工作量 1–5。

系统必须展示四个因子，允许人工调整。优先级不是外部排名预测。

### 3.11 Report Builder

报告是不可变快照，引用：

- 实验版本。
- 指标定义版本。
- 分析方案版本。
- 生成模板版本。
- 参与计算的 sample 集合。

#### 报告页面结构

| 页面 | 必须回答 |
|---|---|
| 执行摘要 | 当前最重要的三项发现、三项行动、数据限制是什么？ |
| 测量合同 | 测了什么、没测什么、何时测、样本多少、口径如何？ |
| 可见性漏斗 | 从有效回答到引用，品牌掉在哪一层？ |
| 平台对比 | 哪个平台表现不同，差异是否可比？ |
| Prompt/意图 | 哪类用户问题最弱或最有机会？ |
| 竞品 Battlecard | 每个竞品在哪些 Prompt、平台、来源和卖点上领先？ |
| 来源机会 | AI 常引用哪些域名、页面类型和证据块？品牌缺什么？ |
| 品牌事实 | 哪些事实正确、缺失、错误、冲突或过时？ |
| 内容缺口 | 需要更新/新建哪些页面、证据或内容 Brief？ |
| 优化计划 | 先做什么、为何、负责人、成本、复测方式是什么？ |
| 证据附录 | 每项结论对应哪些 sample、引用和快照？ |

#### 报告结论约束

- “提升”“下降”必须有可比基线。
- “显著”只有在定义了统计规则并满足样本条件时使用。
- “导致”默认禁用，除非存在控制实验或人工批准。
- 数据缺失要显式显示，不能按零参与排名。
- 跨平台能力不一致时使用“不可比”而不是补值。

#### 报告首页示例（结构示意，非真实测量）

```text
品牌：示例品牌
测量合同：50 Prompt × 2 来源类型 × 2 repetitions
计划 200 samples；有效回答 184；失败 10；不可分析 6

最重要发现
1. 比较/替代类 Prompt 是最大缺口：品牌在 18/92 个有效 sample 中出现，竞品 A 为 57/92。
2. 品牌官网进入来源列表，但正文引用较少；第三方指南和评测页更常被答案实际引用。
3. AI 对核心产品规格存在两个冲突表述，其中一个来自品牌官网的旧页面。

首批行动
1. 修正旧规格页并建立事实唯一来源；绑定 12 个受影响 Prompt。
2. 创建企业采购比较证据页，使用已审批事实、案例和限制条件；绑定 9 个 Prompt。
3. 补齐第三方可核验案例资料包；目标是增加权威来源覆盖，不承诺固定引用提升。

数据限制
- API 与网页原生结果分栏展示。
- 样本量不足以声明统计显著或因果关系。
- 一个原生连接器有 5% 解析失败，失败 sample 未计入品牌未命中。
```

用户点击“18/92”“57/92”“两个冲突表述”或任一行动，都必须能打开对应 sample 和证据。

### 3.12 Optimization Planner

优化计划分四个工作流：

1. **实体与事实**：品牌别名、产品事实、价格/规格、地域、资质、案例、错误纠正。
2. **自有站与页面**：抓取、文本可见性、内部链接、结构化数据一致性、页面更新。
3. **内容与证据资产**：定义、比较、步骤、FAQ、案例、原创数据、第三方证据。
4. **外部权威与口径**：媒体资料、行业目录、合作伙伴页、公开资料一致性；只做合规建议，不自动投放。

系统生成的每项计划：

```json
{
  "title": "补齐企业采购场景的对比证据页",
  "finding_ids": ["finding_123"],
  "target_prompt_ids": ["p_12", "p_19"],
  "target_asset": {
    "type": "comparison_page",
    "url": null,
    "proposed_path": "/compare/example"
  },
  "required_facts": ["fact_8", "fact_9"],
  "competitor_context": ["competitor_2"],
  "expected_metric_direction": ["mention_rate_up", "citation_rate_up"],
  "priority_factors": {
    "impact": 4,
    "confidence": 0.8,
    "controllability": 0.9,
    "effort": 2
  },
  "retest_contract": {
    "prompt_set_version": "psv_3",
    "connector_versions": ["cv_1", "cv_2"],
    "repetitions": 3
  }
}
```

#### 从品牌输入生成方案

给定一个新品牌，平台生成方案的顺序固定为：

1. 建立品牌事实和市场边界。
2. 扫描自有站与公开足迹。
3. 提出并确认竞品。
4. 建立覆盖关键用户旅程的 Prompt Set。
5. 跑基线实验并识别漏斗断点。
6. 将断点映射到实体、页面、内容、来源或技术问题。
7. 生成最多 10 条首批优先行动，避免一次输出几十条泛泛建议。
8. 为每条行动生成 Brief 和复测合同。

### 3.13 Content Brief（P1）

内容 Brief 由证据驱动，至少包含：

- 目标 Prompt Cluster 与用户意图。
- 当前品牌/竞品差距。
- 需要使用的已批准事实和来源。
- 建议内容类型：定义、比较、How-to、FAQ、案例、数据页等。
- 必须回答的问题和可抽取证据块。
- 不允许声称的内容。
- 内链与已有页面关系。
- 发布后复测范围。

文章草稿生成只能消费已批准 Brief；发布仍由人工或外部系统完成。

## 4. 逻辑数据模型

### 4.1 核心关系

```mermaid
erDiagram
    WORKSPACE ||--o{ BRAND : owns
    BRAND ||--o{ BRAND_SNAPSHOT : versions
    BRAND ||--o{ BRAND_FACT : has
    BRAND_FACT }o--o{ SOURCE : supported_by
    BRAND ||--o{ COMPETITOR_SET : has
    COMPETITOR_SET ||--o{ COMPETITOR_SET_ITEM : contains
    COMPETITOR ||--o{ COMPETITOR_SET_ITEM : referenced_by
    BRAND ||--o{ PROMPT_SET : owns
    PROMPT_SET ||--o{ PROMPT_SET_VERSION : versions
    PROMPT_SET_VERSION ||--o{ PROMPT_VERSION : contains
    EXPERIMENT }o--|| BRAND_SNAPSHOT : locks
    EXPERIMENT }o--|| COMPETITOR_SET : locks
    EXPERIMENT }o--|| PROMPT_SET_VERSION : locks
    EXPERIMENT ||--o{ RUN : executes
    RUN ||--o{ SAMPLE : contains
    SAMPLE ||--o{ EVIDENCE_OBJECT : stores
    SAMPLE ||--o{ CITATION : cites
    SAMPLE ||--o{ MENTION : mentions
    SAMPLE ||--o{ SEMANTIC_ANALYSIS : analyzed_by
    EXPERIMENT ||--o{ METRIC_RESULT : aggregates
    EXPERIMENT ||--o{ FINDING : produces
    FINDING }o--o{ RECOMMENDATION : supports
    OPTIMIZATION_PLAN ||--o{ RECOMMENDATION : contains
    RECOMMENDATION ||--o{ RETEST : schedules
```

### 4.2 新增/重构表

| 表 | 关键字段 |
|---|---|
| `brand_snapshots` | `brand_id`, `version`, `payload_json`, `created_at` |
| `brand_facts` | `brand_id`, `fact_key`, `value`, `valid_from/to`, `status`, `confidence` |
| `sources` | `url`, `canonical_url`, `domain`, `source_type`, `title`, `published_at`, `captured_at` |
| `fact_sources` | `fact_id`, `source_id`, `evidence_excerpt`, `relation` |
| `competitors` | 保留现有字段，新增 `relationship_type`, `status` |
| `competitor_sets` | `brand_id`, `version`, `status`, `locked_at` |
| `prompt_sets` | `brand_id`, `name`, `status` |
| `prompt_set_versions` | `prompt_set_id`, `version`, `content_hash`, `locked_at` |
| `prompts` | 稳定实体，保存 `stable_key` |
| `prompt_versions` | 文本、意图、Persona、Cluster、地区、语言、权重、来源 |
| `connectors` | 名称、来源类型、能力、密钥引用、状态 |
| `connector_versions` | 配置快照、parser version、capability snapshot |
| `experiments` | 所有锁定版本、预算、重复数、调度和状态 |
| `runs` | 一次调度尝试、状态、成本和质量摘要 |
| `samples` | 计划键、repetition、context、answer、状态、成本、时间 |
| `sample_attempts` | 重试序号、错误码、延迟、原始证据引用 |
| `evidence_objects` | hash、类型、URI、脱敏、保留策略 |
| `citations` | URL、域名、顺序、片段、来源卡片位置 |
| `mentions` | entity type/id、别名、位置、列表排名、上下文 |
| `semantic_analyses` | task type、模型、Prompt/Schema 版本、输出、置信度 |
| `metric_definitions` | key、version、公式和适用能力 |
| `metric_results` | slice、分子、分母、value、quality flags |
| `findings` | 类型、证据、范围、置信度和严重程度 |
| `reports` | experiment、版本、快照 URI、状态 |
| `optimization_plans` | brand、baseline report、版本、状态 |
| `recommendations` | finding、目标、优先因子、owner、状态、retest contract |
| `audit_events` | actor、action、resource、before/after hash、time |

### 4.3 对现有表的迁移原则

- `brands` 和 `competitors` 保留主键，补版本与状态。
- `question_groups/questions` 迁移为 `prompt_sets/prompts/prompt_versions`，保留旧 ID 映射。
- `check_tasks` 迁移为 `experiments/runs`。
- `check_results` 迁移为 `samples/sample_attempts`；移除旧的“任务+问题+引擎唯一”限制，改用计划键。
- `analysis_results` 拆分为 `mentions` 和 `semantic_analyses`。
- `geo_reports` 先保留为 legacy report，V1 新报告读取新指标模型。
- `score_history` 迁移为报告/实验快照趋势，不再只存综合分和命中率。

迁移采用双读或导入脚本，不直接删除旧表。

## 5. API 契约草案

统一前缀：`/api/v1`。错误响应包含稳定 `code`、用户消息、可重试标记和 request ID。

### 5.1 主要资源

| 方法 | 路径 | 用途 |
|---|---|---|
| POST | `/brands` | 创建品牌最小档案 |
| POST | `/brands/{id}/discovery-runs` | 启动官网与网络足迹发现 |
| GET | `/brands/{id}/facts` | 查看和审批品牌事实 |
| GET | `/brands/{id}/competitor-candidates` | 查看候选竞品 |
| POST | `/brands/{id}/competitor-sets` | 发布竞品集合版本 |
| POST | `/brands/{id}/prompt-candidates:generate` | 生成 Prompt 候选 |
| POST | `/prompt-sets/{id}/versions` | 发布 Prompt Set 版本 |
| GET | `/connectors` | 查看能力、健康和成本模型 |
| POST | `/experiments:estimate` | 估算 sample 数与成本 |
| POST | `/experiments` | 创建实验 |
| POST | `/experiments/{id}:start` | 启动实验 |
| POST | `/experiments/{id}:pause` | 暂停实验 |
| POST | `/experiments/{id}:resume` | 恢复实验 |
| GET | `/experiments/{id}/samples` | 查询 sample 与证据 |
| POST | `/experiments/{id}/reports` | 生成不可变报告 |
| GET | `/reports/{id}` | 获取报告结构化数据 |
| POST | `/reports/{id}/optimization-plans` | 生成优化计划 |
| PATCH | `/recommendations/{id}` | 审批、指派或更新任务 |
| POST | `/recommendations/{id}/retests` | 创建锁定复测 |

### 5.2 创建实验示例

```json
{
  "name": "品牌 A 2026-Q3 基线",
  "brand_snapshot_id": "bs_20260714_01",
  "competitor_set_version_id": "csv_3",
  "prompt_set_version_id": "psv_5",
  "connector_version_ids": ["cv_doubao_web_2", "cv_api_1"],
  "repetitions": 2,
  "contexts": [
    {"language": "zh-CN", "region": "CN", "persona_id": null}
  ],
  "budget": {"max_samples": 400, "max_cost_cny": 200},
  "execution": {"max_concurrency": 2, "timeout_seconds": 120, "max_attempts": 2}
}
```

### 5.3 Sample 响应示例

```json
{
  "id": "sample_01",
  "status": "succeeded",
  "prompt": {"id": "pv_9", "text": "……"},
  "connector": {"id": "cv_2", "source_type": "browser_native"},
  "repetition_index": 1,
  "context": {"language": "zh-CN", "region": "CN", "search_enabled": true},
  "answer": {"text": "……", "model_label": null},
  "citations": [
    {"position": 1, "url": "https://example.com/page", "domain": "example.com", "excerpt": "……"}
  ],
  "mentions": [
    {"entity_type": "brand", "entity_id": "brand_1", "rank": 2, "mention_type": "recommendation"}
  ],
  "evidence": [
    {"type": "screenshot", "uri": "evidence://sha256/...", "redaction_status": "clean"}
  ],
  "quality_flags": []
}
```

## 6. 前端交互架构

### 6.1 品牌 Onboarding Wizard

六步流程：

1. 品牌与官网。
2. 产品、用户、市场与语言。
3. 官网扫描结果与事实确认。
4. 候选竞品确认。
5. Prompt Cluster 与样本 Prompt 评审。
6. 平台、重复数、成本预估与基线启动。

每一步允许保存草稿；自动发现内容都有来源和“接受/修改/拒绝”。

### 6.2 证据优先报告页

布局：

```text
顶部：实验范围、质量、样本数、数据缺口
左侧：报告章节导航
中部：指标、矩阵、发现与建议
右侧：选中结论的证据抽屉
底部：原始 sample、引用、截图与分析版本
```

点击任何数字或建议，右侧显示参与计算的 Prompt、平台、sample、原始回答和引用。

### 6.3 优化计划页

支持看板和表格两种视图：

- 待评审。
- 已批准。
- 进行中。
- 待复测。
- 已验证。
- 无法验证/已否决。

任务卡直接展示影响 Prompt、竞品差距、证据置信度、工作量和复测合同。

## 7. 技术实现边界

### 7.1 继续使用

- Vue 3 + Vite + Element Plus。
- FastAPI + Pydantic + SQLAlchemy async。
- 开发期 SQLite。

### 7.2 必须新增

- 正式数据库迁移工具，替代运行时手写 `ALTER TABLE`。
- 持久任务队列和独立 Worker。
- 对象存储抽象，本地文件与 S3-compatible 两个实现。
- 密钥引用/加密存储，API 响应只返回掩码。
- 后端单元/集成测试和前端核心流程测试。
- 结构化日志、request ID、experiment/run/sample 关联 ID。

### 7.3 数据库升级触发条件

满足任一条件，从 SQLite 迁移 PostgreSQL：

- 多 Worker 并发写入。
- 多用户同时运行实验。
- 活跃 sample 超过 100,000 且聚合明显变慢。
- 需要 JSONB、全文搜索或 pgvector。

迁移前保持 SQLAlchemy 模型不依赖 SQLite 专有 SQL。

## 8. 可靠性、性能与成本

### 8.1 SLO（V1 内部目标）

- 计划 sample 在 24 小时内 95% 进入终态：成功、失败、跳过或取消。
- 已成功落盘的原始证据不因解析失败丢失。
- 报告生成可重复；相同锁定输入和定义版本得到相同确定性指标。
- V1 数据规模下常用聚合查询 P95 < 2 秒。
- Worker 重启后未完成任务可恢复，不把未知状态标为成功。

### 8.2 成本控制

- 实验创建前估算 `Prompt × Connector × Context × Repetition`。
- 预算按 sample 数、API 金额、浏览器运行时长分别限制。
- 达到软阈值告警，达到硬阈值暂停。
- 失败重试也计入预算并单独展示。
- LLM 语义分析可按抽样或 Finding 触发，不默认对所有回答重复分析。

## 9. 安全与合规

- 连接器凭据使用密钥引用，不在 `ai_engines.api_key` 业务字段明文保存。
- Cookie 和会话文件只允许本地/受控 Worker 访问，不进入普通数据库导出。
- 截图和 HTML 在入库前经过可配置脱敏；含个人信息的证据限制访问。
- 外部 URL 抓取需要 SSRF 防护、域名/协议校验、超时和大小限制。
- 遵守 robots、平台条款和用户授权；遇到验证码或访问限制时停止并转手工导入。
- 报告分享默认私有，导出前可选择是否包含原始回答和截图。
- 所有人工覆盖、删除、导出和凭据操作记录审计事件。

## 10. 失败模式与降级

| 失败模式 | 处理 |
|---|---|
| 平台页面改版导致解析失败 | 保留原始截图/HTML；标记 parser error；暂停该连接器而非生成零分 |
| API 限流 | 指数退避、尊重 Retry-After、达到预算后暂停 |
| 浏览器登录失效/验证码 | 标记 `auth_required`；停止自动重试；提示用户处理或导入 |
| LLM 语义输出不合法 | 保留原值；Schema 校验失败；可重跑或人工复核 |
| 竞品别名误命中 | 人工覆盖实体匹配；规则版本化；重新计算派生指标 |
| 引用 URL 重定向/失效 | 保存采集时原 URL 与 canonical；证据快照保留 |
| 小样本波动 | 显示原始计数、稳定性和样本不足；不自动给出因果结论 |
| 任务进程重启 | 持久队列恢复；running lease 超时后安全重领 |
| 报告模板升级 | 旧报告保持不可变，新模板生成新版本 |

## 11. 与参考项目的取舍

| 参考 | 借鉴 | 不照搬 |
|---|---|---|
| GEOFlow | 知识资产、RAG、人审、队列和渠道适配边界 | 不用其站内 Analytics 代替真实 AI 引擎测量 |
| yao-geo-skills | Prompt/品牌图谱/国内平台监测的能力拆分 | 不把 Skill 文档当作已运行服务 |
| geo-citation-lab | 引用选择、内容吸收、实验与特征数据模型 | 未明确 License 时不复制代码/数据，不泛化实验结论 |
| geo-optimizer-skill | 确定性审计、版本化规则和机器可读报告 | 不把启发式权重当作 AI 排名规律 |
| open-geo | 原生浏览器证据、来源→引用漏斗和显式指标 | 不绑定单一浏览器工具或账号方案 |
| geo-aeo-tracker | Prompt Hub、Battlecard、Citation Opportunities 的 UI 信息架构 | License 不明，不复制代码；避免 Bright Data 锁定 |

## 12. 架构决策记录

| 决策 | 选择 | 主要原因 |
|---|---|---|
| 产品中心 | 证据化测量与行动闭环 | 内容生成容易，可靠测量和解释更稀缺 |
| 架构 | 模块化单体 + Worker | 当前规模下最简单、可测试、可演进 |
| 最小数据单元 | sample | 支持重复采样、证据下钻和复测 |
| 原始证据 | 对象存储不可变保存 | 解析器变化时可重放，避免证据丢失 |
| 指标 | 多维漏斗优先 | 单一总分会隐藏平台能力和数据缺口 |
| 竞品 | 确认集合与观察集合分离 | 防止自动发现污染比较分母 |
| 平台接入 | 能力声明连接器 | 不同平台不能假设都有搜索、引用和截图 |
| 内容 | 先 Brief，后草稿 | 让内容动作绑定证据并保留人审 |
| 发布 | V1 延后 | 渠道政策和凭据风险高，不影响核心价值验证 |
