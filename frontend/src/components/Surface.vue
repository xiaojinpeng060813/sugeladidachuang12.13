<script setup lang="ts">
// Orthographic projection of a smooth wave onto the isometric grid.
function point(x: number, y: number) {
  const z = 59 * Math.sin(1.56 * x + 0.6) * Math.cos(1.64 * y) + 5 * x * y;
  return [
    (245 + 70 * x - 50 * y).toFixed(1),
    (134 + 15 * x + 22 * y - z).toFixed(1),
  ].join(",");
}
const range = Array.from({ length: 43 }, (_, i) => i / 14 - 1.5);
const lines = range.map((y) => range.map((x) => point(x, y)).join(" "));
</script>
<template>
  <svg class="surface" viewBox="0 0 470 260" aria-hidden="true">
    <defs>
      <pattern id="grid" width="80" height="36" patternUnits="userSpaceOnUse">
        <path
          d="M0 0L80 36M0 36L80 0"
          fill="none"
          stroke="#9cb6fb"
          opacity=".38"
          stroke-width=".7"
        />
      </pattern>
      <linearGradient id="wave" x2="1" y2=".35">
        <stop stop-color="#96baff" />
        <stop offset=".37" stop-color="#426efa" />
        <stop offset=".72" stop-color="#274ff2" />
        <stop offset="1" stop-color="#9a90ff" />
      </linearGradient>
    </defs>
    <rect x="0" y="0" width="470" height="300" fill="url(#grid)" />
    <g stroke="#7294ed" stroke-width="1.1" fill="none">
      <path
        d="M245 223V16l-4 8m4-8 4 8M40 180L432 89l-9-2m9 2-7 6M69 64l358 143-6-7m6 7-10 1"
      />
    </g>
    <g
      fill="#557bdf"
      font-size="17"
      font-family="Georgia,serif"
      font-style="italic"
    >
      <text x="255" y="23">z</text>
      <text x="435" y="214">x</text>
      <text x="438" y="88">y</text>
      <text x="52" y="45" font-size="21">f (x, y)</text>
    </g>
    <g v-for="(line, i) in lines.slice(1)" :key="i" stroke-linejoin="round">
      <polygon
        :points="lines[i] + ' ' + line.split(' ').reverse().join(' ')"
        fill="url(#wave)"
        stroke="#446afa"
        stroke-width=".65"
        opacity=".87"
      />
      <path
        :d="'M' + lines[i]"
        stroke="white"
        fill="none"
        stroke-width=".65"
        opacity=".8"
      />
      <path
        :d="
          range
            .map((x) => 'M' + point(x, range[i]) + 'L' + point(x, range[i + 1]))
            .join('')
        "
        stroke="white"
        stroke-width=".65"
        opacity=".72"
      />
    </g>
    <g fill="#497bff" stroke="white" stroke-width="2">
      <circle cx="88" cy="169" r="5" />
      <circle cx="367" cy="60" r="5" />
      <circle cx="353" cy="177" r="4" />
    </g>
  </svg>
</template>
