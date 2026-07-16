# GEO 项目工作台阶段验证记录

日期：2026-07-16

## 已验证范围

- 最低信息创建长期品牌项目与版本化快速摸底运行。
- 八阶段运行状态、人工检查点和来源标识。
- 项目主页、不可覆盖的历史版本、深度/增量新版本入口。
- 增量影响预览返回受影响阶段、原因和可复用阶段。
- 增量运行持久化每个阶段的 `reused / invalidated / unavailable` 决策，子运行继承完整输入快照。
- 任意品牌可导入 `live_web_research / public_web_research` 研究包；所有事实和竞品证据引用必须指向包内来源。
- 研究门槛不足时公开研究和综合阶段保持 `partial`，AI 采样不推进。
- 浏览器采样资产持久化 `exploration / formal_baseline` 角色；探索样本不进入正式基线口径。
- 登录挑战可恢复；报告批准后运行转为 `completed`，写 API 返回 409。
- 蔚来公开参考案例在系统内展示完整审计正文、来源、许可、采集时间与完整性限制。
- 工作台不再自动初始化演示或参考数据。

## 真实性边界

- `live_web_research` 在当前工作台表示本次实时研究任务；新建运行初始为 `pending`，不能视作研究已经执行。
- 蔚来案例固定为 `reference_import`，不是当前实时结果。
- 蔚来案例包含 19 个前置研究信源、20 个有效 AI 样本、199 次引用观察、76 个规范化页面、775 条声明和 570 条待复核声明—来源边。
- 案例只有 76 个网页可见摘要、0 个完整正文，因此声明支持关系仍是预诊断。

## 自动验证

- 后端全量：133 passed（通用研究导入后）；终态保护与采样角色加入后的最终结果见收敛命令记录。
- 前端：8 passed。
- 前端生产构建：通过；保留现有大 chunk 警告。
- `npm audit --omit=dev --audit-level=high`：0 vulnerabilities。
- GitHub：`https://github.com/hd2yao/geo-intelligence-workbench`，`PUBLIC`，默认分支 `main`。
- 敏感信息扫描：未发现已提交私钥或真实 token；命中项均为既有 `api_key` 字段/环境变量引用。

## 浏览器验收

- 案例页：1440、768、375 三档 `scrollWidth == innerWidth`。
- 项目主页：375 档 `scrollWidth == innerWidth`。
- 版本对比页：1440、768、375 三档无页面级横向滚动。
- 真实研究导入页：1440、768、375 三档无页面级横向滚动。
- 控制台：0 error、0 warning。
- 截图位于 `output/playwright/case-report-final-*.png` 和 `output/playwright/project-home-final-375.png`。
- 基础无障碍：表单控件有原生 label/可访问名称，按钮可键盘操作，焦点顺序与视觉顺序一致，状态同时使用文字而非只依赖颜色。

## 已知非阻断项

- Vite 仍提示主 chunk 超过 500 kB；页面已按路由懒加载，本阶段未为消除告警重构既有 Element Plus/图表依赖。
- Pydantic V2 与 `datetime.utcnow()` 产生既有弃用警告，不影响本阶段行为或迁移结果，后续可独立清理。

## AC-001–AC-014 完成矩阵

- AC-001/002：最低信息项目、三类不可覆盖运行、父版本和输入快照由工作台 API 测试覆盖。
- AC-003：八阶段、Request ID、检查点、恢复、报告批准和 completed 终态写保护由 API 与状态机测试覆盖。
- AC-004/005：4 个探索 Prompt、严格平台选择、无平台等待和真实研究包质量门由 reconnaissance 单元/API 测试覆盖。
- AC-006：`experiments_v1.sample_role` 迁移与资产回链测试证明探索/正式基线隔离。
- AC-007：影响预览、`EvidenceReuse` 持久化和版本对比页共同证明增量解释与旧版本保留。
- AC-008：研究、Prompt、Experiment、InsightReport 的 `analysis_run_id` 回链及既有诊断全量回归通过。
- AC-009/010：运行来源数组、研究包采集时间、partial 门槛、失败样本规则及各来源徽标持续展示。
- AC-011：蔚来报告显示 commit/许可、19/20/199/78/76/32/775/570、0 正文与待复核边界。
- AC-012：项目、运行、案例、版本对比和研究导入均完成 1440/768/375 验收，无页面级横向滚动。
- AC-013：行为测试先行；最终后端、前端、构建、依赖审计和浏览器控制台验证通过。
- AC-014：Alembic 空库升至 head，再降至 `20260715_0003`；工作台表、回链列和 `sample_role` 均验证可回滚。
