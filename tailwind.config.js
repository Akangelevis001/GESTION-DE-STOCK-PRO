/** @type {import('tailwindcss').Config} */
module.exports = {
  content: ["./app/templates/**/*.html"],
  safelist: [
    { pattern: /bg-(brand|slate|emerald|rose|amber|sky)-(50|100|200|500|600|700|800)/ },
    { pattern: /text-(brand|slate|emerald|rose|amber|sky)-(50|100|200|400|500|600|700|800)/ },
    { pattern: /border-(brand|slate|emerald|rose|amber|sky)-(100|200|300|400|500)/ },
  ],
  theme: {
    extend: {
      colors: {
        brand: { 50:'#f0fdfa',100:'#ccfbf1',500:'#14b8a6',600:'#0d9488',700:'#0f766e',800:'#115e59' }
      }
    }
  },
  plugins: [],
}
