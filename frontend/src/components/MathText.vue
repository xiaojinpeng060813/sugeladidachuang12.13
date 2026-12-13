<script setup lang="ts">
import { computed } from "vue";
import katex from "katex";
import "katex/dist/katex.min.css";
const props = defineProps<{ text: string }>();
const parts = computed(() =>
  props.text.split(/(\$\$[^$]+\$\$|\$[^$\n]+\$)/g).map((raw, i) => {
    if (i % 2 && i < 200 && raw.length < 2000) {
      const n = raw.startsWith("$$") ? 2 : 1;
      try {
        return {
          html: katex.renderToString(raw.slice(n, -n), {
            displayMode: n === 2,
            trust: false,
            maxSize: 10,
            maxExpand: 200,
            strict: "error",
          }),
        };
      } catch {}
    }
    return { raw };
  }),
);
</script>
<template>
  <div class="mathtext">
    <template v-for="(part, i) in parts" :key="i"
      ><span v-if="part.html" v-html="part.html"></span
      ><template v-else>{{ part.raw }}</template></template
    >
  </div>
</template>
