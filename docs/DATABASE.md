# 数据库与恢复

默认 SQLite 文件由升级命令初始化。0001 为无业务表基线，仅建立 Alembic 版本追踪，健康检查只验证连接。测试使用内存库。
每次修改模型后确认模型已在 app.models 导入，从根目录执行以下流程。审查生成脚本和回滚逻辑，提交迁移与代码。禁止 create_all 或手改生产 schema。

```bash
bash scripts/api.sh db migrate -m "describe change"
bash scripts/api.sh db upgrade
bash scripts/api.sh db current
```

以下仅用于默认本地开发库。先停止服务，在项目根目录执行。优先使用 SQLite 在线备份 API，确保包含 WAL 中已提交的数据。

```bash
mkdir -p data/backups
.venv/bin/python -c 'import sqlite3,time; sqlite3.connect("file:data/learning.sqlite?mode=ro",uri=True).backup(sqlite3.connect("data/backups/"+str(time.time_ns())+".sqlite"))'
```

重置前确认备份存在。将旧文件及日志整体移入新目录，随后执行升级。

```bash
old=$(mktemp -d data/old.XXXXXX) && mv data/learning.sqlite* "$old/" && bash scripts/api.sh db upgrade
```

恢复前同样先停服、备份并移走当前库及日志。将选定的备份复制为 data/learning.sqlite，执行 db current 后执行 db upgrade，检查健康接口。若版本超前需切换到匹配代码。备份不得提交。
未来迁移 PostgreSQL 时另装 psycopg，设置 DATABASE_URL 为 postgresql+psycopg 格式，验证类型、约束、事务和数据转移。修改连接不会自动搬迁数据。

## 02 设计
0002_business.py 在 0001 上新增九表。账号一对多登录、会话和所负责课程。课程下设章节，章节下设题目。会话包含调用与消息，每次调用关联一条用户消息和至多一条成功回复。角色保存为受服务端枚举校验的 JSON 数组。停用保留关联和历史。索引和字段详见 database/DATA_DICTIONARY.md。降级至 0001 会移除全部九表，仅在隔离副本操作。

## 03 新增 0003_knowledge
SQLite 文件与 PRIVATE_DIR 同步备份，先停服务。升级使用原 db upgrade。归档保留文件及审计，降级删除本阶段表，仅限临时库。索引见迁移和数据字典。
```mermaid
erDiagram
course ||--o{ material : owns
material ||--o{ fragment : contains
fragment ||--o{ entry : grounds
entry ||--o{ vertex : supports
entry ||--o{ edge : verifies
vertex ||--o{ edge : endpoints
course ||--o{ record : audits
course ||--o{ search_run : retrieves
course ||--o{ benchmark : labels
```

## 04
当前目标 0004，见 [教学轮次和保留策略](database/DATABASE_DESIGN.md)。
