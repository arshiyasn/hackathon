/** @type {import('tailwindcss').Config} */
export default {
  content: [
    './index.html',
    './src/**/*.{js,jsx}',
  ],
  theme: {
    extend: {
      colors: {
        navy: {
          DEFAULT: '#0F172A',
          light: '#1E293B',
          dark: '#090E1A',
        },
        civic: {
          teal: '#0D9488',
          'teal-dark': '#0F766E',
          'teal-light': '#CCFBF1',
          cyan: '#06B6D4',
          'cyan-light': '#CFFAFE',
          purple: '#7C3AED',
          'purple-light': '#EDE9FE',
          bg: '#F1F5F9',
          surface: '#FFFFFF',
          border: '#E2E8F0',
          info: '#2563EB',
          warning: '#F59E0B',
          success: '#16A34A',
          danger: '#DC2626',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', '-apple-system', 'sans-serif'],
        heading: ['Poppins', 'Inter', 'system-ui', 'sans-serif'],
      },
      boxShadow: {
        card: '0 4px 20px -2px rgba(15, 23, 42, 0.06)',
        elevated: '0 10px 30px -5px rgba(15, 23, 42, 0.12)',
      },
      borderRadius: {
        card: '0.875rem',
      },
    },
  },
  plugins: [],
};
