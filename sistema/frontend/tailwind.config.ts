import type { Config } from "tailwindcss";

/** Tokens do protótipo do Figma (print 01 em diante): sidebar azul-marinho, acento verde-escuro, Inter. */
export default {
  content: ["./index.html", "./src/**/*.{ts,tsx}"],
  theme: {
    extend: {
      colors: {
        navy: { 950: "#0f1c2e", 900: "#14233a", 800: "#1b2f4b", 700: "#263d5e", 600: "#3a5278" },
        brand: { 50: "#e8f5ef", 100: "#d3ede1", 200: "#a8dac4", 300: "#6fc29f", 400: "#2fa377", 500: "#0f8a62", 600: "#0b7a57", 700: "#096647", 800: "#0a523a" },
        mint: "#7fe3bd",
        surface: "#f4f6f9",
        line: "#e3e8ee",
        ink: { DEFAULT: "#14233a", soft: "#3f4d63", muted: "#6b7686", faint: "#9aa4b2" },
        ok: { bg: "#e4f4ec", fg: "#1c7a58" },
        warn: { bg: "#fdf1d6", fg: "#94650a" },
        danger: { bg: "#fde6e6", fg: "#b42318" },
        info: { bg: "#e4edfb", fg: "#2c5ba5" },
        neutro: { bg: "#edf0f4", fg: "#586374" },
      },
      fontFamily: { sans: ["Inter", "ui-sans-serif", "system-ui", "sans-serif"] },
      borderRadius: { card: "14px" },
      boxShadow: { card: "0 1px 2px rgba(20,35,58,.04), 0 1px 1px rgba(20,35,58,.03)", pop: "0 10px 30px rgba(20,35,58,.14)" },
    },
  },
  plugins: [],
} satisfies Config;
