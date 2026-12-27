
for (const button of document.querySelectorAll('.copy')) {
 const panel = button.closest('.snippet')
 const code = panel.querySelector('code')
 const status = panel.querySelector('[role=status]')
 let reset
 button.addEventListener('click', async () => {
  clearTimeout(reset)
  try {
   await navigator.clipboard.writeText(code.textContent)
   status.textContent = 'コピーしました'
  } catch {
   const range = document.createRange()
   range.selectNodeContents(code)
   const selection = window.getSelection()
   selection.removeAllRanges()
   selection.addRange(range)
   status.textContent = '選択した文を ⌘C または Ctrl+C でコピーしてください'
  }
  reset = setTimeout(() => { status.textContent = '' }, 4500)
 })
}
