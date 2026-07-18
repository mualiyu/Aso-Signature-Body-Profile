<script setup>
import { computed, ref, toRef } from 'vue'
import { useWizard } from '@/stores/wizard'
import { useCountUp } from '@/composables/useCountUp'

const props = defineProps({
  slug: { type: String, required: true },
})
const emit = defineEmits(['how-to'])

const wizard = useWizard()
const entry = computed(() => wizard.estimates[props.slug] || {})

const valueRef = toRef(() => entry.value.value)
const { display } = useCountUp(valueRef, { duration: 850, decimals: 1 })

const focused = ref(false)
const hasValue = computed(() => entry.value.value != null && entry.value.value !== '')
const shown = computed(() => {
  if (!hasValue.value) return ''
  return focused.value || entry.value.confirmed ? entry.value.value : display.value
})

function onInput(e) {
  wizard.updateValue(props.slug, e.target.value)
}
</script>

<template>
  <div class="measure-card hover:border-ink-faint">
    <div class="flex items-center justify-between gap-2">
      <span class="truncate text-[11px] font-medium text-ink-muted">{{ entry.label }}</span>
      <span v-if="entry.confirmed" class="badge-confirmed">set</span>
      <span v-else-if="hasValue" class="badge-estimated">est.</span>
      <span v-else class="badge-estimated !text-accent-dark">add</span>
    </div>

    <div class="mt-1.5 flex items-baseline gap-1">
      <input
        :value="shown"
        type="number"
        step="0.1"
        min="0"
        placeholder="—"
        class="w-full min-w-0 border-0 border-b border-transparent bg-transparent p-0 text-[17px] font-medium text-ink outline-none transition-colors placeholder:text-ink-faint focus:border-ink"
        @focus="focused = true"
        @input="onInput"
      />
      <span class="text-[12px] text-ink-faint">{{ wizard.unit === 'cm' ? 'cm' : 'in' }}</span>
    </div>

    <button
      type="button"
      class="mt-1 text-[11px] text-ink-faint underline-offset-2 hover:text-ink-muted hover:underline"
      @click="emit('how-to', slug)"
    >
      how to measure
    </button>
  </div>
</template>
