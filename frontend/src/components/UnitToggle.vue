<script setup>
import { useWizard } from '@/stores/wizard'

const wizard = useWizard()
</script>

<template>
  <div class="inline-flex rounded-full bg-panel-soft p-1">
    <button
      type="button"
      class="rounded-full px-5 py-2 text-[13px] font-medium transition-all duration-200"
      :class="
        !wizard.isMetric
          ? 'border border-panel-line bg-paper text-ink shadow-toggle'
          : 'text-ink-faint'
      "
      @click="wizard.toggleUnit('inches')"
    >
      US (in, lb)
    </button>
    <button
      type="button"
      class="rounded-full px-5 py-2 text-[13px] font-medium transition-all duration-200"
      :class="
        wizard.isMetric
          ? 'border border-panel-line bg-paper text-ink shadow-toggle'
          : 'text-ink-faint'
      "
      @click="wizard.toggleUnit('cm')"
    >
      Metric (cm, kg)
    </button>
  </div>
</template>
