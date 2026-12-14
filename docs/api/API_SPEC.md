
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

## 06 项目与测评
共同前缀 /api，Bearer 登录，JSON，UTC 时间以 Z 结尾。R 为有 researcher 角色的创建者，S 为本人映射的纯学生账号，研究角色无权管理其他人的项目。读请求除审计外可重试。成功默认 200，错误返回 error 名称。400 参数、401 未登录、403 越权或条件不允许、404 资源不可见、409 状态/版本/唯一冲突、410 超窗或文件失效、413 超限、422 题目/名单/分层不可用、500 生成失败、503 策略不可用。均为本地同步处理，不访问付费模型。除指明的批处理外均为单项目或本人操作。

|方法与路径|权限和输入|响应与重试|
|---|---|---|
|GET /studies|researcher|items 仅本人项目摘要 id、name、course_id、version、dataset、state、locked、created、updated|
|GET /studies/pool/{cid}|researcher，活跃课|items 研究题编号、题组、审核编号、指纹及知识版本，不返回答案|
|POST /studies|researcher，course、config、dataset 默认 synthetic，research 限 live|201 项目摘要，不自动重试|
|GET /studies/{id}|R|摘要、next、versions、subjects（化名、同意、进度、组别、延迟安排）、audit 最近200条、issues、jobs，写查阅日志|
|POST /studies/{id}/manage|R，version、action、reason 及下述操作字段|项目摘要。版本不符拒绝，批量邀请去重，分组不可重复，其他动作先查询状态再重试|
|GET /my-studies|登录本人|items 仅本人项目说明、同意版本、stage、progress、window、status，不返回待考题干|
|POST /my-studies/{id}|S，version、action，测评带 stage|开始返回 questions、answers、deadline、h、knowledge、adaptive，帮助返回 reply、h、d，其余返回当前进度。提交逐题本地核验，每阶段最多20题|
|POST /studies/{id}/quality|R，空对象全项目批查，或 issue、note|run、count 或 ok，每次追加检查或备注审计|
|GET /studies/{id}/dictionary|R|tables、fields、required，变量释义及类型|
|POST /studies/{id}/extract|R，table、fields 数组、format、page、start/end 可空、synthetic、preview、purpose|默认预览 rows 前3行、dictionary、filters、more。preview=false 需用途，批量500行，返回 id、state、digest。重复生成独立任务，失败无下载。状态通过项目详情 jobs 查询|
|GET /studies/{id}/file/{job}|R 且任务创建者，15分钟内|ZIP 二进制，重复下载均审计|

config 必填 name、description、goal、retention、form、consent、design、start、end、method、missing、arms、stages。可选 notes、delayHours、cuts。method 取随机/分层/人工/导入，missing 取单列/阻止。分层指定递增整数切点 1–99。arms 为 1–12 项 {name,h,content?,adaptive?,knowledge?}，h 为服务端允许的 0–5。stages 按前测、干预、后测、延迟测试键配置 {ids,minutes,start,end}，每阶段 1–20 题、1–1440 分钟。干预必需，分层或自适应须前测。

manage.action 取 next 中的状态名或锁定、编辑/新版本（config）、纳入（users 最多200个账号）、分组（人工/导入附 assign 化名到条件名映射）、调整（code、arm）、记录缺席（code）。审批依据写 reason，不能用测试说明冒充真实审批。

参与动作包含已同意、未同意、撤回（可附 reason）、开始（含恢复）、暂停/保存/提交（answers 为题号字符串到表达式，每题至多500字符）、提示/解析/知识（question 为整数）。相同同意和撤回幂等，重复开始返回原进度，草稿仅追记变化，重复提交不覆盖，不自动重试帮助。撤回可在项目结束后执行。调用示例和错误测试见 backend/tests/test_research.py。
