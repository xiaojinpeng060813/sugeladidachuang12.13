# 数知学伴 · 基于苏格拉底式对话的大学生数学智能学伴系统
## 第 06 阶段 · 教学实验与研究
本版需要迁移到 0006。先备份原库和私有资料。解压后用 VS Code 打开直接包含 backend、frontend 的内层目录，两个终端都应在此。用 PowerShell 运行 `Test-Path .\backend\requirements.txt` 和 `Test-Path .\frontend\package-lock.json` 确认均为 True。首次安装命令见下方 Windows PowerShell 快速启动。已有第五阶段环境且依赖未变，停服备份后只需执行数据库升级及两条启动命令。

### 如何验证
1. 仅在隔离开发库用合成账号。管理员在用户管理中为独立账号授予研究人员角色，变更后重新登录。管理员不能自动访问研究数据。另备一个仅含学生角色的合成账号。
2. 教师按下方 03、05 说明准备已发布知识点和可用章节，审核有参考表达式的题目为「研究专用」。在课程开放前完成，后续不能改回普通练习。课程启用后可选题。
3. 研究人员打开 /admin/projects 新建合成项目，填写研究说明、同意书版本、保留依据、条件及时间。每个启用阶段勾选题目。保存后运行质量检查。每次管理操作须填写依据。合成演练请明确写“合成演练，无真实审批”，只在合成项目模拟状态流转。
4. 锁定方案 → 待审核 → 已批准待启动 → 招募中 → 输入合成学生账号分配邀请。学生在另一浏览器会话打开 /tasks 并主动确认。研究人员转为进行中。所有纳入者完成前测后执行分组，学生刷新任务，依次完成干预、后测及延迟测试。关闭某阶段即不要求该阶段。
5. 研究人员运行检查、记录意见，在 /admin/export 选表和字段。测试项目须主动勾选合成数据并填写用途。预览后生成，15 分钟内下载。本机文件需自行安全保管。
6. 无需接入付费服务。正式项目入口限 APP_ENV=production 下的 live 账号，设置变量不代表获批。请先读 docs/research/EXPERIMENT_DESIGN.md、DATA_GOVERNANCE.md 和 docs/progress/PHASE06.md。当前仅合成验证，禁止直接用于未获批准的研究。

## 第 05 阶段 · 学习记录、画像和推荐
在直接包含 backend、frontend 的目录运行下方 Windows 或 Bash 启动命令。旧项目先停服并备份数据库和私有资料，再执行 db upgrade 至 0006。新解压目录不包含旧账号或教材。若沿用旧库，先核对 DATABASE_URL 和 PRIVATE_DIR。
1. 教师或管理员创建课程、章节，按 03 说明发布知识条目。在题库管理中新增可用单个表达式核验的题，审核练习用途，指定知识点和题组编号。重复题用同组。先提供基础练习或无提示独立练习，再准备不同组的变式和迁移练习。研究和迁移题应在课程未公开时设置用途。无适用题时只推荐阅读。
2. 学生登录后到 /profile 阅读说明并开启学习记录，选择课程和知识点，获取建议。在 /recommend 查看、接受、开始并完成任务。在 /records 回看记录，在画像中查看证据。暂停后不新增分析记录。无提示题不可预核验。
3. 默认开发环境可使用审核练习验证流程。mock 对话只进标记记录，日常课程统计排除演示和测试。管理员到学习数据统计查看快照编号，在画像或推荐规则页比较版本。研究边界见 docs/research，交接见 docs/progress/PHASE05.md。

## 第 04 阶段

用 VS Code 打开直接含 backend 与 frontend 的文件夹。Windows 启动命令见下方。停服备份数据库和私有资料，安装更新后的依赖并迁移到 0006。新解压目录默认没有旧账号。

登录后进入 /chat，普通学习输入 y=sin(x²)，我的答案填 cos(x^2)，点击发送问题、请求提示，再填 2*x*cos(x^2) 并提交修正。可暂停、从历史恢复并结束总结。无提示练习不调用模型或核验。数学辅助核验使用显式乘号，公式预览使用 LaTeX。每道新题建议新建会话。

默认 AI_MODE=mock，回复为本地规则测试，SymPy 和课程关键词检索在本地运行。TUTOR_MAX_HINT=5 为服务端上限。真实模型和向量需另行授权，见 docs/ai/AI_DESIGN.md。追踪矩阵见 docs/progress/PHASE04.md。

## 第 03 阶段使用说明

使用 Python 3.12。升级前停止旧服务，按 docs/DATABASE.md 备份。已有虚拟环境可跳过创建，重新安装 requirements.txt 并执行 db upgrade 到 0006。新解压目录默认使用新库，原账号在旧库内，请核对 DATABASE_URL。

管理员或负责教师登录后切换至管理端，在课程管理建立课程。教材管理上传授权资料并点击解析。知识条目管理选择原文片段，人工填写名称、类型、内容和来源类型。知识审核填写理由并审核发布。演示标记禁止发布。知识图谱管理中先发布节点，再选择起点、终点和知识依据。学生从课程知识进入搜索或打开知识图谱。检索测试、索引、人工评估位于知识条目管理下方。

