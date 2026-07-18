/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{vue,js}'],
  theme: {
    extend: {
      colors: {
        // Hockerty-style light tailoring palette
        paper: '#ffffff',
        panel: {
          DEFAULT: '#e9e7e4', // hero backdrop
          soft: '#f6f5f3', // secondary panels
          line: '#e6e6e3', // borders
        },
        ink: {
          DEFAULT: '#1c1c1c', // headings
          soft: '#2a2a2a', // body text
          muted: '#8f8f8c', // secondary text
          faint: '#a7a7a4', // tertiary / placeholders
        },
        charcoal: {
          DEFAULT: '#111111', // primary buttons
          hover: '#000000',
        },
        accent: {
          DEFAULT: '#f2793a', // Hockerty orange (confirmations)
          soft: '#fdeee6',
          dark: '#d9631f',
        },
        disabled: '#eae9e6',
      },
      fontFamily: {
        sans: ['Poppins', 'ui-sans-serif', 'system-ui', 'sans-serif'],
        display: ['Poppins', 'ui-sans-serif', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 1px 3px rgba(0, 0, 0, 0.06)',
        toggle: '0 1px 3px rgba(0, 0, 0, 0.08)',
        pop: '0 20px 45px -20px rgba(0, 0, 0, 0.25)',
      },
      borderRadius: {
        '2xl': '1rem',
        '3xl': '1.5rem',
      },
      keyframes: {
        floaty: {
          '0%, 100%': { transform: 'translateY(0)', opacity: '0.85' },
          '50%': { transform: 'translateY(-4px)', opacity: '1' },
        },
        shake: {
          '10%, 90%': { transform: 'translateX(-1px)' },
          '20%, 80%': { transform: 'translateX(2px)' },
          '30%, 50%, 70%': { transform: 'translateX(-4px)' },
          '40%, 60%': { transform: 'translateX(4px)' },
        },
        pulseOnce: {
          '0%': { transform: 'scale(1)', opacity: '0.6' },
          '50%': { transform: 'scale(1.08)', opacity: '1' },
          '100%': { transform: 'scale(1)', opacity: '1' },
        },
      },
      animation: {
        floaty: 'floaty 1.1s ease-in-out infinite',
        shake: 'shake 0.5s cubic-bezier(.36,.07,.19,.97) both',
        'pulse-once': 'pulseOnce 0.6s ease-out',
      },
    },
  },
  plugins: [],
}
