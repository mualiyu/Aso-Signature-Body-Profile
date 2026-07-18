<script setup>
import { computed, ref } from 'vue'
import confetti from 'canvas-confetti'
import { useWizard } from '@/stores/wizard'
import CompletenessRing from '@/components/CompletenessRing.vue'
import DisclaimerBanner from '@/components/DisclaimerBanner.vue'

const wizard = useWizard()
const emit = defineEmits(['back', 'edit-basics', 'edit-review'])

const filledMeasurements = computed(() =>
  Object.entries(wizard.estimates).filter(([, m]) => m.value != null && Number(m.value) > 0),
)

const fired = ref(false)
function celebrate() {
  const reduce = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches
  if (reduce || fired.value) return
  fired.value = true
  confetti({
    particleCount: 120,
    spread: 70,
    origin: { y: 0.35 },
    colors: ['#111111', '#f2793a', '#8f8f8c'],
  })
}

async function onSave() {
  try {
    await wizard.save()
    celebrate()
    if (wizard.returnUrl) {
      setTimeout(() => {
        window.location.href = wizard.returnUrl
      }, 2600)
    }
  } catch (_) {
    /* error surfaced via store */
  }
}
</script>

<template>
  <div>
    <!-- Success state -->
    <div v-if="wizard.saved" class="py-6 text-center">
      <h2 class="h-title">Your profile is ready</h2>
      <p class="subtle mt-2">{{ wizard.saveMessage }}</p>

      <div class="my-8 flex justify-center">
        <CompletenessRing :percent="wizard.completeness.percent" :size="120" />
      </div>

      <p class="subtle">
        Saved as <span class="font-medium text-ink">{{ wizard.profileName }}</span>
      </p>
      <a v-if="wizard.returnUrl" :href="wizard.returnUrl" class="btn-primary mt-6">Return to the store</a>
    </div>

    <!-- Review + save state -->
    <div v-else>
      <p class="field-label text-center">Digital profile created</p>
      <div class="mb-6 mt-4">
        <label class="field-label">Give it a name</label>
        <input
          v-model="wizard.profileName"
          type="text"
          maxlength="100"
          placeholder="e.g. My everyday fit"
          class="field-input mt-2 !text-[18px] !font-medium"
        />
      </div>

      <div class="space-y-3">
        <!-- Inputs summary -->
        <div class="rounded-xl border border-panel-line bg-panel-soft p-4">
          <div class="mb-2 flex items-center justify-between">
            <span class="field-label">Your details</span>
            <button class="inline-flex items-center gap-1 text-[12px] text-ink-muted hover:text-ink" @click="emit('edit-basics')">
              <img src="/hockerty/edit.png" alt="" class="h-3 w-3 opacity-60" /> Edit
            </button>
          </div>
          <div class="flex flex-wrap gap-x-6 gap-y-1 text-[13px] text-ink-soft">
            <span>{{ wizard.inputs.age }} years</span>
            <span>{{ wizard.inputs.height }} {{ wizard.isMetric ? 'cm' : 'in' }}</span>
            <span>{{ wizard.inputs.weight }} {{ wizard.isMetric ? 'kg' : 'lb' }}</span>
            <span class="capitalize">{{ wizard.gender }}</span>
          </div>
        </div>

        <!-- Measurements summary -->
        <div class="rounded-xl border border-panel-line bg-panel-soft p-4">
          <div class="mb-2 flex items-center justify-between">
            <span class="field-label">Body measurements ({{ filledMeasurements.length }})</span>
            <button class="inline-flex items-center gap-1 text-[12px] text-ink-muted hover:text-ink" @click="emit('edit-review')">
              <img src="/hockerty/edit.png" alt="" class="h-3 w-3 opacity-60" /> Edit
            </button>
          </div>
          <div class="grid grid-cols-2 gap-x-6 gap-y-1 text-[13px] text-ink-soft">
            <span v-for="[slug, m] in filledMeasurements" :key="slug" class="flex justify-between">
              <span class="text-ink-muted">{{ m.label }}</span>
              <span>{{ m.value }} {{ wizard.unit === 'cm' ? 'cm' : 'in' }}</span>
            </span>
          </div>
        </div>
      </div>

      <!-- Data-use notice (informational — no acceptance step required) -->
      <div class="mt-6 space-y-3">
        <DisclaimerBanner variant="callout" />

        <p class="text-center text-[12px] leading-relaxed text-ink-muted">
          By saving, you agree that Aso Signature may use your body profile to keep improving its
          measurement AI.<template v-if="wizard.privacyPolicyUrl"> <a
            :href="wizard.privacyPolicyUrl"
            target="_blank"
            rel="noopener noreferrer"
            class="font-medium text-accent-dark underline underline-offset-2"
          >See our Privacy Policy.</a></template>
        </p>
      </div>

      <p v-if="wizard.error" class="mt-4 text-center text-[13px] text-accent-dark">{{ wizard.error }}</p>

      <div class="mt-8 flex gap-3">
        <button class="btn-ghost flex-1" @click="emit('back')">Create new body profile</button>
        <button class="btn-primary flex-1" :disabled="wizard.saving" @click="onSave">
          {{ wizard.saving ? 'Saving…' : 'Save it and continue' }}
        </button>
      </div>
    </div>
  </div>
</template>
