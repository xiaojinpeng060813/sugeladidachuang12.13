<script setup lang="ts">
import { ref, reactive, onMounted, watch } from "vue";
import { request, save } from "../api/client";
type Row = Record<string, any>;
const { project } = defineProps<{ project: Row }>();
const emit = defineEmits(["refresh"]);
const base = "/studies/" + project.id;
const meta = ref<Row>(),
  preview = ref<Row>(),
  error = ref(""),
  busy = ref(false);
const names: Record<string, string> = {
  protocol: "方案摘要",
  profiles: "研究画像历史",
  recommendations: "干预题序与后续核验",
  subjects: "参与者及分组",
  steps: "测评进度",
  events: "作答、核验与提示事件",
  quality: "质量异常",
  conditions: "干预条件",
};
const filters = reactive({
  table: "events",
  fields: [] as string[],
  synthetic: false,
  start: "",
  end: "",
  page: 1,
  format: "csv",
  purpose: "",
});
watch(filters, () => (preview.value = undefined));
function change() {
  filters.fields = [...meta.value!.tables[filters.table]];
  filters.page = 1;
}
async function run(fn: () => Promise<void>) {
  busy.value = true;
  error.value = "";
  try {
    await fn();
  } catch (e) {
    error.value = String(e);
  } finally {
    busy.value = false;
  }
}
onMounted(() =>
  run(async () => {
    meta.value = await request<Row>(base + "/dictionary");
    change();
  }),
);
function generate(view: boolean) {
  run(async () => {
    const x = await save<Row>(base + "/extract", { ...filters, preview: view });
    if (view) preview.value = x;
    else {
      preview.value = undefined;
      emit("refresh");
    }
  });
}
function download(id: number) {
  run(async () => {
    const blob = await request<Blob>(base + "/file/" + id);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = project.dataset + "-" + id + ".zip";
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  });
}
</script>
<template>
  <section class="card module">
    <h2>{{ project.name }} · 去标识化导出</h2>
    <p>
      每页最多 500 行。时间为
      UTC，含开始、不含结束。每份文件附筛选条件与字典，不含账号和作答原文。
    </p>
    <p v-if="error" class="error">{{ error }}</p>
    <p v-if="busy">正在处理…</p>
    <fieldset v-if="meta" :disabled="busy">
      <div class="cols">
        <label
          >数据表<select v-model="filters.table" @change="change">
            <option v-for="(name, k) in names" :value="k">{{ name }}</option>
          </select></label
        >
        <label
          >格式<select v-model="filters.format">
            <option>csv</option>
            <option>json</option>
          </select></label
        >
        <label
          >页码<input type="number" min="1" v-model="filters.page"
        /></label>
        <label
          >开始（可空）<input
            v-model="filters.start"
            placeholder="2026-01-01T00:00:00Z"
        /></label>
        <label
          >结束（可空）<input
            v-model="filters.end"
            placeholder="2027-01-01T00:00:00Z"
        /></label>
      </div>
      <p>固定字段 · 数据类型、方案版本、时间</p>
      <div class="cols">
        <label class="check" v-for="k in meta.tables[filters.table]"
          ><input type="checkbox" v-model="filters.fields" :value="k" />{{
            meta.fields[k].label
          }}</label
        >
      </div>
      <details>
        <summary>变量字典</summary>
        <p v-for="k in [...meta.required, ...filters.fields]">
          {{ k }} · {{ meta.fields[k].label }} · {{ meta.fields[k].encoding }} ·
          {{ meta.fields[k].source }}
        </p>
      </details>
      <label v-if="project.dataset === 'synthetic'" class="check"
        ><input
          type="checkbox"
          v-model="filters.synthetic"
        />明确导出合成测试数据，仅供验证</label
      >
      <label>导出用途（必填）<input v-model="filters.purpose" /></label>
      <button
        class="secondary"
        :disabled="
          !filters.fields.length ||
          !filters.purpose.trim() ||
          (project.dataset === 'synthetic' && !filters.synthetic)
        "
        @click="generate(true)"
      >
        预览字段与样本
      </button>
      <template v-if="preview">
        <pre>{{ preview.rows }}</pre>
        <p>{{ preview.more ? "还有下一页" : "已到末页" }}</p>
        <button class="primary" @click="generate(false)">
          生成当前页
        </button></template
      >
      <h2>导出记录</h2>
      <div class="block" v-for="j in project.jobs">
        <b
          >#{{ j.id }} ·
          {{
            j.state === "完成" && Date.parse(j.expires) <= Date.now()
              ? "已过期"
              : j.state
          }}
          · {{ names[j.filters.table] }} · 第 {{ j.filters.page }} 页</b
        >
        <p>{{ j.purpose }} · {{ j.created }} · 有效至 {{ j.expires }}</p>
        <p>SHA-256 · {{ j.digest || "无文件" }}</p>
        <button
          v-if="j.state === '完成' && Date.parse(j.expires) > Date.now()"
          @click="download(j.id)"
        >
          下载 ZIP
        </button>
      </div>
    </fieldset>
  </section>
</template>
