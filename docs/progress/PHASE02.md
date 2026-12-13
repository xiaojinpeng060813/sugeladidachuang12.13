# 第 02 阶段追踪

F/B/D/P 分别为前端、后端、数据库、权限。I = IMPLEMENTED，T = TESTED，M = MOCK_TESTED，E = PENDING_EXTERNAL，R = PENDING_REVIEW，N = NOT_STARTED。横线表示不适用。实现文件分别位于 frontend/src/pages 和 backend/app/api，表在 models/__init__.py，接口均加 /api。以下均属 02，未获人工 ACCEPTED。仅真实模型需外部凭证与计费授权。

|功能和页面|实现 / API|数据表|F/B/D/P|验证与状态|人工审核|
|---|---|---|---|---|---|
|注册登录登出、恢复 /register /login|Account、App、auth /register /login /logout /me|account login|T/T/T/T|test_auth、student registration T|R 上线策略|
|资料 /settings|Account、auth /me|account|I/T/T/T|test_auth T，表单手测待做|R|
|多角色和账号 /admin/users /admin/roles|Desk、auth /users|account audit login|I/T/T/T|test_scope T|R 权限矩阵|
|教师管理和管理工作台 /admin|Desk、Nav、main /model|account|T/I/T/T|navigation、test_scope T|R|
|课程章节 /courses /chapters /admin/courses|Library、library /courses /chapters|course chapter|T/T/T/T|manage library、test_scope T|R 教师分配|
|题库 /practice /admin/questions|Library、library /questions|question|T/T/T/T|分页、停用、隐藏答案 T|R 题目可见性|
|会话与消息 /chat /history|Thread、Desk、chat /sessions /sessions/{id}/messages|conversation message|T/T/T/T|test_history、student registration T|R 数据保留|
|公式输入、落库与回显 /chat|Chat、MathText、chat 消息接口|message|T/T/T/T|行内、独立、非法、文本转义 T|R 复杂公式|
|模拟模式和调用记录 /admin/logs|Desk、chat /logs /model|invocation|I/M/T/T|test_history M|R 日志留存|
|真实模式 /admin/models|Desk、services/ai.py /model|invocation|I/M/I/I|两协议替身 M，真实 E|R 供应商与费用|
|未接入页面|Module、Profile 详见 PAGES.md|—|I/N/—/I|导航 T，业务 N|03–07|

本地验证覆盖多轮存储和错误状态。管理员页面浏览通过，未逐项自动点击角色修改、教师指派或资料保存。研究角色仅有受保护入口。剩余项见 KNOWN_ISSUES。
