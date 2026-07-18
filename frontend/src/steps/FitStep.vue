<script setup>
import { computed } from 'vue'
import { useWizard } from '@/stores/wizard'

const wizard = useWizard()
const emit = defineEmits(['next', 'back'])

const fitPrefs = computed(() => Object.entries(wizard.fitOptions.fit_preferences || {}))
const fitNotes = computed(() => Object.entries(wizard.fitOptions.fit_note_options || {}))
const showOther = computed(() => wizard.fit.fit_notes.includes('other'))
</script>

<template>
  <div>
    <div class="mb-6 text-center">
      <h2 class="h-section">How do you like it to fit?</h2>
      <p class="subtle mx-auto mt-2 max-w-sm">
        Optional, but it helps our tailors read between the numbers. Skip if you're not sure.
      </p>
    </div>

    <div v-if="fitPrefs.length" class="mb-7">
      <label class="field-label">Preferred fit</label>
      <div class="mt-3 grid grid-cols-2 gap-3">
        <button
          v-for="[key, label] in fitPrefs"
          :key="key"
          type="button"
          class="rounded-xl border px-4 py-3 text-[14px] transition-all duration-200"
          :class="
            wizard.fit.fit_preference === key
              ? 'border-ink bg-ink text-white'
              : 'border-panel-line text-ink-soft hover:border-ink-faint'
          "
          @click="wizard.fit.fit_preference = wizard.fit.fit_preference === key ? null : key"
        >
          {{ label }}
        </button>
      </div>
    </div>

    <div v-if="fitNotes.length">
      <label class="field-label">Anything about your build? (select any)</label>
      <div class="mt-3 flex flex-wrap gap-2">
        <button
          v-for="[key, label] in fitNotes"
          :key="key"
          type="button"
          class="chip"
          :class="wizard.fit.fit_notes.includes(key) ? 'chip-active' : ''"
          @click="wizard.toggleFitNote(key)"
        >
          {{ label }}
        </button>
      </div>

      <Transition enter-active-class="transition-all duration-300" enter-from-class="opacity-0 -translate-y-1">
        <textarea
          v-if="showOther"
          v-model="wizard.fit.fit_notes_other"
          rows="2"
          maxlength="500"
          placeholder="Tell us more…"
          class="field-input mt-3"
        />
      </Transition>
    </div>

    <div class="mt-8 flex gap-3">
      <button class="btn-ghost flex-1" @click="emit('back')">Back</button>
      <button class="btn-primary flex-1" @click="emit('next')">Continue</button>
    </div>
  </div>
</template>
