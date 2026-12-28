// Marks of the evaluation charts lead to the questions they count.
;(()=>{
 const root=document.querySelector('.cases:has(.case-tools)')
 const data=sourceDoc.evaluation
 if(!root || !data)return
 const names=Object.values(sourceDoc.pages).flatMap(page=>page.blocks).find(block=>block.cases).cases.methods || data.methods
 const chapter=Number(root.closest('[role=tabpanel]').id.slice(4))
 const tools=root.querySelector('.case-tools')
 const area=tools.querySelector('[data-pick=area]'), verdict=tools.querySelector('[data-pick=verdict]'), query=tools.querySelector('input')
 const targets=new Map()
 const words={correct:'正答',wrong:'誤答'}
 const tally=(method,kind,name)=>data.rows.filter(row=>!name || row[0]===name)
  .reduce((sum,row)=>sum+(kind==='correct'?row[2+method]:row[1]-row[2+method]),0)
 function link(mark,method,kind='wrong',name=''){
  if(!names.includes(data.methods[method]))return
  if(!tally(method,kind,name))return
  targets.set(mark,{method,kind,name})
  mark.dataset.drill=kind
  mark.removeAttribute('aria-pressed')
  mark.setAttribute('role','button')
  const label=mark.getAttribute('aria-label') || mark.textContent.trim()
  mark.setAttribute('aria-label',label+'、'+words[kind]+'の質問を見る')
 }
 const [,right,wrong]=report.querySelectorAll('.stats dd')
 for(const [cell,kind] of [[right,'correct'],[wrong,'wrong']]){
  const button=document.createElement('button')
  button.type='button'
  button.className='drill'
  button.append(...cell.childNodes)
  cell.append(button)
  button.setAttribute('aria-label',data.methods[1]+' '+words[kind]+tally(1,kind)+'問')
  link(button,1,kind)
  if(!targets.has(button))cell.replaceChildren(...button.childNodes)
 }
 for(const bars of report.querySelectorAll('.bars'))bars.querySelectorAll('.track').forEach((mark,i)=>link(mark,i))
 const graphs=document.getElementById('page'+sections.indexOf('graphs'))
 graphs.querySelectorAll('.grid>figure:nth-child(2) rect[data-tip]').forEach((mark,i)=>link(mark,i%2,'wrong',data.rows[Math.floor(i/2)][0]))
 for(const mark of graphs.querySelectorAll('.pie [data-tip]'))link(mark,1,'wrong',mark.dataset.tip)
 graphs.querySelectorAll('.stack .split').forEach((bar,i)=>{
  for(const mark of bar.children)link(mark,i,mark.dataset.tip.endsWith(' '+words.correct)?'correct':'wrong')
 })
 for(const hint of report.querySelectorAll('.pin-hint')){
  const marks=[...hint.parentElement.querySelectorAll('[data-tip]')]
  if(marks.some(mark=>targets.has(mark)))hint.textContent=hint.parentElement.querySelector('.stack')?
   'クリックまたは Enter で該当する質問を見る':'クリックまたは Enter で誤答の質問を見る'
 }

 const banner=document.createElement('div'), back=document.createElement('button'), note=document.createElement('p')
 banner.className='case-origin'
 banner.hidden=true
 back.type='button'
 note.setAttribute('role','status')
 banner.append(back,note)
 root.prepend(banner)
 let origin
 function open(mark){
  const {method,kind,name}=targets.get(mark)
  hideTip()
  clearSelection()
  const from=tabs.findIndex(tab=>tab.getAttribute('aria-selected')==='true')
  const before=[query.value,area.value,verdict.value]
  const y=scrollY
  query.value=''
  area.value=name
  verdict.value=names.indexOf(data.methods[method])+'-'+kind
  root.dispatchEvent(new Event('shiryo-filter'))
  origin=null
  selectTab(chapter)
  origin={mark,from,y,before}
  back.textContent=tabs[from].querySelector('span').textContent+'に戻る'
  const total=tally(method,kind,name), shown=root.querySelectorAll('.case:not([hidden])').length
  note.textContent=(name?name+' / ':'')+data.methods[method]+'の'+words[kind]+total+'問'+
   (shown===total?'':shown?'のうち、この資料に載っている'+shown+'問':'。この資料には該当する質問が載っていません')
  banner.hidden=false
  back.focus({preventScroll:true})
  // The tabs stay where they are unless the list itself is out of sight.
  if(banner.getBoundingClientRect().bottom>innerHeight*.7)root.scrollIntoView({block:'start'})
 }
 back.onclick=()=>{
  const {mark,from,y,before}=origin
  origin=null
  banner.hidden=true
  ;[query.value,area.value,verdict.value]=before
  root.dispatchEvent(new Event('shiryo-filter'))
  selectTab(from)
  window.scrollTo(0,y)
  mark.focus({preventScroll:true})
 }
 // The description only holds for the filter that the mark chose.
 tools.addEventListener('input',()=>{note.textContent=''})
 report.addEventListener('chapter',()=>{
  if(origin && tabs[chapter].getAttribute('aria-selected')!=='true'){origin=null;banner.hidden=true}
 })
 // Capture, so that following a mark does not also pin its value.
 report.addEventListener('click',event=>{
  const mark=event.target.closest('[data-tip],.drill')
  if(!targets.has(mark))return
  event.stopPropagation()
  open(mark)
 },true)
 report.addEventListener('keydown',event=>{
  if(event.key!=='Enter' && event.key!==' ' || !targets.has(event.target))return
  event.preventDefault()
  event.stopPropagation()
  if(!event.repeat)open(event.target)
 },true)
})()
