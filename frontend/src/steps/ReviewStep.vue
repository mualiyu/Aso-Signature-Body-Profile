<script setup>
import { computed, ref } from 'vue'
import { useWizard } from '@/stores/wizard'
import MeasurementRow from '@/components/MeasurementRow.vue'
import HowToModal from '@/components/HowToModal.vue'
import ResetWarningModal from '@/components/ResetWarningModal.vue'
import DisclaimerBanner from '@/components/DisclaimerBanner.vue'

const wizard = useWizard()
const emit = defineEmits(['next', 'back', 'edit-basics'])

const GROUP_LABELS = {
  upper_body: 'Upper body',
  lower_body: 'Lower body',
  custom: 'Additional',
}

const groups = computed(() => Object.entries(wizard.groupedFields))
const expanded = ref(false)
const hasSecondary = computed(() => groups.value.length > 1)
const visibleGroups = computed(() => (expanded.value ? groups.value : groups.value.slice(0, 1)))

const howTo = ref({ open: false, slug: '', label: '', help: '' })
function openHowTo(slug) {
  const f = wizard.estimates[slug]
  howTo.value = { open: true, slug, label: f?.label || slug, help: '' }
}

const resetOpen = ref(false)
function confirmReset() {
  resetOpen.value = false
  emit('edit-basics')
}

const rowDelay = (i) => ({ transitionDelay: `${i * 45}ms` })
</script>

<template>
  <div>
    <div class="mb-6 flex items-start justify-between gap-4">
      <div class="flex items-center gap-2">
        <h2 class="h-section">Your estimated measurements</h2>
        <img src="/hockerty/info.png" alt="" class="h-4 w-4 opacity-70" />
      </div>
      <button class="btn-ghost shrink-0 !px-4 !py-2 !text-[12px]" @click="resetOpen = true">
        Edit details
      </button>
    </div>

    <DisclaimerBanner variant="callout" class="mb-6" />

    <div class="space-y-6">
      <div v-for="[group, fields] in visibleGroups" :key="group">
        <h3 class="field-label mb-3">{{ GROUP_LABELS[group] || group }}</h3>
        <TransitionGroup name="stagger" tag="div" class="grid grid-cols-2 gap-2.5" appear>
          <div v-for="(f, i) in fields" :key="f.slug" :style="rowDelay(i)">
            <MeasurementRow :slug="f.slug" @how-to="openHowTo" />
          </div>
        </TransitionGroup>
      </div>
    </div>

    <button
      v-if="hasSecondary"
      class="mt-5 w-full text-center text-[13px] font-medium text-ink-soft hover:text-ink"
      @click="expanded = !expanded"
    >
      {{ expanded ? 'Show fewer measurements ⌃' : 'Show more measurements ⌄' }}
    </button>

    <div class="mt-8 flex gap-3">
      <button class="btn-ghost flex-1" @click="emit('back')">Change height/weight</button>
      <button class="btn-primary flex-1" @click="emit('next')">Looks good — continue</button>
    </div>

    <HowToModal :open="howTo.open" :label="howTo.label" :help="howTo.help" @close="howTo.open = false" />
    <ResetWarningModal :open="resetOpen" @cancel="resetOpen = false" @confirm="confirmReset" />
  </div>
</template>
