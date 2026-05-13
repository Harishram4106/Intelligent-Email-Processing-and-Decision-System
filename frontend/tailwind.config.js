/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{ts,tsx}'],
  theme: {
    extend: {
      colors: {
        canvas: '#f5f7fb',
        sidebar: '#ffffff',
        surface: '#ffffff',
        primary: '#3b82f6',
        textPrimary: '#1f2937',
        textSecondary: '#6b7280',
        borderLine: '#e5e7eb',
        success: '#22c55e',
        warning: '#f59e0b',
        danger: '#ef4444',
        orange: '#f97316',
        purpleStrip: '#8b5cf6',
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
