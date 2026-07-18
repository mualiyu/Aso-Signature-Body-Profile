<script setup>
import { computed } from 'vue'
import { useWizard, PROGRESS_STEPS } from '@/stores/wizard'

const wizard = useWizard()

const labels = {
  basics: 'You',
  review: 'Measurements',
  fit: 'Fit',
  photos: 'Photos',
  save: 'Save',
}

const percent = computed(() => {
  const total = PROGRESS_STEPS.length - 1
  return Math.round((wizard.progressIndex / total) * 100)
})

const steps = PROGRESS_STEPS
</script>

<template>
  <div class="w-full">
    <div class="mb-3 flex items-center justify-between">
      <div
        v-for="(s, i) in steps"
        :key="s"
        class="flex items-center gap-2"
        :class="i <= wizard.progressIndex ? 'text-brass-light' : 'text-ivory/35'"
      >
        <span
          class="flex h-6 w-6 items-center justify-center rounded-full border text-[0.7rem] font-semibold transition-all duration-300"
          :class="
            i < wizard.progressIndex
              ? 'border-brass bg-brass text-ink'
              : i === wizard.progressIndex
                ? 'border-brass text-brass-light shadow-glow'
                : 'border-white/15'
          "
        >
          {{ i < wizard.progressIndex ? '✓' : i + 1 }}
        </span>
        <span class="hidden text-xs uppercase tracking-[0.14em] sm:inline">{{ labels[s] }}</span>
      </div>
    </div>
    <div class="h-1 w-full overflow-hidden rounded-full bg-white/10">
      <div
        class="h-full rounded-full bg-gradient-to-r from-brass-dark via-brass to-brass-light transition-all duration-500 ease-out"
        :style="{ width: `${percent}%` }"
      />
    </div>
  </div>
</template>
