/** @type {import('tailwindcss').Config} */
export default {
  content: ["./index.html", "./src/**/*.{js,jsx}"],
  theme: {
    extend: {
      colors: {
        bg: "rgb(var(--trainer-bg) / <alpha-value>)",
        panel: "rgb(var(--trainer-panel) / <alpha-value>)",
        panel2: "rgb(var(--trainer-panel-alt) / <alpha-value>)",
        line: "rgb(var(--trainer-line) / <alpha-value>)",
        amber: { DEFAULT: "rgb(var(--trainer-accent) / <alpha-value>)", dim: "rgb(var(--trainer-soft) / <alpha-value>)" },
        primary: "rgb(var(--trainer-accent) / <alpha-value>)",
        danger: { DEFAULT: "rgb(var(--trainer-danger) / <alpha-value>)", dim: "rgb(var(--trainer-danger-soft) / <alpha-value>)" },
        ink: "rgb(var(--trainer-ink) / <alpha-value>)",
        muted: "rgb(var(--trainer-muted) / <alpha-value>)",
      },
      fontFamily: {
        display: ["Inter", "system-ui", "sans-serif"],
        body: ["Inter", "sans-serif"],
        mono: ["'IBM Plex Mono'", "monospace"],
      },
    },
  },
  plugins: [],
}
