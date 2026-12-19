export default {
  content: ["./app/**/*.{ts,tsx}", "./components/**/*.{ts,tsx}"],
  darkMode: "class",
  theme: {
    extend: {
      colors: {
        primary: "var(--ice)",
        foreground: "var(--text)",
        muted: "var(--muted)",
      },
    },
  },
};
