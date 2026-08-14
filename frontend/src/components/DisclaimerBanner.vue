<script setup>
// Single source of truth for the "these are AI estimates - please cross-check"
// notice so the wording stays consistent everywhere it appears.
//   variant="slim"    -> a quiet one-line note (persistent, every step)
//   variant="callout" -> a prominent boxed reminder (review + save steps)
defineProps({
  variant: { type: String, default: 'slim' }, // 'slim' | 'callout'
})
</script>

<template>
  <!-- Prominent reminder -->
  <div
    v-if="variant === 'callout'"
    class="flex items-start gap-2.5 rounded-xl border border-accent/30 bg-accent-soft px-4 py-3"
    role="note"
  >
    <span aria-hidden="true" class="mt-px text-[15px] leading-none">⚠️</span>
    <p class="text-[12.5px] leading-relaxed text-accent-dark">
      <!-- These are <span class="font-semibold">AI estimates</span> from a model that's still
      learning. Please <span class="font-semibold">double-check every measurement</span> — ideally
      against a tape measure — and edit anything that looks off before you save. -->

      These measurements are  <span class="font-semibold">AI-generated estimates</span> and may not be fully accurate. 
      Please review and adjust them before confirming, especially waist, chest/bust, hip, sleeve width, armhole, 
      and other circumference measurements.
    </p>
  </div>

  <!-- Quiet persistent line -->
  <p v-else class="text-center text-[11px] leading-relaxed text-ink-faint">
    Measurements are AI estimates and our model is still learning — please review and confirm each
    value before saving.
  </p>
</template>
