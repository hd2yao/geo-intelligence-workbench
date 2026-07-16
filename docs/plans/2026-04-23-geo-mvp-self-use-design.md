# GEO MVP 系统技术方案（完善版）

日期：2026-04-23
状态：基于以下约束条件完善
- 前端：Vue 3 + Vite + Element Plus
- 数据库：SQLite（零部署，自用足够）
- 检测 LLM：豆包模型（通过火山引擎 OpenAI 兼容接口）
- 分析 LLM：DeepSeek 模型（通过火山引擎，同一个 API Key，换 model_id）
- 火山引擎 API Key：共用同一个 key，通过不同 model_id 区分
- 优先级：检测可信 > 评分可解释 > 报告可读 > 历史趋势

---

## 1. 目标

自建一套 GEO 检测与报告系统，核心闭环为：

```
品牌档案 + 问题库 → AI 检测 → 结果分析 → GEO 评分 → 可读报告 → 优化建议
```

参考项目的 GEO 核心逻辑未开源，本方案从零实现完整的检测-分析-评分链路。

---

## 2. 系统架构

### 2.1 整体架构

```text
┌─────────────────────────────────────────────────────────────┐
│                        前端（Vue 3）                         │
│  品牌档案页 | 问题库页 | 检测任务页 | 报告详情页 | 平台配置页    │
└──────────────────────────┬──────────────────────────────────┘
                           │ HTTP / REST
┌──────────────────────────▼──────────────────────────────────┐
│                       后端（FastAPI）                        │
│                                                          │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐ │
│  │  品牌管理     │   │  问题管理     │   │  平台配置     │ │
│  └──────────────┘   └──────────────┘   └──────────────┘ │
│  ┌──────────────────────────────────────────────────────┐ │
│  │                    检测任务引擎                        │ │
│  │  ┌────────────┐  ┌────────────┐  ┌────────────┐    │ │
│  │  │ AI Provider │  │ 规则分析器  │  │ LLM 分析器  │    │ │
│  │  │  (豆包)     │  │ (命中/位置) │  │ (情绪/建议) │    │ │
│  │  └────────────┘  └────────────┘  └────────────┘    │ │
│  └──────────────────────────────────────────────────────┘ │
│  ┌──────────────┐   ┌──────────────┐   ┌──────────────┐ │
│  │ GEO 评分引擎  │   │ 报告生成器    │   │ 历史记录      │ │
│  └──────────────┘   └──────────────┘   └──────────────┘ │
└──────────────────────────┬──────────────────────────────────┘
                           │
              ┌────────────▼────────────┐
              │      SQLite 数据库       │
              │  brands | questions     │
              │  check_tasks | results  │
              │  geo_reports | configs  │
              └─────────────────────────┘
```

### 2.2 关键设计决策

**为什么选 SQLite 而非 PostgreSQL？**

自用场景下，数据量有限（百级别品牌、千级别问题、万级别检测结果），SQLite 完全够用，且零部署成本（文件即数据库）。当数据量超过 10 万条记录时再考虑迁移 PostgreSQL，SQLAlchemy 支持平滑切换。

**为什么分析和检测用同一个模型？**

豆包的成本远低于 GPT-4o，且"情绪分析"和"优化建议生成"对模型能力要求不高，同一模型足够。如果分析质量不够，切换到更强的模型即可，接口不变。

**为什么用 Vue 3 而非 React？**

参考项目有现成的页面结构可借鉴（虽然不能直接复用依赖），Vue 3 + Vite 的开发效率高，Element Plus 组件库覆盖管理后台场景无压力。

---

## 3. 技术选型详表

### 后端依赖

```
fastapi==0.115.0          # Web 框架
uvicorn[standard]==0.30.6  # ASGI 服务器
sqlalchemy==2.0.35         # ORM
pydantic==2.10.0           # 数据校验
pydantic-settings==2.5.2  # 环境配置
httpx==0.27.2              # 异步 HTTP（调用 AI API）
python-multipart==0.0.12  # 文件上传
jinja2==3.1.4              # 报告模板渲染
aiosqlite==0.20.0          # 异步 SQLite 驱动
```

### 前端依赖

```
vue: ^3.4.0
vite: ^5.0.0
vue-router: ^4.2.0
pinia: ^2.1.0
element-plus: ^2.5.0
axios: ^1.6.0
chart.js: ^4.4.0
vue-chartjs: ^5.3.0
marked: ^11.0.0            # Markdown 渲染
```

### 火山引擎 API 接入（双模型架构）

共用同一个火山引擎 API Key，通过不同 `model_id` 区分：

