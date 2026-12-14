<script setup lang="ts">
import { ref, onMounted } from "vue";
import { request, save } from "../api/client";
import Heading from "../components/Heading.vue";
import MathText from "../components/MathText.vue";
import type { Page } from "../catalog";
import "../styles/study.css";
defineProps<{ page: Page }>();
type Row = Record<string, any>;
const list = ref<Row[]>([]),
  active = ref<Row>(),
  test = ref<Row>(),
  busy = ref(false),
  message = ref(""),
  error = ref(""),
  help = ref<Record<string, string>>({});
async function run(fn: () => Promise<void>) {
  if (busy.value) return;
  busy.value = true;
  message.value = error.value = "";
  try {
    await fn();
  } catch (e) {
    error.value = String(e);
  } finally {
    busy.value = false;
  }
}
async function load() {
  list.value = (await request<Row>("/my-studies")).items;
}
onMounted(() => run(load));
function act(p: Row, action: string, question?: number) {
  if (
    ["已同意", "未同意", "撤回", "提交"].includes(action) &&
    !confirm("确认此操作（" + action + "）？提交后无法修改，撤回后停止采集。")
  )
    return;
  run(async () => {
    const result = await save<Row>("/my-studies/" + p.id, {
      action,
      version: p.version,
      stage: p.stage,
      question,
      answers: ["暂停", "提交", "保存"].includes(action)
        ? test.value?.answers
        : undefined,
    });
    if (action === "开始") {
      test.value = result;
      active.value = p;
      help.value = {};
      return;
    }
    if (question) {
      help.value[question] =
        (result.h ? "H" + result.h + " · " : "") + result.reply;
      return;
    }
    if (action !== "保存") {
      active.value = test.value = undefined;
      await load();
    }
    message.value =
      action === "保存" ? "草稿已保存" : "已记录「" + action + "」";
  });
}
const time = (t: string) => new Date(t).toLocaleString();
</script>
<template>
  <div class="study">
    <Heading :page="page" />
    <p role="alert" v-if="error" class="error">
      {{ error }}
      <button
        @click="
          active = test = undefined;
          run(load);
        "
      >
        返回并刷新
      </button>
    </p>
    <p role="status">{{ busy ? "正在处理…" : message }}</p>
    <fieldset :disabled="busy">
      <section v-if="active && test" class="card module">
        <span class="tag"
          >{{ active.dataset === "synthetic" ? "合成测试" : "正式研究" }} ·
          {{ active.stage }}</span
        >
        <h2>{{ active.info.name }}</h2>
        <p>截止 {{ time(test.deadline) }} · 暂停仍计时。请保存草稿后离开。</p>
        <strong>{{
          test.h ? "本地引导 · 最高 H" + test.h : "无提示测评 · 请独立完成"
        }}</strong>
        <p v-if="test.adaptive">优先排列前测中核验不一致的知识点。</p>
        <div v-for="(q, i) in test.questions" :key="q.id" class="block">
          <b>第 {{ Number(i) + 1 }} 题</b><MathText :text="q.text" />
          <label
            >作答（数学表达式）<textarea
              maxlength="500"
              v-model="test.answers[q.id]"
            />
          </label>
          <div class="actions" v-if="test.h">
            <button class="secondary" @click="act(active, '提示', q.id)">
              请求提示
            </button>
            <button
              class="secondary"
              v-if="test.knowledge"
              @click="act(active, '知识', q.id)"
            >
              查看关联知识
            </button>
            <button
              class="secondary"
              v-if="test.h === 5"
              @click="act(active, '解析', q.id)"
            >
              完整解析
            </button>
          </div>
          <MathText v-if="help[q.id]" :text="help[q.id]" />
        </div>
        <div class="actions">
          <button class="secondary" @click="act(active, '保存')">
            保存草稿</button
          ><button class="secondary" @click="act(active, '暂停')">暂停</button
          ><button class="primary" @click="act(active, '提交')">提交测评</button
          ><button @click="act(active, '撤回')">撤回参与</button>
        </div>
      </section>
      <template v-else>
        <button class="secondary" @click="run(load)">刷新任务</button>
        <section v-if="!list.length && !busy && !error" class="card module">
          暂无分配给你的实验任务。
        </section>
        <section v-for="p in list" :key="p.id" class="card module">
          <span class="tag"
            >{{ p.dataset === "synthetic" ? "合成测试" : "正式研究" }} · 第
            {{ p.version }} 版</span
          >
          <h2>{{ p.info.name }}</h2>
          <p>{{ p.info.description }}</p>
          <p>目的 · {{ p.info.goal }}</p>
          <div class="block">
            <b>知情同意 · {{ p.info.form }} · {{ p.consent }}</b>
            <p>{{ p.info.consent }}</p>
            <p>
              采集 {{ p.info.collection.join("、") }}。保留方案 ·
              {{ p.info.retention }}
            </p>
            <p>在线确认仅记录你的选择。如有疑问，请先咨询项目负责人。</p>
            <div
              class="actions"
              v-if="p.consent === '待确认' && p.state === '招募中'"
            >
              <button class="primary" @click="act(p, '已同意')">
                我已阅读并同意</button
              ><button class="secondary" @click="act(p, '未同意')">
                不同意
              </button>
            </div>
          </div>
          <b>{{ p.state }} · {{ p.status }}</b>
          <template v-if="p.consent === '已同意'">
            <p v-for="(a, k) in p.progress">
              {{ k }} · {{ a.state }} {{ time(a.start) }}
            </p>
            <p v-if="p.window">
              {{ p.stage }} · {{ time(p.window.start) }} 至
              {{ time(p.window.end) }} · 限时 {{ p.window.minutes }} 分钟
            </p>
            <div class="actions">
              <button
                v-if="
                  p.state === '进行中' &&
                  ['未开始', '暂停', '作答中'].includes(p.status)
                "
                class="primary"
                @click="act(p, '开始')"
              >
                {{ p.status === "未开始" ? "开始" : "恢复"
                }}{{ p.stage }}</button
              ><button @click="act(p, '撤回')">撤回参与</button>
            </div>
          </template>
        </section></template
      >
    </fieldset>
  </div>
</template>
