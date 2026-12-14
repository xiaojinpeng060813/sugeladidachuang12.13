# 02 数据字典

所有表有整数主键 id 和 UTC created。下列关联为整数外键且有索引，除标注可空之外均非空。时间以 UTC 记录，API 长度约束见 ../API.md。

|表|字段、约束|
|---|---|
|account|username 字符串唯一且小写，name 显示名，password_hash 文本，roles JSON 数组，active 布尔，updated 时间|
|login|account_id → account，digest 唯一 SHA256 摘要，expires 过期时间|
|audit|actor、target → account，action JSON 记录提交的角色或状态|
|course|teacher → account 可空，code 字符串唯一，name 名称，description 简介，active，updated|
|chapter|course_id → course，position 整数，name，description，active，updated|
|question|chapter_id → chapter，name 题干，kind 题型，answer、explanation 文本，active，updated|
|conversation|account_id → account，title，mode，status open/sending，updated 带索引，表示最近活动|
|invocation|conversation_id → conversation，provider、model、task、version、mode、status，error 分类、ended 时间、latency_ms 整数、input_tokens 和 output_tokens 大整数均可空|
|message|conversation_id → conversation，invocation_id → invocation，role user/assistant，content 文本，kind text_latex，mode，status pending/failed/ok，按 id 定序|

模式 mock/real。费用无可信来源，不存估算。模拟记录不可用于正式研究。

## 03 新表
除 fragment 外均含 course_id 和 actor 外键。material、entry、vertex、edge、benchmark 共享 active、updated、version、status、data JSON。外键及状态建索引。记录 ID 与创建时间沿用 Base。

|表|扩展字段与约束|
|---|---|
|material|每版本一行，name 与 version 同课唯一，digest 同课唯一，storage 唯一，chapter_id 可空，demo、error，data 存授权、来源、MIME、大小、解析版本和缺页|
|fragment|material_id 与 position 联合唯一，content、digest、locator 含位置/偏移/标题，searchable 为发布必要条件|
|entry|fragment_id、generated、data 结构化知识、vector 可空含模型与单位向量、index_state|
|vertex / edge|entry_id 依据，节点名和备注在 data，边 start/end 指向节点，kind 关系类型|
|record|kind、subject 索引，按类别指向知识、资料、片段、图谱或评估，data 为版本快照或任务审计|
|search_run|summary 查询哈希，data 含过滤、排序、来源、配置、错误|
|benchmark|query 查询文本，data 保存章节、人工相关 ID；运行与核验见 record|

## 0004
conversation 新增 course_id、chapter_id 可空外键与 restricted 非空布尔。账号由 account_id 关联。自由题暂不绑定题库任务。
teaching_turn 含 id、created、updated、conversation_id、nonce（会话内唯一）、action、submission（各字段原文）、result（结构化快照）。student_id 和 assistant_id 引用 message，非用户 ID。invocation_id 唯一关联模型、用量、版本和错误，控制动作允许空关联。
result 保存 problem、goal、strategy、phase、h/d、prior_help、requested、after_prompt、correction、steps、facts、issues、sufficient、clarify、review、advance、knowledge、retrieval、sources、citations、math、check、mode、rules、prompt 等。控制、拒绝和失败结果仅存适用字段。model_proposal 仅内部审计。

## 0005
沿用 Base.id 与 created UTC。owner/actor 指向账号。外键有索引，事件按 owner+created+id 查询并约束 owner+nonce 唯一。
- notice 保存 enabled 和告知 version。policy 保存 params、actor、reason、stage、locked 预留。id 为参数版本，created 为发布时刻。
- approval 追加 question_id、entry_id、审核人、purpose、题组 family、题目 fingerprint、知识版本。最新审核有效。
- learning_event、evidence、snapshot、recommendation 共用 owner、dataset、course_id、entry_id。事件关联见 research/EVENT_DICTIONARY.md。evidence.event_id 唯一，data 保存六维证据。
- snapshot 保存 previous、policy_id、cutoff、state、replay、actor 和 data 内的事件、证据、解释与时间估计。最新非 replay 行即当前快照。
- recommendation 的 approval_id 可空，snapshot_id 为输入，after_id 为完成后快照，basis 存依据与提示上限，kind、reason、state、due、policy_id、result 存类别、理由、进度、建议时间、版本和结果。

## 06 · 主键 id 与 UTC created 沿用 Base，外键建索引
- study.owner/course_id、dataset、state、version、locked、updated。protocol 按 study_id+version 唯一，policy_id 指向固定规则，config 存阶段、条件、题审及工具版本，actor/reason 记录变更。
- subject.code 唯一化名，version、dataset、consent、agreed、withdrawn、included、arm、updated 表示归属和状态。identity_link.subject_id 唯一，study_id+account_id 唯一。
- sitting.subject_id+stage 唯一。deadline、finished、gap、state、answers 和 grades 分别为截止、实际提交、间隔秒、进度、按题草稿和核验。study_trace.event_id 唯一关联 sitting_id。learning_event.meta 保存版本、题审、条件及事件特有修订、回复或快照引用，原文受限。
- study_log 的 actor 或 subject_id 区分角色，action、version、detail 记录批准、同意、分配输入输出、调整和访问。finding.run 指向核查日志，rule、issue、ref、note 表示规则、异常、关联、处理意见，非空为已备注。
- extract 按项目和 actor 限定，filters、purpose、state、expires、digest、payload 对应筛选、用途、状态、截止、SHA-256 和受限 ZIP。研究 evidence、snapshot、recommendation 按 study:项目号隔离。
