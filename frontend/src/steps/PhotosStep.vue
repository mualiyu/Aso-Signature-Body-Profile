<script setup>
import { ref } from 'vue'
import { useWizard } from '@/stores/wizard'

const wizard = useWizard()
const emit = defineEmits(['next', 'back'])

const slots = [
  { key: 'front', label: 'Full body — front' },
  { key: 'side', label: 'Full body — side' },
  { key: 'back', label: 'Full body — back' },
  { key: 'other', label: 'Other' },
]

const dragging = ref(null)

function pick(slot, e) {
  const file = e.target.files?.[0]
  if (file) wizard.setPhoto(slot, file)
}

function onDrop(slot, e) {
  dragging.value = null
  const file = e.dataTransfer.files?.[0]
  if (file && file.type.startsWith('image/')) wizard.setPhoto(slot, file)
}
</script>

<template>
  <div>
    <div class="mb-6 text-center">
      <h2 class="h-section">Add photos <span class="text-ink-faint">(optional)</span></h2>
      <p class="subtle mx-auto mt-2 max-w-sm">
        Photos help our tailors fine-tune your pattern, but they're not required. They're private
        and only used to perfect your fit.
      </p>
    </div>

    <div class="grid grid-cols-2 gap-3">
      <label
        v-for="s in slots"
        :key="s.key"
        class="group relative flex aspect-[3/4] cursor-pointer flex-col items-center justify-center overflow-hidden rounded-xl border-2 border-dashed transition-all duration-200"
        :class="[
          dragging === s.key ? 'border-ink bg-panel-soft' : 'border-panel-line hover:border-ink-faint',
          wizard.photos[s.key] ? '!border-solid !border-ink' : '',
        ]"
        @dragover.prevent="dragging = s.key"
        @dragleave.prevent="dragging = null"
        @drop.prevent="onDrop(s.key, $event)"
      >
        <input type="file" accept="image/*" class="hidden" @change="pick(s.key, $event)" />

        <template v-if="wizard.photos[s.key]">
          <img :src="wizard.photos[s.key].preview" :alt="s.label" class="absolute inset-0 h-full w-full object-cover" />
          <div class="absolute inset-0 bg-ink/40 opacity-0 transition-opacity group-hover:opacity-100" />
          <span class="absolute right-2 top-2 z-10 rounded-full bg-accent px-2 py-0.5 text-[10px] font-medium text-white">
            ✓ added
          </span>
          <button
            type="button"
            class="absolute bottom-2 z-10 rounded-full bg-white/90 px-3 py-1 text-[11px] text-ink opacity-0 transition-opacity group-hover:opacity-100"
            @click.prevent="wizard.setPhoto(s.key, null)"
          >
            Remove
          </button>
        </template>

        <template v-else>
          <img src="/hockerty/camera.png" alt="" class="h-6 w-6 opacity-40" />
          <span class="mt-2 px-2 text-center text-[12px] text-ink-muted">{{ s.label }}</span>
        </template>
      </label>
    </div>

    <div class="mt-8 flex gap-3">
      <button class="btn-ghost flex-1" @click="emit('back')">Back</button>
      <button class="btn-primary flex-1" @click="emit('next')">Continue</button>
    </div>
  </div>
</template>
