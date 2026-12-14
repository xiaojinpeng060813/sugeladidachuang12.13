<script setup lang="ts">
import { ref, reactive } from "vue";
import { request, save } from "../api/client";
import Heading from "../components/Heading.vue";
import MathText from "../components/MathText.vue";
import type { Page } from "../catalog";
type Row = Record<string, any>;
const { page } = defineProps<{ page: Page }>(),
  path = page.path,
  records = path === "/records",
  rec = path === "/recommend",
  admin = page.management,
  rules = admin && path != "/admin/stats";
const courses = ref<Row[]>([]),
  course = ref<number>(),
  points = ref<Row[]>([]),
  list = ref<Row[]>([]),
  detail = ref<Row>(),
  busy = ref(false),
  error = ref(""),
  message = ref(""),
  index = ref(1),
  more = ref(false),
  info = ref<Row>({}),
  params = ref<Row>({}),
  reason = ref(""),
  stage = ref("product"),
  version = ref<number>(),
  snapshot = ref<number>(),
  forms = reactive<Record<number, Row>>({});
const fields: Record<string, string> = {
  stable: "稳定所需题组数",
  days: "独立作答日期数",
  errors: "连续不一致次数",
  strong: "强提示起点 H",
  gap: "推迟天数",
  idle: "交互上限（秒）",
  stale: "近期窗口（天）",
};
const labels: Record<string, string> = {
  offered: "待查看",
  seen: "已查看",
  later: "稍后",
  accepted: "已接受",
  started: "进行中",
  done: "已完成",
  rejected: "已拒绝",
  abandoned: "已放弃",
};
const time = (s: string) => new Date(s).toLocaleString();
const get = (p: string) => request<Row>("/learning/" + p);
async function run(fn: () => Promise<void>) {
  if (busy.value) return;
  busy.value = true;
  error.value = "";
  message.value = "";
  try {
    await fn();
  } catch (e) {
    error.value = String(e) + "。请检查记录开关、规则版本或任务状态。";
  } finally {
    busy.value = false;
  }
}
async function load(n = 1) {
  detail.value = undefined;
  if (!records && !rules) {
    if (!courses.value.length) {
      for (let i = 1; ; i++) {
        const data = await request<Row>(
          "/courses?page=" + i + (admin ? "&manage=1" : ""),
        );
        courses.value.push(...data.items);
        if (!data.more) break;
      }
      course.value = courses.value[0]?.id;
    }
    points.value = [];
    if (course.value) {
      if (admin) info.value = await get("stats/" + course.value);
      else points.value = (await get("course/" + course.value)).points;
    }
  }
  if (records || rec || rules) {
    const data = await get(
      (records ? "events" : rec ? "recommend" : "rules") + "?page=" + n,
    );
    list.value = data.items;
    more.value = data.more;
    index.value = n;
    if (rules) {
      info.value = data;
      if (n === 1) {
        version.value = data.active;
        params.value = {
          ...(list.value.find((x) => x.id === data.active) || list.value[0])
            .params,
        };
      }
    }
    if (rec) for (const r of list.value) forms[r.id] ??= {};
  }
}
function generate(id: number) {
  run(async () => {
    await save("/learning/recommend", {
      entry: id,
      nonce: crypto.randomUUID(),
    });
    await load();
    message.value = "已获取建议，请在学习推荐查看。";
  });
}
function feedback(r: Row, action: string) {
  run(async () => {
    await save("/learning/recommend/" + r.id, {
      action,
      ...(["try", "done"].includes(action) ? forms[r.id] : {}),
    });
    await load(index.value);
    message.value =
      action === "done" && r.exercise
        ? "已保存作答并更新画像证据"
        : "已保存操作";
  });
}
function publish() {
  run(async () => {
    await save("/learning/rules", {
      params: params.value,
      base: info.value.active,
      reason: reason.value,
      stage: stage.value,
    });
    await load();
    message.value = "已保存新版本";
  });
}
function replay() {
  run(async () => {
    const r = await save<Row>("/learning/replay", {
      policy: version.value,
      snapshot: snapshot.value,
    });
    message.value =
      "截止 " +
      time(r.cutoff) +
      " · 原状态 " +
      r.before +
      " → 比较结果 " +
      r.after +
      " · 重算记录 #" +
      r.id;
  });
}
function evidence(id?: number) {
  run(async () => {
    detail.value = id ? await get("profile/" + id) : { events: [], items: [] };
  });
}
run(() => load());
</script>
<template>
  <Heading :page />
  <div class="learn">
    <p role="status" v-if="busy">加载或计算中…</p>
    <p class="error" v-if="error">
      {{ error }} <button @click="run(() => load())">重试</button>
    </p>
    <p role="status" v-if="message">
      {{ message }}
      <RouterLink v-if="!admin" to="/recommend">学习推荐</RouterLink>
    </p>
    <fieldset :disabled="busy">
      <section class="card module" v-if="!records && !rules">
        <label
          >课程<select v-model="course" @change="run(() => load())">
            <option v-for="c in courses" :value="c.id">{{ c.name }}</option>
          </select></label
        >
        <p v-if="!course && !busy">暂无可用课程</p>
        <template v-if="!admin"
          ><p>
            画像依据现有记录临时判断，仅用于辅助复习。独立题组数统计最近一次不一致之后有理由的独立首答。理由质量与步骤完整性未评分。
          </p>
          <div v-if="!points.some((p) => p.snapshot)">
            <button class="secondary" @click="evidence()">学习证据详情</button>
            {{ points.length ? "暂无画像快照" : "暂无已发布知识点" }}
          </div>
          <article v-for="p in points" :key="p.id">
            <h2>{{ p.name }}</h2>
            <template v-if="p.snapshot">
              <p>
                {{ p.snapshot.data.explanation }} · 规则 v{{
                  p.snapshot.policy_id
                }}
                · {{ p.snapshot.dataset }}
              </p>
              <p>
                {{ p.snapshot.data.events.length }} 条证据 ·
                {{ p.snapshot.data.start || "暂无" }} 至
                {{ p.snapshot.data.end || "暂无" }} · 独立题组
                {{ p.snapshot.data.independent }} · 强提示辅助
                {{ p.snapshot.data.assisted }} 次 · 迁移
                {{
                  p.snapshot.data.transfer === null
                    ? "待验证"
                    : p.snapshot.data.transfer
                      ? "一致"
                      : "待核对"
                }}
              </p>
              <p>
                主动求助 {{ p.snapshot.data.requests }} 次 · 再答或修正
                {{ p.snapshot.data.corrections }} 次 · 最高帮助 H{{
                  p.snapshot.data.peak
                }}
              </p>
              <p v-if="p.snapshot.data.stale">近期缺少新证据</p>
              <p v-if="p.snapshot.data.conflict">证据冲突，请结合时间线复核</p>
              <p v-if="p.snapshot.data.review">
                待复核 · {{ p.snapshot.data.issues.join("、") || "结论不确定" }}
              </p>
              <button class="secondary" @click="evidence(p.id)">
                学习证据详情
              </button>
            </template>
            <p v-else>证据不足，等待独立验证</p>
            <button class="primary" @click="generate(p.id)">
              获取下一步建议
            </button>
          </article>
          <div v-if="detail">
            <h2>学习证据详情</h2>
            <p v-if="!detail.events.length">暂无知识点关联记录</p>
            <p v-for="s in detail.items">
              {{ time(s.cutoff) }} · {{ s.data.explanation }} · v{{
                s.policy_id
              }}
            </p>
            <p v-for="e in detail.events">
              #{{ e.id }} {{ time(e.created) }} · {{ e.status }} ·
              {{ e.evidence?.source }} · 此前 H{{ e.evidence?.help }}
              {{ e.evidence?.correction }}
            </p>
            <button @click="detail = undefined">收起</button>
          </div>
        </template>
        <template v-else-if="course">
          <p>
            日常学习汇总 · 规则 v{{ info.version }} ·
            排除测试和模拟。仅描述观察结果。
          </p>
          <p v-if="info.suppressed">数据不足，已隐藏小样本统计。</p>
          <template v-else
            ><div
              v-for="(label, key) in {
                states: '画像分布',
                hints: '提示使用',
                issues: '待复核问题',
                outcomes: '推荐状态',
                performance: '已完成练习的观察结果',
                quality: '判断记录',
              }"
            >
              <h3>{{ label }}</h3>
              <span v-for="(v, k) in info[key]">{{ k }} · {{ v }}　</span
              ><span v-if="!Object.keys(info[key] || {}).length">数据不足</span>
            </div></template
          >
          <p v-if="info.snapshots">
            可重算的快照编号
            <span v-for="s in info.snapshots">
              #{{ s.id }}（v{{ s.policy_id }}）
            </span>
          </p>
        </template>
      </section>
      <section class="card module" v-if="rules">
        <h2>画像与推荐共用规则 · 当前 v{{ info.active || "不可用" }}</h2>
        <p>
          产品版立即生效，理论与预测试版本仅供比较。正式研究锁定待第六阶段。
        </p>
        <div class="grid">
          <label v-for="(label, k) in fields"
            >{{ label }}<input type="number" v-model.number="params[k]"
          /></label>
        </div>
        <label
          >版本用途<select v-model="stage">
            <option value="product">产品</option>
            <option value="pilot">预测试</option>
            <option value="theory">理论</option>
          </select></label
        >
        <label>变更说明<input v-model="reason" /></label
        ><button class="primary" :disabled="!reason.trim()" @click="publish">
          保存新规则版本
        </button>
        <h3>按原截止时间重新计算</h3>
        <label
          >课程统计中的快照编号<input type="number" v-model.number="snapshot"
        /></label>
        <label
          >比较规则版本<input type="number" v-model.number="version" /></label
        ><button class="secondary" @click="replay">计算并比较</button>
        <p v-for="r in list">
          v{{ r.id }} · {{ r.stage }} · {{ time(r.created) }} · {{ r.reason }}
        </p>
      </section>
      <template v-if="rec">
        <h2>建议与任务历史</h2>
        <section class="card module" v-for="r in list" :key="r.id">
          <span class="tag">{{ labels[r.state] }}</span> {{ r.dataset }} ·
          {{ time(r.created) }}
          <h2>{{ r.name }} · {{ r.kind }}</h2>
          <p>{{ r.reason }}</p>
          <p>
            快照 #{{ r.snapshot_id }} · {{ r.basis.events.length }} 条依据 ·
            规则 v{{ r.policy_id }} · 提示上限 H{{ r.basis.max_hint }}
          </p>
          <p v-if="r.due">建议复习 {{ time(r.due) }}</p>
          <p v-if="!r.valid">内容已失效，请拒绝或放弃后重新获取。</p>
          <template v-if="r.valid">
            <button
              v-if="r.state === 'offered'"
              class="secondary"
              @click="feedback(r, 'seen')"
            >
              查看推荐详情
            </button>
            <p v-else>
              依据事件 {{ r.basis.events.join("、") || "尚无，初始建议" }}
              {{ r.basis.edge ? " · 先修关系 #" + r.basis.edge : "" }}
            </p>
            <button
              v-if="['seen', 'later'].includes(r.state)"
              class="primary"
              @click="feedback(r, 'accepted')"
            >
              接受
            </button>
            <button
              v-if="['seen', 'accepted'].includes(r.state)"
              class="secondary"
              @click="feedback(r, 'later')"
            >
              稍后
            </button>
            <button
              v-if="r.state === 'accepted'"
              class="primary"
              @click="feedback(r, 'started')"
            >
              开始任务
            </button>
            <div v-if="r.state === 'started'" :data-task="r.id">
              <MathText :text="r.content" />
              <template v-if="r.exercise">
                <label
                  >我的答案（表达式，显式乘号）<input
                    v-model="forms[r.id].answer"
                    maxlength="140"
                /></label>
                <label>步骤<textarea v-model="forms[r.id].steps" /></label>
                <label
                  >关键理由及适用条件<textarea v-model="forms[r.id].reason" />
                </label>
                <template v-if="r.basis.max_hint">
                  <button
                    v-if="!r.result.try"
                    :disabled="!forms[r.id].answer"
                    @click="feedback(r, 'try')"
                  >
                    核验初答
                  </button>
                  <p v-else>
                    初答 ·
                    {{
                      r.result.try === "verified_correct"
                        ? "一致"
                        : r.result.try === "inconsistency_found"
                          ? "请核对"
                          : "无法判断"
                    }}
                  </p>
                  <button v-if="!r.result.hint" @click="feedback(r, 'hint')">
                    {{
                      r.basis.max_hint === 5
                        ? "查看提示或完整解析"
                        : "请求开放追问"
                    }}
                  </button>
                  <p v-else>
                    H{{ r.result.h }} · {{ r.result.hint }}
                  </p></template
                ></template
              >
              <button
                class="primary"
                :disabled="r.exercise && !forms[r.id].answer"
                @click="feedback(r, 'done')"
              >
                提交并完成
              </button>
            </div>
          </template>
          <button
            v-if="['seen', 'accepted', 'later', 'offered'].includes(r.state)"
            @click="feedback(r, 'rejected')"
          >
            拒绝
          </button>
          <button
            v-if="r.state === 'started'"
            @click="feedback(r, 'abandoned')"
          >
            放弃任务
          </button>
          <p v-if="r.after_id">
            核验结果 · {{ r.result.status }} · H{{ r.result.h }} · 更新后快照
            #{{ r.after_id }}
          </p>
        </section></template
      >
      <template v-if="records">
        <p>
          近 90 天 · 本地时间 ·
          有效交互时间是扣除已知中断和等待的估计，缺失时不推断。
        </p>
        <section v-for="e in list" class="card module">
          <strong>{{ e.kind }} · {{ e.mode }}</strong
          >　{{ e.dataset }} · {{ time(e.created) }}
          <p>
            #{{ e.id }} {{ e.status }} {{ e.h != null ? "H" + e.h : "" }}
            {{ e.d ? "D" + e.d : "" }} {{ e.evidence?.correction }}
          </p>
          <details v-if="e.submission?.answer">
            <summary>查看本次作答</summary>
            <p>{{ e.submission.answer }}</p>
            <p>{{ e.submission.steps }} {{ e.submission.reason }}</p>
          </details>
          <p v-if="e.evidence">
            {{ e.evidence.source }} ·
            {{
              e.evidence.time
                ? e.evidence.time.active + " 秒（估计）"
                : "用时数据不完整"
            }}
            {{
              e.evidence.wait_ms != null
                ? " · 系统等待 " + e.evidence.wait_ms + " ms"
                : ""
            }}
          </p>
          <RouterLink
            v-if="e.conversation_id"
            :to="'/chat?id=' + e.conversation_id"
            >查看原对话</RouterLink
          >
        </section></template
      >
      <p v-if="(records || rec) && !list.length && !busy">暂无记录</p>
      <button v-if="index > 1" @click="run(() => load(index - 1))">
        上一页</button
      ><button v-if="more" @click="run(() => load(index + 1))">下一页</button>
    </fieldset>
  </div>
</template>
<style scoped>
.learn {
  overflow-wrap: anywhere;
  line-height: 1.75;
}
.learn fieldset {
  padding: 0;
  border: 0;
  min-width: 0;
  margin: 0;
}
.learn section {
  margin: 16px 0;
}
.learn article {
  padding: 18px 0;
  border-top: 1px solid #e4e9f1;
}
.learn label {
  display: block;
  margin: 12px 0;
}
.learn button {
  margin: 6px 8px 6px 0;
  min-height: 44px;
}
.learn select,
.learn input,
.learn textarea {
  display: block;
  width: 100%;
  min-height: 44px;
  border: 1px solid #c7d2e4;
  border-radius: 10px;
  background: white;
  padding: 10px;
  font: inherit;
}
.grid {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(200px, 100%), 1fr));
  gap: 12px;
}
</style>
