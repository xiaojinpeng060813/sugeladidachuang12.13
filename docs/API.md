# API 契约

公开健康接口为 GET /api/health，无需身份和输入。数据库执行 SELECT 1 成功返回 HTTP 200 和 `{"status":"ok"}`。数据库异常返回 503。该状态不代表会话、模型、权限或数据已就绪。

错误统一返回 JSON，如 `{"error":"Not Found"}`。保留 404、405 等 HTTP 状态，未知异常返回通用 500。后续写接口只接受约定的 Content-Type，显式校验必填、类型、长度、枚举与未知字段，非法输入使用 400，类型不支持用 415，校验通过后在服务层执行权限和资源归属校验。

开发日志输出至标准错误，默认 INFO。保留请求方法、状态及异常类别，禁止记录密钥、身份、完整题目、提示词和模型原文，查询字符串中不得传敏感信息。前端读请求超时 6 秒，带请求体的写操作 75 秒，流式对话需单独处理取消和超时。

## 02 接口规范

前缀 /api。写请求为 JSON。除注册、登录、健康外均需 Authorization 头，值为 Bearer 加空格和登录返回的 token。成功默认 200，列表为 {items,more}，page 从 1 起，每页 20，最大页号 100000。对象含 id、created（UTC）及下列业务字段。错误如 {"error":"Forbidden"}。400 校验错误，401 未登录或过期，403 禁止，404 无记录或隐藏归属，409 唯一性、会话占用或模式冲突，413 超 64 KiB，415 非 JSON，502 模型失败。未知字段在注册、资料和资源写入时拒绝。

|路径|方法、权限和输入|结果|
|---|---|---|
|/register|POST 公开 username,password,name 可选，规则见 README|201 公开账号字段 username,name,roles,active|
|/login|POST 公开 username,password|user 公开字段和 token|
|/me|GET 本人，PATCH 仅 name 1–40 字|本人公开字段|
|/logout|POST 本人|ok 为 true，当前凭证撤销|
|/users|GET 管理员|账号分页|
|/users/{id}|PATCH 管理员，禁止改自己，active 布尔或 roles 非空数组，student/teacher/admin/researcher|更新账号，撤销目标登录并审计|
|/courses|GET 登录，POST 教师或管理员|name 1–120，code 1–32 唯一，description 可选 ≤4000，teacher 可空，由管理员指定或默认创建教师|
|/chapters|GET 登录，POST 授权维护者|course_id、name 1–120、position 正整数、description 可选|
|/questions|GET 登录，POST 授权维护者|chapter_id、name 题干 1–6000、kind 1–40、answer 和 explanation 各 ≤4000 可选|
|/sessions|GET 本人，POST title 1–80、mode 与服务一致|会话分页或 201 会话，含 title,mode,status,updated|
|/sessions/{id}/messages|GET 本人，POST content 1–6000|GET 含 session 和分页，最新页内升序，每项 role,content,kind,mode,status,invocation_id。POST 201 返回 ok，失败如 {"error":"timeout"}|
|/model|GET 登录|mode,ready 仅指配置|
|/logs|GET 管理员|调用记录分页，字段见数据字典|

三个教学资源均支持 GET /资源/{id} 和 PATCH /资源/{id}。创建返回 201，更新返回对象，active 默认 true，设 false 停用，父级不可换。默认只读启用链，隐藏教师 ID、答案和解析。manage=1 仅管理员或所属教师查看管理字段及停用项。q 按名称或题干子串搜索，course_id 和 chapter_id 按适用范围过滤。

示例（示意 ID 和时间，不是种子数据）
```
PATCH /api/me
{"name":"演示同学"}
200
{"id":7,"created":"2026-12-13T00:00:00Z","name":"演示同学","username":"demo_07","active":true,"roles":["student"]}

POST /api/sessions/3/messages
{"content":"求 $x^2$ 的导数"}
201
{"ok":true}
```

## 03 前缀 /api/kb/{课程ID}
沿用 Bearer。读者为启用公共课程的已登录账号，维护者限管理员及课程负责教师。GET 根路径返回 items、vertices、edges、paths；?manage=1 限维护者，附 docs、chunks、candidates、history、runs、benchmarks 及枚举。GET /file/{资料ID} 为维护者附件下载。

以下为 POST，除 search 对读者开放外均限维护者。默认返回 200，新增资料 201。状态 409 表示重复或版本冲突，412 服务或授权不足，415 文件不符，422 条件不齐、演示发布或先修环，502 外部失败。

|路径|输入及结果|
|---|---|
|/upload|multipart file、rights=yes、source、可选 chapter 和 demo=yes → id|
|/parse/{id}、/archive/{id}|空对象 → status 或 ok|
|/extract|fragment、consent=true → 候选 id|
|/entry|fragment、data（名称、类型、内容、来源类型必填，其余见 fields），修订带 id、version → id|
|/review|id、version、status、reason → id|
|/graph|edge 布尔、entry_id、kind、status、notes、节点 label 或关系 start/end，修订带 id、version → id|
|/index|consent=true 或 reset=true → count|
|/search|q 1–500，chapter 可选，mode 关键词/混合/语义，k 1–30 → id、mode、error、results、related|
|/evaluate|q、可选 chapter、labels 相关 ID 数组创建标注；id、k、mode 执行返回检索及 metrics；run 检索 ID、judgments 布尔字典登记人工核验|

示例请求 POST /api/kb/1/search，JSON 为 `{"q":"连续","mode":"混合","k":5}`。未配向量且未命中时 mode 为关键词降级，error 为语义服务未配置，results 为空数组。

## 04
[对话、修正、核验与会话控制](api/API_SPEC.md) 取代旧消息接口说明，旧 content 请求仍可用。
