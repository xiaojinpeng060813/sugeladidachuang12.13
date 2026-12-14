
# 第 06 阶段需求追踪矩阵
所有研究流程验证均为合成数据，未进行真实招募或人体研究。实体新增统一迁移 0006。R 为项目所有研究人员，S 为参与学生，以下 API 相对 /api。测试名对应 backend/tests/test_research.py，浏览器对应 research.spec.ts。

|编号与范围|界面 / API|实体|权限|测试|状态|模拟、外部责任与 07 验收|
|---|---|---|---|---|---|---|
|06-01 方案与封版|项目 /studies、manage|study protocol|R|test_lock|MOCK_TESTED|合成，负责人核对版本与审批|
|06-02 题审隔离|题库、项目 pool|approval protocol|教师审核、R 选择|test_version_invalid|MOCK_TESTED|合成，教师复核等值与曝光|
|06-03 映射、同意与退出|任务 my-studies|identity_link subject study_log|R 邀请、S 主动确认|test_decline、test_timeout、test_export|MOCK_TESTED|合成，机构审批及数据处置|
|06-04 分层、随机、人工、导入|项目 manage|study_log subject|R|test_draw、test_assign、test_sequence|MOCK_TESTED|合成，方法负责人复算分配|
|06-05 流程、延迟、暂停|任务 my-studies|sitting|S|test_sequence、test_delay_and_closure|MOCK_TESTED|合成，现场复测时区及真实间隔|
|06-06 提示与答案限制|任务及普通学习 API|study_trace learning_event|S 服务端限制|test_sequence|MOCK_TESTED|合成，跨设备需监考|
|06-07 过程、画像与建议|任务、导出 extract|evidence snapshot recommendation|S 写 R 脱敏读|test_sequence|MOCK_TESTED|合成，复核题序与证据|
|06-08 异常与意见|项目 quality|finding study_log|R|test_checks|MOCK_TESTED|合成，补做大样本核查|
|06-09 预览、分页、下载|导出 dictionary extract file|extract study_log|R|test_export、test_paging|MOCK_TESTED|合成，审核重识别风险及存储|
|06-10 双端联调|/admin/projects、/admin/export、/tasks|上述实体|R、S|research.spec.ts|MOCK_TESTED|合成，需实机验收|
|06-11 迁移保留|Flask db upgrade|0005 → 0006|运维|test_upgrade05_to_06|TESTED|隔离库合成行，运维验证恢复|
|06-12 正式实施|线下与项目|正式库|校方、负责人|未运行|PENDING_EXTERNAL|非模拟，审批、真实同意和招募|
|06-13 生产审计|部署与运维|全库|安全负责人|未运行|PENDING_REVIEW|非模拟，第 07 阶段复核|
