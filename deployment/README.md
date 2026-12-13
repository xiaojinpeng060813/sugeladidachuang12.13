# 后续部署

预留 Dockerfile、Compose 和 Nginx 配置位置。本阶段仅支持本地开发。部署时由 Nginx 提供 frontend/dist、history 回退到 index.html、同源转发 /api 至生产 WSGI 服务。独立注入密钥、挂载数据卷、在发布时单次执行迁移。上线前必须启用服务端授权、TLS 和脱敏审计。
