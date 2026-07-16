# GEO 洞察与优化平台

本项目已经具备一条可运行的 GEO Intelligence V1 纵向闭环，并于 2026-07-16 新增“深度诊断与信源智能核心”：不再停在品牌提及率和引用链接，而是继续拆解回答声明、解析显式引用序号、区分原始 URL 与规范化页面、检查声明支持度、解释竞品信源优势并生成可回溯的内容与外部信源任务。

同日新增版本化 GEO 项目工作台：`/projects` 可以用品牌名称这一项最低信息创建长期项目和快速摸底运行；项目主页保留不可覆盖的版本历史，并可创建深度或增量运行。等待阶段明确显示为等待，不会由前端填入演示结果。`/cases/nio-reference` 可直接审阅蔚来端到端公开案例，页面固定标为 `reference_import` 和“非实时”，并披露只有 76 个可见摘要、0 个完整正文这一限制。

快速摸底创建后生成 4 个探索问题，并只从已授权且预检通过的平台选择一个探索平台。任意品牌的本任务真实联网研究可从运行页进入“导入真实研究包”：系统验证来源引用、采集时间、事实、需求和竞品关系，重新计算研究门槛；证据不足时只标为 `partial`。浏览器采样资产按 `exploration` 或 `formal_baseline` 隔离，挑战可人工处理后恢复。报告必须在诊断资产存在后人工批准，批准运行转为不可写的历史版本。

2026-07-15 已加入通用 GEO 核心引擎和国内消费端 AI 网页原生校准：核心代码不含品牌专用判断，可从任意品牌输入生成研究计划、样本分析、Finding、行动与锁定复测合同。

核心闭环：

```text
品牌建档 → 网络足迹与竞品发现 → Prompt Universe
→ 跨平台重复采样 → 声明—引用—正文诊断
→ 竞品/信源差距 → 内容与外部信源任务 → 锁定复测
```

## 深度诊断核心

新增 `POST /api/v1/core/diagnose`，输入品牌、竞品、网页端回答、可见引用和已读取来源正文，输出：

- 引用观察、原始 URL、规范化页面、域名和发布主体的独立统计。
- 回答声明、品牌/竞品实体、数值、声明类型和显式引用序号。
- `supported / partial / unsupported / contradicted / unverified` 声明级支持预检；自动结果统一进入 `pending_review`。
- 可见性、事实性、证据性、稳定性、竞争性、治理与归因六层问题。
- 逐问题诊断、显式榜单排名、首次出现顺序、竞品对比、信源类型结构和高影响来源。
- 回链 Issue、Prompt、Sample、Claim 和 Source 的 P0/P1 内容与信源任务，以及锁定复测指标。

公开蔚来 Golden Case 已完整导入参考仓库的 20 个回答和 199 次引用观察。上游报告的 78 个“唯一 URL”包含两个 `#commentsiframe` 锚点重复，规范化后为 76 个实际页面、32 个域名。另一个重要口径修正是：参考项目的 Top3 算法按已知品牌在回答中的首次出现位置排序，本系统将其明确命名为“首次出现顺序 Top3”，与真实编号/列表的“显式榜单 Top3”分开。

当前 Golden Case 的 76 个页面只有 DeepSeek 可见摘要，没有完整网页正文，因此报告明确标记为“声明级预诊断”，不冒充完整内容审计。完整正文读取能力已实现安全限量读取、内容哈希、访问状态和 SSRF 防护，仍需对真实项目逐页执行并人工复核高影响来源。

可审阅产物：

- `output/diagnostic/nio-end-to-end-geo-audit.md`（主报告：前置研究到 AI 诊断的完整证据链）
- `output/diagnostic/nio-end-to-end-geo-audit.json`（主报告结构化数据）
- `output/diagnostic/nio-source-intelligence.md`
- `output/diagnostic/nio-source-intelligence.json`
- `docs/validation/2026-07-16-geo-diagnostic-core-validation.md`
- `docs/specs/geo-diagnostic-intelligence-core/`

当前代码已经具备品牌、竞品、问题库、AI API 检测和基础报告；V1 设计与实施任务位于：

