<script setup>
import { onMounted, onUnmounted, ref } from 'vue'

const messages = [
  'Analyzing your proportions…',
  'Referencing tailoring patterns…',
  'Drafting your measurements…',
  'Almost ready…',
]
const current = ref(0)
let timer = null

onMounted(() => {
  timer = setInterval(() => {
    current.value = (current.value + 1) % messages.length
  }, 900)
})
onUnmounted(() => clearInterval(timer))
</script>

<template>
  <div class="py-6 text-center">
    <h2 class="h-section">We are calculating your<br />body measurements</h2>
    <p class="subtle mx-auto mt-3 max-w-sm">
      It will just take some milliseconds while our prediction system estimates your body
      measurements.
    </p>

    <div class="mt-6 flex justify-center gap-2">
      <span
        v-for="i in 3"
        :key="i"
        class="h-2.5 w-2.5 rounded-full bg-ink"
        :style="{ animation: `floaty 1.1s ease-in-out ${i * 0.15}s infinite` }"
      />
    </div>

    <Transition mode="out-in" enter-active-class="transition-opacity duration-300" enter-from-class="opacity-0" leave-active-class="transition-opacity duration-200" leave-to-class="opacity-0">
      <p :key="current" class="mt-4 text-[13px] text-ink-faint">{{ messages[current] }}</p>
    </Transition>

    <div class="mt-14">
      <p class="subtle">Do you want to know more about the technology behind?</p>
      <button type="button" class="btn-ghost mt-4">How do we do this?</button>
    </div>
  </div>
</template>
