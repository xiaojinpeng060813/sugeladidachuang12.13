# 工程架构与 UI 约定

frontend/src/main.ts 根据 catalog.ts 建立 history 路由。App.vue 提供头部、桌面侧栏和移动抽屉。个人中心归入访客菜单，管理端分组折叠。components 提供标题、导航、状态、数学曲面插图。pages 下首页、对话和画像独立实现，其余由 Module 按元数据渲染，业务接入时在 views 按路径注册专用页。状态层 stores/session.ts 管理连接和草稿，api/client.ts 负责请求。全局状态包括连接中、在线、失败重试，空数据使用 Status，目标更新使用 ElMessage，清空使用 ElDialog。

styles/base.css 的 :root 管理颜色、字体、行高、字号、间距、圆角、阴影、图标、控件和单元格。沿用需求主色、背景及状态色，小字错误用更深的 #b52323。状态同时显示文字，焦点有描边。1000px 及以下改抽屉，1150px 及以下对话变单栏，820px 和 620px 调整首页密度。长公式在专用容器滚动。插图为本地生成的数学曲面和书本图形，不表达真实指标。

backend/app 工厂装配 config、models、api、services 和 utils。services/health.py 验证数据库。backend/migrations 由 Flask-Migrate 管理。scripts 负责开发初始化和 Flask CLI。data 仅限本地，deployment 保留生产部署边界。

## 第 02 阶段
main.ts 进行身份恢复和导航守卫，api/client.ts 管理标签页凭证。Account、Desk、Library 复用现有页面布局，Thread 负责调用和历史。后端 api/auth.py 的蓝图钩子统一认证，library.py 管理资源范围，chat.py 管理会话事务，services/ai.py 封装外部调用。权限与模型配置详见 progress/DECISIONS.md 和 ai/AI_DESIGN.md。

## 03
Knowledge.vue 与 Network.vue 使用现有鉴权客户端。kb 负责课程范围和私有文件，parse_file 运行于受限子进程，entries 复用 ai，graph 提供邻接和路径，search 调用 embedding，统一使用 models/knowledge.py。详见 ai/RAG_DESIGN.md。

## 04
[教学引擎、数学工具及状态流](architecture/ARCHITECTURE.md)。
