// Says why a list of questions is empty: none exist, they are left out, or the search has no hits.
const listedCases=()=>Object.values(sourceDoc.pages).flatMap(page=>page.blocks).find(block=>block.cases).cases
function countCases(name,kind,area){
 const data=sourceDoc.evaluation, i=data?data.methods.indexOf(name):-1
 if(i<0 || !['correct','wrong'].includes(kind))return null
 const cases=listedCases()
 const own=(cases.methods || data.methods).indexOf(name)
 const rows=data.rows.filter(row=>!area || row[0]===area)
 return {
  total:rows.reduce((sum,row)=>sum+(kind==='correct'?row[2+i]:row[1]-row[2+i]),0),
  hidden:(cases.withheld || []).filter(item=>(!area || item.area===area) && item.verdicts[own]===kind).reduce((sum,item)=>sum+item.count,0)
 }
}
for(const root of document.querySelectorAll('.cases:has(.case-tools)')){
 const tools=root.querySelector('.case-tools'), head=root.querySelector('.case-head')
 const area=tools.querySelector('[data-pick=area]'), verdict=tools.querySelector('[data-pick=verdict]')
 const names=listedCases().methods || sourceDoc.evaluation?.methods || []
 const empty=document.createElement('p')
 empty.className='case-empty'
 empty.setAttribute('role','status')
 head.after(empty)
 function explain(){
  const none=!root.querySelector('.case:not([hidden])')
  head.hidden=none
  empty.textContent=''
  if(!none)return
  tools.querySelector('output').textContent='0 / '+root.querySelectorAll('.case').length+'件'
  const [i,kind]=verdict.value.split('-')
  const found=tools.querySelector('input').value.trim()?null:countCases(names[i],kind,area?.value)
  if(!found){empty.textContent='該当する質問がありません。条件を変えてください。';return}
  const label=(area?.value?area.value+' / ':'')+names[i]+'の'+(kind==='correct'?'正答':'誤答')
  empty.textContent=label+(!found.total?'は0問です。':found.hidden===found.total?found.total+'問は、すべて非公開です。':
   'は'+found.total+'問ありますが、この資料には載っていません。')
 }
 tools.addEventListener('input',explain)
 root.addEventListener('shiryo-filter',explain)
}
