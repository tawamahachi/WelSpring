/**
 * Tailwind config for WelSpring — ported from the former inline `tailwind.config`
 * in templates/base/base.html so the compiled CSS keeps the exact custom palette.
 *
 * Rebuild after changing templates/classes:
 *   npx tailwindcss@3 -c tailwind.config.js -i tailwind.input.css -o static/vendor/tailwind.css --minify
 */
module.exports = {
  content: [
    './templates/**/*.html',
    './static/js/**/*.js',
  ],
  theme: {
    extend: {
      colors: {
        primary: { 50:'#f4f9ef',100:'#EAF2E0',200:'#C5D9A4',300:'#9ABF72',400:'#74A648',500:'#4A7C28',600:'#3D6B1A',700:'#2D5016',800:'#253F13',900:'#1a2e0e' },
        blue:    { 50:'#f4f9ef',100:'#EAF2E0',200:'#C5D9A4',300:'#9ABF72',400:'#74A648',500:'#4A7C28',600:'#3D6B1A',700:'#2D5016',800:'#253F13',900:'#1a2e0e' },
        indigo:  { 50:'#f4f9ef',100:'#EAF2E0',200:'#C5D9A4',300:'#9ABF72',400:'#74A648',500:'#4A7C28',600:'#3D6B1A',700:'#2D5016',800:'#253F13',900:'#1a2e0e' },
        green:   { 50:'#f0f7ea',100:'#E0F0D0',200:'#BDD99F',300:'#97C06E',400:'#7BAF4A',500:'#6B8F3C',600:'#537030',700:'#3F5425',800:'#30401D',900:'#222F15' },
        yellow:  { 50:'#fdf8f0',100:'#FAF0DC',200:'#F5DFB4',300:'#E8C47A',400:'#D4A84B',500:'#C48B2C',600:'#A67424',700:'#885C1D',800:'#6E4A18',900:'#5A3D14' },
        orange:  { 50:'#fdf5ef',100:'#FAE8D4',200:'#F0CCA3',300:'#DDA86E',400:'#CC8844',500:'#B87333',600:'#995D28',700:'#7A4A20',800:'#613B19',900:'#4D2F14' },
        purple:  { 50:'#f7f4f0',100:'#F0E8DA',200:'#DDC9AD',300:'#C5A57C',400:'#AD8556',500:'#8B6B3C',600:'#745830',700:'#5D4626',800:'#4A381F',900:'#3A2C18' },
        red:     { 50:'#fef2f0',100:'#FDEAEA',200:'#F8CACA',300:'#F0A0A0',400:'#E07070',500:'#C44040',600:'#9B2C2C',700:'#7A2222',800:'#5C1A1A',900:'#441414' },
        gray:    { 50:'#FAF7F2',100:'#F5F0E8',200:'#E8E2D8',300:'#D5CCBE',400:'#B5AA98',500:'#9A9080',600:'#7A7068',700:'#5A5248',800:'#3D3832',900:'#2D2B26' },
        // Login/auth page palette (templates/auth/login.html)
        forest:  { 50:'#f4f9ef',100:'#EAF2E0',200:'#C5D9A4',300:'#9ABF72',400:'#74A648',500:'#4A7C28',600:'#3D6B1A',700:'#2D5016',800:'#253F13',900:'#1a2e0e' },
        cream:   { 50:'#FFFDF9',100:'#FAF7F2',200:'#F5F0E8',300:'#E8E2D8',400:'#D5CCBE' },
        accent:  { 400:'#D4A84B',500:'#C48B2C',600:'#A67424' },
      },
      fontFamily: {
        display: ['"Playfair Display"', 'serif'],
        body: ['"DM Sans"', 'sans-serif'],
      },
    },
  },
  plugins: [],
};
