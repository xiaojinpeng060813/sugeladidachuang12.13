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
  "/": Home,
  "/chat": () => import("./pages/Chat.vue"),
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
router.afterEach((to) => {
  document.title = String(to.name) + " · 数知学伴";
});
createApp(App).use(createPinia()).use(router).mount("#app");
