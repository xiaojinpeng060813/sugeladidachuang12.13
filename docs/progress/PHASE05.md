# 05 实施清单
1. f1520ba 基线、迁移 0004 → 0005，用隔离库验证。
2. 依赖账号和教学轮次，接入告知、事件、六类证据，检查幂等、时间、隔离。
3. 依赖证据，追加规则、快照与重算，按轨迹验证截止边界。
4. 依赖发布知识、先修图、人工题审，验证推荐状态和 H0 作答闭环。
5. 依赖 API 接入学生与管理页，浏览器回归后更新文档和归档。

## 需求追踪与实际边界
以下均使用迁移 0005。UI 已接入的页面引用路由，接口省略 /api/learning。测试数据均为开发或测试合成样本。TESTED 表示本地程序行为，MOCK_TESTED 表示合成轨迹或模拟模型。没有正式研究数据。

|需求|来源和字段|前端|服务或接口|表与规则|权限|测试和状态|审核和外部依赖|06 接续|
|---|---|---|---|---|---|---|---|---|
|05.01 告知和撤回|enabled|Tracking|notice|notice-1|本人|test_events TESTED|隐私文案|研究同意另建|
|05.02 事件|turn、nonce、mode、dataset|records|events、teaching|learning_event v1|本人|test_events TESTED|页面漏报|映射参与者|
|05.03 质量与速度|status、first、time|records|profile.timing|evidence active-1|本人|test_clock、test_loop TESTED|等待精度|时长规则冻结|
|05.04 求助、适配、修正|h、d、requested、correction|chat、records|submitted、replied|evidence profile-1|本人|test_events、test_paths MOCK_TESTED|真实模型与分类|分层观察|
|05.05 迁移|family、transfer、reason|recommend|review、feedback|approval、recommendation|课程负责人审核，学生本人作答|test_loop TESTED|教师审核变式|题组隔离|
|05.06 画像|state、conflict、events|profile|course、profile|snapshot profile-1|本人|test_paths、test_distinct_points_and_cutoff MOCK_TESTED|参数预测试|冻结参数|
|05.07 规则重算|policy、cutoff、replay|admin/profile、admin/recommend|rules、replay|policy、snapshot|管理员|test_loop TESTED|研究版本未锁定|审批与审计|
|05.08 图谱推荐|edge、target、events|recommend|recommend、prerequisite|recommendation recommend-1|本人|test_order MOCK_TESTED|先修边审核|比较组|
|05.09 反馈和结果|state、result、after_id|recommend|feedback|recommendation recommend-1|本人|test_loop、learning.spec TESTED|无因果解释|观察指标|
|05.10 汇总|dataset、owner|admin/stats|stats|live 最新快照|教师限本人课程、管理员|test_loop 小样本与越权 TESTED|大样本未验证|去标识|
|05.11 题目失效|fingerprint、版本|admin/questions|review、eligible|approval|教师限所属课程|test_isolation_and_withdrawal TESTED|题目质量|研究专用隔离|
|05.12 研究有效性|全部|说明文本|无测量认证|产品初版|无研究导出|PENDING_REVIEW|教师、伦理、团队|实验设计|

18 条轨迹对应 test_paths（1–10、14–15）、test_clock（11）、test_events（12、17）、test_distinct_points_and_cutoff（13、16）、test_loop（16–18）。部分测试直接构造分类输入，未验证自然语言质量。
