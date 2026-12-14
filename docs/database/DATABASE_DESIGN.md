
# 04 迁移
备份方法见 [数据库](../DATABASE.md)。停服后执行 bash scripts/api.sh db upgrade，db current 核对 0004。SQLite 批量改 conversation，保留历史行并默认普通模式。新增 teaching_turn，内容见 [字典](DATA_DICTIONARY.md)。仅隔离测试库可演练 db downgrade 0003，该操作删除教学证据和课程绑定。生产回退应恢复备份。
学生原文和修正均敏感，按会话所有者隔离。结束只锁定会话，不删除。尚无自动删除、归档、研究授权或销毁机制。正式采集前约定期限、撤回与脱敏流程。

## 05 · 0005_learning
仅新增表，初始规则由迁移写入。旧轮次不追溯授权。不得在业务库运行 downgrade 0004，它会移除本阶段数据。
```mermaid
erDiagram
account ||--o{ notice : chooses
account ||--o{ learning_event : owns
teaching_turn o|--o{ learning_event : produces
learning_event ||--o| evidence : supports
entry ||--o{ approval : binds
question ||--o{ approval : reviewed
policy ||--o{ snapshot : computes
evidence }o--o{ snapshot : "JSON IDs"
snapshot ||--o{ recommendation : informs
approval o|--o{ recommendation : permits
recommendation o|--o{ learning_event : tracks
```
退出仅撤销登录，停采不删除历史。事件不提供原地修改接口。更正需审计、追加修订并重算，自动修订和删除流程待建设。正式采集前确认授权、保留期、退出和销毁流程。

## 06 增量 0006
```mermaid
erDiagram
account ||--o{ study : owns
study ||--|{ protocol : versions
policy ||--o{ protocol : freezes
study ||--o{ subject : invites
subject ||--|| identity_link : maps
account ||--o{ identity_link : links
subject ||--o{ sitting : attempts
sitting ||--o{ study_trace : collects
learning_event ||--o| study_trace : references
study ||--o{ study_log : audits
study_log ||--o{ finding : detects
study ||--o{ extract : exports
```
新增九表。禁改 0001–0005。升级前停服做一致备份。回退优先恢复备份，downgrade 会丢失新增表，且关联学习数据可能留在旧表，不能作为正式数据清除手段。
