<script setup>
import { ref } from 'vue'

defineProps({ open: Boolean })
const emit = defineEmits(['confirm', 'cancel'])

const shaking = ref(false)

function confirm() {
  shaking.value = true
  setTimeout(() => {
    shaking.value = false
    emit('confirm')
  }, 350)
}
</script>

<template>
  <Transition name="modal">
    <div
      v-if="open"
      class="fixed inset-0 z-50 flex items-center justify-center bg-ink/40 p-4 backdrop-blur-sm"
      @click.self="emit('cancel')"
    >
      <div class="modal-panel w-full max-w-sm rounded-2xl border border-panel-line bg-paper p-7 shadow-pop" :class="shaking ? 'animate-shake' : ''">
        <h3 class="h-section mb-2">Start over?</h3>
        <p class="text-[13px] leading-relaxed text-ink-muted">
          Changing your height, weight, or age will recalculate every measurement. Any values you
          have adjusted will be replaced with fresh estimates.
        </p>
        <div class="mt-6 flex gap-3">
          <button class="btn-ghost flex-1" @click="emit('cancel')">Keep my edits</button>
          <button class="btn-primary flex-1" @click="confirm">Recalculate</button>
        </div>
      </div>
    </div>
  </Transition>
</template>
