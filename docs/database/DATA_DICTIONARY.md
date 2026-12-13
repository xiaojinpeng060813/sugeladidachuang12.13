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
