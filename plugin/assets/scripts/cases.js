for(const root of document.querySelectorAll('.cases')){
 const tools=root.querySelector('.case-tools')
 const query=tools.querySelector('input'), status=tools.querySelector('output')
 const area=tools.querySelector('[data-pick=area]'), verdict=tools.querySelector('[data-pick=verdict]')
 const fold=value=>value.normalize('NFKC').toLowerCase()
 const cases=[...root.querySelectorAll('.case')].map(el=>{
  const parts=[...el.querySelectorAll('.case-id,.case-area,.case-question,p')].filter(part=>!part.querySelector('.unrecorded'))
  return {el,text:fold(parts.map(part=>part.textContent).join('\n'))}
 })
 function filter(){
  const words=fold(query.value).split(/\s+/).filter(Boolean)
  let shown=0
  for(const {el,text} of cases){
   el.hidden=!(words.every(word=>text.includes(word)) && (!area?.value || el.dataset.area===area.value) &&
    (!verdict.value || el.dataset.verdicts.split(' ').includes(verdict.value)))
   shown+=!el.hidden
  }
  status.textContent=shown?shown+' / '+cases.length+'件':'該当する質問がありません。条件を変えてください。'
 }
 tools.addEventListener('input',filter)
 root.addEventListener('shiryo-filter',filter)
 tools.hidden=false
 filter()
}
