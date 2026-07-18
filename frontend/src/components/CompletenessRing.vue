<script setup>
import { computed, ref, toRef, watch, onMounted } from 'vue'

const props = defineProps({
  percent: { type: Number, default: 0 },
  size: { type: Number, default: 96 },
})

const radius = computed(() => props.size / 2 - 8)
const circumference = computed(() => 2 * Math.PI * radius.value)

const animated = ref(0)
const percentRef = toRef(props, 'percent')

function animateTo(target) {
  const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  if (reduce) {
    animated.value = target
    return
  }
  const start = performance.now()
  const from = animated.value
  const tick = (now) => {
    const t = Math.min(1, (now - start) / 900)
    animated.value = from + (target - from) * (1 - Math.pow(1 - t, 3))
    if (t < 1) requestAnimationFrame(tick)
  }
  requestAnimationFrame(tick)
}

onMounted(() => animateTo(props.percent))
watch(percentRef, (v) => animateTo(v))

const offset = computed(() => circumference.value * (1 - animated.value / 100))
</script>

<template>
  <div class="relative inline-flex items-center justify-center" :style="{ width: `${size}px`, height: `${size}px` }">
    <svg :width="size" :height="size" class="-rotate-90">
      <circle
        :cx="size / 2"
        :cy="size / 2"
        :r="radius"
        fill="none"
        stroke="#e6e6e3"
        stroke-width="6"
      />
      <circle
        :cx="size / 2"
        :cy="size / 2"
        :r="radius"
        fill="none"
        stroke="#111111"
        stroke-width="6"
        stroke-linecap="round"
        :stroke-dasharray="circumference"
        :stroke-dashoffset="offset"
      />
    </svg>
    <span class="absolute text-xl font-semibold text-ink">{{ Math.round(animated) }}%</span>
  </div>
</template>
