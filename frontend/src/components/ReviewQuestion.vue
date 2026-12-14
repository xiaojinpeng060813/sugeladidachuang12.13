<script setup lang="ts">
import { ref } from "vue";
import { request, save } from "../api/client";
const props = defineProps<{ qid: number }>(),
  data = ref<any>(),
  entry = ref<number>(),
  purpose = ref("基础练习"),
  family = ref(""),
  error = ref("");
async function run(write = false) {
  const path = "/learning/review/" + props.qid;
  try {
    data.value = await (write
      ? save(path, {
          entry: entry.value,
          purpose: purpose.value,
          family: family.value,
        })
      : request(path));
    error.value = "";
  } catch (e) {
    error.value = String(e) + "。请检查参考答案是否为可核验表达式。";
  }
}
</script>
<template>
  <button class="secondary" @click="run()">审核练习用途</button>
  <p v-if="error">{{ error }}</p>
  <section v-if="data">
    <p>
      当前用途 · {{ data.approval?.purpose || "未审核" }} ·
      {{ data.valid ? "允许推荐" : "不参与推荐" }}
    </p>
    <p>
      请核对题干、答案与知识点。仅支持单个等价表达式。重复或近似题用同一题组。迁移题需确认情境有变化且未向学生公开。
    </p>
    <label
      >已发布知识<select v-model="entry">
        <option v-for="x in data.points" :value="x.id">{{ x.name }}</option>
      </select></label
    >
    <label
      >用途<select v-model="purpose">
        <option v-for="x in data.purposes">{{ x }}</option>
      </select></label
    >
    <label>题组编号<input v-model="family" maxlength="80" /></label>
    <button
      class="primary"
      :disabled="!entry || !family.trim()"
      @click="run(true)"
    >
      确认人工审核
    </button>
  </section>
</template>