- **检测模型（豆包）**：用于回答用户问题，量大便宜，适合批量检测
- **分析模型（DeepSeek）**：用于二次分析（情绪判断 + 优化建议），质量更高

endpoint 格式：

```
https://ark.cn-beijing.volces.com/api/v3/chat/completions
```

实际模型 ID 需要你在火山引擎控制台确认，以下为示例占位：
- 豆包模型 ID：`doubao-seed-1-5-20250501`
- DeepSeek 模型 ID：`deepseek-chat-v3-5-20250601`

---

## 4. 数据模型（完整字段定义）

### 4.1 ER 图

```text
┌─────────────┐     ┌─────────────┐     ┌─────────────────┐
│   brands    │────<│ competitors │     │  question_groups│
└──────┬──────┘     └─────────────┘     └────────┬────────┘
       │                                       │
       │ 1:n                                   │ 1:n
       │                                  ┌────▼────────┐
       │                                  │  questions  │
       │                                  └────┬────────┘
       │ 1:n                                   │
┌──────▼──────┐                          ┌─────▼──────┐
│ check_tasks │─────────────────────────>│check_results│
└──────┬──────┘     1:n                 └──────┬─────┘
       │ 1:1                                  │ 1:1
┌──────▼──────┐                         ┌─────▼──────┐
│ geo_reports │                         │anal_results│
└─────────────┘                         └────────────┘
```

### 4.2 表结构 SQL（SQLite）

