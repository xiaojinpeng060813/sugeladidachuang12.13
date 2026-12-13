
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
