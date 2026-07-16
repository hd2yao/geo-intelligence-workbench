# GEO 项目工作台与真实任务闭环实现方案

## 推荐方案

在现有 V1 模型上增加统一项目与运行状态机。`GEOProject` 保存长期上下文；`AnalysisRun` 保存一次不可覆盖的版本；`AnalysisStage` 保存阶段进度和人工检查点；`EvidenceReuse` 记录增量版本如何复用旧证据。现有研究、Prompt、实验和报告通过可空外键逐步归属运行，旧接口暂时兼容读取。

## 第一性原理评审

- 真实目标不是增加一个“新建任务”按钮，而是让一次真实 GEO 分析能够启动、暂停、审阅、恢复、更新和追溯。
- 最小可用结果是：最低信息创建项目，完成真实公开研究和少量探索采样，并能诚实呈现缺口。
- 现有诊断算法已经足够，本阶段价值来自编排、版本和证据呈现，不能因 UI 重构破坏核心链。
- 通用作业引擎、分布式队列和多租户不是当前真实约束，数据库状态机足够验证闭环。

## 架构和数据流

```text
GEOProject
  -> AnalysisRun(input snapshot, parent run)
  -> AnalysisStage(scope/research/prompts/sample/diagnose/plan/report)
  -> existing V1 assets + diagnostic core
  -> versioned report + evidence provenance
  -> incremental impact + EvidenceReuse
```

后端分为领域合同、状态机、快速摸底编排、增量影响、诊断适配和 API 六层。状态迁移与影响分析优先保持纯函数；外部研究、浏览器采样和数据库写入由编排层负责。所有阶段写入幂等键，人工检查点以结构化动作恢复。

前端新增项目入口和运行工作台，以运行 ID 为主要上下文；现有研究页面继续作为阶段详情复用。报告页改为运行版本入口，持续显示真实性与完整度。

## 变更文件

- 后端模型与迁移：`backend/app/models/workbench.py`、`backend/app/models/geo_v1.py`、`backend/alembic/versions/*`。
- 后端合同和 API：`backend/app/schemas/workbench.py`、`backend/app/routers/workbench.py`、`backend/app/main.py`。
- 后端服务：`backend/app/services/workbench/*`，以及现有研究、平台和诊断桥接的最小适配。
- 前端：`frontend/src/api/workbench.js`、项目/运行/对比页面、阶段和来源组件、路由与 store。
- 测试：`backend/tests/{unit,integration,api}/workbench*`、前端 Vitest 测试。
- 文档：README、规格和验证报告。

完整逐步文件与命令见 `docs/plans/2026-07-16-geo-project-workbench.md`。

## 测试和验证

- TDD 覆盖合同、状态机、迁移、API、快速摸底、平台选择、增量影响和诊断适配。
- 前端建立 Vitest 基础，覆盖创建、阶段状态、来源标签、等待授权、报告和版本对比。
- 后端全量回归不得低于现有 103 项。
- 真实浏览器验收新建项目、快速摸底状态流、蔚来报告及证据抽屉。
- 1440×1000、768×1024、375×812 截图与控制台/API 检查。

## 风险和回滚

- **双模型长期并存**：新入口只写统一运行链，旧链只保留兼容读取；README 标记弃用方向。
- **迁移误归类旧数据**：新增外键默认可空，不自动批量关联；用显式导入命令/服务处理参考案例。
- **后台中断**：每阶段持久化状态和幂等键；重启后从未完成检查点恢复。
- **探索结果被误用**：数据库和 UI 同时保存运行类型/基线资格，报告和统计双重过滤。
- **平台挑战**：立即转 `waiting_for_user`，不自动重试绕过。
- **范围膨胀**：触发非目标时更新 Spec/执行契约并重新确认。
- **数据库回滚**：迁移提供 downgrade；操作真实数据库前必须备份，本轮只在临时库验证往返。

## 对抗式评审

最可能的失败是“页面显示已完成，但真实阶段只创建了空记录”。因此完成状态必须由阶段输出和质量门推导，不能由前端按钮直接设置。第二个风险是旧演示数据自动初始化污染新项目；新项目 API 不调用 bootstrap，项目列表按来源分区。第三个风险是增量复用过度；任何范围、时间敏感事实或采样合同变化都必须解释失效，保守重跑优先于静默沿用。

## 实现前一致性检查

- AC-001–AC-003 映射 T001–T004。
- AC-004–AC-006 映射 T005。
- AC-007 映射 T006。
- AC-008–AC-011 映射 T007、T010、T011。
- AC-012 映射 T009–T012。
- AC-013 映射所有测试先行任务及 T012。
- AC-014 映射 T002。
- 非目标没有被实施计划突破；无阻断开放问题。
