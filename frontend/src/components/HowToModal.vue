<script setup>
defineProps({
  open: Boolean,
  label: String,
  help: String,
})
defineEmits(['close'])
</script>

<template>
  <Transition name="modal">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4 backdrop-blur-sm"
      @click.self="$emit('close')"
    >
      <div class="modal-panel w-full max-w-md rounded-2xl border border-panel-line bg-paper p-7 shadow-pop">
        <div class="mb-4 flex items-center justify-between">
          <h3 class="h-section">How to measure: {{ label }}</h3>
          <button class="text-ink-faint hover:text-ink" @click="$emit('close')">✕</button>
        </div>
        <div class="mb-5 flex aspect-video items-center justify-center rounded-xl border border-panel-line bg-panel-soft text-ink-faint">
          <span class="text-sm">Measurement guide video</span>
        </div>
        <p class="text-[13px] leading-relaxed text-ink-muted">
          {{ help || 'Keep the tape snug and parallel to the floor. Do not add extra allowance.' }}
        </p>
        <button class="btn-primary mt-6 w-full" @click="$emit('close')">Got it</button>
      </div>
    </div>
  </Transition>
</template>
