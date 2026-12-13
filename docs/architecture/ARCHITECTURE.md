
# 04 教学数据流
Thread.vue → chat.messages（身份和归属）→ teaching.submit（校验、会话状态条件更新、nonce）→ pending 消息与调用 → 课程检索、数学子进程 → tutor.plan / teach / validate → 发布状态复查 → 同事务提交回复、教学轮次和调用状态。
open → sending → open，open ↔ paused，open → ended。发送中断超过五分钟可用新请求恢复。结束后仅查阅。教学阶段另记澄清、待核查、等待作答、说明理由。未建立掌握度计算。
数学子进程用 -I 启动，白名单 AST 手工构造 SymPy 对象，140 字、70 节点、深度 10、幂至多四处且指数 1–10、禁止嵌套幂，超时 5 秒，Linux 地址空间 384 MiB。限实变量 x、pi、十进制、四则、sin/cos/exp/abs。含未知参数、分母定义域、不可导点等从严处理。等价靠符号化简，抽样只用于发现反例。未提供任意代码执行或一般证明。
[整体架构](../ARCHITECTURE.md)
