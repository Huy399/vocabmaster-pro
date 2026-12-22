/** @type {import('tailwindcss').Config} */
module.exports = {
  darkMode: 'class',
  content: [
    './app/static/index.html',
    './app/static/**/*.js',
  ],
  theme: {
    extend: {
      fontFamily: {
        sans: [
          'var(--app-font)',
          '"Be Vietnam Pro"',
          '"Plus Jakarta Sans"',
          '"Inter"',
          'system-ui',
          'sans-serif',
        ],
      },
    },
  },
  plugins: [],
};
