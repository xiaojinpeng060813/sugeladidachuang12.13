<script setup lang="ts">
import { computed, ref } from "vue";
import { useRoute, useRouter } from "vue-router";
import { request, save } from "../api/client";
import MathText from "../components/MathText.vue";
import { ElMessage } from "element-plus";
import { useSession } from "../stores/session";
const store = useSession(),
  router = useRouter(),
  id = useRoute().query.id;
type Message = { id: number; role: string; status: string; content: string };
const busy = ref(false),
  error = ref(""),
  mode = ref(""),
  ready = ref(false),
  items = ref<Message[]>([]),
  more = ref(false),
  index = ref(1);
async function load(n = 1) {
  busy.value = true;
  error.value = "";
  try {
    const config = await request<{ mode: string; ready: boolean }>("/model");
    mode.value = config.mode;
    ready.value = config.ready;
    if (id) {
      const data = await request<{
        items: Message[];
        more: boolean;
        session: { mode: string };
      }>("/sessions/" + Number(id) + "/messages?page=" + n);
      items.value = data.items;
      index.value = n;
      more.value = data.more;
      if (data.session.mode !== mode.value) {
        mode.value = data.session.mode;
        ready.value = false;
        error.value = "服务模式已切换，请新建会话";
      }
    }
  } catch (e) {
    error.value = (e as Error).message;
    ready.value = false;
  } finally {
    busy.value = false;
  }
}
const content = computed(() =>
  [
    store.question.trim(),
    store.steps.trim() && "已有步骤：" + store.steps.trim(),
    store.formula.trim() && "$$" + store.formula.trim() + "$$",
  ]
    .filter(Boolean)
    .join("\n"),
);
async function send() {
  busy.value = true;
  let target = Number(id);
  try {
    if (!target)
      target = (
        await save<{ id: number }>("/sessions", {
          title: Array.from(content.value).slice(0, 80).join(""),
          mode: mode.value,
        })
      ).id;
    await save("/sessions/" + target + "/messages", { content: content.value });
    store.clearDraft();
  } catch (e) {
    ElMessage.error((e as Error).message);
  } finally {
    if (!id && target) await router.replace("/chat?id=" + target);
    else await load();
    busy.value = false;
  }
}
load();
</script>
<template>
  <span class="tag" v-if="mode">{{
    mode === "mock" ? "模拟模式 · 测试回复" : "真实模式"
  }}</span>
  <p role="status" v-if="busy">正在处理…</p>
  <p class="error" v-else-if="error">{{ error }}</p>
  <p v-else-if="!ready">模型未配置或不可用</p>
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
          ? " · 调用失败"
          : m.status === "pending"
            ? " · 待处理"
            : ""
      }}</small
    >
    <MathText :text="m.content" />
  </article>
  <button v-if="index > 1" @click="load(index - 1)">更新消息</button>
  <slot v-if="!items.length" name="empty" />
  <fieldset style="min-width: 0; border: 0; padding: 0" :disabled="busy">
    <slot />
  </fieldset>
  <div class="actions">
    <small>{{ content.length }} / 6000</small
    ><button
      class="primary"
      :disabled="busy || !ready || !content || content.length > 6000"
      @click="send"
    >
      发送问题
    </button>
  </div>
</template>
