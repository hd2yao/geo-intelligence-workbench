# GEO 核心分析与网页原生采样设计

状态：已批准，实施中  
日期：2026-07-15  
范围：通用 GEO 核心引擎（A）+ 网页端原生多平台采样（B）

## 0. 2026-07-15 范围收敛

用户确认本阶段暂缓国外平台，优先完成国内消费端 AI 网页面的真实闭环。当前执行合同调整为：

- 第一阶段正式范围：DeepSeek、豆包、通义千问。
- DeepSeek、千问已经形成网页原生有效校准样本；豆包已登录，但提交后触发图形人机验证，保留为 `challenge_required`，不绕过、不重试刷验证。
- ChatGPT 登录持续进入人机验证循环，记为访问受限并移出本阶段分母；Gemini 不在本阶段启动。
- 先生成“国内网页原生校准报告”：它只用于验证采集、证据、分析、Finding 和行动链路，不冒充完整基线。
- 蔚来公开参考案例与本次真实网页样本保持两个独立实验；`reference_import` 与 `browser_native` 不混合计算指标。
- 完整基线仍要求同一 Prompt Set、每平台多次独立新会话重复采样；校准报告因样本量小，只输出描述性结论和下一步采样计划。

## 1. 目标

系统接收一个此前未预置的品牌名称、官网、目标市场和语言后，能够形成可审计的品牌事实、竞品候选、Prompt Universe、网页端原生实验、证据报告、优化行动和锁定复测合同。

本阶段不以页面数量为完成标准。完成标准是：不写品牌专用分支，也能从输入和真实证据生成报告中的每一项结论。

## 2. 方法来源与产品取舍

核心方法来自多源交叉提炼，而不是复制单一项目：

- `yao-geo-brand-graph`：事实、实体、来源账本与消歧。
- `yao-geo-intent-miner`：问题生成、意图、追问、重写、聚类与质量门。
- `yao-geo-effect-monitor`：平台独立采样、六层指标、谨慎归因与纠偏。
- `open-geo`：登录态浏览器证据、回答→来源→引用漏斗和可追溯指标。
- `geo-citation-lab`：Citation Selection 与 Citation Absorption 分层。
- `geo-optimizer-skill`：确定性审计、版本化规则和机器可读输出。
- `geo-aeo-tracker`：Prompt Hub、Battlecard 与 Citation Opportunities。
- `GEOFlow`：知识资产、Content Brief、人审、队列和执行层。
- KDD GEO 论文、Google/OpenAI 官方资料：黑盒、随机性、可抓取性和反作弊边界。

以下是本产品自己的版本化设计，不宣称为行业统一标准：Prompt 分类数量、重复次数、优先级公式、平台批次和 30/60/90 天节奏。

## 3. 第一性原理

1. 最小可信单位是 `sample`，不是综合分，也不是报告页面。
2. 事实、问题、实验和分析都必须版本化，旧报告不能随最新资料漂移。
3. API、网页原生、搜索 API、公开参考导入和人工导入分口径保存。
4. 未触发搜索、拒答、登录失效、验证码和解析失败不能算品牌未命中。
5. 确定性分析优先；LLM 仅处理推荐立场、事实一致性和内容吸收等语义任务。
6. 每个 Finding 和行动必须能追溯到 Prompt、Sample、来源与规则版本。
7. 优化后使用同一 Prompt Set 和可比连接器合同复测；默认只声明观察相关，不声明因果。
8. 网页连接器失败时不得静默切换 API。

## 4. 核心闭环

```text
Brand Intake
→ Web Footprint / Source Ledger
→ Facts / Entities / Competitor Candidates
→ Prompt Universe
→ Experiment Contract
→ Browser Native Capture
→ Normalize / Deterministic Extract
→ Semantic Review
→ Metrics / Findings
→ Recommendations / Content Brief
→ Locked Retest
```

## 5. 模块设计

### 5.1 Brand Research Engine

输入：

