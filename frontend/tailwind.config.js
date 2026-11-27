/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: { 950: "#06132A", 900: "#0B1F3A", 800: "#13294B", 700: "#1C3760", 600: "#2A4A7A" },
        brand: { 50: "#EEF5FF", 100: "#DBE9FE", 500: "#2563EB", 600: "#1D4FD7", 700: "#1A3FB0" },
        teal: { 50: "#E8F8F7", 100: "#C9EFEC", 500: "#0E9F9A", 600: "#0B837F", 700: "#096A67" },
      },
      fontFamily: { sans: ["Inter", "system-ui", "-apple-system", "Segoe UI", "Roboto", "sans-serif"] },
      boxShadow: { card: "0 1px 2px rgba(15,23,42,.06), 0 1px 3px rgba(15,23,42,.08)" },
      keyframes: { fadein: { "0%": { opacity: 0, transform: "translateY(4px)" }, "100%": { opacity: 1, transform: "none" } } },
      animation: { fadein: "fadein .25s ease-out" },
    },
  },
  plugins: [],
};
