# 数据库迁移

- 新建/升级数据库：`.venv/bin/alembic upgrade head`
- 查看版本：`.venv/bin/alembic current`
- 临时数据库回退：`.venv/bin/alembic downgrade -1`
- 指定其他数据库：设置 `ALEMBIC_DATABASE_URL`，不要把带凭据的 URL 写入仓库。

初始迁移可识别旧版已存在的表并补齐缺失表，以及 `check_tasks.engine_ids`、`check_tasks.max_questions` 两个旧增量字段。对真实数据库操作前仍必须备份。

