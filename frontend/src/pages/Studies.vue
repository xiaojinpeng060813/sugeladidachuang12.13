<script setup lang="ts">
import { ref, computed, onMounted } from "vue";
import { request, save, user } from "../api/client";
import Heading from "../components/Heading.vue";
import type { Page } from "../catalog";
import StudyExport from "./StudyExport.vue";
import "../styles/study.css";
type Row = Record<string, any>;
const { page } = defineProps<{ page: Page }>();
const exporting = page.path === "/admin/export",
  allowed = user.value?.roles.includes("researcher");
const projects = ref<Row[]>([]),
  courses = ref<Row[]>([]),
  pool = ref<Row[]>([]),
  selected = ref<Row>(),
  editing = ref(false),
  busy = ref(false),
  error = ref(""),
  message = ref("");
const form = ref<Row>({}),
  course = ref<number>(),
  dataset = ref("synthetic"),
  reason = ref(""),
  names = ref(""),
  assign = ref<Row>({}),
  cuts = ref("50"),
  notes = ref<Row>({});
const stages = ["前测", "干预", "后测", "延迟测试"];
const config = computed(() => selected.value?.versions[0].config);
const fields: Record<string, string> = {
  name: "项目名称",
  goal: "研究问题",
  description: "参与者说明",
  form: "同意书版本",
  consent: "同意说明",
  retention: "保留及退出处理方案",
  design: "同题或平行题组方案",
  notes: "执行限制与备注",
};
const today = (days: number) =>
  new Date(Date.now() + days * 86400000).toISOString().slice(0, 10) +
  "T00:00:00Z";
