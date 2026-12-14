<script setup lang="ts">
import ReviewQuestion from "../components/ReviewQuestion.vue";
import { ref } from "vue";
import { useRoute } from "vue-router";
import type { Page } from "../catalog";
import { request, save, user } from "../api/client";
import MathText from "../components/MathText.vue";
import { ElDialog, ElMessage } from "element-plus";
type Row = {
  id?: number;
  name: string;
  code?: string;
  teacher?: number | null;
  description?: string;
  position?: number;
  chapter_id?: number;
  course_id?: number;
  kind?: string;
  answer?: string;
  explanation?: string;
  active: boolean;
};
const { page } = defineProps<{ page: Page }>();
const query = useRoute().query,
  manage = page.management;
const questions = page.path.endsWith("questions") || page.path === "/practice";
const chapters = !questions && (page.path === "/chapters" || !!query.course_id);
const resource = questions ? "/questions" : chapters ? "/chapters" : "/courses";
const label = questions ? "题目" : chapters ? "章节" : "课程";
const rows = ref<Row[]>([]),
  draft = ref<Row>(),
  q = ref(""),
  index = ref(1),
  more = ref(false),
  busy = ref(false),
  error = ref(""),
  issue = ref("");
async function load(n = 1) {
  busy.value = true;
  error.value = "";
  try {
    const params = new URLSearchParams({
      page: String(n),
      q: q.value,
      manage: manage ? "1" : "0",
    });
    for (const k of ["course_id", "chapter_id"])
      if (query[k]) params.set(k, String(query[k]));
    const result = await request<{ items: Row[]; more: boolean }>(
      resource + "?" + params,
    );
    rows.value = result.items;
    more.value = result.more;
    index.value = n;
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
function edit(row?: Row) {
  issue.value = "";
  draft.value = row
    ? { ...row }
    : {
        name: "",
        active: true,
        ...(questions
          ? {
              chapter_id: Number(query.chapter_id) || undefined,
              kind: "解答题",
            }
          : chapters
            ? { course_id: Number(query.course_id), position: 1 }
            : {}),
      };
}
async function update() {
  const r = draft.value!;
  busy.value = true;
  try {
    const { id, created, ...data } = r as Row & { created?: string };
    if ((data.teacher as unknown) === "") data.teacher = null;
    await save(resource + (id ? "/" + id : ""), data, id ? "PATCH" : "POST");
    draft.value = undefined;
    ElMessage.success("保存成功");
    await load(id ? index.value : 1);
  } catch (e) {
    issue.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
load();
</script>
<template>
  <div class="heading">
    <h1>{{ chapters && manage ? "章节管理" : page.title }}</h1>
    <button v-if="manage" class="primary" @click="edit()">
      新增{{ label }}
    </button>
  </div>
  <section class="card module">
    <RouterLink
      v-if="chapters || questions"
      :to="manage ? '/admin/courses' : '/courses'"
      >← 课程目录</RouterLink
    >
    <p v-if="query.course_id">课程 #{{ query.course_id }}</p>
    <p v-if="query.chapter_id">章节 #{{ query.chapter_id }}</p>
    <p v-if="questions && !manage">
      可浏览普通题目。<RouterLink to="/recommend"
        >进入学习推荐，开始审核过的练习</RouterLink
      >
    </p>
    <form class="actions" @submit.prevent="load()">
      <input
        style="max-width: 65%"
        aria-label="搜索"
        v-model="q"
        maxlength="100"
        :placeholder="'搜索' + label"
      /><button class="secondary" :disabled="busy">搜索</button>
    </form>
    <p v-if="busy">正在加载…</p>
    <p class="error" v-else-if="error">{{ error }}</p>
    <p class="empty" v-else-if="!rows.length">暂无{{ label }}</p>
    <article class="entry" v-else v-for="r in rows" :key="r.id">
      <small
        >#{{ r.id }} · {{ r.code || r.kind || "顺序 " + r.position }}
        {{ r.chapter_id ? " · 章节 #" + r.chapter_id : "" }}
        {{ manage ? (r.active ? " · 已启用" : " · 已停用") : "" }}</small
      >
      <MathText :text="r.name" />
      <p>{{ r.description }}</p>
      <RouterLink
        v-if="!manage && !questions && !chapters"
        :to="'/graph?course=' + r.id"
        >搜索知识与图谱</RouterLink
      >
      <ReviewQuestion v-if="manage && questions && r.id" :qid="r.id" />
      <details v-if="manage && questions">
        <summary>参考答案和解析</summary>
        <MathText :text="(r.answer || '') + '\n' + (r.explanation || '')" />
      </details>
      <div class="actions">
        <RouterLink
          class="secondary"
          v-if="!questions"
          :to="
            chapters
              ? (manage ? '/admin/questions' : '/practice') +
                '?chapter_id=' +
                r.id
              : (manage ? '/admin/courses' : '/chapters') + '?course_id=' + r.id
          "
          >{{ chapters ? "查看题目" : "查看章节" }}</RouterLink
        >
        <button class="secondary" v-if="manage" @click="edit(r)">编辑</button>
      </div>
    </article>
    <div class="actions">
      <button v-if="index > 1" @click="load(index - 1)">上一页</button
      ><button v-if="more" @click="load(index + 1)">下一页</button>
    </div>
  </section>
  <ElDialog
    :model-value="!!draft"
    @close="draft = undefined"
    :title="label + '信息'"
    width="min(500px,94vw)"
  >
    <form v-if="draft" @submit.prevent="update">
      <label
        >{{ questions ? "题干（支持 $公式$）" : "名称"
        }}<textarea
          required
          :maxlength="questions ? 6000 : 120"
          v-model="draft.name"
        />
      </label>
      <template v-if="questions">
        <label
          >章节 ID（可从课程目录进入）<input
            required
            type="number"
            min="1"
            :disabled="!!draft.id"
            v-model.number="draft.chapter_id"
        /></label>
        <label
          >题型<input required maxlength="40" v-model="draft.kind"
        /></label>
        <label
          >参考答案<textarea maxlength="4000" v-model="draft.answer" /></label
        ><label
          >解析<textarea maxlength="4000" v-model="draft.explanation" />
        </label>
      </template>
      <template v-else>
        <label v-if="chapters"
          >顺序<input
            type="number"
            min="1"
            required
            v-model.number="draft.position"
        /></label>
        <template v-else
          ><label
            >课程代码<input required maxlength="32" v-model="draft.code"
          /></label>
          <label v-if="user?.roles.includes('admin')"
            >负责教师用户 ID（选填）<input
              type="number"
              min="1"
              v-model.number="draft.teacher" /></label
        ></template>
        <label
          >简介<textarea maxlength="4000" v-model="draft.description" /></label
      ></template>
      <label
        >状态<select v-model="draft.active">
          <option :value="true">启用</option>
          <option :value="false">停用</option>
        </select></label
      >
      <p class="error">{{ issue }}</p>
      <button class="primary" :disabled="busy">保存</button>
    </form></ElDialog
  >
</template>
