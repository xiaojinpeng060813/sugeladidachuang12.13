
# 去标识化导出 · 06
每个 ZIP 包含 data.csv（UTF-8 BOM）或 data.json 及 manifest.json。固定 dataset、version、time，时间以 UTC 表示。筛选按行时间左闭右开，项目和条件取版本创建，参与者取同意时间，步骤取开始时间，其余取对应事件或异常创建时间。结果字段为导出当时状态，不能据此回填过去预测。页码从 1 开始，500 行，more 表示后续页。预览最多三行。活动期各页可能变化，正式分析应在封库后生成并核对摘要。

|表|粒度与变量|
|---|---|
|protocol|一版方案的 policy、software、model、prompt、scoring、method 和 cut|
|conditions|按方案顺序的 arm 编码与 limit 提示上限|
|subjects|纳入者 code、当前 arm、consent、agreed|
|steps|每次测评 stage、finished、status、gap 秒数|
|events|kind、question、approval、point、sourceVersion、h、d、status。修订按事件保留，不导出内容|
|profiles|知识点 point、snapshot、policy、S0–S4 状态|
|recommendations|rank、输入 snapshot、后续 after、核验 status 和 policy|
|quality|issue、rule、reviewed，不含意见原文|

精确类型、来源、缺失值、派生标记和限制按 api/extracts.py 的 FIELDS 和 dictionary() 同时生成到预览和文件。未审核变量均待复核。verified_correct 表示限定表达式核验一致，inconsistency_found 表示发现不一致，其他值不能当作零分。缺失用 JSON null 或 CSV 空字段。排除自由文本、身份映射、参考答案、种子及审计人。
