# GEO 品牌研究核心实现方案

## 推荐方案

采用“研究快照 + 证据关系 + 发布门禁”。联网发现与页面读取产生可审计输入；核心系统负责存储、核验、排序、生成 Prompt 和展示门禁。AI 实验只引用已发布研究快照与 Prompt Set。

## 第一性原理评审

- 最小可信单位不是品牌简介，而是带 URL、证据片段和采集时间的来源。
- 品牌自述只能证明“品牌这样宣称”；跨来源事实必须有独立来源或明确标为自述。
- 社区内容用于需求语言和反对意见，不直接成为产品事实。
- AI 回答里的引用属于 AI 观察证据，不能反向补作实验前的品牌研究。
- 在 Prompt 未人工发布前，研究可以完成，但 AI 基线必须保持禁止状态。

## 架构和数据流

```text
ResearchRunV1
 ├─ ResearchSourceV1
 ├─ ResearchFactV1 ── source_ids
 ├─ DemandSignalV1 ── source_id
 ├─ CompetitorEvidenceV1 ── evidence_source_ids
 └─ PromptSetV1 / PromptItemV1
      └─ PromptProvenanceV1 ── source_ids / fact_keys / demand_signal_keys
```

品牌工作区读取最新 ResearchRun，动态计算：

- 可达来源数与来源层级覆盖；
- 已批准/冲突/候选事实数；
- 需求信号与竞品证据数；
- 候选 Prompt、基线候选和来源覆盖；
- 研究完成与 AI 采样门禁。

## 变更文件

- `backend/app/models/geo_v1.py`：新增研究模型。
- `backend/migrations/versions/20260715_0003_brand_research_core.py`：Schema 迁移。
- `backend/app/services/geo_brand_research.py`：通用研究持久化、门禁和投影。
- `backend/app/services/geo_nio_research_case.py`：蔚来真实研究快照数据与幂等导入。
- `backend/app/routers/geo_v1.py`：研究 API 与品牌工作区投影。
- `backend/scripts/bootstrap_nio_research_case.py`：本地执行入口。
- `frontend/src/views/BrandWorkspace.vue`：研究证据工作区。
- `frontend/src/views/PromptUniverse.vue`：显示 Prompt 来源和候选状态。
- 对应测试和文档。

## 测试和验证

- 单元：研究门禁、事实来源约束、Prompt 来源覆盖、幂等导入。
- API：蔚来研究摘要、来源、事实、需求、竞品和 Prompt 来源。
- 迁移：upgrade/head 与临时数据库创建。
- 前端：production build。
- 浏览器：1440×1000、768×1024、375×812；无横向溢出、无未命名交互控件。

## 风险和回滚

- 来源页面会变化：保存证据片段、采集时间和内容摘要，不把实时页面当永久事实。
- 社区访问受限：保留 restricted gap，不绕过。
- 旧页面依赖旧字段：API 保留兼容字段，但值改为真实计算。
- 回滚：新表为追加式；旧实验、样本和报告不修改。

## 执行契约

- 不新增 AI 平台或运行 AI 采样。
- 不把旧 AI 引用当作研究前置来源。
- 所有“已验证/已核验”必须来自数据库状态和来源关系。
- 蔚来只作为真实验收案例；通用服务不得出现品牌分支。
