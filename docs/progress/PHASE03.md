# 03 实施与验收
基线 1b4aee4，0002。复用账户、课程、章节、模型和客户端。
1. 新迁移 → 隔离库保留旧数据
2. 私有导入 → 格式、定位、重试和权限
3. 分块抽取 → 原文审核、版本与撤销
4. 发布过滤 → 检索、降级与引用核对
5. 图谱 → 先修路径、循环和相关查询
6. 人工标注 → 样例指标和空集
7. 界面、回归、交接 → 浏览器、构建、归档

## 追踪矩阵
所有变更在迁移 0003。页面共用 Knowledge.vue，测试在 backend/tests/test_kb.py 和 frontend/tests/knowledge.spec.ts。下列 TESTED 表示对应样例通过，不代表人工验收。

|需求|页面|后端与表|验证及状态|审核、依赖和 04 使用|
|---|---|---|---|---|
|03-01 上传、版本、权限|/admin/books|kb upload/file，material|test_files TESTED|核验使用权，保留原件|
|03-02 解析、分块、重试|/admin/books|kb parse、parse_file，fragment|test_files TESTED|公式人工核对，OCR PENDING_EXTERNAL|
|03-03 抽取|/admin/books|entries extract，record|test_extract MOCK_TESTED|真实模型 PENDING_EXTERNAL，禁止直接用于教学|
|03-04 编辑、重复、审核、撤销|/admin/entries、review|entries entry/review，entry、record|test_versions_and_scope、test_flow、浏览器 TESTED|逐项审核，04 仅取发布版本|
|03-05 关键词、降级、定位|/graph、/admin/entries|search，search_run|test_flow、浏览器 TESTED|04 用来源白名单|
|03-06 向量与融合|/admin/entries|index、embedding，entry.vector|test_embedding_protocol、test_flow MOCK_TESTED|真实向量 PENDING_EXTERNAL|
|03-07 节点、边、路径、循环|Network.vue 双端 graph|graph，vertex、edge|test_flow、test_versions_and_scope TESTED|关系需复核，04 参考一跳关联|
|03-08 评估|/admin/entries|evaluate，benchmark、record|test_metrics、test_flow TESTED|人工集 PENDING_REVIEW，无法评定真实质量|
|03-09 回归、存储、交接|原 36 路由|0001 至 0003|TEST_REPORT TESTED|生产安全 PENDING_REVIEW|
