<script setup lang="ts">
import Tracking from "./components/Tracking.vue";
import { allowed, user, save, signOut } from "./api/client";
import { ElMessage } from "element-plus";
async function logout() {
  try {
    await save("/logout", {});
    signOut();
  } catch {
    ElMessage.error("退出失败，请重试");
  }
}
import { computed, ref, watch } from "vue";
import { useRoute } from "vue-router";
import { ElDrawer, ElConfigProvider } from "element-plus";
import zhCn from "element-plus/es/locale/lang/zh-cn";
import {
  Menu,
  PanelLeft,
  UserRound,
  ChevronDown,
  CircleHelp,
  ChevronRight,
  RefreshCw,
} from "@lucide/vue";
import Nav from "./components/Nav.vue";
import { pages } from "./catalog";
import { useSession } from "./stores/session";
const route = useRoute(),
  store = useSession();
const page = computed(
  () => pages.find((p) => p.path === route.path) || pages[0],
);
const drawer = ref(false),
  hidden = ref(false),
  account = ref<HTMLDetailsElement>();
function close() {
  if (account.value) account.value.open = false;
}
watch(page, () => {
  drawer.value = false;
  close();
});
store.check();
</script>
<template>
  <ElConfigProvider :locale="zhCn">
    <div
      class="shell"
      :class="{ hidden }"
      @click="!account?.contains($event.target as Node) && close()"
      @keydown.esc="close"
    >
      <aside class="rail"><Nav :page /></aside>
      <ElDrawer
        v-model="drawer"
        direction="ltr"
        size="min(282px,88vw)"
        :with-header="false"
        title="主导航"
        ><Nav
          :page
          @click="($event.target as Element).closest('a') && (drawer = false)"
      /></ElDrawer>
      <div class="body">
        <header>
          <button class="mobile" aria-label="打开导航" @click="drawer = true">
            <Menu />
          </button>
          <button
            class="desktop"
            aria-label="切换导航"
            @click="hidden = !hidden"
          >
            <PanelLeft />
          </button>
          <span class="crumb"
            >{{ page.management ? "管理端" : "学生端" }} <ChevronRight /></span
          ><strong>{{ page.title }}</strong>
          <div class="push"></div>
          <button
            v-if="store.status === '连接失败'"
            class="error"
            @click="store.check"
          >
            <RefreshCw />重试连接
          </button>
          <span v-else class="health" role="status"
            ><i :class="{ online: store.status === '服务在线' }"></i
            >{{ store.status }}</span
          >
          <RouterLink to="/help" aria-label="帮助与反馈"
            ><CircleHelp
          /></RouterLink>
          <details ref="account" class="account">
            <summary aria-label="访客菜单">
              <span class="avatar"><UserRound /></span
              ><span class="visitor">{{ user?.name || "访客" }}</span
              ><ChevronDown />
            </summary>
            <div class="card menu">
              <button v-if="user" @click="logout">退出登录</button>
              <RouterLink
                v-for="item in pages.filter(
                  (p) => p.group === '个人中心' && allowed(p.path),
                )"
                :to="item.path"
                :key="item.path"
                >{{ item.title }}</RouterLink
              >
            </div>
          </details>
        </header>
        <main :class="{ wide: page.path === '/chat' }">
          <Tracking
            v-if="
              user &&
              [
                '/chat',
                '/profile',
                '/recommend',
                '/records',
                '/practice',
                '/courses',
                '/graph',
                '/chapters',
              ].includes(route.path)
            "
            :key="route.fullPath"
          />
          <RouterView :key="route.fullPath" />
        </main>
      </div></div
  ></ElConfigProvider>
</template>