- `docs/specs/geo-intelligence-platform-v1/spec.md`
- `docs/specs/geo-intelligence-platform-v1/architecture.md`
- `docs/specs/geo-intelligence-platform-v1/plan.md`
- `docs/specs/geo-intelligence-platform-v1/tasks.md`
- `docs/specs/geo-intelligence-platform-v1/execution-contract.md`
- `DESIGN.md`

## 已实现的 V1 页面

- `/projects`：品牌项目列表、最低信息引导创建和版本化运行入口。
- `/projects/:projectId`：项目主页、历史版本以及深度/增量新版本入口。
- `/projects/:projectId/runs/:runId`：八阶段运行进度、来源、阻塞与下一步。
- `/projects/:projectId/runs/:runId/research-import`：真实研究包验证、质量门和运行回链。
- `/projects/:projectId/compare/:leftRunId/:rightRunId`：输入变化、阶段复用与失效原因。
- `/cases/nio-reference`：可追溯的蔚来实际公开案例、真实指标、完整审计正文和完整性限制。
- `/dashboard`：洞察总览、研究合同、平台矩阵、竞品差距和优先行动。
- `/workspace`：品牌事实、歧义保护、竞品范围和权威来源。
- `/prompts`：版本化问题集、研究意图、用户阶段和质量检查。
- `/experiments`：平台能力、采样合同、有效/失败样本和实验批次。
- `/reports`：可解释漏斗、平台/意图/竞品/来源域分析和 Evidence Drawer。
- `/optimization`：透明优先公式、30/60/90 天动作、证据回链和状态更新。
- `/connectors`：6 个国内与 4 个海外 AI 搜索产品的能力矩阵，另含 API 与样本导入通道；真实凭证只保存 Secret Ref。

系统不再在首次打开页面时自动写入演示或参考数据。需要界面演示时可显式调用演示初始化接口；演示数据持续显示“演示数据”标签，不会被表示成真实平台当前结果。

