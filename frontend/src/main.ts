import { allowed, user, request, type User } from "./api/client";
import { ElMessage } from "element-plus";
import Account from "./pages/Account.vue";
const Library = () => import("./pages/Library.vue");
import Desk from "./pages/Desk.vue";
import { createApp, type Component } from "vue";
import { createPinia } from "pinia";
import { createRouter, createWebHistory } from "vue-router";
import App from "./App.vue";
import { pages } from "./catalog";
import Home from "./pages/Home.vue";
import Module from "./pages/Module.vue";
import "element-plus/theme-chalk/el-message.css";
import "element-plus/theme-chalk/el-dialog.css";
import "element-plus/theme-chalk/el-overlay.css";
import "element-plus/theme-chalk/el-drawer.css";
import "element-plus/theme-chalk/base.css";
import "./styles/base.css";
const views: Record<string, Component> = {
  "/tasks": () => import("./pages/Participation.vue"),
  "/admin/projects": () => import("./pages/Studies.vue"),
  "/admin/export": () => import("./pages/Studies.vue"),
  "/graph": () => import("./pages/Knowledge.vue"),
  "/admin/books": () => import("./pages/Knowledge.vue"),
  "/admin/entries": () => import("./pages/Knowledge.vue"),
  "/admin/review": () => import("./pages/Knowledge.vue"),
  "/admin/graph": () => import("./pages/Knowledge.vue"),
  "/login": Account,
  "/register": Account,
  "/settings": Account,
  "/courses": Library,
  "/chapters": Library,
  "/practice": Library,
  "/admin/courses": Library,
  "/admin/questions": Library,
  "/admin": Desk,
  "/admin/users": Desk,
  "/admin/roles": Desk,
  "/admin/logs": Desk,
  "/admin/models": Desk,
  "/history": Desk,
  "/": Home,
  "/chat": () => import("./pages/Chat.vue"),
  "/records": () => import("./pages/Profile.vue"),
  "/recommend": () => import("./pages/Profile.vue"),
  "/admin/stats": () => import("./pages/Profile.vue"),
  "/admin/profile": () => import("./pages/Profile.vue"),
  "/admin/recommend": () => import("./pages/Profile.vue"),
  "/profile": () => import("./pages/Profile.vue"),
};
const router = createRouter({
  history: createWebHistory(),
  scrollBehavior: () => ({ top: 0 }),
  routes: [
    ...pages.map((page) => ({
      path: page.path,
      name: page.title,
      component: views[page.path] || Module,
      props: { page },
    })),
    { path: "/:pathMatch(.*)*", redirect: "/" },
  ],
});
router.beforeEach(async (to) => {
  if (!user.value && sessionStorage.getItem("session")) {
    try {
      user.value = await request<User>("/me");
    } catch {
      ElMessage.error("无法恢复登录，请重试");
    }
  }
  if (!user.value && !["/", "/login", "/register", "/help"].includes(to.path))
    return "/login";
  if (!allowed(to.path)) {
    ElMessage.warning("当前账号无法访问该页面");
    return "/";
  }
});
router.afterEach((to) => {
  document.title = String(to.name) + " · 数知学伴";
});
createApp(App).use(createPinia()).use(router).mount("#app");
