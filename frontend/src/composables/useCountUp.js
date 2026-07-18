import { ref, watch } from 'vue'

const prefersReducedMotion = () =>
  typeof window !== 'undefined' &&
  window.matchMedia &&
  window.matchMedia('(prefers-reduced-motion: reduce)').matches

// Animate a displayed number from 0 -> target with an ease-out curve.
export function useCountUp(target, { duration = 900, decimals = 1 } = {}) {
  const display = ref(0)
  let raf = null

  const run = (to) => {
    if (raf) cancelAnimationFrame(raf)
    const end = Number(to) || 0

    if (prefersReducedMotion()) {
      display.value = end
      return
    }

    const start = performance.now()
    const from = 0
    const tick = (now) => {
      const t = Math.min(1, (now - start) / duration)
      const eased = 1 - Math.pow(1 - t, 3)
      display.value = Number((from + (end - from) * eased).toFixed(decimals))
      if (t < 1) raf = requestAnimationFrame(tick)
    }
    raf = requestAnimationFrame(tick)
  }

  watch(
    () => target.value,
    (v) => run(v),
    { immediate: true },
  )

  return { display }
}
