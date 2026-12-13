<script setup lang="ts">
import { ref } from "vue";
import { request, save, roles, allowed, user, type User } from "../api/client";
import { pages, type Page } from "../catalog";
import { ElMessage } from "element-plus";
const { page } = defineProps<{ page: Page }>();
const history = page.path === "/history",
  logs = page.path === "/admin/logs",
  accounts = ["/admin/users", "/admin/roles"].includes(page.path);
type RecordRow = User & {
  title: string;
  mode: string;
  status: string;
  provider: string;
  model: string;
  created: string;
  error: string;
  input_tokens: number | null;
  output_tokens: number | null;
  latency_ms: number;
};
const rows = ref<RecordRow[]>([]),
  index = ref(1),
  more = ref(false),
  error = ref(""),
  busy = ref(false),
  model = ref<{ mode: string; ready: boolean }>();
async function load(n = 1) {
  busy.value = true;
  error.value = "";
  try {
    if (accounts || logs || history) {
      const result = await request<{ items: RecordRow[]; more: boolean }>(
        (history ? "/sessions" : logs ? "/logs" : "/users") + "?page=" + n,
      );
      rows.value = result.items;
      more.value = result.more;
      index.value = n;
    } else model.value = await request("/model");
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
async function change(r: User) {
  try {
    await save("/users/" + r.id, { roles: r.roles, active: r.active }, "PATCH");
    ElMessage.success("账号已更新");
    await load(index.value);
  } catch (e) {
    ElMessage.error((e as Error).message);
    await load(index.value);
  }
}
load();
</script>
<template>
  <div class="heading">
    <h1>{{ page.title }}</h1>
    <RouterLink v-if="history" to="/chat" class="primary">新问题</RouterLink>
  </div>
  <section class="card module">
    <p v-if="busy">加载中…</p>
    <div v-else-if="error" class="error">
      {{ error }}<button @click="load(index)">重试</button>
    </div>
    <template v-else-if="model"
      ><h2>
        {{ model.mode === "mock" ? "模拟模式 · 仅测试" : "真实模式" }} ·
        {{ model.ready ? "配置已提供" : "未配置或不可用" }}
      </h2>
      <p>模型由服务端环境变量管理。连接状态以实际调用结果为准。</p>
      <div v-if="page.path === '/admin'" class="actions">
        <RouterLink
          class="secondary"
          v-for="p in pages.filter(
            (p) => p.management && allowed(p.path) && p.path !== '/admin',
          )"
          :key="p.path"
          :to="p.path"
          >{{ p.title }}</RouterLink
        >
      </div></template
    >
    <template v-else>
      <p v-if="accounts">
        至少保留一个角色。保存将撤销该用户现有登录。无法修改当前账号。
      </p>
      <p v-if="!rows.length" class="empty">暂无记录</p>
      <article v-for="r in rows" :key="r.id" class="entry">
        <template v-if="accounts"
          ><strong>#{{ r.id }} {{ r.name }} · {{ r.username }}</strong>
          <fieldset :disabled="r.id === user?.id" class="actions">
            <label v-for="(name, key) in roles" :key="key"
              ><input type="checkbox" v-model="r.roles" :value="key" />{{
                name
              }}</label
            ><label><input type="checkbox" v-model="r.active" />启用</label
            ><button
              class="secondary"
              :disabled="!r.roles.length"
              @click="change(r)"
            >
              保存
            </button>
          </fieldset></template
        >
        <template v-else
          ><small
            >{{ r.mode === "mock" ? "模拟模式" : "真实模式" }} ·
            {{ new Date(r.created).toLocaleString() }}</small
          >
          <RouterLink v-if="history" :to="'/chat?id=' + r.id"
            >{{ r.title }} →</RouterLink
          >
          <template v-else
            ><h2>
              #{{ r.id }} {{ r.provider }} / {{ r.model }} · {{ r.status }}
              {{ r.error }}
            </h2>
            <p>
              耗时 {{ r.latency_ms ?? "未知" }} ms · 输入 / 输出 token
              {{ r.input_tokens ?? "未知" }} / {{ r.output_tokens ?? "未知" }} ·
              费用未知
            </p></template
          ></template
        >
      </article>
      <div class="actions">
        <button v-if="index > 1" @click="load(index - 1)">上一页</button
        ><button v-if="more" @click="load(index + 1)">下一页</button>
      </div></template
    >
  </section>
</template>
