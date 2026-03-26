/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        bg: '#0d0f14',
        surface: '#161a22',
        border: '#232838',
        accent: '#6c63ff',
        green: { 400: '#34d399', 500: '#10b981' },
        red: { 400: '#f87171', 500: '#ef4444' },
      },
    },
  },
  plugins: [],
}
