<script setup lang="ts">
import Surface from "../components/Surface.vue";
import { useRouter } from "vue-router";
import { ref } from "vue";
import { ElDialog, ElMessage } from "element-plus";
import {
  Target,
  CalendarDays,
  Plus,
  Play,
  ArrowRight,
  ChevronRight,
  BookOpen,
  NotebookPen,
  BookX,
  Network,
  Clock3,
  Compass,
  ShieldCheck,
  PencilLine,
} from "@lucide/vue";
import Heading from "../components/Heading.vue";
import type { Page } from "../catalog";
import { useSession } from "../stores/session";
defineProps<{ page: Page }>();
const store = useSession(),
  edit = ref(false),
  draft = ref("");
const replacing = ref(false),
  router = useRouter();
function start() {
  if (store.hasDraft && !replacing.value) {
    replacing.value = true;
    return;
  }
  store.clearDraft();
  router.push("/chat");
}
const date = new Intl.DateTimeFormat("zh-CN", {
  year: "numeric",
  month: "long",
  day: "numeric",
  weekday: "long",
}).format(new Date());
const shortcuts = [
  [BookOpen, "课程知识", "浏览课程与章节", "/courses", "blue"],
  [NotebookPen, "独立练习", "检验学习成果", "/practice", "green"],
  [BookX, "错题复习", "回顾与巩固", "/mistakes", "orange"],
  [Network, "知识图谱", "探索知识关联", "/graph", "violet"],
] as const;
const rows = [
  [Clock3, "上次未完成", "学习任务尚未接入", "/records", "blue"],
  [Compass, "推荐复习", "暂无复习推荐", "/recommend", "violet"],
  [ShieldCheck, "待独立验证", "暂无待验证知识点", "/profile", "green"],
] as const;
function save() {
  store.goal = draft.value.trim();
  edit.value = false;
  ElMessage.success("本页学习目标已更新");
}
</script>
<template>
  <Heading :page
    ><span class="date"><CalendarDays />{{ date }}</span></Heading
  >
  <section class="hero">
    <Surface />
    <div>
      <button
        class="goal"
        @click="
          draft = store.goal;
          edit = true;
        "
      >
        <Target />当前学习目标
        <span>{{ store.goal ? "修改" : "设置目标" }}</span><PencilLine />
      </button>
      <h2>{{ store.goal || "今天想探索什么数学问题？" }}</h2>
      <p>
        {{
          store.goal
            ? "目标仅在当前页面会话有效，刷新后清除。"
            : "从一个问题开始，和 AI 学伴一起梳理解题思路。"
        }}
      </p>
      <div class="actions">
        <button class="primary" @click="start"><Plus />开始新问题</button>
        <RouterLink
          class="secondary"
          :to="store.hasDraft ? '/chat' : '/history'"
          ><Play />继续学习</RouterLink
        >
      </div>
    </div>
  </section>
  <h2 class="sectionTitle">快捷入口</h2>
  <div class="shortcuts">
    <RouterLink
      class="card shortcut"
      v-for="[icon, title, sub, path, color] in shortcuts"
      :to="path"
      :key="path"
      ><span class="tile" :class="color"><component :is="icon" /></span>
      <div>
        <strong>{{ title }}</strong>
        <p>{{ sub }}</p>
      </div>
      <ChevronRight
    /></RouterLink>
  </div>
  <div class="overview">
    <section class="card">
      <div class="row">
        <h2>学习任务</h2>
        <RouterLink to="/tasks">实验任务 <ArrowRight /></RouterLink>
      </div>
      <RouterLink
        v-for="[icon, title, sub, path, color] in rows"
        :key="path"
        class="task"
        :to="path"
        ><span class="tile" :class="color"><component :is="icon" /></span
        ><strong>{{ title }}</strong
        ><span>{{ sub }}</span
        ><ChevronRight
      /></RouterLink>
    </section>
    <section class="card">
      <div class="row">
        <h2>最近学习</h2>
        <RouterLink to="/records">查看记录 <ArrowRight /></RouterLink>
      </div>
      <div class="empty">
        <img src="/book.svg" alt="" /><strong>暂无学习记录</strong
        ><span>学习记录服务尚未接入</span>
      </div>
    </section>
  </div>
  <ElDialog v-model="replacing" title="开始新问题？" width="min(420px,92vw)"
    ><p>这会清空原有草稿。选择继续学习可返回原题。</p>
    <div class="actions">
      <RouterLink class="secondary" to="/chat">继续学习</RouterLink
      ><button class="primary" @click="start">清空并开始</button>
    </div></ElDialog
  >
  <ElDialog v-model="edit" title="当前学习目标" width="min(420px,92vw)">
    <form @submit.prevent="save">
      <label
        >本次学习目标<input
          v-model="draft"
          maxlength="40"
          placeholder="例如，理解函数极限的定义"
      /></label>
      <p>仅本次会话有效，刷新后清除。留空可取消目标。</p>
      <div class="actions">
        <button class="secondary" type="button" @click="edit = false">
          取消</button
        ><button class="primary">确认</button>
      </div>
    </form></ElDialog
  >
</template>
