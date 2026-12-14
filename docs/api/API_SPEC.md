
# 04 对话 API
沿用 [鉴权与通用接口](../API.md)。Bearer 登录。GET /api/model 读取 mode 和 ready。POST /api/sessions 传 title、mode、可选 course_id、chapter_id、restricted 布尔值。GET /api/sessions 查本人会话。
GET /api/sessions/{id}/messages?page=1 返回 session、items、more、summary，助手消息的 teaching 包含 goal、phase、strategy、h、d、reply、review、evidence、sources、citations、math、check 等。
POST 同一路径。每次新动作生成 nonce（最多 80 字），网络重放沿用原值。同值异参或处理中 409。兼容未传 nonce 的旧请求，此时无法去重。示例请求按顺序发送。
```json
{"nonce":"a","action":"answer","content":"y=sin(x²)","steps":"先求外层","answer":"cos(x^2)","reason":"复合函数","formula":"","difficulty":""}
{"nonce":"b","action":"hint"}
{"nonce":"c","action":"correct","answer":"2*x*cos(x^2)"}
{"nonce":"d","action":"verify","check":{"op":"left_diff","expr":"abs(x)","answer":"-1","point":0}}
{"nonce":"e","action":"end"}
```
另支持 difficulty（需同名文本）、pause、resume。check 的 op 可选 equal、simplify、diff、integral（答案末尾 +C）、value（可用 piece(0,-x,x)）、root、solve（一次）、limit、left、right、left_diff、right_diff。point 默认 0，整数绝对值不超过 10000。expr 和 answer 各 140 字。仅核验给定式。返回 verified_correct、inconsistency_found、insufficient_conditions、unable_to_determine、unsupported_operation、parse_error、timeout 或 not_called。
201 新教学回复，200 控制或成功重放，400 输入无效，403 限制，404 不可见，409 状态冲突，502 调用失败。

## 05 学习接口
统一前缀 /api/learning，登录 Bearer。通用列表 page 从 1 开始，每页 20 项，返回 items、more。GET 只读。
|路径|请求和结果|
|---|---|
|GET、POST notice|读取记录开关、环境和告知版本。写入 enabled 布尔和 version=notice-1|
|GET events|本人记录，since、until 用 UTC Z，默认近 90 天，跨度至多 366 天。dataset 可筛选|
|POST events|kind、nonce，选填 page、task 或 session。仅允许页面类事件。同键同参返回原 id|
|GET course/{cid}|当前课程已发布知识点和各自最新快照，未计算为 null|
|GET profile/{entry}|本人快照历史及最近 50 条支持事件。全量事件可按时间翻页|
|GET、POST recommend|本人历史。写入 entry 和 nonce 获取建议，已有未处理任务则返回原任务|
|GET、POST recommend/{id}|详情或 action=seen/accepted/later/rejected/started/hint/try/done/abandoned。练习 try、done 传 answer，选填 steps、reason。核验表达式最多 140 字。H0 拒绝提示和预核验|
|GET、POST review/{question}|所属教师和管理员查看知识和用途，提交 entry、purpose、family 追加审核。先确认题目及答案可用|
|GET stats/{cid}|课程负责人或管理员查看日常汇总，管理员另见当前环境最近 30 条快照编号|
|GET、POST rules|管理员查看版本。提交 base、stage、reason 和完整 params。stable 2–30，days 2–stable，errors 2–10，strong 2–5，gap/stale 1–365，idle 30–7200|
|POST replay|管理员提交 snapshot、policy，返回 before、after、cutoff 及比较记录编号。每人每分钟最多 10 次|

400 参数错误，403 未开启或无权，404 资源不可见，409 内容或状态失效，422 参考答案不受支持，429 重算过频，503 产品规则不可用。个人数据不对其他学生开放。
