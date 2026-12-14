# GEO Agent 工具箱

四个独立的 Skill，分别处理出题、信源分析、写作和图文策划。可以只用其中一个。它们按需读取你提供的材料，无须启动工作台后端。

| 任务 | 入口 | 最少需要 | 输出 |
| --- | --- | --- | --- |
| 设计搜索问题 | [geo-question-design](skills/geo-question-design/SKILL.md) · 1.1.2 | 业务介绍、问卷或用户反馈 | 意图分析、可讨论的候选问题和逐题依据 |
| 核查 AI 回答与来源 | [geo-content-optimization](skills/geo-content-optimization/SKILL.md) · 1.1.18 | 原题、回答、可核对的来源 | 证据与内容缺口，按需提供写作任务卡 |
| 撰写与审稿 | [geo-article-writing](skills/geo-article-writing/SKILL.md) · 1.0.14 | 题目、可信资料和发布要求 | 提纲、正文、证据说明与独立审稿记录 |
| 策划抖音图文 | [geo-douyin-image-post](skills/geo-douyin-image-post/SKILL.md) · 1.0.0 | 读者问题和获准材料，或历史发布记录 | 逐页文案、画面安排和配文，或单独的发布复盘 |

## 使用方法

把需要的技能目录完整复制到工具支持的 Skill 目录，保留其中的相对路径。也可以让助手直接读取对应的 `SKILL.md` 及其引用，再提供当前任务的材料。

例如，假设一家虚构的乐器租赁店提供按月租用和上门取还服务，潜在客户想短期练习，也担心退租费用。可以先试着出题。

> 使用 `geo-question-design`，判断顾客在选择租赁店时需要比较哪些条件。逐题说明依据，标出还需要向店家确认的信息。

取得实际回答后，再将原题、原答和来源交给信源分析 Skill。写稿时可以使用它给出的任务卡，也可以从已核实的材料直接开始。每个项目的知识库、客户偏好和工作记录由使用者独立管理，避免放入通用技能目录。实际发布需另行授权。

出题工具的来源和许可见 [来源说明](skills/geo-question-design/ORIGIN.md)。
