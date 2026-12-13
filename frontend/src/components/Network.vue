<script setup lang="ts">
import { ref, computed } from "vue";
import MathText from "./MathText.vue";
type Row = Record<string, any>;
const props = defineProps<{ kb: Row; admin: boolean }>();
defineEmits(["change"]);
const draft = ref<Row>({ edge: false, status: "待审核" }),
  term = ref(""),
  selected = ref<number>();
const center = computed(
  () =>
    props.kb.vertices.find((v: Row) => v.id === selected.value) ||
    props.kb.vertices[0],
);
const adjacent = computed(() =>
  props.kb.edges.filter((e: Row) =>
    [e.start, e.end].includes(center.value?.id),
  ),
);
function label(id: number) {
  return props.kb.vertices.find((v: Row) => v.id === id)?.data.label || "失效";
}
function edit(v: Row) {
  draft.value = {
    ...v.data,
    id: v.id,
    version: v.version,
    entry_id: v.entry_id,
    edge: !!v.start,
    start: v.start,
    end: v.end,
    status: "待审核",
  };
}
</script>
<template>
  <section class="card module">
    <h2>局部知识图谱</h2>
    <p v-if="!center">暂无图谱节点</p>
    <template v-else>
      <label>查找节点<input v-model="term" /></label>
      <button
        v-for="v in kb.vertices.filter((x: Row) => x.data.label.includes(term))"
        @click="selected = v.id"
      >
        {{ v.data.label }}
      </button>
      <h3>
        {{ center.data.label }} · {{ center.data.kind }} · {{ center.status }}
      </h3>
      <p>{{ center.data.notes }}</p>
      <template
        v-for="i in kb.items.filter((x: Row) => x.id === center.entry_id)"
        ><MathText :text="i.data.内容" />{{ i.source.file }} · v{{
          i.source.version
        }}
        · {{ i.source.location }}</template
      >
      <button v-if="admin" @click="edit(center)">编辑节点</button>
      <p v-if="!adjacent.length">暂无相邻关系</p>
      <article v-for="e in adjacent" class="entry">
        <div class="linkage">
          <button @click="selected = e.start">{{ label(e.start) }}</button
          ><span>── {{ e.kind }} →</span
          ><button @click="selected = e.end">{{ label(e.end) }}</button>
        </div>
        <p>
          {{ e.status }} · v{{ e.version }} · 依据 #{{ e.entry_id }}
          {{ e.data.notes }} {{ e.valid ? "" : "关联失效，请核查" }}
        </p>
        <button v-if="admin" @click="edit(e)">编辑与审核关系</button>
      </article>
      <h3>先修路径</h3>
      <p v-if="!kb.paths[center.id]?.length">暂无已发布的先修路径</p>
      <p v-for="path in kb.paths[center.id]">
        {{ path.map(label).join(" → ") }}
      </p>
    </template>
    <form
      v-if="admin"
      @submit.prevent="
        $emit('change', { ...draft });
        draft = { edge: false, status: '待审核' };
      "
    >
      <h3>{{ draft.id ? "修订 #" + draft.id : "新增节点或关系" }}</h3>
      <p>
        仅使用已发布知识作依据。学习先修方向从当前知识指向先修知识。修改节点后，相关关系需重新审核。
      </p>
      <label
        >对象<select
          :disabled="!!draft.id"
          v-model="draft.edge"
          @change="draft = { edge: draft.edge, status: '待审核' }"
        >
          <option :value="false">节点</option>
          <option :value="true">关系</option>
        </select></label
      >
      <label
        >知识依据<select required v-model="draft.entry_id">
          <option v-for="i in kb.items" :value="i.id">
            #{{ i.id }} {{ i.data.名称 }}
          </option>
        </select></label
      >
      <template v-if="draft.edge"
        ><label v-for="key in ['start', 'end']"
          >{{ key === "start" ? "起点" : "终点"
          }}<select required v-model="draft[key]">
            <option v-for="v in kb.vertices" :value="v.id">
              {{ v.data.label }} · {{ v.status }}
            </option>
          </select></label
        ></template
      >
      <label v-else>节点名称<input required v-model="draft.label" /></label>
      <label
        >类型<select required v-model="draft.kind">
          <option v-for="v in draft.edge ? kb.links : kb.nodes">{{ v }}</option>
        </select></label
      >
      <label>审核备注<input v-model="draft.notes" /></label>
      <label
        >处理结果<select v-model="draft.status">
          <option>待审核</option>
          <option>已发布</option>
          <option>已停用</option>
        </select></label
      >
      <button class="primary">保存图谱</button
      ><button type="button" @click="draft = { edge: false, status: '待审核' }">
        重置
      </button>
    </form>
  </section>
</template>
<style scoped>
.linkage {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  color: #53648b;
}
.linkage button {
  max-width: 100%;
  overflow-wrap: anywhere;
}
</style>
