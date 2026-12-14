<script setup lang="ts">
export interface CompetitorItem {
  name: string
  description?: string
  /** Horizontal position in % (0 = left, 100 = right) */
  x: number
  /** Vertical position in % (0 = top, 100 = bottom) */
  y: number
  highlight?: boolean
  logo?: string
}

withDefaults(
  defineProps<{
    items?: CompetitorItem[]
    topLabel?: string
    bottomLabel?: string
    leftLabel?: string
    rightLabel?: string
    highlightQuadrant?: boolean
  }>(),
  {
    items: () => [],
    topLabel: 'LUOGHI PUBBLICI & B2B',
    bottomLabel: 'USO CASALINGO',
    leftLabel: 'SMISTAMENTO\nMANUALE',
    rightLabel: 'SMISTAMENTO\nAUTOMATICO',
    highlightQuadrant: true,
  },
)
</script>

<template>
  <div class="w-full h-full flex flex-col items-center justify-between pt-1 pb-1 select-none relative z-10">
    <!-- Top axis label -->
    <div class="relative z-10 text-[0.78rem] font-bold text-[#0F172A] uppercase tracking-wide mb-2">
      {{ topLabel }}
    </div>

    <!-- Middle row: Left axis + Quadrant area + Right axis -->
    <div class="w-full flex-1 flex items-center gap-4 min-h-0">
      <div class="relative z-10 w-28 shrink-0 text-center text-[0.78rem] font-bold text-[#0F172A] uppercase leading-tight whitespace-pre-line">
        {{ leftLabel }}
      </div>

      <div class="relative flex-1 h-full">
        <!-- Soft radial glow strictly inside bottom-right quadrant (no box edge clipping) -->
        <div
          v-if="highlightQuadrant"
          class="absolute left-1/2 top-1/2 right-0 bottom-0 pointer-events-none z-0"
          style="background: radial-gradient(ellipse 60% 60% at 46% 48%, rgba(16, 185, 129, 0.22) 0%, rgba(167, 243, 208, 0.22) 38%, rgba(209, 250, 229, 0.08) 72%, rgba(209, 250, 229, 0) 100%);"
        />
        <!-- Crosshair lines -->
        <div class="absolute z-10 left-1/2 top-0 bottom-0 w-[2px] bg-[#94A3B8] -translate-x-1/2" />
        <div class="absolute z-10 top-1/2 left-0 right-0 h-[2px] bg-[#94A3B8] -translate-y-1/2" />

        <!-- Competitor items -->
        <template v-for="item in items" :key="item.name">
          <div
            v-if="item.highlight"
            class="absolute z-10 -translate-x-1/2 -translate-y-1/2 flex flex-col items-center"
            :style="{ left: `${item.x}%`, top: `${item.y}%` }"
          >
            <img
              v-if="item.logo"
              :src="item.logo"
              :alt="item.name"
              class="w-24 h-24 object-contain mb-1.5"
            />
            <span v-else class="w-7 h-7 rounded-full bg-[#10B981] mb-1.5 shadow-sm" />
            <span class="text-[1.25rem] font-extrabold text-[#059669] tracking-wide">{{ item.name }}</span>
          </div>

          <div
            v-else
            class="absolute z-10 flex items-start gap-2.5 -translate-y-1/2"
            :style="{ left: `${item.x}%`, top: `${item.y}%` }"
          >
            <span class="w-4 h-4 rounded-full bg-[#475569] mt-1 shrink-0" />
            <div>
              <div class="text-[0.95rem] font-bold text-[#0F172A] leading-tight whitespace-nowrap">
                {{ item.name }}
              </div>
              <div v-if="item.description" class="text-[0.75rem] text-[#64748B] whitespace-nowrap">
                {{ item.description }}
              </div>
            </div>
          </div>
        </template>
      </div>

      <div class="relative z-10 w-36 shrink-0 flex justify-center">
        <div class="bg-[#D1FAE5] text-[#059669] px-5 py-2 rounded-full text-center text-[0.78rem] font-bold uppercase leading-tight whitespace-pre-line">
          {{ rightLabel }}
        </div>
      </div>
    </div>

    <!-- Bottom axis label -->
    <div class="relative z-10 bg-[#D1FAE5] text-[#059669] px-10 py-1.5 rounded-full text-[0.78rem] font-bold uppercase tracking-wide mt-2">
      {{ bottomLabel }}
    </div>
  </div>
</template>
