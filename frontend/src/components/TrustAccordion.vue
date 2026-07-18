<script setup>
import { ref } from 'vue'

defineProps({
  title: { type: String, required: true },
})

const open = ref(false)
</script>

<template>
  <div class="overflow-hidden rounded-xl border border-panel-line bg-paper">
    <button
      type="button"
      class="flex w-full items-center justify-between px-5 py-4 text-left"
      @click="open = !open"
    >
      <span class="text-[14px] font-medium text-ink">{{ title }}</span>
      <span class="text-ink-muted transition-transform duration-300" :class="open ? 'rotate-180' : ''">⌄</span>
    </button>
    <Transition
      enter-active-class="transition-all duration-300 ease-out"
      leave-active-class="transition-all duration-200 ease-in"
      enter-from-class="opacity-0 max-h-0"
      enter-to-class="opacity-100 max-h-60"
      leave-from-class="opacity-100 max-h-60"
      leave-to-class="opacity-0 max-h-0"
    >
      <div v-if="open" class="px-5 pb-5 text-[13px] leading-relaxed text-ink-muted">
        <slot />
      </div>
    </Transition>
  </div>
</template>