```sql
-- 品牌档案
CREATE TABLE brands (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,                      -- 品牌名称
    aliases TEXT,                            -- 别名列表，JSON 数组 ["XXX", "XXX公司"]
    website TEXT,                            -- 官网 URL
    industry TEXT,                           -- 所属行业
    description TEXT,                         -- 产品/服务简介
    selling_points TEXT,                      -- 核心卖点，多行文本
    target_users TEXT,                        -- 目标用户描述
    target_regions TEXT,                      -- 目标地区，逗号分隔
    keywords TEXT,                            -- 品牌关键词，JSON 数组
    authority_links TEXT,                     -- 权威资料链接，JSON 数组
    ambiguity_notes TEXT,                     -- 歧义说明（如"苹果"可能指水果）
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 竞品档案
CREATE TABLE competitors (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    aliases TEXT,                            -- 别名
    brand_id INTEGER REFERENCES brands(id),  -- 所属品牌
    website TEXT,
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 问题分组
CREATE TABLE question_groups (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_id INTEGER REFERENCES brands(id),
    name TEXT NOT NULL,                      -- 分组名称，如"适老化产品"
    description TEXT,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 检测问题
CREATE TABLE questions (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    group_id INTEGER REFERENCES question_groups(id),
    text TEXT NOT NULL,                      -- 问题文本
    intent_type TEXT DEFAULT 'recommendation',-- recommendation|comparison|education|purchase|solution
    priority INTEGER DEFAULT 5,               -- 1-10，优先级
    is_active BOOLEAN DEFAULT 1,              -- 是否启用
    verified_stable BOOLEAN DEFAULT 0,        -- 是否为回答稳定的已验证问题
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- AI 平台配置
CREATE TABLE ai_engines (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,                      -- 平台名称：豆包 / DeepSeek / 通义千问
    provider TEXT NOT NULL,                   -- provider 标识
    base_url TEXT NOT NULL,                   -- API base URL
    api_key TEXT NOT NULL,                    -- API Key（可加密存储）
    model_id TEXT NOT NULL,                   -- 模型 ID
    max_tokens INTEGER DEFAULT 2048,
    temperature REAL DEFAULT 0.7,
    is_active BOOLEAN DEFAULT 1,
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 检测任务
CREATE TABLE check_tasks (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_id INTEGER REFERENCES brands(id),
    question_group_id INTEGER REFERENCES question_groups(id),
    status TEXT DEFAULT 'pending',            -- pending|running|completed|failed|partial
    total_questions INTEGER DEFAULT 0,
    completed_questions INTEGER DEFAULT 0,
    total_platforms INTEGER DEFAULT 0,
    started_at DATETIME,
    completed_at DATETIME,
    estimated_cost REAL,                       -- 预估费用（Token 估算）
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 检测结果（原始 AI 回答）
CREATE TABLE check_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER REFERENCES check_tasks(id),
    question_id INTEGER REFERENCES questions(id),
    engine_id INTEGER REFERENCES ai_engines(id),
    raw_answer TEXT NOT NULL,                  -- 原始 AI 回答
    model_version TEXT,                        -- 模型版本
    prompt_tokens INTEGER,
    completion_tokens INTEGER,
    total_tokens INTEGER,
    latency_ms INTEGER,                        -- 响应耗时
    error_message TEXT,                        -- 错误信息
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(task_id, question_id, engine_id)
);

-- 结构化分析结果
CREATE TABLE analysis_results (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    result_id INTEGER REFERENCES check_results(id) UNIQUE,
    -- 规则分析（确定性）
    brand_mentioned BOOLEAN,                   -- 品牌是否出现
    brand_mentions INTEGER DEFAULT 0,          -- 品牌出现次数
    brand_alias_hit TEXT,                      -- 命中的别名
    brand_position TEXT,                       -- first_third | middle_third | last_third | not_found
    brand_position_ratio REAL,                  -- 品牌在回答中的文字位置比例 0-1
    competitor_mentions TEXT,                  -- JSON：{"竞品A": 2, "竞品B": 1}
    -- LLM 分析（有一定随机性）
    sentiment TEXT,                            -- positive | neutral | negative
    sentiment_score REAL,                       -- -1.0 到 1.0
    is_recommended BOOLEAN,                    -- 是否被推荐
    recommendation_strength TEXT,               -- strong | moderate | weak | none
    answer_summary TEXT,                       -- 回答摘要（100字内）
    -- 优化建议
    improvement_suggestion TEXT,                -- 具体建议
    missing_topics TEXT,                       -- 缺失的话题
    reason TEXT,                               -- 分析原因
    analysis_llm_version TEXT,                 -- 分析用的模型版本
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- GEO 报告
CREATE TABLE geo_reports (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    task_id INTEGER REFERENCES check_tasks(id) UNIQUE,
    brand_id INTEGER REFERENCES brands(id),
    -- 综合评分
    overall_score REAL,                        -- 0-100 综合 GEO 分
    brand_hit_rate REAL,                      -- 品牌命中率 0-1
    avg_position_score REAL,                  -- 平均位置分 0-20
    sentiment_score REAL,                      -- 情绪分 0-15
    competitor_pressure_score REAL,            -- 竞品压力分 0-15
    coverage_stability_score REAL,             -- 覆盖稳定性分 0-10
    -- 关键指标
    total_questions INTEGER,
    total_platforms INTEGER,
    brand_hit_count INTEGER,
    brand_miss_count INTEGER,
    positive_count INTEGER,
    neutral_count INTEGER,
    negative_count INTEGER,
    avg_brand_position TEXT,                  -- 平均位置（前/中/后）
    -- 平台对比
    platform_comparison TEXT,                  -- JSON：每个平台的分项数据
    -- 竞品分析
    competitor_analysis TEXT,                  -- JSON：竞品出现统计
    -- 生成数据
    summary TEXT,                              -- 报告摘要
    recommendations TEXT,                      -- JSON：优化建议列表
    model_version TEXT,                        -- 评分模型版本
    created_at DATETIME DEFAULT CURRENT_TIMESTAMP
);

-- 历史趋势记录（支持多次检测对比）
CREATE TABLE score_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    brand_id INTEGER REFERENCES brands(id),
    report_id INTEGER REFERENCES geo_reports(id),
    overall_score REAL,
    brand_hit_rate REAL,
    detected_at DATETIME DEFAULT CURRENT_TIMESTAMP
);
```

---

## 5. 核心模块详解

### 5.1 AI Provider 适配层（双模型架构）

共用同一个火山引擎 API Key，通过不同 `model_id` 区分检测和分析模型：

```python
# 抽象接口
class BaseAIProvider(Protocol):
    async def ask(
        self,
        question: str,
        model: str,
        temperature: float,
        max_tokens: int
    ) -> AIResponse

@dataclass
class AIResponse:
    answer: str
    model: str
    prompt_tokens: int
    completion_tokens: int
    total_tokens: int
    latency_ms: int
    error: str | None
```

火山引擎实现（OpenAI 兼容接口，只需改 model_id）：

```python
class VolcEngineProvider:
    """统一接入：豆包（检测）+ DeepSeek（分析）"""
    base_url = "https://ark.cn-beijing.volces.com/api/v3"
    
    def __init__(self, api_key: str):
        self.api_key = api_key
    
    async def ask(self, question: str, model: str, temperature: float, max_tokens: int) -> AIResponse:
        async with httpx.AsyncClient(timeout=60.0) as client:
            response = await client.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json"
                },
                json={
                    "model": model,
                    "messages": [{"role": "user", "content": question}],
                    "temperature": temperature,
                    "max_tokens": max_tokens
                }
            )
            data = response.json()
            return AIResponse(
                answer=data["choices"][0]["message"]["content"],
                model=data.get("model", model),
                prompt_tokens=data["usage"]["prompt_tokens"],
                completion_tokens=data["usage"]["completion_tokens"],
                total_tokens=data["usage"]["total_tokens"],
                latency_ms=response.elapsed.total_seconds() * 1000,
                error=None
            )
```

