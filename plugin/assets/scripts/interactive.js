
const sourceDoc = JSON.parse(document.getElementById('shiryo-data').textContent).document
for (const link of report.querySelectorAll('.jump')) {
 const index = sections.indexOf(link.hash.slice(1))
 link.setAttribute('aria-controls','page'+index)
 link.addEventListener('click',event=>{
  if(event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return
  event.preventDefault()
  selectTab(index)
  tabs[index].scrollIntoView({block:'nearest'})
 })
}

function rowFor(mark, box, index, count) {
 const table = box.querySelector('details table')
 if (box.matches('.plot')) {
  const rows = table.tBodies[0].rows
  return mark.dataset.rows.split(",").map(i=>rows[Number(i)])
 }
 if (mark.matches('td')) return mark.parentElement
 const panel = box.closest('[role=tabpanel]')
 if (box.querySelector('.scatter')) return panel.querySelector('details tbody').rows[index]
 const data = panel.querySelector('.grid + .box > .scroll tbody')
 if (!data) return null
 if (box.querySelector('.pie')) {
  const rows = sourceDoc.evaluation.rows
  return data.rows[rows.findIndex(row => row[0] === mark.dataset.tip)]
 }
 if (box.querySelector('.bars,.stack')) return data.rows[data.rows.length-1]
 return data.rows[Math.floor(index * (data.rows.length-1) / count)]
}

let selection
function clearSelection() {
 if (!selection) return
 const {mark, rows, status, details, opened} = selection
 mark.setAttribute('aria-pressed','false')
 for (const row of rows) row.classList.remove('selected-row')
 status.hidden = true
 if (opened) details.open = false
 selection = null
}
for (const box of report.querySelectorAll('figure, .box:has(> .bars)')) {
 const marks = [...box.querySelectorAll('[data-tip]')]
 if (!marks.length) continue
 const status = document.createElement('div')
 status.className = 'readout'
 status.hidden = true
 const output = document.createElement('output')
 const reset = document.createElement('button')
 reset.type = 'button'
 reset.textContent = '解除'
 reset.addEventListener('click',()=>{
  const mark = selection.mark
  clearSelection()
  mark.focus({preventScroll:true})
 })
 status.append(output,reset)
 const hint = document.createElement('small')
 hint.className = 'pin-hint'
 hint.textContent = 'クリックまたは Enter で値を固定'
 const bottom = box.querySelector('details,figcaption')
 box.insertBefore(hint,bottom)
 box.insertBefore(status,bottom)
 marks.forEach((mark,index)=>{
  mark.setAttribute('role','button')
  mark.setAttribute('aria-pressed','false')
  function activate(){
   const prior = selection?.mark
   clearSelection()
   hideTip()
   if (prior === mark) return
   const rows = [rowFor(mark,box,index,marks.length)].flat().filter(Boolean)
   const row = rows[0]
   const details = row?.closest('details')
   const opened = details && !details.open
   if (details) details.open = true
   mark.setAttribute('aria-pressed','true')
   for (const selected of rows) selected.classList.add('selected-row')
   output.textContent = mark.dataset.tip + '　' + mark.dataset.value
   status.hidden = false
   selection = {mark,rows,status,details,opened}
   if (details && row.getBoundingClientRect().bottom > innerHeight) {
    row.scrollIntoView({block:'nearest', inline:'nearest'})
   }
  }
  mark.addEventListener('click',activate)
  mark.addEventListener('keydown',event=>{
   if (event.key==='Enter' || event.key===' ') {
    event.preventDefault()
    if (!event.repeat) activate()
   }
  })
 })
}
document.addEventListener('keydown',event=>{
 if (event.key === 'Escape') clearSelection()
})
document.addEventListener('click',event=>{
 if (!event.target.closest('[data-tip],.readout,details,.selected-row')) clearSelection()
})
report.addEventListener('keydown',event=>{
 if (event.target.matches('[role=tab]')) clearSelection()
})
window.addEventListener('hashchange',clearSelection)
