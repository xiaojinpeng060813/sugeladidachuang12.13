<script setup lang="ts">
import { ref, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { request, save } from "../api/client";
import MathText from "../components/MathText.vue";
import { useSession } from "../stores/session";
type Row = Record<string, any>;
const store = useSession(),
  router = useRouter(),
  id = Number(useRoute().query.id);
const mode = ref(""),
  ready = ref(false),
  busy = ref(false),
  error = ref(""),
  session = ref<Row>({ status: "open" }),
  items = ref<Row[]>([]),
  index = ref(1),
  more = ref(false),
  summary = ref(""),
  courses = ref<Row[]>([]),
  chapters = ref<Row[]>([]);
const op = ref("equal"),
  expr = ref(""),
  point = ref(0);
const ops: Record<string, string> = {
  equal: "表达式等价",
  simplify: "化简结果",
  diff: "求导",
  integral: "原函数（含 +C）",
  limit: "双侧极限",
  left: "左极限",
  right: "右极限",
  left_diff: "左导数",
  right_diff: "右导数",
  value: "函数值",
  root: "检验方程的一个根",
  solve: "一次方程求解",
};
const states: Record<string, string> = {
  verified_correct: "在指定核验范围内一致",
  inconsistency_found: "发现不一致，请核对表达式和条件",
  insufficient_conditions: "条件不足，请核对定义域、常数或方向",
  unable_to_determine: "无法可靠判断",
  unsupported_operation: "暂不支持此操作",
  parse_error: "无法解析，请检查表达式格式",
  timeout: "计算超时",
};
const content = computed(() =>
  [
    store.question,
    store.answer,
    store.steps,
    store.reason,
    store.formula,
    store.difficulty,
  ]
    .join("")
    .trim(),
);
async function list(path: string) {
  let rows: Row[] = [];
  for (let i = 1; ; i++) {
    const r = await request<Row>(path + "page=" + i);
    rows.push(...r.items);
    if (!r.more) return rows;
  }
}
async function selectCourse() {
  session.value.chapter_id = undefined;
  chapters.value = [];
  if (session.value.course_id)
    try {
      chapters.value = await list(
        "/chapters?course_id=" + session.value.course_id + "&",
      );
    } catch (e) {
      error.value = String(e);
    }
}
async function load(n = 1) {
  busy.value = true;
  error.value = "";
  try {
    const config = await request<Row>("/model");
    mode.value = config.mode;
    ready.value = config.ready;
    if (id) {
      const data = await request<Row>(
        "/sessions/" + id + "/messages?page=" + n,
      );
      items.value = data.items;
      session.value = data.session;
      summary.value = data.summary;
      more.value = data.more;
      index.value = n;
      mode.value = data.session.mode;
      if (mode.value !== config.mode) {
        ready.value = false;
        error.value = "服务模式已切换，请新建会话";
      }
    } else courses.value = await list("/courses?");
  } catch (e) {
    error.value = (e as Error).message;
    ready.value = false;
  } finally {
    busy.value = false;
  }
}
async function send(action: string, retry?: Row) {
  if (busy.value) return;
  let target = id;
  const payload: Row = retry || { nonce: crypto.randomUUID(), action };
  if (!retry && !["pause", "resume", "hint", "end"].includes(action)) {
    Object.assign(payload, {
      content: store.question,
      steps: store.steps,
      answer: store.answer,
      reason: store.reason,
      difficulty: store.difficulty,
      formula: store.formula,
    });
    if (action === "verify")
      payload.check = {
        op: op.value,
        expr: expr.value,
        point: point.value,
        answer: store.answer,
      };
  }
  busy.value = true;
  error.value = "";
  try {
    if (!target)
      target = (
        await save<Row>("/sessions", {
          title: (content.value || expr.value).slice(0, 80),
          mode: mode.value,
          course_id: session.value.course_id,
          chapter_id: session.value.chapter_id,
          restricted: !!session.value.restricted,
        })
      ).id;
    sessionStorage.setItem("pendingTurn:" + target, JSON.stringify(payload));
    await save("/sessions/" + target + "/messages", payload);
    sessionStorage.removeItem("pendingTurn:" + target);
    if (payload.content !== undefined) store.clearDraft();
  } catch (e) {
    error.value = (e as Error).message;
    if (target && !error.value.includes("超时"))
      sessionStorage.removeItem("pendingTurn:" + target);
  } finally {
    if (!id && target) await router.replace("/chat?id=" + target);
    else if (!error.value) await load();
    busy.value = false;
  }
}
function retryPending() {
  const raw = sessionStorage.getItem("pendingTurn:" + id);
  if (raw) send("", JSON.parse(raw));
}
const pending = computed(() => {
  void busy.value;
  return !!sessionStorage.getItem("pendingTurn:" + id);
});
load();
</script>
<template>
  <span class="tag" v-if="mode">{{
    mode === "mock" ? "模拟模式 · 测试回复" : "真实模式"
  }}</span>
  <span v-if="session.restricted"> · 无提示练习</span>
  <p role="status" v-if="busy">正在处理…</p>
  <p class="error" v-if="error">
    {{ error }} <button @click="load()">刷新记录</button>
  </p>
  <p v-else-if="!busy && !ready">模型未配置或不可用</p>
  <button v-if="pending && !busy" @click="retryPending">重试上次请求</button>
  <button v-if="more" @click="load(index + 1)">更早消息</button>
  <article
    class="bubble"
    :class="{ mine: m.role === 'user' }"
    v-for="m in items"
    :key="m.id"
  >
    <small
      >{{ m.role === "user" ? "我" : "学伴" }}
      {{
        m.status === "failed"
          ? " · 调用失败，请重新提交"
          : m.status === "pending"
            ? " · 待处理"
            : ""
      }}</small
    >
    <MathText :text="m.content" />
    <template v-if="m.teaching">
      <p class="turnMeta">
        H{{ m.teaching.h }} ·
        {{ m.teaching.d ? "D" + m.teaching.d : "难度未定" }} ·
        {{ m.teaching.strategy }} · {{ m.teaching.phase }}
      </p>
      <p v-if="m.teaching.context_truncated">本轮使用原题、最近四轮和本次输入，请补充更早的必要条件。</p>
      <p v-if="m.teaching.review">存在不确定信息，待人工核查。</p>
      <p v-if="m.teaching.after_prompt">已记录为追问或提示后的修正</p>
      <p v-if="m.teaching.check">
        {{ ops[m.teaching.check.op] }} · {{ m.teaching.check.expr }} · 作答 {{ m.teaching.check.answer }} ·
        {{ states[m.teaching.math] }}
      </p>
      <details>
        <summary>{{ m.teaching.goal }} · 查看依据</summary>
        <p>{{ m.teaching.evidence }}</p>
        <p v-for="s in m.teaching.sources">
          {{ m.teaching.citations.includes(s.id) ? "引用" : "检索相关" }} ·
          {{ s.name }} · {{ s.source.file }} v{{ s.source.version }} ·
          {{ s.source.location }} · #{{ s.source.fragment }}
        </p>
      </details></template
    >
  </article>
  <button v-if="index > 1" @click="load(index - 1)">更新消息</button>
  <slot v-if="!items.length" name="empty" />
  <p v-if="session.status === 'sending'" role="status">
    正在等待本轮结果。若服务中断超过五分钟，可暂停后恢复学习。
    <button :disabled="busy" @click="load()">刷新记录</button>
    <button :disabled="busy" @click="send('pause')">暂停学习</button>
  </p>
  <p v-if="summary">{{ summary }}</p>
  <button
    v-if="session.status === 'paused'"
    :disabled="busy"
    @click="send('resume')"
  >
    恢复学习
  </button>
  <fieldset v-if="session.status === 'open'" :disabled="busy" class="compose">
    <template v-if="!id"
      ><label
        >课程依据<select v-model="session.course_id" @change="selectCourse">
          <option :value="undefined">暂不关联</option>
          <option v-for="c in courses" :value="c.id">{{ c.name }}</option>
        </select></label
      >
      <label v-if="chapters.length"
        >章节<select v-model="session.chapter_id">
          <option :value="undefined">全课程</option>
          <option v-for="c in chapters" :value="c.id">{{ c.name }}</option>
        </select></label
      >
      <label
        >学习方式<select v-model="session.restricted">
          <option :value="undefined">普通学习</option>
          <option :value="true">无提示练习</option>
        </select></label
      ></template
    >
    <slot />
    <label
      >我的答案<input v-model="store.answer" placeholder="例如 cos(x^2)"
    /></label>
    <label>理由<input v-model="store.reason" /></label>
    <label>当前困难<input v-model="store.difficulty" /></label>
    <div class="actions">
      <button
        class="primary"
        :disabled="!ready || !content || content.length > 6000"
        @click="send('answer')"
      >
        发送问题
      </button>
      <template v-if="id"
        ><button
          v-if="!session.restricted"
          :disabled="!ready"
          @click="send('hint')"
        >
          请求提示
        </button>
        <button :disabled="!ready || !store.answer" @click="send('correct')">
          提交修正答案
        </button>
        <button
          :disabled="!ready || !store.difficulty"
          @click="send('difficulty')"
        >
          标记当前困难
        </button></template
      >
    </div>
    <details v-if="!session.restricted">
      <summary>数学辅助核验</summary>
      <p>
        只核对输入式与“我的答案”。使用实变量 x、显式乘号和 ^，如
        sin(x^2)。分段值 piece(0,-x,x) 在 x 小于 0
        时取左式。方程填移项后的左式，右式为零。
      </p>
      <label
        >操作<select v-model="op">
          <option v-for="(v, key) in ops" :value="key">{{ v }}</option>
        </select></label
      >
      <label>待核验原式<input maxlength="140" v-model="expr" /></label>
      <label
        >取值或趋近点（整数）<input type="number" v-model.number="point"
      /></label>
      <button
        :disabled="!ready || !expr || !store.answer"
        @click="send('verify')"
      >
        提交并核验
      </button>
    </details>
    <div class="actions" v-if="id">
      <button @click="send('pause')">暂停学习</button
      ><button @click="send('end')">结束学习并总结</button>
    </div>
  </fieldset>
</template>
<style scoped>
.compose {
  border: 0;
  min-width: 0;
  padding: 0;
}
.compose select {
  width: 100%;
}
.compose button:not(.primary),
.turnMeta {
  background: #edf3ff;
  color: #2248bc;
  border-radius: 9px;
  padding: 10px 12px;
}
.compose details,
summary {
  margin: 16px 0;
  cursor: pointer;
}
.bubble {
  overflow-wrap: anywhere;
}
</style>
