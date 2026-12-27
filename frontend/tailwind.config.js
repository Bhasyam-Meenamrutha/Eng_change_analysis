/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx,ts,tsx}"],
  theme: {
    extend: {
      fontFamily: {
        sans: ["Montserrat", "sans-serif"],
        montserrat: ["Montserrat", "sans-serif"],
      },
      colors: {
        primary: {
          DEFAULT: "#0F2942",
          hover: "#163A5C",
          light: "#EBF1F6",
        },
        secondary: {
          DEFAULT: "#1677FF",
          hover: "#4096FF",
          light: "#E6F4FF",
        },
        border: {
          DEFAULT: "#D9D9D9",
          input: "#C9D2DC",
        },
        background2: "#F5F7FA",
        background3: "#EEF4FB",
        muted: "#64748B",
        white: "#FFFFFF",
      },
      boxShadow: {
        inset: "inset 0 0 6px rgba(0, 0, 0, 0.15)",
      },
    },
  },
  plugins: [],
};
