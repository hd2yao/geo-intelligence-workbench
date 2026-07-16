# GEO 项目工作台与真实任务闭环任务拆分

- [ ] **T001 项目与运行合同**
  - 映射：AC-001、AC-002
  - 验收：最低信息项目、三种运行类型、父版本和输入快照可持久化。
  - 验证：`tests/unit/workbench/test_contracts.py`。

- [ ] **T002 数据库迁移与回滚**
  - 映射：AC-002、AC-014
  - 验收：空库升级、旧库兼容、临时库升降级往返通过。
  - 验证：`tests/integration/test_workbench_migration.py`、Alembic 往返。

- [ ] **T003 状态机与人工检查点**
  - 映射：AC-003、AC-005
  - 验收：合法迁移、等待用户、挑战暂停、幂等继续和只读终态成立。
  - 验证：`tests/unit/workbench/test_state_machine.py`、`test_checkpoints.py`。

- [ ] **T004 项目与运行 API**
  - 映射：AC-001–AC-003、AC-009
  - 验收：创建/更新项目、创建/读取运行、处理检查点、历史版本接口可用。
  - 验证：`tests/api/test_workbench.py`。

- [ ] **T005 快速摸底编排**
  - 映射：AC-004–AC-006、AC-010
  - 验收：真实研究、范围草案、3–5 个探索 Prompt、智能单平台选择和无平台等待成立。
  - 验证：`test_reconnaissance.py`、`test_workbench_reconnaissance.py`。

- [ ] **T006 增量影响与证据复用**
  - 映射：AC-007
  - 验收：更新创建新版本，受影响阶段和复用/失效原因可解释。
  - 验证：`test_impact_analysis.py`、`test_workbench_incremental.py`。

- [ ] **T007 诊断与真实报告适配**
  - 映射：AC-008–AC-011
  - 验收：运行资产回链诊断核心；探索、参考、演示和真实基线口径隔离；蔚来报告完整接入。
  - 验证：`test_workbench_diagnostic.py`、`test_workbench_reports.py` 和既有诊断套件。

- [ ] **T008 前端测试与 API 基础**
  - 映射：AC-013
  - 验收：Vitest/Vue Test Utils 可运行，工作台 API 封装有自动测试。
  - 验证：`npm run test -- --run`、`npm run build`。

- [ ] **T009 项目列表与引导创建**
  - 映射：AC-001、AC-009、AC-010、AC-012
  - 验收：最低信息创建可用，真实/参考/演示分区，移动端无关键阻断。
  - 验证：组件测试和 375/768/1440 浏览器验收。

- [ ] **T010 项目首页与运行工作台**
  - 映射：AC-003–AC-005、AC-009、AC-012
  - 验收：阶段、检查点、真实性、阻塞和恢复入口可见且行为正确。
  - 验证：`AnalysisRun.test.js` 和真实浏览器状态流。

- [ ] **T011 报告与版本对比**
  - 映射：AC-006–AC-012
  - 验收：报告口径正确、蔚来证据可下钻、版本变化可解释。
  - 验证：报告/对比组件测试和多视口截图。

- [ ] **T012 全量收敛验证**
  - 映射：AC-001–AC-014
  - 验收：全量测试、构建、浏览器、控制台、API、迁移、敏感信息和 focused diff 检查完成。
  - 验证：中文验证报告与验收截图。