配置示例（.env）：
```bash
VOLCENGINE_API_KEY=your_api_key_here
VOLCENGINE_BASE_URL=https://ark.cn-beijing.volces.com/api/v3
DOUBAO_MODEL=doubao-seed-1-5-20250501    # 检测用豆包
DEEPSEEK_MODEL=deepseek-chat-v3-5-20250601 # 分析用 DeepSeek
```

扩展新平台只需新增一个 Provider 类，实现 `ask` 方法即可。

### 5.2 检测任务执行器

检测任务支持异步执行（使用 FastAPI BackgroundTasks 或 asyncio）：

```python
async def execute_check_task(task_id: int):
    task = await get_task(task_id)
    questions = await get_questions_by_group(task.question_group_id)
    engines = await get_active_engines()
    
    task.status = "running"
    task.started_at = datetime.utcnow()
    await save_task(task)
    
    for engine in engines:
        for question in questions:
            try:
                # 1. 调用 AI 获取回答
                response = await provider_map[engine.provider].ask(
                    question=question.text,
                    model=engine.model_id,
                    temperature=engine.temperature,
                    max_tokens=engine.max_tokens
                )
                
                # 2. 保存原始结果
                result = await save_check_result(task_id, question.id, engine.id, response)
                
                # 3. 规则分析（同步，无 API 调用）
                rule_analysis = analyze_rules(response.answer, brand, competitors)
                
                # 4. LLM 二次分析（异步 API 调用）
                llm_analysis = await llm_analyzer.analyze(
                    answer=response.answer,
                    question=question.text,
                    brand=brand,
                    competitors=competitors
                )
                
                # 5. 保存分析结果
                await save_analysis_result(result.id, rule_analysis, llm_analysis)
                
            except Exception as e:
                await save_error_result(task_id, question.id, engine.id, str(e))
            
            task.completed_questions += 1
            await save_task_progress(task)
    
    # 6. 计算 GEO 分数并生成报告
    await generate_geo_report(task_id)
    task.status = "completed"
    task.completed_at = datetime.utcnow()
    await save_task(task)
```

### 5.3 规则分析器（确定性，无需 LLM）

```python
def analyze_rules(answer: str, brand: Brand, competitors: list[Competitor]) -> RuleAnalysis:
    """纯规则分析，结果确定，无随机性"""
    answer_lower = answer.lower()
    
    # 1. 品牌命中检测
    brand_hit = False
    brand_mentions = 0
    brand_alias_hit = None
    brand_positions = []
    
    all_names = [brand.name] + json.loads(brand.aliases or "[]")
    for name in all_names:
        if name.lower() in answer_lower:
            brand_hit = True
            brand_mentions += answer_lower.count(name.lower())
            brand_alias_hit = name
            # 记录首次出现位置（相对于回答总长度的比例）
            pos = answer_lower.index(name.lower())
            brand_positions.append(pos / len(answer) if len(answer) > 0 else 0)
    
    # 2. 位置分析
    if brand_positions:
        avg_position_ratio = sum(brand_positions) / len(brand_positions)
        if avg_position_ratio < 0.33:
            position = "first_third"
        elif avg_position_ratio < 0.66:
            position = "middle_third"
        else:
            position = "last_third"
    else:
        position = "not_found"
        avg_position_ratio = 1.0  # 完全未出现给最差位置
    
    # 3. 竞品命中检测
    competitor_mentions = {}
    for comp in competitors:
        count = answer_lower.count(comp.name.lower())
        if count > 0:
            competitor_mentions[comp.name] = count
    
    return RuleAnalysis(
        brand_mentioned=brand_hit,
        brand_mentions=brand_mentions,
        brand_alias_hit=brand_alias_hit,
        brand_position=position,
        brand_position_ratio=min(brand_positions) if brand_positions else 1.0,
        competitor_mentions=competitor_mentions
    )
```

### 5.4 LLM 分析器（情绪判断 + 优化建议）

使用 DeepSeek 模型（通过火山引擎）对已命中的回答做深度分析：