- 品牌名、别名、官网。
- 核心产品/服务、目标用户、地区和语言。
- 用户提供的竞品、资料和业务目标，可为空。
- 官网与公开搜索返回的来源记录。

输出：

- `SourceRecord`：来源类型、URL、标题、采集时间、证据片段、可达状态。
- `FactCandidate`：主体、谓词、值、来源、时效、置信度、审批状态。
- `EntityCandidate`：品牌、产品、用户、场景、地点、资质和术语。
- `CompetitorCandidate`：seeded/discovered/observed、类别和排序因素。
- `ResearchGap`：缺官网事实、缺第三方证据、来源冲突或无法验证。

自动发现结果只进入候选层；未确认事实不能作为内容 Brief 的已批准事实。

### 5.2 Prompt Universe Engine

候选来自品牌事实、用户场景、官网主题、搜索问题、社区语言、竞品覆盖和用户导入。

基础意图簇：

1. 痛点与问题发现。
2. 品类发现。
3. 选择标准。
4. 场景推荐。
5. 比较与替代。
6. 信任、风险与事实验证。
7. 品牌验证。
8. 决策与行动。

每条 Prompt 保存：stable key、原文、独立重写、意图、用户阶段、Persona、主题簇、地区、语言、业务权重、来源、品牌泄漏标记和研究理由。

处理顺序：生成 → 规范化 → 近似去重 → 聚类 → 覆盖检查 → 业务排序 → 人工确认 → 发布不可变版本。

### 5.3 Experiment Engine

实验合同锁定：

- 品牌快照、竞品集合和 Prompt Set 版本。
- 连接器与解析器版本。
- 地区、语言、登录/联网状态。
- 每题重复次数、计划样本、并发、节流、预算和停止条件。

同一 Prompt 的重复样本必须使用新会话，不能共享聊天上下文。

### 5.4 Browser Native Capture

采用能力声明连接器，不把核心绑定到单一工具：

```text
BrowserNativeConnector
- preflight()
- open_fresh_conversation()
- set_search_mode()
- submit_prompt()
- wait_for_completion()
- extract_answer()
- extract_citations()
- capture_screenshot()
- classify_blocker()
- close_conversation()
```

推荐运行方式：

- 正式采样使用 GEO 专用持久化 Chrome Profile。
- 用户首次手动登录并完成验证码、二次验证；系统不读取密码，不导出 Cookie。
- Playwright/CDP 负责可复现交互和结构化证据采集。
- OpenCLI、Chrome Extension 或 Computer Use 仅作为人工接管/适配辅助。
- 浏览器 Profile、截图、HTML 与会话数据保存在项目外的本地运行目录，不进入 Git。

当前第一批平台：DeepSeek、豆包、通义千问。国内第二批：腾讯元宝、文心一言、Kimi。国外平台（ChatGPT Search、Gemini、Perplexity、Claude）暂缓，待访问条件稳定后单独校准。

### 5.5 Evidence Contract

每个 `CaptureEnvelope` 至少包含：

- prompt、platform、surface、model label、region、language、captured_at。
- conversation id、repetition、search_requested、search_observed。
- raw answer、normalized answer、answer state。
- citation title、URL、visible snippet、order。
- screenshot URI、HTML/DOM URI、capture hash。
- login state、blocker、parser version、collector version。

数据来源枚举：`browser_native`、`ai_api`、`search_api`、`manual_import`、`reference_import`、`demo`。

### 5.6 Analysis Engine

确定性层：

- Unicode、大小写、全半角和空白规范化。
- 品牌/产品/竞品别名边界匹配和消歧。
- 列表项目、推荐位置、Top 1/3/5 和普通提及。
- URL canonicalization、域名归一、引用顺序和重复去除。
- 回答、搜索、引用与失败状态分类。

语义层：

- 推荐强度、立场和适用边界。
- 品牌事实与已批准事实对齐。
- 卖点、风险、用户场景和问题满足度。
- 引用片段是否支持回答主张，页面内容是否被吸收。

