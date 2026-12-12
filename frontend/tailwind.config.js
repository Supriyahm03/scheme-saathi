/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      colors: {
        primary: {
          50: "#EEF4FF",
          100: "#D9E6FF",
          600: "#1250B5",
          700: "#0B3D91",
          800: "#082D6B",
          900: "#051E4A",
        },
        secondary: {
          50: "#ECFDF3",
          100: "#D1FAE5",
          600: "#15803D",
          700: "#0F7B43",
          800: "#0B5D32",
        },
      },
      fontFamily: {
        sans: ['"Inter"', '"Noto Sans Kannada"', "system-ui", "sans-serif"],
      },
    },
  },
  plugins: [],
};