```python
ANALYSIS_PROMPT = """你是一个 GEO（生成式引擎优化）分析专家。请分析以下 AI 回答，判断其对目标品牌的描述质量。

目标品牌：{brand_name}
品牌别名：{brand_aliases}
品牌核心卖点：{selling_points}
竞品列表：{competitor_names}

用户问题：{question}

AI 回答：
{answer}

请以 JSON 格式输出分析结果：
{{
    "sentiment": "positive|neutral|negative",
    "sentiment_score": -1.0 到 1.0 的浮点数,
    "is_recommended": true|false,
    "recommendation_strength": "strong|moderate|weak|none",
    "answer_summary": "50字以内的回答摘要",
    "improvement_suggestion": "具体可执行的优化建议，引用具体问题",
    "missing_topics": "缺失的话题或信息",
    "reason": "判断原因的简要说明"
}}

注意：
- sentiment_score: 1.0=非常正面, 0.0=中性, -1.0=非常负面
- improvement_suggestion 必须具体，不能泛泛而谈
- 如果品牌未被提及，sentiment 填 "not_found"，improvement_suggestion 说明如何让 AI 提及品牌
"""

async def llm_analyze(answer: str, question: str, brand: Brand, competitors: list) -> LLMAnalysis:
    """调用 DeepSeek 进行二次分析，temperature=0 减少随机性"""
    prompt = ANALYSIS_PROMPT.format(
        brand_name=brand.name,
        brand_aliases=", ".join(json.loads(brand.aliases or "[]") or ["无"]),
        selling_points=brand.selling_points or "无",
        competitor_names=", ".join([c.name for c in competitors]) or "无",
        question=question,
        answer=answer
    )
    
    response = await volcengine_provider.ask(
        question=prompt,
        model=DEEPSEEK_ANALYSIS_MODEL,  # DeepSeek 模型做分析
        temperature=0.0,  # 固定为 0，减少分析随机性
        max_tokens=1024
    )
    
    return parse_llm_response(response.answer)
```

---

## 6. GEO 评分算法（详细版）

### 6.1 评分公式

```
GEO_Score = Brand_Hit_Score + Position_Score + Sentiment_Score + Competitor_Score + Stability_Score
```

### 6.2 各维度计算方式

#### Brand_Hit_Score（品牌命中分，满分 40 分）

| 命中情况 | 得分 |
|---------|------|
| 品牌被正面推荐 | 40 |
| 品牌被中性提及 | 30 |
| 品牌被提及但语义模糊 | 15 |
| 品牌未被提及 | 0 |

**判断规则**：品牌出现 + (is_recommended=True 或 sentiment=positive) → 40 分
品牌出现 + sentiment=neutral → 30 分
品牌出现但不在推荐语境 → 15 分
品牌未出现 → 0 分

#### Position_Score（位置分，满分 20 分）

| 位置 | 得分 |
|------|------|
| 品牌在回答前 1/3 | 20 |
| 品牌在回答中 1/3 | 12 |
| 品牌在回答后 1/3 | 6 |
| 品牌未出现 | 0 |

品牌出现在前 3 条推荐项中额外加 5 分。

#### Sentiment_Score（情绪分，满分 15 分）

| 情绪 | 得分 |
|------|------|
| strong positive（分数 ≥ 0.8）| 15 |
| moderate positive（分数 0.3-0.8）| 10 |
| neutral（分数 -0.3 到 0.3）| 5 |
| negative（分数 < -0.3）| 0（甚至扣分）|

#### Competitor_Pressure_Score（竞品压力分，满分 15 分）

| 竞品情况 | 得分 |
|---------|------|
| 无竞品出现 | 15 |
| 1 个竞品出现在品牌后 | 12 |
| 1 个竞品出现在品牌前 | 9 |
| 2 个竞品出现 | 6 |
| 3+ 个竞品出现 | 0 |

#### Coverage_Stability_Score（覆盖稳定性分，满分 10 分）

跨问题的稳定性：品牌在多少比例的问题中被命中。
| 命中率 | 得分 |
|--------|------|
| 100% 命中 | 10 |
| ≥80% 命中 | 8 |
| ≥60% 命中 | 6 |
| ≥40% 命中 | 3 |
| <40% 命中 | 0 |

### 6.3 评分输出示例

```json
{
  "overall_score": 72.5,
  "breakdown": {
    "brand_hit_score": 30,
    "position_score": 14,
    "sentiment_score": 10,
    "competitor_score": 9,
    "stability_score": 8
  },
  "explanation": "品牌在 80% 的问题中被提及，普遍出现在回答中前段，推荐语正面。竞品 A 在 3 个问题中出现在品牌前，建议加强在'对比类'问题中的曝光。",
  "grade": "B+"
}
```

分级标准：
- A+：90-100，GEO 表现优秀
- A：80-89，GEO 表现良好
- B+：70-79，GEO 表现中等，有优化空间
- B：60-69，需要关注
- C：<60，严重不足

