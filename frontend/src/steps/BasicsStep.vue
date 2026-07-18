<script setup>
import { computed } from 'vue'
import { useWizard } from '@/stores/wizard'
import UnitToggle from '@/components/UnitToggle.vue'
import TrustAccordion from '@/components/TrustAccordion.vue'

const wizard = useWizard()
const emit = defineEmits(['next'])

const heightFt = computed({
  get: () => (wizard.inputs.height ? Math.floor(Number(wizard.inputs.height) / 12) : null),
  set: (v) => setImperialHeight(v, heightIn.value),
})
const heightIn = computed({
  get: () => (wizard.inputs.height ? Math.round(Number(wizard.inputs.height) % 12) : null),
  set: (v) => setImperialHeight(heightFt.value, v),
})
function setImperialHeight(ft, inch) {
  const total = (Number(ft) || 0) * 12 + (Number(inch) || 0)
  wizard.inputs.height = total || null
}
</script>

<template>
  <div>
    <div class="mb-7 text-center">
      <h1 class="h-title">
        Let's create your<br />digital body profile
        <img src="/hockerty/info.png" alt="" class="ml-1 inline-block h-4 w-4 align-middle opacity-70" />
      </h1>
      <p class="subtle mx-auto mt-3 max-w-sm">
        First, share with us some information about you.
      </p>
    </div>

    <div class="mb-7 flex justify-center">
      <UnitToggle />
    </div>

    <div class="space-y-5">
      <!-- Gender -->
      <div>
        <label class="field-label">I am tailoring for</label>
        <div class="mt-2 grid grid-cols-2 gap-3">
          <button
            v-for="g in ['female', 'male']"
            :key="g"
            type="button"
            class="rounded-xl border px-4 py-3 text-[14px] font-medium capitalize transition-all duration-200"
            :class="
              wizard.gender === g
                ? 'border-ink bg-ink text-white'
                : 'border-panel-line text-ink-soft hover:border-ink-faint'
            "
            @click="wizard.gender = g"
          >
            {{ g }}
          </button>
        </div>
      </div>

      <!-- Height -->
      <div>
        <label class="field-label">Height</label>
        <div v-if="wizard.isMetric" class="relative mt-2">
          <input v-model="wizard.inputs.height" type="number" min="0" placeholder="—" class="field-input pr-12" />
          <span class="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-ink-faint">cm</span>
        </div>
        <div v-else class="mt-2 grid grid-cols-2 gap-3">
          <div class="relative">
            <input v-model="heightFt" type="number" min="0" placeholder="—" class="field-input pr-10" />
            <span class="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-ink-faint">ft</span>
          </div>
          <div class="relative">
            <input v-model="heightIn" type="number" min="0" max="11" placeholder="—" class="field-input pr-10" />
            <span class="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-ink-faint">in</span>
          </div>
        </div>
      </div>

      <!-- Weight + Age -->
      <div class="grid grid-cols-2 gap-3">
        <div>
          <label class="field-label">Weight</label>
          <div class="relative mt-2">
            <input v-model="wizard.inputs.weight" type="number" min="0" placeholder="—" class="field-input pr-12" />
            <span class="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-ink-faint">
              {{ wizard.isMetric ? 'kg' : 'lb' }}
            </span>
          </div>
        </div>
        <div>
          <label class="field-label">Age</label>
          <div class="relative mt-2">
            <input v-model="wizard.inputs.age" type="number" min="1" max="120" placeholder="—" class="field-input pr-14" />
            <span class="absolute right-4 top-1/2 -translate-y-1/2 text-sm text-ink-faint">yrs</span>
          </div>
        </div>
      </div>

      <button class="btn-primary mt-2 w-full" :disabled="!wizard.basicsComplete" @click="emit('next')">
        Estimate my body profile
      </button>
    </div>

    <div class="mt-8 space-y-3">
      <TrustAccordion title="How does this work?">
        Our engine estimates your measurements from your height, weight, age and build, then lets
        you review and adjust each one. Nothing is final until you confirm it — think of the numbers
        as a precise starting point, not a guess.
      </TrustAccordion>
      <TrustAccordion title="What if it doesn't fit?">
        Every Aso Signature garment is backed by our fit promise. If something isn't right, we'll
        guide you through simple alterations or remake the piece so it sits exactly as it should.
      </TrustAccordion>
    </div>
  </div>
</template>
