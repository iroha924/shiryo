// Filters a list of two runs by what changed between them.
for(const root of document.querySelectorAll('.cases:has(.case-changes)')){
 const bar=root.querySelector('.case-changes'), tools=root.querySelector('.case-tools')
 const area=tools.querySelector('[data-pick=area]'), verdict=tools.querySelector('[data-pick=verdict]')
 const buttons=[...bar.querySelectorAll('button')]
 const pairs={improved:'wrong correct',worsened:'correct wrong',right:'correct correct',wrong:'wrong wrong'}
 const labels={improved:'改善した質問',worsened:'悪化した質問',right:'どちらも正答の質問',wrong:'どちらも誤答の質問',unjudged:'比べられない質問',common:'共通の質問'}
 const {scope,withheld=[]}=listedCases()
 for(const button of buttons)labels[button.dataset.change] ||= button.firstChild.data.trim()+'の質問'
 const kind=verdicts=>verdicts[0]===null?'second':verdicts[1]===null?'first':Object.keys(pairs).find(key=>pairs[key]===verdicts.join(' ')) || 'unjudged'
 function show(){
  const change=root.dataset.change
  for(const button of buttons)button.setAttribute('aria-pressed',String(button.dataset.change===change))
  const empty=root.querySelector('.case-empty')
  if(change && change!=='common' && verdict.value && empty.textContent)empty.textContent='該当する質問がありません。条件を変えてください。'
  // Private questions without an area cannot be told apart by area.
  if(!change || !empty.textContent || verdict.value || tools.querySelector('input').value.trim() ||
     area?.value && withheld.some(item=>!item.area))return
  const hidden=withheld.filter(item=>(!area?.value || item.area===area.value) &&
   (change==='common'?!item.verdicts.includes(null):kind(item.verdicts)===change)).reduce((sum,item)=>sum+item.count,0)
  empty.textContent=(area?.value?area.value+' / ':'')+labels[change]+(hidden?hidden+'問は、すべて非公開です。':(scope==='part'?'は、この資料には載っていません。':'は0問です。'))
 }
 tools.addEventListener('input',show)
 root.addEventListener('shiryo-filter',show)
 bar.addEventListener('click',event=>{
  const button=event.target.closest('button')
  if(!button)return
  root.dataset.change=root.dataset.change===button.dataset.change?'':button.dataset.change
  // A verdict chosen earlier could contradict the change and hide all of it.
  verdict.value=''
  tools.dispatchEvent(new Event('input'))
 })
}
