/** @type {import('tailwindcss').Config} */
export default {
  content: [
    "./index.html",
    "./src/**/*.{js,ts,jsx,tsx}",
  ],
  theme: {
    extend: {
      screens: {
        // Waveshare 7" display: 1024x600
        'waveshare': '1024px',
        // 13" laptops (typical 1280x800 or 1366x768)
        'laptop-sm': '1280px',
        // 14-15" laptops (typical 1440x900 or 1920x1080)
        'laptop-md': '1440px',
        // 15"+ laptops and larger (1920x1080+)
        'laptop-lg': '1920px',
      },
    },
  },
  plugins: [],
}
