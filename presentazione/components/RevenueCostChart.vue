<script setup lang="ts">
import { computed } from 'vue'

export interface YearPoint {
  year: string
  units?: string
  revenue: number
  cost: number
  net?: string
}

const props = withDefaults(
  defineProps<{
    data?: YearPoint[]
    title?: string
    unitLabel?: string
    revenueLabel?: string
    costLabel?: string
  }>(),
  {
    data: () => [
      { year: 'Anno 0', units: 'Pre-lancio', revenue: 0.0, cost: 0.09 },
      { year: 'Anno 1', units: '6.000 pezzi', revenue: 0.53, cost: 1.12 },
      { year: 'Anno 2', units: '11.200 pezzi', revenue: 1.0, cost: 1.35 },
      { year: 'Anno 3', units: '42.000 pezzi', revenue: 3.74, cost: 2.65 },
    ],
    title: 'Break even point',
    unitLabel: 'M€',
    revenueLabel: 'Ricavi',
    costLabel: 'Costi totali',
  },
)

const xPositions = computed(() => {
  const n = props.data.length
  if (n === 1) return [500]
  const start = 140
  const end = 860
  return props.data.map((_, i) => start + ((end - start) * i) / (n - 1))
})

const maxValue = computed(() => {
  const vals = props.data.flatMap(d => [d.revenue, d.cost])
  return Math.max(...vals, 1)
})

function yFor(val: number): number {
  return 385 - (val / maxValue.value) * 260
}

function formatVal(val: number): string {
  return val.toFixed(2).replace('.', ',')
}

const points = computed(() =>
  props.data.map((d, i) => {
    const x = xPositions.value[i]
    const ry = yFor(d.revenue)
    const cy = yFor(d.cost)
    const revAbove = d.revenue >= d.cost
    const close = Math.abs(ry - cy) < 18
    const isPositive = d.net ? d.net.includes('+') : d.revenue >= d.cost
    return {
      ...d,
      x,
      ry,
      cy,
      revLabelX: close ? x - 20 : x,
      revAnchor: close ? 'end' : 'middle',
      revLabelY: revAbove ? ry - 18 : Math.min(ry + 25, 408),
      costLabelX: close ? x + 20 : x,
      costAnchor: close ? 'start' : 'middle',
      costLabelY: revAbove ? Math.min(cy + 25, 408) : cy - 16,
      isPositive,
    }
  }),
)

const revenuePath = computed(() =>
  points.value.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.ry}`).join(' '),
)

const costPath = computed(() =>
  points.value.map((p, i) => `${i === 0 ? 'M' : 'L'} ${p.x} ${p.cy}`).join(' '),
)
</script>

<template>
  <svg viewBox="0 0 1000 590" class="rc-chart w-full h-auto max-h-[420px] select-none">
    <!-- Titolo e legenda -->
    <text v-if="title" x="66" y="42" class="rc-title">{{ title }}</text>
    <circle cx="66" cy="78" r="8" fill="#059669" />
    <text x="86" y="85" class="rc-legend">{{ revenueLabel }}</text>
    <circle cx="220" cy="78" r="8" fill="#0F172A" />
    <text x="240" y="85" class="rc-legend">{{ costLabel }}</text>
    <text x="935" y="85" text-anchor="end" class="rc-unit">{{ unitLabel }}</text>

    <!-- Linee -->
    <path
      :d="revenuePath"
      fill="none"
      stroke="#059669"
      stroke-width="5"
      stroke-linecap="round"
      stroke-linejoin="round"
    />
    <path
      :d="costPath"
      fill="none"
      stroke="#0F172A"
      stroke-width="5"
      stroke-linecap="round"
      stroke-linejoin="round"
    />

    <!-- Punti e valori -->
    <g v-for="p in points" :key="p.year">
      <circle :cx="p.x" :cy="p.ry" r="8" fill="#059669" />
      <circle :cx="p.x" :cy="p.cy" r="8" fill="#0F172A" />

      <text :x="p.revLabelX" :y="p.revLabelY" :text-anchor="p.revAnchor" class="rc-value">
        {{ formatVal(p.revenue) }}
      </text>
      <text :x="p.costLabelX" :y="p.costLabelY" :text-anchor="p.costAnchor" class="rc-value">
        {{ formatVal(p.cost) }}
      </text>
    </g>

    <!-- Separatore -->
    <line x1="65" y1="422" x2="935" y2="422" stroke="#E2E8F0" stroke-width="1.5" />

    <!-- Anni, unità, netto -->
    <g v-for="p in points" :key="`meta-${p.year}`">
      <text :x="p.x" y="460" text-anchor="middle" class="rc-year">
        {{ p.year }}
      </text>
      <text v-if="p.units" :x="p.x" y="492" text-anchor="middle" class="rc-units">
        {{ p.units }}
      </text>
      <text
        v-if="p.net"
        :x="p.x"
        y="540"
        text-anchor="middle"
        class="rc-net"
        :fill="p.isPositive ? '#059669' : '#0F172A'"
      >
        {{ p.net }}
      </text>
    </g>
  </svg>
</template>

<style scoped>
.rc-chart text {
  font-family: 'Inter', 'Segoe UI', Arial, sans-serif;
}
.rc-title {
  font-size: 26px;
  font-weight: 700;
  fill: #10B981;
}
.rc-legend {
  font-size: 19px;
  fill: #0F172A;
}
.rc-unit {
  font-size: 19px;
  fill: #64748B;
}
.rc-value {
  font-size: 20px;
  font-weight: 600;
  fill: #0F172A;
}
.rc-year {
  font-size: 23px;
  font-weight: 600;
  fill: #0F172A;
}
.rc-units {
  font-size: 18px;
  fill: #64748B;
}
.rc-net {
  font-size: 21px;
  font-weight: 700;
}
</style>
