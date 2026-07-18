<script setup>
import { computed, onMounted } from 'vue'
import { useWizard } from '@/stores/wizard'
import BasicsStep from '@/steps/BasicsStep.vue'
import CalculatingStep from '@/steps/CalculatingStep.vue'
import ReviewStep from '@/steps/ReviewStep.vue'
import FitStep from '@/steps/FitStep.vue'
import PhotosStep from '@/steps/PhotosStep.vue'
import SaveStep from '@/steps/SaveStep.vue'
import DisclaimerBanner from '@/components/DisclaimerBanner.vue'

const wizard = useWizard()

const STEP_COMPONENTS = {
  basics: BasicsStep,
  calculating: CalculatingStep,
  review: ReviewStep,
  fit: FitStep,
  photos: PhotosStep,
  save: SaveStep,
}
const currentComponent = computed(() => STEP_COMPONENTS[wizard.step])

// Left-panel imagery adapts to the current step, mirroring Hockerty's flow.
const heroImage = computed(() => {
  if (wizard.saved) return '/hockerty/perfect_fit.png'
  return wizard.step === 'basics' ? '/hockerty/screen_mob.jpg' : '/hockerty/hiw_desktop.jpg'
})
const heroCover = computed(() => wizard.step === 'basics' && !wizard.saved)

onMounted(() => {
  const params = new URLSearchParams(window.location.search)
  const token = params.get('token')
  if (token) {
    wizard.initSession(token)
  } else {
    wizard.initDemo()
  }
})

async function startCalculation() {
  wizard.setStep('calculating')
  await wizard.runEstimate()
  wizard.setStep('review')
}

function go(step) {
  wizard.setStep(step)
}
</script>

<template>
  <!-- Loading -->
  <div v-if="wizard.status === 'loading'" class="flex min-h-screen items-center justify-center bg-paper">
    <div class="text-center">
      <div class="mx-auto h-9 w-9 animate-spin rounded-full border-2 border-panel-line border-t-ink" />
      <p class="mt-4 text-sm text-ink-muted">Preparing your session…</p>
    </div>
  </div>

  <!-- Error -->
  <div v-else-if="wizard.status === 'error'" class="flex min-h-screen items-center justify-center bg-paper px-6">
    <div class="max-w-md rounded-2xl border border-panel-line bg-paper p-8 text-center shadow-card">
      <h2 class="h-section">We couldn't start the tool</h2>
      <p class="mt-2 text-sm text-ink-muted">{{ wizard.error }}</p>
      <a v-if="wizard.returnUrl" :href="wizard.returnUrl" class="btn-ghost mt-6">Back to the store</a>
    </div>
  </div>

  <!-- Wizard -->
  <div v-else class="stage">
    <div class="topbar">
      <svg width="22" height="22" viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
        <path d="M4 7h16M4 12h16M4 17h16" stroke="#1c1c1c" stroke-width="1.7" stroke-linecap="round" />
      </svg>
      <span class="brand">Aso Signature</span>
    </div>

    <!-- Left imagery -->
    <aside class="hero-panel">
      <Transition name="hero" mode="out-in">
        <img
          :key="heroImage"
          :src="heroImage"
          alt=""
          class="h-full w-full"
          :class="heroCover ? 'object-cover' : 'object-contain p-8 lg:p-16'"
        />
      </Transition>
    </aside>

    <!-- Right content -->
    <main class="form-panel">
      <div class="form-col">
        <div v-if="wizard.demo && !wizard.saved" class="mb-6 flex justify-center">
          <p class="rounded-full border border-panel-line bg-panel-soft px-4 py-1.5 text-center text-[11px] text-ink-muted">
            Preview mode — measurements won't be saved
          </p>
        </div>

        <Transition name="step" mode="out-in">
          <component
            :is="currentComponent"
            :key="wizard.step"
            @next="
              wizard.step === 'basics'
                ? startCalculation()
                : wizard.step === 'review'
                  ? go('fit')
                  : wizard.step === 'fit'
                    ? go('photos')
                    : go('save')
            "
            @back="
              wizard.step === 'review'
                ? go('basics')
                : wizard.step === 'fit'
                  ? go('review')
                  : wizard.step === 'photos'
                    ? go('fit')
                    : go('photos')
            "
            @edit-basics="go('basics')"
            @edit-review="go('review')"
          />
        </Transition>

        <DisclaimerBanner v-if="!wizard.saved" variant="slim" class="mt-10 border-t border-panel-line pt-5" />

        <p class="mt-6 text-center text-[11px] text-ink-faint">
          Aso Signature · Made-to-measure tailoring
        </p>
      </div>
    </main>
  </div>
</template>
