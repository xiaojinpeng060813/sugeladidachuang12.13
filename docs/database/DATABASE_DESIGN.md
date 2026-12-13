
# 04 迁移
备份方法见 [数据库](../DATABASE.md)。停服后执行 bash scripts/api.sh db upgrade，db current 核对 0004。SQLite 批量改 conversation，保留历史行并默认普通模式。新增 teaching_turn，内容见 [字典](DATA_DICTIONARY.md)。仅隔离测试库可演练 db downgrade 0003，该操作删除教学证据和课程绑定。生产回退应恢复备份。
学生原文和修正均敏感，按会话所有者隔离。结束只锁定会话，不删除。尚无自动删除、归档、研究授权或销毁机制。正式采集前约定期限、撤回与脱敏流程。
