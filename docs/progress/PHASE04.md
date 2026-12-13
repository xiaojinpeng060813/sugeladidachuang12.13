# 04 实施清单
1. 复核 92aa916、原测试和权限，隔离库验证 0003 → 0004。
2. 复用会话、调用日志，新增教学轮次和请求去重，用历史恢复测试验收。
3. 限制数学语法和进程资源，验证边界、条件、解析失败。
4. 规则、结构化候选、已发布检索和引用，覆盖双案例、冲突和越权。
5. 接入 Thread，浏览器验证提示、修正、暂停、恢复、总结。
6. 回归、文档和归档，区分模拟、待外部和待审核。

## 交付矩阵
前六步已在隔离环境实施。下表区分本地通过、测试替身与人工验收。T = frontend/src/pages/Thread.vue，M = /api/sessions/{id}/messages，R = teaching_turn (0004)，S = socratic-1，— 表示无此依赖。后端用例见 backend/tests/test_teaching.py。

|编号与要求|前端|服务/API|实体|版本|检索|数学|用例|状态|人工审核|外部依赖|05 接口|
|---|---|---|---|---|---|---|---|---|---|---|---|
|04.01 会话、不可覆盖修正、幂等|T/历史|M submit|R/message|S|可选|可选|test_dialog|TESTED|隐私|—|首答与修正|
|04.02 暂停、恢复、总结|T|M controls|conversation/R|S|—|—|teaching.spec|TESTED|—|—|最高帮助|
|04.03 H0–5 与 D1–5|T|tutor.plan|R|S|—|diff|test_dialog、test_directions_and_levels|TESTED|难度校准|—|h/d|
|04.04 JSON、16 类候选和冲突|T|teach/validate|R/invocation|S|候选 ID|冲突|test_schema、test_guardrails|MOCK_TESTED|推测合理性|模型|review|
|04.05 发布、失效和降级|T 依据|search/public|search_run/R|S|关键词与图谱|—|test_reference、test_direction、test_kb|TESTED|语义相关性|向量可选|知识版本|
|04.06 真实模型引用|T 依据|ai.complete|R|S|候选|—|test_reference 用替身|PENDING_EXTERNAL|引用质量|授权模型|citations|
|04.07 受限语法和七状态|T 核验|math_worker|R|S|—|SymPy 1.14|test_math、test_timeout|TESTED|数学边界|—|check/math|
|04.08 连续与可导|T|plan|R|S|可选|左右导数|test_direction、test_math|PENDING_REVIEW|教师审核|授权资料|方向证据|
|04.09 复合求导|T|math_request|R|S|可选|diff|test_dialog、teaching.spec|PENDING_REVIEW|教师审核|—|after_prompt|
|04.10 受限模式与归属|T|mine/cap|R|S|禁用|禁用|test_guardrails、test_dialog|TESTED|实验边界|—|排除违规请求|
|04.11 真实教学效果|Chat|ai.complete|invocation|S|课程|可选|未实测|PENDING_EXTERNAL|教师评估|授权供应商|隔离模拟|
|04.12 学习画像和推荐|Profile|待建|待建|—|—|—|未运行|NOT_STARTED|研究审核|授权|05 实施|
