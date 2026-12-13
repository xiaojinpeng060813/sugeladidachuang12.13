<script setup lang="ts">
import { ref } from "vue";
import { ElDrawer } from "element-plus";
import Heading from "../components/Heading.vue";
import Status from "../components/Status.vue";
import type { Page } from "../catalog";
defineProps<{ page: Page }>();
const open = ref(false);
</script>
<template>
  <Heading :page />
  <section class="card module">
    <div class="row">
      <h2>知识点掌握状态</h2>
      <button class="secondary" @click="open = true">学习证据详情</button>
    </div>
    <Status title="暂无知识点可评估" :phase="5" />
  </section>
  <div class="metrics">
    <section
      class="card module"
      v-for="name in [
        '近期知识状态变化',
        '独立完成情况',
        '提示辅助完成情况',
        '无提示迁移表现',
        '主要困难',
        '常见错误',
        '尚需验证的知识点',
        '推荐下一步行动',
      ]"
      :key="name"
    >
      <h2>{{ name }}</h2>
      <p>暂无证据 · 画像服务尚未接入</p>
    </section>
  </div>
  <ElDrawer v-model="open" title="知识点 · 学习证据详情" size="min(420px,93vw)"
    ><Status title="暂无知识点关联记录" :phase="5"
  /></ElDrawer>
</template>
