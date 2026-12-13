<script setup lang="ts">
import { Inbox } from "@lucide/vue";
defineProps<{ title: string; phase: number }>();
</script>
<template>
  <div class="empty" role="status">
    <Inbox /><strong>{{ title }}</strong
    ><span>尚未接入业务 · 第 0{{ phase }} 阶段</span><slot />
  </div>
</template>
