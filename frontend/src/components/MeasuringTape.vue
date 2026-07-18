<script setup>
// Animated measuring-tape wrapping a body silhouette. The tape path draws in
// via stroke-dashoffset; the silhouette gently breathes. Purely decorative.
</script>

<template>
  <div class="relative mx-auto h-56 w-56">
    <!-- soft halo -->
    <div class="absolute inset-0 rounded-full bg-brass/10 blur-2xl" />

    <svg viewBox="0 0 200 200" class="relative h-full w-full">
      <!-- Body silhouette -->
      <g class="tape-breathe" fill="rgba(246,241,231,0.12)" stroke="rgba(246,241,231,0.25)" stroke-width="1.5">
        <circle cx="100" cy="42" r="16" />
        <path
          d="M78 62 Q100 54 122 62 L128 108 Q128 120 120 120 L118 168 Q118 176 110 176 L104 176 L100 128 L96 176 L90 176 Q82 176 82 168 L80 120 Q72 120 72 108 Z"
        />
      </g>

      <!-- Measuring tape band (draws around the torso) -->
      <ellipse
        cx="100"
        cy="92"
        rx="34"
        ry="13"
        fill="none"
        stroke="#c9a24b"
        stroke-width="4"
        stroke-linecap="round"
        class="tape-draw"
        pathLength="100"
      />
      <ellipse cx="100" cy="92" rx="34" ry="13" fill="none" stroke="rgba(201,162,75,0.25)" stroke-width="4" />

      <!-- tape ticks -->
      <g stroke="#e2c680" stroke-width="1.5" class="tape-ticks">
        <line x1="100" y1="79" x2="100" y2="83" />
        <line x1="120" y1="84" x2="123" y2="87" />
        <line x1="80" y1="84" x2="77" y2="87" />
      </g>
    </svg>
  </div>
</template>

<style scoped>
.tape-draw {
  stroke-dasharray: 100;
  stroke-dashoffset: 100;
  animation: draw 1.6s ease-in-out infinite alternate;
}
@keyframes draw {
  to {
    stroke-dashoffset: 0;
  }
}
.tape-breathe {
  transform-origin: 100px 110px;
  animation: breathe 3s ease-in-out infinite;
}
@keyframes breathe {
  0%,
  100% {
    transform: scale(1);
  }
  50% {
    transform: scale(1.02);
  }
}
.tape-ticks {
  animation: fadeTicks 1.6s ease-in-out infinite alternate;
}
@keyframes fadeTicks {
  from {
    opacity: 0.3;
  }
  to {
    opacity: 1;
  }
}
@media (prefers-reduced-motion: reduce) {
  .tape-draw {
    stroke-dashoffset: 0;
    animation: none;
  }
  .tape-breathe,
  .tape-ticks {
    animation: none;
  }
}
</style>
