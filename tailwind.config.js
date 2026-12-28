/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./content/templates/**/*.html"],
  theme: {
    extend: {
      colors: {
        bg: "#F2F0EB",
        surface: "#FFFFFF",
        "surface-soft": "#F0F0ED",
        ink: "#171717",
        text: "#242424",
        muted: "#707070",
        border: "#E3E3DF",
        accent: "#6258E8",
        "accent-hover": "#4E45CC",
        "accent-soft": "#EEEDFF",
        "category-glass": "#28263F",
        "code-bg": "#191A22",
        "code-text": "#F2F2F5",
        danger: "#B42318",
      },
      fontFamily: {
        sans: [
          "ui-sans-serif",
          "system-ui",
          "-apple-system",
          "BlinkMacSystemFont",
          "Segoe UI",
          "Tahoma",
          "Arial",
          "sans-serif",
        ],
        mono: [
          "ui-monospace",
          "SFMono-Regular",
          "Menlo",
          "Monaco",
          "Consolas",
          "monospace",
        ],
      },
      boxShadow: {
        card: "0 8px 28px rgba(23, 23, 23, 0.045)",
        "card-hover": "0 14px 36px rgba(23, 23, 23, 0.08)",
        glass: "0 12px 40px rgba(23, 23, 23, 0.08)",
      },
      borderRadius: {
        "ds-sm": "8px",
        "ds-md": "14px",
        "ds-lg": "20px",
      },
    },
  },
  plugins: [],
};
