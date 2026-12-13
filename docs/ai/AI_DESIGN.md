# 统一对话服务

services/ai.py 的 complete(messages, mode) 返回 Reply(text, inputs, outputs)，只发送至多 12 条成功历史和当前消息。无身份字段，无隐藏推理请求或存储。后续 stream(messages, mode) 拟返回文本增量和最终用量，本阶段仅同步。

根目录 .env 由服务端加载，修改后重启。APP_ENV=development 可使用默认 AI_MODE=mock。生产设 APP_ENV=production 禁用模拟。真实调用需 AI_MODE=real、AI_KEY、AI_MODEL、AI_BASE_URL（可信 HTTPS 接口根，如含 /v1）和 AI_PROVIDER。openai-compatible 追加 /chat/completions，Bearer 认证，可选 AI_MAX_TOKENS 仅用于支持 max_tokens 的模型。anthropic 追加 /messages，使用 x-api-key 和版本头，默认上限 1024。AI_TIMEOUT 默认 15 秒，套接字限制 1–30 秒。仅 HTTP 429/503 重试一次。失败记录类别，不落供应商原始错误。真实发送可能计费，配置前确认授权。无自动连接测试。

调用前提交 pending 消息，成功后同时保存回复和日志，失败保留失败消息。会话绑定模式，切换需新建。发送锁超 5 分钟后可由下次发送恢复。仅记录供应商返回的非负整数用量，未知为 null，费用未知。模拟仅开发测试，正式研究须排除 mock 和演示用户。服务器配置与调用日志仅向管理员展示相应管理界面。

## 03
抽取使用原 complete，单次只送选中片段，服务端绑定来源，拒绝未知字段及错误类型。内容为不可信数据，模型输出不得直接发布。记录在 record，独立于会话。无密钥时使用人工录入。
向量仅在负责人批准后设置 EMBED_ENABLED=yes，EMBED_PROVIDER=compatible 或 ollama，EMBED_URL 为完整 HTTPS 路径或 http://127.0.0.1:11434/api/embed，设置 EMBED_MODEL、EMBED_VERSION、EMBED_DIM，有需要再设服务端 EMBED_KEY。索引只传名称和内容，每批 EMBED_BATCH 默认 4 上限 16，已缓存跳过。配置开启且索引就绪后混合/语义请求会发送查询并可能计费，超时 10 秒，429/503 重试一次。没有自动批量任务。OCR 未接入。
