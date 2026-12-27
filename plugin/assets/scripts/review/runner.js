async function runChecks(reviewId, heights) {
  const frame = document.querySelector('iframe')
  const result = document.querySelector('pre')
  const report = {review_id:reviewId, screens:[], print:null}
  function show() { result.textContent = JSON.stringify(report) }
  // Resolve tab fragments inside srcdoc, not against the outer file URL.
  const base = frame.contentDocument.createElement('base')
  base.href = 'about:srcdoc'
  frame.contentDocument.head.append(base)
  const errors = []
  frame.contentWindow.addEventListener('error', event => errors.push(event.message))
  try {
    for (const width of Object.keys(heights)) {
      frame.width = width
      frame.height = heights[width]
      await new Promise(resolve => requestAnimationFrame(resolve))
      const screen = await measure(frame.contentWindow)
      screen.failures.push(...errors)
      report.screens.push(screen)
    }
    show()
    const media = matchMedia('print')
    media.addEventListener('change', () => {
      if (!media.matches) return
      const doc = frame.contentDocument
      frame.contentWindow.dispatchEvent(new Event('beforeprint'))
      const style = frame.contentWindow.getComputedStyle(doc.body)
      if (style.backgroundColor !== 'rgb(255, 255, 255)' || style.color !== 'rgb(50, 47, 43)' ||
          doc.getElementById('mode')?.offsetWidth) {
        report.print = []
        show()
        return
      }
      const source = JSON.parse(doc.querySelector('#shiryo-data').textContent).document
      function tablesPrinted(panel) {
        const key = doc.getElementById(panel.getAttribute('aria-labelledby')).dataset.section
        return [...panel.querySelectorAll('.sheet')].every(sheet => {
          const data = source.pages[key].blocks[sheet.dataset.block].table
          const grid = sheet.querySelector('.st-paper table')
          return grid?.offsetHeight && grid.tBodies[0].rows.length === data.rows.length * (data.columns.length > 7 ? data.columns.length : 1)
        })
      }
      report.print = [...doc.querySelectorAll('[role=tabpanel]')].filter(panel =>
        panel.offsetHeight && tablesPrinted(panel) &&
        [...panel.querySelectorAll('.photo img')].every(img => img.naturalWidth && img.offsetHeight) && [...panel.querySelectorAll('.viewer figure')].every(f=>f.offsetHeight) && [...panel.querySelectorAll('details table')].every(t => t.offsetHeight)
      ).map(panel => doc.getElementById(panel.getAttribute('aria-labelledby')).dataset.section)
      show()
    })
  } catch (error) {
    result.textContent = String(error)
  }
}