---

## 7. API 接口设计

### 7.1 认证

极简实现：使用固定的管理员 Token 或简单密码认证，不做复杂的 JWT。

```
Authorization: Bearer <admin_token>
```

### 7.2 接口列表

#### 品牌管理

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/brands | 品牌列表 |
| POST | /api/brands | 创建品牌 |
| GET | /api/brands/{id} | 品牌详情 |
| PUT | /api/brands/{id} | 更新品牌 |
| DELETE | /api/brands/{id} | 删除品牌 |
| GET | /api/brands/{id}/competitors | 竞品列表 |
| POST | /api/brands/{id}/competitors | 添加竞品 |

#### 问题管理

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/groups | 问题分组列表 |
| POST | /api/groups | 创建分组 |
| GET | /api/groups/{id}/questions | 问题列表 |
| POST | /api/questions | 批量创建问题 |
| PUT | /api/questions/{id} | 更新问题 |
| DELETE | /api/questions/{id} | 删除问题 |

#### 检测任务

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/tasks | 任务列表 |
| POST | /api/tasks | 创建并发起检测任务 |
| GET | /api/tasks/{id} | 任务详情（含进度） |
| DELETE | /api/tasks/{id} | 取消/删除任务 |
| GET | /api/tasks/{id}/results | 任务下的所有检测结果 |
| GET | /api/tasks/{id}/report | 获取报告 |

#### 报告

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/reports/{id} | 报告详情 |
| GET | /api/reports/{id}/export | 导出报告（?format=md 或 ?format=html） |
| GET | /api/brands/{id}/history | 品牌历史评分趋势 |

#### 平台配置

| 方法 | 路径 | 说明 |
|------|------|------|
| GET | /api/engines | AI 平台列表 |
| POST | /api/engines | 添加平台配置 |
| PUT | /api/engines/{id} | 更新平台配置 |
| DELETE | /api/engines/{id} | 删除平台配置 |
| POST | /api/engines/{id}/test | 测试连接 |

### 7.3 创建检测任务的请求体

```json
POST /api/tasks
{
  "brand_id": 1,
  "question_group_id": 3,
  "engine_ids": [1, 2],
  "max_questions": 50
}
```

返回：

```json
{
  "task_id": 42,
  "status": "pending",
  "estimated_calls": 100,
  "estimated_cost": "约 0.05 元（豆包标准价）",
  "message": "任务已创建，正在后台执行"
}
```

---

## 8. 报告模板

报告支持导出为 HTML 和 Markdown 两种格式。以下是 Markdown 模板结构：

```markdown
# GEO 检测报告

**品牌**：XXX
**检测时间**：2026-04-23 10:00
**AI 平台**：豆包
**问题数量**：50
**综合评分**：72.5（B+）

---

## 总览

| 指标 | 数值 |
|------|------|
| 品牌命中率 | 80%（40/50） |
| 推荐率 | 65% |
| 正面率 | 55% |
| 平均位置 | 前段 |
| 竞品压力 | 中等（竞品 A 在 3 个问题中领先） |

## 评分明细

- 品牌命中分：30/40 ✅
- 位置分：14/20 ✅
- 情绪分：10/15 ✅
- 竞品压力分：9/15 ⚠️
- 覆盖稳定性分：8/10 ✅

## 竞品分析

| 竞品 | 出现次数 | 领先品牌的问题数 |
|------|---------|--------------|
| 竞品 A | 12 | 3 |
| 竞品 B | 8 | 1 |

## 问题明细

### ✅ 命中问题（40 个）

#### Q1: "适合老年人的智能设备有哪些？"
- 品牌是否出现：✅ 是
- 出现次数：1 次
- 位置：前 1/3
- 情绪：正面
- 推荐强度：中等
- 分数：35/100
- 摘要：...

### ❌ 未命中问题（10 个）

#### Q2: "上海适老化改造方案选哪个好？"
- 品牌是否出现：❌ 否
- 分数：5/100
- 原因：品牌未出现在回答中，AI 推荐了竞品 A 和竞品 B
- 建议：补充上海本地化内容和案例

## 优化建议

### 高优先级（影响 3+ 问题）

1. **补充上海本地化内容**：品牌在 4 个涉及地区的问题中完全缺失，建议在品牌官网和权威媒体补充上海地区案例。
2. **加强'对比类'问题覆盖**：竞品 A 在 3 个对比类问题中领先，建议制作对比内容。

### 中优先级

3. **补充产品评测类内容**：在权威科技媒体发布产品评测文章，提升 AI 引用的权威来源。

## 原始回答

<details>
<summary>点击展开 50 个问题的原始 AI 回答</summary>

（完整存档，方便人工复核）

</details>

---

*本报告由 GEO MVP 系统自动生成 | 检测时间：2026-04-23 | 模型版本：xxx*
```

