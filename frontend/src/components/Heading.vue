<script setup lang="ts">
import type { Page } from "../catalog";
defineProps<{ page: Page }>();
</script>
<template>
  <div class="heading">
    <div>
      <h1>{{ page.title }}</h1>
      <p v-if="page.path !== '/'">{{ page.description }}</p>
    </div>
    <slot />
  </div>
</template>