async function run(fn: () => Promise<void>) {
  if (busy.value) return;
  busy.value = true;
  error.value = message.value = "";
  try {
    await fn();
  } catch (e) {
    error.value = String(e);
  } finally {
    busy.value = false;
  }
}
async function load() {
  projects.value = (await request<Row>("/studies")).items;
  if (!exporting) {
    let n = 1,
      r: Row;
    courses.value = [];
    do {
      r = await request<Row>("/courses?page=" + n++);
      courses.value.push(...r.items);
    } while (r.more);
  }
}
onMounted(() => {
  if (allowed) run(load);
});
async function open(id: number) {
  selected.value = await request<Row>("/studies/" + id);
  editing.value = false;
  names.value = reason.value = "";
  assign.value = {};
  notes.value = {};
}
function refresh() {
  run(async () => {
    await load();
    if (selected.value) await open(selected.value.id);
  });
}
async function choices() {
  pool.value = [];
  if (course.value)
    pool.value = (await request<Row>("/studies/pool/" + course.value)).items;
}
function edit() {
  run(async () => {
    const p = selected.value;
    course.value = p?.course_id ?? courses.value[0]?.id;
    dataset.value = p?.dataset || "synthetic";
    form.value = p
      ? JSON.parse(JSON.stringify(config.value))
      : {
          method: "随机",
          missing: "阻止",
          cuts: [50],
          start: today(0),
          end: today(30),
          arms: [{ name: "", h: 0 }],
          stages: Object.fromEntries(
            stages.map((k) => [
              k,
              { start: today(0), end: today(30), minutes: 30, ids: [] },
            ]),
          ),
        };
    cuts.value = form.value.cuts.join(",");
    editing.value = true;
    await choices();
  });
}
async function action(action: string, extra: Row = {}) {
  const p = selected.value!;
  if (!reason.value.trim()) throw Error("请填写本次操作依据");
  if (
    action === "已批准待启动" &&
    !confirm("仅在完成必要的线下审批后确认。已核对审批依据？")
  )
    return;
  await save("/studies/" + p.id + "/manage", {
    action,
    reason: reason.value,
    version: p.version,
    ...extra,
  });
  await open(p.id);
  await load();
  message.value = "已记录 · " + action;
}
function submit() {
  run(async () => {
    if (
      !form.value.stages.前测 &&
      (form.value.method === "分层" ||
        form.value.arms.some((a: Row) => a.adaptive))
    )
      throw Error("分层或调整题序需要前测，请启用前测");
    if (
      stages.some(
        (k) => form.value.stages[k] && !form.value.stages[k].ids.length,
      )
    )
      throw Error("请为每个启用的阶段勾选题目");
    form.value.cuts = cuts.value ? cuts.value.split(",").map(Number) : [];
    if (selected.value) await action("新版本", { config: form.value });
    else {
      const p = await save<Row>("/studies", {
        course: course.value,
        dataset: dataset.value,
        config: form.value,
      });
      await load();
      await open(p.id);
    }
  });
}
function toggle(k: string) {
  const c = form.value;
  if (c.stages[k]) delete c.stages[k];
  else c.stages[k] = { ids: [], minutes: 30, start: c.start, end: c.end };
}
function inspect(id?: number) {
  run(async () => {
    const p = selected.value!;
    const r = await save<Row>(
      "/studies/" + p.id + "/quality",
      id ? { issue: id, note: notes.value[id] } : {},
    );
    await open(p.id);
    message.value = id ? "处理意见已记录" : "本轮需核查 " + r.count + " 项";
  });
}
function importGroups() {
  const file = prompt("粘贴两列 CSV（化名,条件名），每行一人，无表头");
  if (file)
    run(async () => {
      const pairs = file
        .trim()
        .split(/\r?\n/)
        .map((x) => x.split(",").map((y) => y.trim()));
      if (
        pairs.some((x) => x.length !== 2) ||
        new Set(pairs.map((x) => x[0])).size !== pairs.length
      )
        throw Error("请核对列数与重复化名");
      assign.value = Object.fromEntries(pairs);
    });
}
</script>
<template>
  <div class="study">
    <Heading :page="page" />
    <p v-if="!allowed" class="card module">
      请使用获授研究人员角色的账号访问。管理员身份不自动获得项目数据权限。
    </p>
    <template v-else>
      <p v-if="error" role="alert" class="error">
        {{ error }} <button @click="refresh">刷新</button>
      </p>
      <p role="status">{{ busy ? "处理中…" : message }}</p>
      <fieldset :disabled="busy">
        <div class="actions">
          <button
            v-if="selected || editing"
            class="secondary"
            @click="
              selected = undefined;
              editing = false;
              error = message = '';
            "
          >
            项目列表
          </button>
          <button v-else-if="!exporting" class="primary" @click="edit">
            新建实验
          </button>
          <button v-if="!editing" class="secondary" @click="refresh">
            刷新
          </button>
        </div>
        <form v-if="editing" class="card module" @submit.prevent="submit">
          <h2>{{ selected ? "创建新版本" : "实验设计" }}</h2>
          <p>
            同意说明、研究问题和保留方案会展示给参与者。请勿录入个人身份信息。
          </p>
          <div class="cols">
            <label
              >课程<select
                required
                v-model="course"
                :disabled="!!selected"
                @change="
                  stages.forEach((k) => {
                    if (form.stages[k]) form.stages[k].ids = [];
                  });
                  run(choices);
                "
              >
                <option v-for="c in courses" :value="c.id">{{ c.name }}</option>
              </select></label
            >
            <label
              >数据类型<select v-model="dataset" :disabled="!!selected">
                <option value="synthetic">合成测试</option>
                <option value="research">正式研究（仅生产环境）</option>
              </select></label
            >
          </div>
          <div class="cols">
            <label v-for="(title, k) in fields"
              >{{ title
              }}<textarea v-model="form[k]" :required="k !== 'notes'" />
            </label>
          </div>
          <h2>分组与干预条件</h2>
          <div class="cols">
            <label
              >分配方案<select v-model="form.method">
                <option v-for="m in ['随机', '分层', '人工', '导入']">
                  {{ m }}
                </option>
              </select></label
            >
            <template v-if="form.method === '分层'"
              ><label
                >前测核验一致率切点（百分数，英文逗号）<input
                  v-model="cuts"
                  required /></label
              ><label
                >存在未知核验结果<select v-model="form.missing">
                  <option>阻止</option>
                  <option>单列</option>
                </select></label
              ></template
            >
          </div>
          <div class="block" v-for="(a, i) in form.arms">
            <div class="cols">
              <label>条件名称<input required v-model="a.name" /></label
              ><label>说明<input v-model="a.content" /></label>
              <label
                >本地引导上限<select v-model="a.h">
                  <option v-for="h in 6" :value="h - 1">
                    H{{ h - 1 }}
                    {{
                      h === 1
                        ? "固定练习"
                        : h === 6
                          ? "允许完整解析"
                          : "苏格拉底追问"
                    }}
                  </option>
                </select></label
              >
            </div>
            <label class="check"
              ><input
                type="checkbox"
                v-model="a.adaptive"
              />按前测核验结果调整干预题序</label
            >
            <label v-if="a.h" class="check"
              ><input
                type="checkbox"
                v-model="a.knowledge"
              />允许查看题目关联知识</label
            >
            <button
              v-if="form.arms.length > 1"
              type="button"
              @click="form.arms.splice(Number(i), 1)"
            >
              移除此条件
            </button>
          </div>
          <button
            type="button"
            class="secondary"
            @click="form.arms.push({ name: '', h: 0 })"
          >
            添加条件
          </button>
          <h2>测评与时间窗</h2>
          <p>
            时间使用 UTC，例如
            {{
              today(0)
            }}。所有测试均无提示，干预按条件开放。各阶段需全部作答，表达式等价核验结果供人工复核。
          </p>
          <div class="cols">
            <label
              >延迟测试距上一步提交至少几小时（默认 0）<input
                type="number"
                min="0"
                max="8760"
                v-model="form.delayHours"
            /></label>
            <label>项目开始<input v-model="form.start" required /></label
            ><label>项目结束<input v-model="form.end" required /></label>
          </div>
          <p v-if="!pool.length" class="error">
            暂无可选研究题。请先在有效课程中发布知识条目，并由教师审核题目为研究专用。
          </p>
          <template v-for="k in stages">
            <div class="block">
              <label class="check"
                ><input
                  type="checkbox"
                  :disabled="k === '干预'"
                  :checked="!!form.stages[k]"
                  @change="toggle(k)"
                />{{ k }} · 启用后必做</label
              >
              <template v-if="form.stages[k]"
                ><div class="cols">
                  <label
                    >开放<input
                      required
                      v-model="form.stages[k].start" /></label
                  ><label
                    >关闭<input required v-model="form.stages[k].end" /></label
                  ><label
                    >时限（分钟）<input
                      type="number"
                      min="1"
                      max="1440"
                      required
                      v-model="form.stages[k].minutes"
                  /></label>
                </div>
                <label class="check" v-for="q in pool"
                  ><input
                    type="checkbox"
                    v-model="form.stages[k].ids"
                    :value="q.id"
                  />题 {{ q.id }} · {{ q.family }} · 审核 #{{ q.approval }} ·
                  知识点 {{ q.entry }}</label
                ></template
              >
            </div>
          </template>
          <label v-if="selected"
            >修改依据<input v-model="reason" required
          /></label>
          <div class="actions">
            <button class="primary" :disabled="!pool.length">保存草稿</button
            ><button type="button" @click="editing = false">取消</button>
          </div>
        </form>
        <template v-else-if="!selected">
          <p v-if="!projects.length && !busy && !error" class="card module">
            暂无你负责的实验项目。
          </p>
          <section class="card module" v-for="p in projects">
            <span class="tag"
              >{{ p.state }} ·
              {{ p.dataset === "synthetic" ? "合成测试" : "正式研究" }}</span
            >
            <h2>{{ p.name }}</h2>
            <button class="secondary" @click="run(() => open(p.id))">
              {{ exporting ? "配置导出" : "查看项目" }} · v{{ p.version }}
            </button>
          </section>
        </template>
        <StudyExport
          v-else-if="exporting"
          :project="selected"
          @refresh="refresh"
        />
        <template v-else>
          <section class="card module">
            <span class="tag"
              >{{ selected.dataset }} · {{ selected.state }} · v{{
                selected.version
              }}
              · {{ selected.locked ? "已锁定" : "未锁定" }}</span
            >
            <h2>{{ selected.name }}</h2>
            <p>{{ config.goal }}</p>
            <p>
              {{ config.method }}分组 ·
              {{ config.arms.map((a: Row) => a.name + " H" + a.h).join(" / ") }}
            </p>
            <p v-for="k in stages.filter((k) => config.stages[k])">
              {{ k }} · {{ config.stages[k].start }} 至
              {{ config.stages[k].end }} · {{ config.stages[k].minutes }} 分钟
            </p>
            <details>
              <summary>方案与版本历史</summary>
              <div v-for="v in selected.versions">
                v{{ v.version }} · {{ v.created }} · {{ v.reason }} · 策略 #{{
                  v.policy_id
                }}
                <pre>{{ v.config }}</pre>
              </div>
            </details>
            <label
              >操作依据（批准时填写线下审批依据）<input
                v-model="reason"
                maxlength="500"
            /></label>
            <div class="actions">
              <template v-if="selected.state === '草稿'">
                <button class="secondary" @click="edit">编辑为新版本</button
                ><button
                  class="primary"
                  v-if="!selected.locked"
                  @click="run(() => action('锁定'))"
                >
                  锁定方案
                </button></template
              >
              <button
                v-for="a in selected.next"
                class="secondary"
                :disabled="a === '待审核' && !selected.locked"
                @click="run(() => action(a))"
              >
                转为{{ a }}
              </button>
            </div>
          </section>
          <section class="card module">
            <h2>参与进度 · {{ selected.subjects.length }} 人</h2>
            <template v-if="selected.state === '招募中'"
              ><label
                >授权的学生账号（每行一个，仅用于建立映射）<textarea
                  v-model="names"
                />
              </label>
              <button
                class="secondary"
                @click="
                  run(() =>
                    action('纳入', { users: names.trim().split(/\s+/) }),
                  )
                "
              >
                分配邀请
              </button></template
            >
            <p>
              请在招募期完成同意确认。启用前测时，所有纳入者须完成前测才能分组。小样本可能不稳定。
            </p>
            <div class="block" v-for="s in selected.subjects">
              <b>{{ s.code }}</b> · {{ s.consent }} · {{ s.arm || "未分组" }}
              <p v-if="!s.included && s.consent === '已同意'">缺席 · 未纳入</p>
              <button
                v-if="
                  selected.state === '暂停' &&
                  s.included &&
                  !s.arm &&
                  config.stages.前测 &&
                  !s.progress.前测?.finished &&
                  Date.parse(
                    s.progress.前测?.deadline || config.stages.前测.end,
                  ) <= Date.now()
                "
                @click="run(() => action('记录缺席', { code: s.code }))"
              >
                记录前测缺席并排除
              </button>
              <p v-if="s.delayed">
                延迟测试窗口 · {{ s.delayed.start }} 至 {{ s.delayed.end }}
              </p>
              <p v-for="(a, k) in s.progress">
                {{ k }} · {{ a.state }} · {{ a.start }} →
                {{ a.finished || "未提交" }} · 间隔 {{ a.gap ?? "—" }} 秒
              </p>
              <template
                v-if="
                  s.included &&
                  ((!s.arm && ['人工', '导入'].includes(config.method)) ||
                    (s.arm && selected.state === '暂停' && !s.progress.干预))
                "
              >
                <label
                  >指定条件<select v-model="assign[s.code]">
                    <option v-for="a in config.arms">{{ a.name }}</option>
                  </select></label
                >
                <button
                  v-if="s.arm"
                  @click="
                    run(() =>
                      action('调整', { code: s.code, arm: assign[s.code] }),
                    )
                  "
                >
                  批准调整
                </button></template
              >
            </div>
            <div
              class="actions"
              v-if="
                selected.state === '进行中' &&
                !selected.subjects.some((s: Row) => s.arm)
              "
            >
              <button v-if="config.method === '导入'" @click="importGroups">
                粘贴 CSV
              </button>
              <button
                class="primary"
                @click="run(() => action('分组', { assign }))"
              >
                执行{{ config.method }}分组
              </button>
            </div>
          </section>
          <section class="card module">
            <h2>质量核查</h2>
            <button class="secondary" @click="inspect()">运行检查</button>
            <details v-for="x in selected.issues">
              <summary>
                #{{ x.run }} · {{ x.issue }} ·
                {{ x.note ? "已备注" : "待核查" }}
              </summary>
              <p>{{ x.ref }} · {{ x.created }} · {{ x.rule }}</p>
              <p>{{ x.note }}</p>
              <label>处理意见<input v-model="notes[x.id]" /></label
              ><button @click="inspect(x.id)">保存意见</button>
            </details>
          </section>
          <section class="card module">
            <h2>操作记录 · 最近 200 条</h2>
            <details v-for="x in selected.audit">
              <summary>
                {{ x.created }} · {{ x.action }} ·
                {{ x.actor ? "负责人 #" + x.actor : "参与者" }}
              </summary>
              <pre>{{ x.detail }}</pre>
            </details>
          </section>
        </template>
      </fieldset></template
    >
  </div>
</template>
