# GEO 深度诊断与信源智能核心实现方案

## 推荐架构

在现有 `CaptureEnvelope`、品牌研究和报告核心之上增加独立的 `diagnostic` 纯函数层。采集方式继续统一输出回答与引用；诊断层负责把引用规范化为观察与页面、把回答拆成断言、核验声明支持、聚合信源影响、生成六层问题和内容机会。

## 数据流

```text
CaptureEnvelope + SourceDocument + Brand/Competitors
  ├─ CitationObservation normalization
  ├─ AnswerClaim extraction
  ├─ CitationAssessment
  ├─ SourceInfluence aggregation
  ├─ DiagnosticIssue generation
  ├─ ContentOpportunity planning
  └─ DiagnosticReport + Markdown
```

## 文件设计

- `backend/app/core/diagnostic_contracts.py`：诊断领域合同。
- `backend/app/core/source_intelligence.py`：引用观察归一化、页面/域名/发布主体聚合和内容形态分类。
- `backend/app/core/claim_evidence.py`：断言拆解、关键实体/数字提取、引用支持度预检。
- `backend/app/core/diagnosis.py`：六层诊断与 observed/inferred 边界。
- `backend/app/core/opportunities.py`：站内/站外/伙伴/社区/知识库机会规划。
- `backend/app/core/diagnostic_report.py`：结构化报告与 Markdown 渲染。
- `backend/app/services/public_evidence_fetcher.py`：公开引用页面安全限量读取。
- `backend/app/services/geo_diagnostic_pipeline.py`：编排服务。
- `backend/app/routers/geo_core.py`：新增诊断和来源读取 API。
- `backend/tests/unit/diagnostic/*`、`backend/tests/api/test_geo_diagnostic.py`：行为测试。
- `backend/tests/fixtures/geo_diagnostic/*`：未预置品牌与蔚来 Golden Fixture。

## 第一性原理评审

- 最小可信单位从 Sample 进一步细化为 `Sample × Claim × Source`。
- 来源多不代表支持强；必须同时看独立来源、支持度、覆盖问题和来源集中度。
- 自动语义判断不可成为最终事实审批者；必须保留待复核状态和依据。
- 外部信源机会不是“去某网站发文章”的承诺，而是发布主体、内容形态、证据要求和进入方式的可行性判断。
- 报告应暴露数据缺口，不应用模板填满空白。

## 风险与处理

- **网页正文变化**：保存获取时间、哈希和证据范围。
- **动态页面/登录墙/PDF**：记录 restricted/unsupported，允许后续人工或授权导入。
- **中文断言拆解误差**：提供确定性基础拆分和人工覆盖输入，不让低置信自动结论进入已复核状态。
- **引用与段落位置不明确**：按可见编号/顺序生成候选关联，并明确是候选关系。
- **错误归因平台内部机制**：所有不可见内部结论标记 inferred，并说明替代解释。

## 验证

- 单元测试覆盖合同、归一化、支持度、聚合、诊断、机会和报告。
- API 测试覆盖完整结构化输入输出。
- 蔚来公开数据回归覆盖 199/78/32 口径和代表样本。
- 未预置品牌 fixture 验证无品牌硬编码。
- 全量 pytest、敏感数据扫描和 focused diff review。