---

## 9. 项目文件结构

```
geo-mvp/
├── backend/
│   ├── app/
│   │   ├── __init__.py
│   │   ├── main.py              # FastAPI 入口
│   │   ├── config.py            # 配置管理
│   │   ├── database.py          # SQLAlchemy 初始化
│   │   ├── models/
│   │   │   ├── __init__.py
│   │   │   ├── brand.py
│   │   │   ├── question.py
│   │   │   ├── task.py
│   │   │   ├── result.py
│   │   │   ├── report.py
│   │   │   └── engine.py
│   │   ├── schemas/
│   │   │   ├── __init__.py
│   │   │   ├── brand.py
│   │   │   ├── question.py
│   │   │   ├── task.py
│   │   │   └── report.py
│   │   ├── routers/
│   │   │   ├── __init__.py
│   │   │   ├── brands.py
│   │   │   ├── questions.py
│   │   │   ├── tasks.py
│   │   │   ├── reports.py
│   │   │   └── engines.py
│   │   ├── services/
│   │   │   ├── __init__.py
│   │   │   ├── providers/
│   │   │   │   ├── __init__.py
│   │   │   │   ├── base.py      # 抽象基类
│   │   │   │   └── doubao.py    # 豆包实现
│   │   │   ├── analyzer.py      # 规则分析
│   │   │   ├── llm_analyzer.py  # LLM 分析
│   │   │   ├── scorer.py        # GEO 评分
│   │   │   ├── report_gen.py    # 报告生成
│   │   │   └── task_executor.py # 任务执行器
│   │   └── templates/
│   │       └── report.md.j2     # 报告 Markdown 模板
│   ├── requirements.txt
│   └── .env.example
│
├── frontend/
│   ├── src/
│   │   ├── api/
│   │   │   ├── index.js         # axios 实例
│   │   │   ├── brand.js
│   │   │   ├── question.js
│   │   │   ├── task.js
│   │   │   └── report.js
│   │   ├── views/
│   │   │   ├── layout/
│   │   │   │   └── index.vue
│   │   │   ├── Login.vue
│   │   │   ├── BrandList.vue
│   │   │   ├── BrandDetail.vue
│   │   │   ├── QuestionGroup.vue
│   │   │   ├── QuestionManage.vue
│   │   │   ├── TaskCreate.vue
│   │   │   ├── TaskList.vue
│   │   │   ├── TaskDetail.vue
│   │   │   ├── ReportDetail.vue
│   │   │   ├── ReportExport.vue
│   │   │   ├── BrandHistory.vue
│   │   │   └── EngineConfig.vue
│   │   ├── router/
│   │   │   └── index.js
│   │   ├── stores/
│   │   │   ├── auth.js
│   │   │   └── app.js
│   │   ├── utils/
│   │   │   └── index.js
│   │   ├── App.vue
│   │   └── main.js
│   ├── public/
│   │   └── index.html
│   ├── package.json
│   └── vite.config.js
│
└── README.md
```

---

## 10. 执行计划（4 周）

### 第 1 周：基础闭环（核心功能跑通）

**目标**：完成最小可用系统，一个品牌 + 一个问题 + 一个平台，完整走通检测→分析→报告全流程。

- [ ] 搭建后端项目（FastAPI + SQLite + SQLAlchemy）
- [ ] 实现数据模型（brands, questions, engines, tasks, results 表）
- [ ] 实现豆包 Provider（调用火山引擎 OpenAI 兼容接口）
- [ ] 实现检测任务执行器（同步版，先跑通逻辑）
- [ ] 实现规则分析器（品牌命中 + 位置分析）
- [ ] 实现基础报告（Markdown 输出，终端查看）
- [ ] 搭建前端项目（Vue 3 + Vite + Element Plus）
- [ ] 实现登录页 + 品牌档案页
- [ ] 实现问题库管理页面
- [ ] 实现 AI 平台配置页面
- [ ] 手动触发一次完整检测，打印报告，验证结果合理性

**交付物**：能在终端看到一份包含评分和原始回答的报告。

### 第 2 周：分析与评分（可解释的评分系统）

**目标**：把评分体系实现完整，支持前端查看。

