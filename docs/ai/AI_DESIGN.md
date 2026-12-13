# 统一对话服务

services/ai.py 的 complete(messages, mode) 返回 Reply(text, inputs, outputs)，只发送至多 12 条成功历史和当前消息。无身份字段，无隐藏推理请求或存储。后续 stream(messages, mode) 拟返回文本增量和最终用量，本阶段仅同步。

根目录 .env 由服务端加载，修改后重启。APP_ENV=development 可使用默认 AI_MODE=mock。生产设 APP_ENV=production 禁用模拟。真实调用需 AI_MODE=real、AI_KEY、AI_MODEL、AI_BASE_URL（可信 HTTPS 接口根，如含 /v1）和 AI_PROVIDER。openai-compatible 追加 /chat/completions，Bearer 认证，可选 AI_MAX_TOKENS 仅用于支持 max_tokens 的模型。anthropic 追加 /messages，使用 x-api-key 和版本头，默认上限 1024。AI_TIMEOUT 默认 15 秒，套接字限制 1–30 秒。仅 HTTP 429/503 重试一次。失败记录类别，不落供应商原始错误。真实发送可能计费，配置前确认授权。无自动连接测试。

调用前提交 pending 消息，成功后同时保存回复和日志，失败保留失败消息。会话绑定模式，切换需新建。发送锁超 5 分钟后可由下次发送恢复。仅记录供应商返回的非负整数用量，未知为 null，费用未知。模拟仅开发测试，正式研究须排除 mock 和演示用户。服务器配置与调用日志仅向管理员展示相应管理界面。
