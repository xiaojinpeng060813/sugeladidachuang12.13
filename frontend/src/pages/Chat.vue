<script setup lang="ts">
import Thread from "./Thread.vue";
import { computed, ref } from "vue";
import { ElDialog } from "element-plus";
import katex from "katex";
import "katex/dist/katex.min.css";
import { Sparkles, ChevronDown, ImagePlus, Send, Lightbulb } from "@lucide/vue";
import type { Page } from "../catalog";
import Heading from "../components/Heading.vue";
import { useSession } from "../stores/session";
defineProps<{ page: Page }>();
const store = useSession(),
  confirm = ref(false);
const expanded = ref(false);
const preview = computed(() => {
  try {
    return katex.renderToString(store.formula, {
      displayMode: true,
      trust: false,
      maxSize: 10,
      maxExpand: 200,
    });
  } catch {
    return "";
  }
});
function reset() {
  store.clearDraft();
  confirm.value = false;
}
</script>
<template>
  <Heading :page
    ><button
      class="secondary"
      :disabled="!store.hasDraft"
      @click="confirm = true"
    >
      清空草稿
    </button></Heading
  >
  <div class="chat">
    <section class="card module side">
      <button :aria-expanded="expanded" @click="expanded = !expanded">
        历史与课程 <ChevronDown />
      </button>
      <div :class="{ expanded }">
        <RouterLink to="/history">历史对话</RouterLink>
        <RouterLink to="/chat">新建对话</RouterLink>
        <RouterLink to="/courses">课程知识</RouterLink
        ><RouterLink to="/chapters">章节学习</RouterLink>
      </div>
    </section>
    <section class="card module conversation">
      <Thread
        ><template #empty
          ><div class="empty" aria-live="polite">
            <Sparkles />
            <h2>写下你的数学问题</h2>
            <span>发送后保存至历史对话。支持 $...$ 和 $$...$$。</span>
          </div></template
        >
        <label
          >数学问题<textarea
            v-model="store.question"
            rows="3"
            placeholder="描述题目和你遇到的困难…"
          ></textarea>
        </label>
        <label
          >已有解题步骤<textarea
            v-model="store.steps"
            rows="2"
            placeholder="你已经尝试了哪些方法？"
          ></textarea>
        </label>
        <label
          >公式输入（LaTeX）<input
            v-model="store.formula"
            maxlength="1500"
            placeholder="例如 x^2 + y^2"
        /></label>
        <div
          v-if="store.formula && preview"
          class="formula"
          tabindex="0"
          aria-label="公式预览"
          v-html="preview"
        ></div>
        <p class="error" v-else-if="store.formula">
          公式无法解析，保留原文 {{ store.formula }}
        </p>
        <p>图片、提示和以下学习操作尚未接入</p>
        <div class="actions">
          <button disabled><ImagePlus />题目图片</button
          ><button disabled><Lightbulb />请求提示</button>
        </div>
        <div class="actions">
          <button
            disabled
            v-for="name in [
              '提交修正答案',
              '标记当前困难',
              '结束学习',
              '保存学习记录',
            ]"
            :key="name"
          >
            {{ name }}
          </button>
        </div>
      </Thread>
    </section>
    <section class="card module context">
      <details
        open
        v-for="[title, info] in [
          ['学习目标', store.goal || '尚未设置临时目标'],
          ['知识依据', '关联定义和定理、教学资料来源尚未接入'],
          ['提示信息', '分级提示尚未接入'],
        ]"
        :key="title"
      >
        <summary>{{ title }}<ChevronDown /></summary>
        <p>{{ info }}</p>
      </details>
      <RouterLink class="secondary" to="/practice">进入独立练习</RouterLink>
    </section>
  </div>
  <ElDialog v-model="confirm" title="清空当前草稿？" width="min(400px,92vw)"
    ><p>题目、解题步骤和公式将一起清除，无法恢复。</p>
    <div class="actions">
      <button class="secondary" @click="confirm = false">取消</button
      ><button class="primary" @click="reset">确认清空</button>
    </div></ElDialog
  >
</template>
