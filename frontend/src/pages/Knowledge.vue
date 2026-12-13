<script setup lang="ts">
import { ref, computed } from "vue";
import { useRoute } from "vue-router";
import { request, save } from "../api/client";
import type { Page } from "../catalog";
import MathText from "../components/MathText.vue";
import Network from "../components/Network.vue";
import { ElMessage } from "element-plus";
type Row = Record<string, any>;
const { page } = defineProps<{ page: Page }>();
const admin = page.management,
  books = page.path.endsWith("books"),
  graph = page.path.endsWith("graph"),
  review = page.path.endsWith("review");
const cid = ref(Number(useRoute().query.course) || 0),
  courses = ref<Row[]>([]),
  chapters = ref<Row[]>([]),
  kb = ref<Row>(),
  busy = ref(false),
  error = ref(""),
  filter = ref(""),
  draft = ref<Row>({ data: {} }),
  result = ref<Row>(),
  reason = ref(""),
  q = ref(""),
  mode = ref("混合"),
  k = ref(5),
  chapter = ref<number>(),
  labels = ref<number[]>([]),
  checks = ref<Row>({}),
  doc = ref(0);
const root = computed(() => "/kb/" + cid.value);
async function run(fn: () => Promise<void>) {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  try {
    await fn();
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
async function list(path: string) {
  let rows: Row[] = [];
  for (let n = 1; ; n++) {
    const r = await request<{ items: Row[]; more: boolean }>(
      path + "&page=" + n,
    );
    rows.push(...r.items);
    if (!r.more) return rows;
  }
}
async function refresh() {
  kb.value = await request(root.value + "?manage=" + Number(admin));
}
async function load() {
  kb.value = undefined;
  result.value = undefined;
  chapter.value = undefined;
  labels.value = [];
  doc.value = 0;
  draft.value = { data: {} };
  filter.value = "";
  reason.value = "";
  courses.value = await list("/courses?manage=" + Number(admin));
  cid.value =
    courses.value.find((c) => c.id === cid.value)?.id ||
    courses.value[0]?.id ||
    0;
  if (!cid.value) return;
  chapters.value = await list(
    "/chapters?manage=" + Number(admin) + "&course_id=" + cid.value,
  );
  await refresh();
}
function action(path: string, data: Row = {}) {
  run(async () => {
    const response = await save<Row>(root.value + "/" + path, data);
    if (path === "search" || (path === "evaluate" && data.id)) {
      result.value = response;
      checks.value = {};
    } else {
      result.value = undefined;
      ElMessage.success(
        response.status ??
          (response.count != null ? "索引条数 " + response.count : "操作成功"),
      );
    }
    if (path === "entry") {
      draft.value = { data: {} };
    }
    if (path === "review") reason.value = "";
    if (admin) await refresh();
  });
}
function upload(e: Event) {
  const form = e.target as HTMLFormElement;
  run(async () => {
    const r = await request<Row>(root.value + "/upload", {
      method: "POST",
      body: new FormData(form),
    });
    doc.value = r.id;
    form.reset();
    await refresh();
    ElMessage.success("已上传，请点击解析");
  });
}
function download(d: Row) {
  run(async () => {
    const blob = await request<Blob>(root.value + "/file/" + d.id);
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = d.name;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 10000);
  });
}
function approve(i: Row, status: string) {
  action("review", {
    id: i.id,
    version: i.version,
    reason: reason.value,
    status,
  });
}
const original = computed(() =>
  kb.value?.chunks.find((f: Row) => f.id === draft.value.fragment),
);
function edit(i: Row) {
  draft.value = {
    id: i.id,
    version: i.version,
    fragment: i.source.fragment,
    data: { ...i.data },
  };
  window.scrollTo(0, 0);
}
function cite(i: Row) {
  let s = i.source;
  return (
    s.file +
    " · v" +
    s.version +
    " · " +
    s.location +
    " +" +
    s.offset +
    " · " +
    s.heading +
    " · 片段 #" +
    s.fragment
  );
}
function confirmCost() {
  return window.confirm(
    "将向已配置的服务发送必要文本，可能产生费用。确认已获授权并继续？",
  );
}
run(load);
</script>
<template>
  <div class="kb">
    <h1>{{ page.title }}</h1>
    <section class="card module">
      <label
        >当前课程<select v-model="cid" :disabled="busy" @change="run(load)">
          <option v-for="c in courses" :value="c.id">
            {{ c.name }} · {{ c.code }}
          </option>
        </select></label
      >
      <p role="status" v-if="busy">处理中，请稍候…</p>
      <p v-else-if="error" class="error" role="alert">
        {{ error }} <button @click="run(load)">重新加载</button>
      </p>
      <p v-else-if="!cid">
        暂无可用课程。{{ admin ? "请先在课程管理中建立课程。" : "" }}
      </p>
    </section>
    <fieldset v-if="kb" :disabled="busy" :key="cid">
      <template v-if="books">
        <form class="card module" @submit.prevent="upload">
          <h2>导入课程资料</h2>
          <label
            >选择文件 · 最大 8 MiB<input
              required
              name="file"
              type="file"
              accept=".txt,.md,.markdown,.docx,.pdf,.png,.jpg,.jpeg"
          /></label>
          <label
            >归属章节<select name="chapter">
              <option value="">全课程</option>
              <option v-for="c in chapters" :value="c.id">{{ c.name }}</option>
            </select></label
          >
          <label
            >来源说明<input
              name="source"
              required
              maxlength="100"
              placeholder="如自编讲义"
          /></label>
          <label
            ><input type="checkbox" name="demo" value="yes" />
            演示资料，禁止发布</label
          >
          <label
            ><input required type="checkbox" name="rights" value="yes" />
            我有权使用这份资料</label
          >
          <button class="primary">上传资料</button>
        </form>
        <section class="card module">
          <h2>资料与解析任务</h2>
          <p v-if="!kb.docs.length">尚未上传资料</p>
          <article class="entry" v-for="d in kb.docs">
            <strong>{{ d.name }} · v{{ d.version }}</strong> {{ d.status }}
            {{ d.error }} {{ d.demo ? "演示" : "" }}
            <p>
              {{ d.data.source }} · {{ d.data.size }} B · {{ d.data.parser }}
            </p>
            <p v-if="d.data.missing?.length">
              需核对或 OCR：{{ d.data.missing.join("、") }}
            </p>
            <div class="actions">
              <button @click="download(d)">下载原件</button>
              <template v-if="d.active"
                ><button
                  v-if="
                    [
                      '待解析',
                      '解析失败',
                      '解析中',
                      '需要 OCR 或人工核对',
                    ].includes(d.status)
                  "
                  @click="
                    action('parse/' + d.id);
                    doc = d.id;
                  "
                >
                  解析 / 重试</button
                ><button @click="doc = d.id">预览分块</button
                ><button @click="action('archive/' + d.id)">
                  归档并退出检索
                </button></template
              >
            </div>
            <template v-if="doc === d.id && d.active"
              ><p v-if="!kb.ai">真实模型未配置，可在知识条目管理中人工录入。</p>
              <article
                v-for="f in kb.chunks.filter(
                  (x: Row) => x.material_id === d.id,
                )"
                class="entry"
              >
                #{{ f.id }} · {{ f.locator.location }} · {{ f.locator.heading
                }}<MathText :text="f.content" /><button
                  v-if="kb.ai && !d.demo"
                  @click="
                    confirmCost() &&
                    action('extract', { fragment: f.id, consent: true })
                  "
                >
                  抽取候选
                </button>
              </article></template
            >
          </article>
        </section></template
      >
      <template v-else-if="!graph">
        <form class="card module" @submit.prevent="action('entry', draft)">
          <h2>{{ draft.id ? "修订 #" + draft.id : "人工录入候选" }}</h2>
          <p v-if="!kb.chunks.length">请先在教材管理中上传并解析资料。</p>
          <template v-else>
            <label
              >来源片段<select required v-model="draft.fragment">
                <option v-for="f in kb.chunks" :value="f.id">
                  #{{ f.id }} ·
                  {{ kb.docs.find((d: Row) => d.id === f.material_id)?.name }} ·
                  {{ f.locator.location }} · {{ f.content.slice(0, 24) }}
                </option>
              </select></label
            >
            <blockquote v-if="original">{{ original.content }}</blockquote>
            <div class="fields">
              <label v-for="field in kb.fields"
                >{{ field
                }}<select
                  required
                  v-if="['类型', '来源类型'].includes(field)"
                  v-model="draft.data[field]"
                >
                  <option
                    v-for="v in field === '类型'
                      ? kb.types
                      : ['原文提取', '人工撰写', 'AI 整理', 'AI 补充']"
                  >
                    {{ v }}
                  </option></select
                ><textarea
                  v-else
                  :required="['名称', '内容'].includes(field)"
                  v-model="draft.data[field]"
                />
              </label>
            </div>
            <button class="primary">保存并送审</button
            ><button
              type="button"
              v-if="draft.id"
              @click="draft = { data: {} }"
            >
              取消修订
            </button>
          </template>
        </form>
        <section class="card module">
          <h2>知识版本与审核</h2>
          <label>筛选名称、类型或状态<input v-model="filter" /></label>
          <label v-if="review"
            >本次审核理由<input
              v-model="reason"
              placeholder="填写理由后可执行审核"
          /></label>
          <p v-if="!kb.candidates.length">暂无候选知识</p>
          <article
            class="entry"
            v-for="i in kb.candidates.filter((x: Row) =>
              (x.data.名称 + x.data.类型 + x.status).includes(filter),
            )"
          >
            <strong
              >#{{ i.id }} {{ i.data.名称 }} · v{{ i.version }} ·
              {{ i.status }}</strong
            >
            <p v-if="i.similar.length">相似候选 #{{ i.similar.join("、") }}</p>
            <p>
              {{ cite(i) }} · {{ i.index_state }}
              {{ i.generated ? "含 AI 内容" : "" }}
            </p>
            <blockquote>{{ i.source.original }}</blockquote>
            <template v-for="(v, key) in i.data"
              ><MathText v-if="v" :text="key + ' · ' + v"
            /></template>
            <div class="actions">
              <button
                @click="
                  download(kb.docs.find((d: Row) => d.id === i.source.document))
                "
              >
                下载原件</button
              ><button @click="edit(i)">修订</button
              ><template v-if="review"
                ><button
                  v-for="state in [
                    '已发布',
                    '已拒绝',
                    '退回修改',
                    '待核查',
                    '已停用',
                  ]"
                  :disabled="!reason.trim()"
                  @click="approve(i, state)"
                >
                  {{ state === "已发布" ? "审核发布" : state }}
                </button></template
              >
            </div>
          </article>
        </section></template
      >
      <template v-if="graph || (!review && !books)">
        <section class="card module">
          <h2>{{ admin ? "检索测试" : "搜索已审核知识" }}</h2>
          <form @submit.prevent="action('search', { q, k, mode, chapter })">
            <label
              >输入术语、定理或公式<input required maxlength="500" v-model="q"
            /></label>
            <div class="fields">
              <label
                >章节<select v-model="chapter">
                  <option :value="undefined">全部章节</option>
                  <option v-for="c in chapters" :value="c.id">
                    {{ c.name }}
                  </option>
                </select></label
              >
              <label
                >检索模式<select v-model="mode">
                  <option>关键词</option>
                  <option>语义</option>
                  <option>混合</option>
                </select></label
              >
              <label
                >返回条数<input
                  type="number"
                  min="1"
                  max="30"
                  v-model.number="k"
                  required
              /></label>
            </div>
            <button class="primary">检索</button>
          </form>
          <template v-if="result"
            ><p>#{{ result.id }} · {{ result.mode }} {{ result.error }}</p>
            <p v-if="!result.results.length">没有可核验结果，证据不足。</p>
            <article v-for="(i, n) in result.results" class="entry">
              <strong
                >{{ Number(n) + 1 }}. {{ i.data.名称 }} · {{ i.status }} ·
                排名分 {{ i.score.toFixed(5) }}</strong
              >
              <MathText :text="i.data.内容" /><small>{{ cite(i) }}</small>
              <details>
                <summary>结构化详情</summary>
                <template v-for="(v, key) in i.data"
                  ><MathText v-if="v" :text="key + ' · ' + v"
                /></template>
              </details>
            </article>
            <details v-for="r in result.related">
              <summary>
                #{{ r.start }} → {{ r.kind }} → #{{ r.end }} ·
                {{ r.item.data.名称 }}
              </summary>
              <MathText :text="r.item.data.内容" />{{ cite(r.item) }}
            </details>
            <p v-if="result.metrics">本次人工标注样例 {{ result.metrics }}</p>
          </template>
        </section>
        <Network
          v-if="graph"
          :kb="kb"
          :admin="admin"
          @change="action('graph', $event)"
        />
        <section class="card module" v-if="admin && !graph">
          <h2>索引与人工评估</h2>
          <div class="actions">
            <button
              @click="confirmCost() && action('index', { consent: true })"
            >
              建立下一批向量</button
            ><button @click="action('index', { reset: true })">
              清除本课向量
            </button>
          </div>
          <p v-if="!kb.benchmarks.length">
            评估数据不足，请填写上方查询并标注相关知识。
          </p>
          <label v-for="i in kb.items"
            ><input type="checkbox" v-model="labels" :value="i.id" /> #{{
              i.id
            }}
            {{ i.data.名称 }}</label
          >
          <button
            :disabled="!labels.length || !q.trim()"
            @click="action('evaluate', { q, labels, chapter })"
          >
            保存查询和标注
          </button>
          <p v-for="b in kb.benchmarks">
            {{ b.query }} · 相关 {{ b.data.labels }}
            <button @click="action('evaluate', { id: b.id, k, mode })">
              按当前模式评估
            </button>
          </p>
          <template v-if="result"
            ><label
              v-for="j in [
                '来源正确',
                '条件匹配',
                '反例匹配',
                '无依据',
                '错误引用',
              ]"
              ><input type="checkbox" v-model="checks[j]" />{{ j }}</label
            ><button
              @click="action('evaluate', { run: result.id, judgments: checks })"
            >
              记录本次人工核验
            </button></template
          >
          <details>
            <summary>最近 50 次检索审计</summary>
            <pre v-for="r in kb.runs">{{ r }}</pre>
          </details>
        </section>
      </template>
      <details class="card module" v-if="admin">
        <summary>操作与版本历史</summary>
        <pre v-for="r in kb.history">{{ r }}</pre>
      </details>
    </fieldset>
  </div>
</template>
<style>
.kb {
  overflow-wrap: anywhere;
}
.kb fieldset {
  min-width: 0;
  border: none;
  padding: 0;
  margin: 0;
}
.kb .card {
  margin: 16px 0;
}
.kb pre,
.kb blockquote {
  white-space: pre-wrap;
  background: #f5f7fc;
  padding: 14px;
  margin: 12px 0;
}
.kb .fields {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(200px, 100%), 1fr));
  gap: 10px;
}
.kb label {
  display: block;
  margin: 12px 0;
}
.kb input:not([type="checkbox"]),
.kb select,
.kb textarea {
  width: 100%;
  min-width: 0;
  max-width: 100%;
  display: block;
}
.kb button:not(.primary) {
  padding: 10px 14px;
  color: #254ed1;
  background: #eef3ff;
  border-radius: 9px;
  margin: 4px;
}
.kb button:disabled {
  opacity: 0.55;
}
.kb summary {
  cursor: pointer;
  padding: 10px 0;
}
.kb input[type="checkbox"] {
  width: 18px;
  height: 18px;
}
</style>