- [ ] 实现 LLM 二次分析（情绪判断 + 优化建议）
- [ ] 实现 GEO 评分算法（5 个维度，附解释）
- [ ] 实现报告生成模块（Markdown + HTML）
- [ ] 前端：检测任务创建 + 执行状态展示（进度条）
- [ ] 前端：检测结果列表（品牌命中状态一览）
- [ ] 前端：报告详情页（评分 + 问题明细）
- [ ] 实现报告导出功能（下载 Markdown）
- [ ] 添加错误处理（API 超时、平台失败、任务中断续传）

**交付物**：前端可以创建一个检测任务，等待完成后看到完整评分报告。

### 第 3 周：体验完善（多平台 + 可读性）

**目标**：提升系统的实用性和可读性。

- [ ] 前端：竞品分析视图（竞品出现统计图表）
- [ ] 前端：平台对比视图（豆包 vs 其他平台分数对比）
- [ ] 前端：历史趋势图（Chart.js，Brand History 页面）
- [ ] 前端：优化建议分类展示（高/中/低优先级）
- [ ] 报告页增加"原始回答"展开收起
- [ ] 实现 API 限流和费用估算（任务创建前提示预估费用）
- [ ] 补充火山引擎 API Key 配置界面和连接测试

**交付物**：一份完整、美观、可导出的 GEO 报告。

### 第 4 周：自用验证（真实数据 + 调优）

**目标**：用真实品牌和问题测试，验证系统价值，调整评分权重。

- [ ] 用真实品牌（自己的或客户项目）跑 50-100 个问题
- [ ] 验证评分结果是否符合预期（人工复核）
- [ ] 根据真实结果调整评分权重
- [ ] 优化报告可读性（排版、数据可视化）
- [ ] 添加结果缓存（同一问题 24 小时内不重复调用）
- [ ] 补充 README 和使用说明
- [ ] 性能优化：异步任务队列（如果检测超过 50 个问题响应太慢）

**交付物**：经过真实数据验证的 GEO MVP 系统。

---

## 11. 成本估算

以豆包标准 API 定价（参考火山引擎公开价格，实际以控制台为准）：

| 操作 | Token 估算 | 单次费用 |
|------|-----------|---------|
| 1 次检测（用户问题回答） | ~500 token | ~0.001 元 |
| 1 次 LLM 分析 | ~800 token | ~0.002 元 |
| 50 问题 × 1 平台检测 | — | ~0.15 元 |
| 含分析 + 评分 | — | ~0.25 元 |

50 个问题 + 2 个平台的检测任务，费用约 0.5 元，自用完全可接受。

---

## 12. 主要风险与缓解

| 风险 | 缓解方案 |
|------|---------|
| 豆包 API 响应慢/超时 | 每个问题独立调用，失败不影响其他；添加超时控制（60s）；重试 2 次 |
| 评分主观性 | 每个分数都附原因；规则分析和 LLM 分析分开存储；支持人工修正 |
| AI 回答随机性 | temperature 固定为 0.7；重复检测时对比结果；报告中标注回答时间 |
| 报告泛泛而谈 | 分析 Prompt 中强制要求引用具体问题和具体回答 |
| 数据量增长后性能下降 | SQLite 数据量 <10 万条时无压力；超量后迁移 PostgreSQL |

---

## 13. 后续扩展方向

第一阶段跑通后自然延伸：

- **多平台**：接入 DeepSeek、通义千问（每个平台一个 Provider 类）
- **趋势分析**：跨多次检测的分数对比图
- **网页采集**：用 Playwright 采集真实 AI 搜索页面（补充 API 采集的差异）
- **内容建议**：根据未命中问题自动生成内容优化方向
- **权威资料库**：管理品牌的新闻稿、白皮书、案例等
- **多租户**：增加用户认证和权限系统
- **PDF 导出**：用 weasyprint 或 pdfkit 渲染 HTML 为 PDF

---

## 14. 核心技术问题清单

以下是方案中需要你确认或补充的信息：

1. **火山引擎豆包 API 的具体模型 ID** — 请确认你在火山引擎控制台看到的模型 ID（如 `doubao-seed-1-5-20250501` 或类似），我会在 Provider 中使用这个 ID。
2. **是否有其他 AI 平台 Key** — 除了豆包，是否还计划接入 DeepSeek 或通义千问？我会设计为可扩展架构，但第一周只接豆包。
3. **需要接入的待检测品牌和真实问题** — 有没有具体的品牌和 10-20 个初始问题可以开始测试？这影响规则分析器的关键词匹配逻辑。
4. **竞品分析的深度** — 目前方案只做"竞品是否出现"和"出现次数"，是否需要分析"竞品的描述方式是正面还是负面"？
5. **报告的使用场景** — 报告主要是自己看，还是要分享给客户/同事？影响报告的格式和隐私设计。
