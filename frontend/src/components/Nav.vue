<script setup lang="ts">
import { allowed } from "../api/client";
import { computed } from "vue";
import { pages, type Page } from "../catalog";
import { Settings, ArrowLeftRight, ChevronDown } from "@lucide/vue";
const props = defineProps<{ page: Page }>();
const groups = computed(() =>
  [
    ...new Set(
      pages
        .filter(
          (p) => allowed(p.path) && p.management === props.page.management,
        )
        .map((p) => p.group),
    ),
  ].filter((g) => g !== "个人中心"),
);
</script>
<template>
  <nav aria-label="主导航">
    <RouterLink class="brand" to="/"
      ><img src="/mark.svg" width="36" alt="" />数知学伴</RouterLink
    >
    <div class="links">
      <details
        v-for="group in groups"
        :key="group"
        :open="!page.management || page.group === group"
      >
        <summary>{{ group }}<ChevronDown v-if="page.management" /></summary>
        <RouterLink
          v-for="item in pages.filter(
            (p) => allowed(p.path) && p.group === group,
          )"
          :key="item.path"
          :to="item.path"
          ><component :is="item.icon" />{{ item.title }}</RouterLink
        >
      </details>
    </div>
    <div class="bottom">
      <RouterLink v-if="!page.management" to="/settings"
        ><Settings />个人设置</RouterLink
      >
      <RouterLink
        v-if="allowed('/admin')"
        :to="page.management ? '/' : '/admin'"
        ><ArrowLeftRight />切换至{{
          page.management ? "学生" : "管理"
        }}端</RouterLink
      >
    </div>
  </nav>
</template>
