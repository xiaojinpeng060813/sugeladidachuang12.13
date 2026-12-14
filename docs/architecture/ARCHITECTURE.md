
# 04 教学数据流
Thread.vue → chat.messages（身份和归属）→ teaching.submit（校验、会话状态条件更新、nonce）→ pending 消息与调用 → 课程检索、数学子进程 → tutor.plan / teach / validate → 发布状态复查 → 同事务提交回复、教学轮次和调用状态。
open → sending → open，open ↔ paused，open → ended。发送中断超过五分钟可用新请求恢复。结束后仅查阅。教学阶段另记澄清、待核查、等待作答、说明理由。未建立掌握度计算。
数学子进程用 -I 启动，白名单 AST 手工构造 SymPy 对象，140 字、70 节点、深度 10、幂至多四处且指数 1–10、禁止嵌套幂，超时 5 秒，Linux 地址空间 384 MiB。限实变量 x、pi、十进制、四则、sin/cos/exp/abs。含未知参数、分母定义域、不可导点等从严处理。等价靠符号化简，抽样只用于发现反例。未提供任意代码执行或一般证明。
[整体架构](../ARCHITECTURE.md)

## 05 教学证据
Tracking.vue → notice / events。教学提交和回复在各自业务事务内写事件。题目审核使用新增的 approval，课程知识和图谱仍以 03 发布过滤为准。services/profile.py 以事件为依据写 evidence，按截止时间生成 snapshot。services/recommend.py 从画像、先修关系和题审生成任务，练习提交由现有数学子进程核验，追加证据、完成事件和新快照。重算结果独立保存。同步处理适合小规模试用，大规模批量任务尚未启用。

## 06 受控实验
auth.authenticate → assessments.restrict → 项目归属或身份映射 → 方案与时间窗校验 → sitting + study_trace → learning_event → study_evidence 调用 profile.project → 快照与题序后续记录。研究 POST 对项目行加锁，SQLite 用同值更新取得写锁。测评同步调用受限数学子进程。extracts 仅遍历关联事件，使用字段白名单、内存压缩、摘要及定时失效。下载重新校验权限。禁止将日常历史按账号自动迁入研究。