蔚来公开参考案例数据来自 [yaojingang/yao-geo-skills](https://github.com/yaojingang/yao-geo-skills/tree/main/skills/yao-deepseek-crawler/examples/nio-nev-deepseek-20260620) 的 MIT 许可案例：DeepSeek 原生网页搜索、4 个 Prompt、每题 5 次，共 20 条有效样本。`/cases/nio-reference` 明确标为“公开参考数据”，只保存结构化摘要并回链来源，不表示平台当前回答或 GEO Lens 新发起的实时测试。

本地还保存一个独立的“国内 AI 网页原生四意图小批次”实验：覆盖品类推荐、细分品类、信任比较和决策推荐，共记录 9 次真实网页尝试，其中 7 条有效、2 次触发 `challenge_required`。DeepSeek 有 3 条有效回答和 1 次挑战，千问有 4 条有效回答，豆包首题触发挑战后按停止条件终止。有效样本总体品牌提及率为 5/7，但通用 `新能源汽车推荐` 在 DeepSeek 与千问两条有效回答中均未自然提及蔚来；系统会把该 Prompt 级缺口单独呈现，避免被总体平均值掩盖。该结果只用于验证采集与分析链路，不与 20 条公开参考数据混合计算。

平台矩阵当前覆盖：

- 国内：DeepSeek、豆包、通义千问、腾讯元宝、百度文心一言、Kimi。
- 海外：ChatGPT Search、Gemini、Perplexity、Claude。
- 消费端原生搜索与开发者 API 分开记录；默认权重是可调整的项目配置，不代表市场份额。
- 本阶段国内优先：DeepSeek、千问已完成真实小批次，DeepSeek 第 4 次与豆包首题因人机验证暂停；ChatGPT Search 因登录验证循环暂缓，Gemini 和其他海外平台未进入本阶段实验分母。

## GEO 核心与网页原生工具

- 核心 API：`POST /api/v1/core/plan`、`/analyze`、`/diagnose`、`/demand-assess`、`/retest-contract`。
- 原生登录：`backend/scripts/native_browser_login.py`，只有明确输入 `READY` 才会标记已登录；验证码或挑战输入 `CHALLENGE`。
- 单样本校准：`backend/scripts/native_browser_smoke.py`。
- 蔚来国内校准导入：`backend/scripts/bootstrap_nio_domestic_case.py`。
- 方案与验证：`docs/plans/2026-07-15-geo-core-native-browser-design.md`、`docs/validation/2026-07-15-geo-core-validation.md`。

## 技术栈

- 前端：Vue 3、Vite、Element Plus
- 后端：FastAPI、Pydantic、SQLAlchemy async
- 开发数据库：SQLite
- 数据库迁移：Alembic

推荐使用 Python 3.12、Node.js 20+ 和 npm 10+。

## 本地启动

### 1. 后端

```bash
cd backend
python3 -m venv .venv
.venv/bin/python -m pip install -r requirements-dev.txt
cp .env.example .env
```

编辑 `.env`，通过本地环境提供模型凭据。不要把 `.env`、Cookie、账号密码或真实客户数据提交到版本控制。

新数据库先运行迁移：

```bash
.venv/bin/alembic upgrade head
```

启动 API：

```bash
.venv/bin/uvicorn app.main:app --reload --host 127.0.0.1 --port 8000
```

健康检查：`http://127.0.0.1:8000/health`。

V1 OpenAPI：`http://127.0.0.1:8000/docs`。所有响应带 `X-Request-ID`，便于故障关联。

### 2. 前端

```bash
cd frontend
npm install
npm run dev
```

默认开发地址：`http://127.0.0.1:5173`。

## 测试

后端测试只使用内存或临时数据库，不应访问 `geo.db`、`geo_e2e.db`、`geo_real_e2e.db`：

```bash
cd backend
.venv/bin/python -m pytest
```

前端构建验证：

```bash
cd frontend
npm run build
```

## 数据库迁移

创建或更新本地空数据库：

```bash
cd backend
.venv/bin/alembic upgrade head
```

查看当前版本：

```bash
.venv/bin/alembic current
```

回退一版仅用于临时/测试数据库：

```bash
.venv/bin/alembic downgrade -1
```

已有旧版 SQLite 数据库在操作前必须先复制备份。初始迁移支持识别已有表并补齐缺失表/字段，但不要在没有备份的情况下对真实数据库执行 downgrade。

## 数据与安全边界

- `.env`、`*.db`、浏览器会话、截图和原始证据默认不进入版本控制。
- API 回答、浏览器原生回答和手工导入必须分口径保存。
- 浏览器采样只使用授权账号和可见交互，不绕过验证码或访问控制。
- 自动发布到第三方平台不属于 V1 范围。
- V1 连接器只接受 `env:NAME` 或 `vault:PATH` 形式的 Secret Ref，不接收真实密钥值。
- 清流项目里的 ChatGPT Search、Perplexity 和豆包样本仍是显式演示数据。蔚来项目同时包含独立的公开参考实验和网页原生校准实验，二者不混合口径。其他平台接入真实原生检索前必须完成授权、平台条款和验证码停止策略。
- `frontend/dist/`、`node_modules/`、`.venv/` 和测试缓存属于可再生文件。

## 当前生产化顺序

1. 对品牌官网、监管、研究、媒体、评测、社区和竞品来源完成公开研究与事实账本，记录正文/摘要/不可达状态。
2. 基于真实需求信号建立 Prompt Universe、竞品候选和锁定采样合同。
3. 对网页端回答解析声明和显式引用，优先读取高影响来源正文并完成声明级人工复核。
4. 先解决正文覆盖、声明关联和事实冲突，再解释竞品信源与内容形态差距。
5. 只有证据链满足质量门后才生成内容/外部信源任务；按同一 Prompt、平台和重复次数复测。
6. 国内平台扩样和海外平台另立实验合同，不与当前公开案例或连接器校准混合口径。

蔚来端到端审计进一步验证：虽然前置研究库存已有 19 个来源、20 条事实、10 个需求信号和 8 个竞品候选，但公开 DeepSeek 案例的 4 个宽泛 Prompt 只显式覆盖 1/10 个需求主题。系统会把这类“研究有了、问题却没有进入采样”的断点作为质量缺口，而不是用总体品牌提及率掩盖。

当前页面的原生结果仍是连接器校准，不等于统计稳定的生产基线。深度诊断 API 和蔚来端到端报告已经可独立审阅；前端呈现将在核心口径稳定后再接入。真实客户项目仍需执行完整公开研究、正文获取、人工复核和多平台锁定采样。
