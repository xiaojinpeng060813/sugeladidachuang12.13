<script setup lang="ts">
import { ref, onMounted, onUnmounted } from "vue";
import { save, request } from "../api/client";
import { useRoute } from "vue-router";
const route = useRoute(),
  active = ref(false),
  error = ref(""),
  ready = ref(false),
  dataset = ref("");
async function toggle(value?: boolean) {
  try {
    const result = await (value === undefined
      ? request<any>("/learning/notice")
      : save<any>("/learning/notice", { enabled: value, version: "notice-1" }));
    active.value = result.enabled;
    dataset.value = result.dataset;
    ready.value = true;
    error.value = "";
    if (active.value) log("进入页面");
  } catch (e) {
    error.value = String(e);
  }
}
let started = false;
function log(kind: string, taskKey?: string) {
  if (!active.value) return;
  const task =
    taskKey ||
    document
      .querySelector("[data-task]:focus-within")
      ?.getAttribute("data-task");
  save("/learning/events", {
    kind,
    nonce: crypto.randomUUID(),
    page: route.path,
    session:
      route.path === "/chat" ? Number(route.query.id) || undefined : undefined,
    task: task ? Number(task) : undefined,
  }).catch(() => (error.value = "本次记录不完整"));
}
function visibility() {
  const tasks = document.querySelectorAll<HTMLElement>("[data-task]");
  if (tasks.length)
    tasks.forEach((el) =>
      log(document.hidden ? "离开" : "返回", el.dataset.task),
    );
  else log(document.hidden ? "离开" : "返回");
}
function input() {
  if (!started && route.path === "/chat") {
    started = true;
    log("开始作答");
  }
}
function opened(e: Event) {
  if ((e.target as HTMLElement)?.matches?.(".bubble details[open]"))
    log("查看依据");
}
onMounted(() => {
  toggle();
  document.addEventListener("visibilitychange", visibility);
  document.addEventListener("input", input);
  document.addEventListener("toggle", opened, true);
});
onUnmounted(() => {
  document.removeEventListener("visibilitychange", visibility);
  document.removeEventListener("input", input);
  document.removeEventListener("toggle", opened, true);
});
</script>
<template>
  <div class="tracking">
    <div>
      <strong>学习记录{{ active ? "已开启" : "未开启" }}</strong> ·
      {{ dataset === "live" ? "日常学习" : "开发或演示环境"
      }}<br />开启后记录作答、步骤、追问、提示、修正、推荐反馈与页面离开时间，用于个人画像、复习建议和课程汇总。可随时暂停，已有记录保留。对话本身仍保存到历史。
    </div>
    <button v-if="ready" class="secondary" @click="toggle(!active)">
      {{ active ? "暂停记录" : "开启学习记录" }}</button><span v-if="error"
      >{{ error }} <button @click="toggle()">重试</button></span
    >
  </div>
</template>
<style scoped>
.tracking {
  display: flex;
  align-items: center;
  gap: 14px;
  flex-wrap: wrap;
  background: #ebf3ff;
  color: #304976;
  padding: 14px 18px;
  border-radius: 14px;
  margin-bottom: 20px;
  font-size: 14px;
  line-height: 1.7;
}
.tracking div {
  flex: 1 1 300px;
}
</style>
