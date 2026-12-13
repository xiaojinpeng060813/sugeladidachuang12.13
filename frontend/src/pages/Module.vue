<script setup lang="ts">
import { ref } from "vue";
import Heading from "../components/Heading.vue";
import Status from "../components/Status.vue";
import { pages, type Page } from "../catalog";
defineProps<{ page: Page }>();
const keyword = ref("");
</script>
<template>
  <Heading :page
    ><span class="tag">第 0{{ page.phase }} 阶段接入</span></Heading
  >
  <section class="card module" v-if="page.management">
    <div class="filters">
      <label>关键词<input disabled placeholder="业务接入后可搜索" /></label
      ><label
        >状态<select disabled>
          <option>全部状态</option>
        </select></label
      >
    </div>
    <table>
      <caption>
        {{
          page.title
        }}
        · 列表预留区
      </caption>
      <thead>
        <tr>
          <th>名称 / 标识</th>
          <th>状态</th>
          <th>更新时间</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td colspan="3">
            <Status
              :title="page.description + ' · 暂无数据'"
              :phase="page.phase"
            />
          </td>
        </tr>
      </tbody>
    </table>
  </section>
  <section
    class="card module auth"
    v-else-if="['/register', '/login'].includes(page.path)"
  >
    <h2>{{ page.description }}</h2>
    <p>身份服务尚未接入，表单不可用。</p>
    <label>账号<input disabled placeholder="邮箱或学号" /></label
    ><label>密码<input type="password" disabled /></label
    ><label v-if="page.path === '/register'"
      >确认密码<input type="password" disabled
    /></label>
    <RouterLink
      class="secondary"
      :to="page.path === '/login' ? '/register' : '/login'"
      >{{ page.path === "/login" ? "前往注册" : "返回登录" }}</RouterLink
    >
  </section>
  <section class="card module" v-else-if="page.path === '/help'">
    <h2>如何使用学习空间？</h2>
    <p>
      首页可设置临时目标。打开 AI 智能学伴，输入题目、步骤或 LaTeX
      公式并预览。刷新页面会清除草稿。
    </p>
    <p>当前为访客界面，切换管理端仅供浏览。反馈提交尚未接入。</p>
    <label
      >查找页面<input
        type="search"
        v-model="keyword"
        placeholder="输入页面名称"
    /></label>
    <div class="actions">
      <RouterLink
        v-for="item in pages.filter((p) => p.title.includes(keyword.trim()))"
        :key="item.path"
        class="secondary"
        :to="item.path"
        >{{ item.title }}</RouterLink
      >
    </div>
    <p v-if="!pages.some((p) => p.title.includes(keyword.trim()))">
      未找到匹配页面
    </p>
  </section>
  <section v-else class="card module">
    <Status :title="'暂无' + page.title + '数据'" :phase="page.phase"
      ><div class="actions">
        <RouterLink
          class="secondary"
          v-if="page.path === '/courses'"
          to="/chapters"
          >章节学习</RouterLink
        >
        <RouterLink
          class="secondary"
          v-if="page.path === '/settings'"
          to="/login"
          >前往登录</RouterLink
        >
        <RouterLink
          class="secondary"
          :to="page.path === '/history' ? '/chat' : '/'"
          >{{
            page.path === "/history" ? "返回学伴" : "返回学习首页"
          }}</RouterLink
        >
      </div></Status
    >
  </section>
</template>
