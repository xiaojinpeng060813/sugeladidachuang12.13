<script setup lang="ts">
import { ref } from "vue";
import { useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { user, save, roles, type User } from "../api/client";
import type { Page } from "../catalog";
const { page } = defineProps<{ page: Page }>();
const register = page.path === "/register",
  settings = page.path === "/settings",
  router = useRouter();
const name = ref(user.value?.name || ""),
  username = ref(""),
  password = ref(""),
  again = ref(""),
  error = ref(""),
  busy = ref(false);
async function submit() {
  busy.value = true;
  error.value = "";
  try {
    if (settings) {
      user.value = await save<User>("/me", { name: name.value }, "PATCH");
      ElMessage.success("资料已更新");
      return;
    }
    const data = { username: username.value, password: password.value };
    if (register) {
      if (password.value !== again.value) throw Error("两次密码不一致");
      await save("/register", data);
      ElMessage.success("注册成功，请登录");
      await router.replace("/login");
    } else {
      const result = await save<{ user: User; token: string }>("/login", data);
      sessionStorage.setItem("session", result.token);
      user.value = result.user;
      await router.replace("/");
    }
  } catch (e) {
    error.value = (e as Error).message;
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <form class="card module auth" @submit.prevent="submit">
    <h1>{{ page.title }}</h1>
    <template v-if="settings && user"
      ><p>
        {{ user.username }} · {{ user.roles.map((r) => roles[r]).join("、") }}
      </p>
      <label>显示名称<input required maxlength="40" v-model="name" /></label
    ></template>
    <template v-else>
      <p>
        {{ register ? "注册后获得学生身份" : "登录后继续学习和查看历史对话" }}
      </p>
      <label
        >用户名<input
          required
          pattern="[A-Za-z0-9_]{3,32}"
          placeholder="3–32 位字母、数字或下划线"
          v-model="username"
          autocomplete="username"
      /></label>
      <label
        >密码<input
          required
          type="password"
          minlength="8"
          maxlength="128"
          :pattern="register ? '(?=.*[A-Za-z])(?=.*[0-9]).{8,128}' : undefined"
          placeholder="至少 8 位，含字母和数字"
          v-model="password"
      /></label>
      <label v-if="register"
        >确认密码<input type="password" required v-model="again" /></label
    ></template>
    <p role="alert" class="error">{{ error }}</p>
    <div class="actions">
      <button class="primary" :disabled="busy">
        {{ busy ? "提交中…" : settings ? "保存资料" : page.title }}
      </button>
      <RouterLink v-if="!settings" :to="register ? '/login' : '/register'">{{
        register ? "已有账号，去登录" : "注册学生账号"
      }}</RouterLink>
    </div>
  </form>
</template>