LLM 输出必须通过 JSON Schema；失败保留原输出并进入重跑/人工复核，不覆盖确定性结果。

### 5.7 Finding Engine

标准类型：

- `data_quality_issue`
- `visibility_gap`
- `competitor_dominance`
- `decision_evidence_gap`
- `citation_gap`
- `source_authority_gap`
- `fact_error`
- `fact_missing`
- `content_format_gap`
- `technical_discovery_gap`
- `category_whitespace`
- `demand_not_validated`
- `instability`

“没有搜到”必须先分类：平台/采集失败、需求未验证、品类尚未形成、竞品占位、来源权威不足、品牌已知但决策证据不足、或技术不可发现。只有存在真实需求证据时才生成品类教育或内容机会。

### 5.8 Recommendation Planner

优先级使用可解释启发式：

```text
priority_raw = impact × confidence × controllability / effort
```

四个因子必须单独显示并允许人工调整。每项行动包含 Finding、目标 Prompt、目标资产、所需事实、竞品背景、预期指标方向、成功标准和复测合同。

行动分为四类：

1. 实体与事实。
2. 自有站与页面。
3. 内容与证据资产。
4. 外部权威与口径。

### 5.9 Report Builder

报告固定回答：测了什么、数据是否有效、品牌在哪些意图/平台掉队、竞品为何领先、AI 使用哪些来源、事实哪里错误或缺失、先做哪些动作、如何复测。

报告首页不使用单一综合分遮蔽差距；所有指标保留 numerator、denominator、excluded、sample count、definition version 和 quality flags。

## 6. 浏览器会话与安全

- 每个工作区/平台使用独立 Profile，避免复用日常个人浏览器。
- 账号密码、验证码、Cookie 和 Local Storage 值不进入业务数据库、日志或导出。
- 登录失效、验证码、安全挑战、平台条款阻断时暂停并请求人工处理。
- 不使用代理池、账号池、隐藏式抓取或规避检测技术。
- 采用保守顺序采样和显式节流；失败样本保留 attempt，不无限重试。
- 浏览器证据默认本地私有；报告导出可选择排除原始回答和截图。

## 7. 错误处理

标准失败类型：`auth_required`、`challenge_required`、`rate_limited`、`search_not_available`、`answer_timeout`、`empty_answer`、`parser_failure`、`navigation_failure`、`user_cancelled`。

只有 `valid` 和满足指标能力的 sample 进入对应分母。任何失败都不自动映射为品牌未命中。

## 8. 第一阶段验收

1. 输入未预置品牌，生成带来源的事实、竞品和至少 24 个 Prompt 候选。
2. 发布 12 个覆盖至少 6 类意图的基线 Prompt。
3. 国内三个平台各重复 3 次，完整基线计划 108 个网页原生样本；本轮先完成单题校准并明确有效/失败状态。
4. 每个样本有完整证据或明确失败原因；不使用 API 填补缺口。
5. 每个指标和 Finding 能下钻到 Sample。
6. 每条行动有证据引用、成功指标和锁定复测合同。
7. 使用蔚来公开案例做回归，并用新采样形成独立实验，不覆盖参考数据。
8. 核心代码不存在品牌专用条件和预写结论。

## 9. 非目标

- 自动发布到外部平台。
- 大规模无人值守账号运营。
- 绕过验证码、访问控制或平台限制。
- 宣称固定 GEO 技巧、综合分或内容模板能保证排名。
- 在核心稳定前扩展复杂多租户、计费和白标。

## 10. 实施顺序

1. 纯函数核心合同与 Golden Fixtures。
2. Prompt、分析、Finding、建议和报告引擎。
3. 标准导入接口和蔚来回归。
4. 浏览器会话、证据存储和连接器合同。
5. 国内三个平台逐一完成登录预检、单样本、重复采样和证据校验；国外平台作为后续独立阶段。
6. 使用未预置品牌做盲测并收敛规则。