默认无需密钥，关键词可用，混合请求明确降级。文件限制和存储见 docs/ai/RAG_DESIGN.md，外部授权配置见 docs/ai/AI_DESIGN.md，验收见 docs/progress/PHASE03.md。


第 02 阶段支持账号、多角色、课程题库和持久会话。默认开发模拟模式，仅用于测试。旧阶段压缩包是历史快照，请使用当前源码。项目根目录应直接包含 frontend 和 backend。

## Windows PowerShell 快速启动

用 VS Code 打开上述根目录。首次执行以下命令。已有本地配置时先核对 DATABASE_URL。升级前按 docs/DATABASE.md 备份。

```powershell
python -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m flask --app backend.app db upgrade
npm.cmd --prefix frontend ci
.\.venv\Scripts\python.exe -m flask --app backend.app run --port 5000
```

第二个终端在同一根目录执行 `npm.cmd --prefix frontend run dev`。浏览器访问 http://127.0.0.1:3000/register 。后续启动只需两个 run 命令。

## 身份和模型

公开注册为学生。首次管理账号由操作者在根目录执行 `.\.venv\Scripts\python.exe -m flask --app backend.app init-admin myadmin`，Bash 使用 `bash scripts/api.sh init-admin myadmin`，按提示输入密码两次。用户名 3–32 位英文字母、数字、下划线，密码 8–128 位含字母和数字。无自动账号或预置题目。开发演示账号建议使用 demo_ 前缀。

登录管理员账号后从管理端用户管理分配教师或研究人员角色，可多选。教师可创建课程，管理员也可填写教师 ID 指派课程。点查看章节、新增章节、查看题目、新增题目。学生通过课程知识浏览。研究业务待 06。修改角色后目标用户需重新登录。

默认无需模型密钥。开发环境模拟回复会写入历史并标记 mock。真实配置和计费边界见 docs/ai/AI_DESIGN.md。详见 docs/progress/PHASE02.md。

## 本地启动
Linux 或 macOS Bash，Python 3.12（含 venv 和 pip），Node.js 22.12+（本次使用 24），npm 11。首次安装需访问 PyPI 与 npm。进入项目根目录后执行以下命令。已有 .env 时保留原文件，先确认 DATABASE_URL 为本地开发库。

```bash
test -f .env || cp .env.example .env
bash scripts/setup.sh
bash scripts/api.sh run
```

第二个终端在项目根目录启动前端。

```bash
npm --prefix frontend run dev
```

打开 http://127.0.0.1:3000/ ，管理端为 /admin 。两个进程分别用 Ctrl+C 停止。setup.sh 创建 .venv、按锁文件安装 Python 依赖、升级迁移并执行 npm ci。npm ci 会重装前端依赖。只升级数据库时执行 bash scripts/api.sh db upgrade。

根目录 .env 可省略。DATABASE_URL 留空使用 data/learning.sqlite，LOG_LEVEL 默认为 INFO。VITE_API_BASE 为浏览器可见的相对接口前缀 /api，API_PROXY 仅用于开发代理，指向本地 Flask。所有 VITE_ 变量都可能进入浏览器，严禁写入密钥。

## 验证
健康检查需要两个服务。浏览器测试脚本另启隔离服务，需 Bash。已安装 Chromium 时可使用下方命令，否则先进入 frontend 执行 npx playwright install chromium，回到根目录并去掉 CHROMIUM_PATH 前缀。

```bash
curl -f http://127.0.0.1:5000/api/health
curl -f http://127.0.0.1:3000/api/health
bash scripts/api.sh db current
(cd backend && ../.venv/bin/python -m pytest -q)
npm --prefix frontend run typecheck
npm --prefix frontend run build
CHROMIUM_PATH=/usr/bin/chromium bash scripts/browser-test.sh
```

## 故障定位
- 页面报告连接失败时先检查 5000，再查 3000 的代理请求。若端口占用，用 bash scripts/api.sh run --port 5001 并同步修改 API_PROXY，重启 Vite。
- 前端端口冲突时同步调整 frontend/vite.config.ts 和 playwright.config.ts。开发服务默认只监听 127.0.0.1。
- pip 启动器异常时使用 .venv/bin/python -m pip。无法写入 SQLite 时检查 data 权限与当前数据库地址。迁移版本不符时先备份，按 docs/DATABASE.md 处理，禁止直接改版本号。
- 查看 docs/ARCHITECTURE.md、docs/API.md、docs/progress/PAGES.md、docs/testing/TEST_REPORT.md 和 docs/progress/HANDOFF.md 获取详细约定。
- 更换前端依赖后若遇 504 Outdated Optimize Dep，停止旧 Vite 并用 npm --prefix frontend run dev -- --force 重新预构建，再刷新页面。
