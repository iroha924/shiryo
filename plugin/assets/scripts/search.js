;(()=>{
 const launch=document.getElementById('find-open')
 const box=document.getElementById('find-box')
 const query=box.querySelector('input')
 const status=box.querySelector('.find-state')
 const list=box.querySelector('.find-list')
 const nav=document.getElementById('find-nav')
 const [again,prev,next,exit]=nav.querySelectorAll('button')
 const batch=40
 let saved, hits=[], index=0, timer, undo, term=''
 const fold=value=>value.replace(/[\uFF01-\uFF5E]/g,c=>String.fromCharCode(c.charCodeAt(0)-65248))
  .replace(/　/g,' ').replace(/[A-Z]/g,c=>c.toLowerCase())
 const tabName=tab=>tab.querySelector('span').textContent
 function* content(){
  const summary=sections.indexOf('summary')
  for(const node of report.querySelectorAll(':scope>h1,:scope>.meta span')){
   yield {chapter:summary,node,text:node.textContent,context:'資料'}
  }
  for(const [chapter,tab] of tabs.entries()){
   const panel=document.getElementById(tab.getAttribute('aria-controls'))
   yield {chapter,node:tab.querySelector('span'),text:tabName(tab),context:'章'}
   for(const note of panel.querySelectorAll('.diagram-info .note')){
    yield {chapter,node:note,text:note.textContent,context:'図の補足'}
   }
   const walker=document.createTreeWalker(panel,NodeFilter.SHOW_ELEMENT|NodeFilter.SHOW_TEXT,{
    acceptNode(node){
     if(node.nodeType===3)return node.data.trim()?NodeFilter.FILTER_ACCEPT:NodeFilter.FILTER_REJECT
     if(node.matches('.sheet,img,p,h2,h3,td,th,code,aside,figcaption,caption'))return NodeFilter.FILTER_ACCEPT
     if(node.matches('script,style,template,.viewer-tools,.player,.tools,.readout,.compare,summary,.actor-strip,output,input,select,button:not(.jump,[data-photo]),svg:not(.flow,.sequence,.network)'))return NodeFilter.FILTER_REJECT
     return NodeFilter.FILTER_SKIP
    }
   })
   const processed=new Set()
   while(walker.nextNode()){
    const node=walker.currentNode
    const el=node.nodeType===3?node.parentElement:node
    if(el.closest('.sheet') && !el.matches('.sheet'))continue
    if(el.matches('.sheet')){
     const data=sourceDoc.pages[tab.dataset.section].blocks[el.dataset.block].table
     yield {chapter,node:el.querySelector('.st-title strong'),text:data.title,context:'表'}
     for(const [col,text] of data.columns.entries())yield {chapter,sheet:el,col,row:null,text,context:data.title}
     for(const [row,values] of data.rows.entries()){
      for(const [col,text] of values.entries()){
       if(text)yield {chapter,sheet:el,row,col,text,table:data}
      }
     }
    }else if(el.matches('img')){
     yield {chapter,node:el,text:el.alt,context:'画像の説明'}
    }else{
     const target=el.closest('p,h2,h3,th,td,code,aside,figcaption,caption,svg text')||node
     if(processed.has(target))continue
     processed.add(target)
     const text=target.textContent
     if(text.trim())yield {chapter,node:target,text,context:el.closest('figure')?'図・画像':''}
    }
   }
  }
 }
 function emphasize(hit){
  const mark=document.createElement('mark')
  mark.textContent=hit.text.slice(hit.start,hit.end)
  const prefix=hit.text.slice(Math.max(0,hit.start-28),hit.start)
  const suffix=hit.text.slice(hit.end,hit.end+52)
  return [(hit.start>28?'…':'')+prefix,mark,suffix+(hit.text.length>hit.end+52?'…':'')]
 }
 function select(n){
  index=n
  for(const b of list.children)b.setAttribute('aria-current',String(Number(b.dataset.hit)===index))
  list.querySelector('[aria-current=true]')?.scrollIntoView({block:'nearest'})
 }
 function renderResults(){
  list.replaceChildren()
  status.textContent=!term?'すべての章・表・図の説明を検索できます。':
   hits.length?hits.length.toLocaleString('ja-JP')+'件の一致':'一致する箇所がありません。別の言葉で検索してください。'
  if(!hits.length)return
  const start=Math.floor(index/batch)*batch
  function add(label,action){
   const b=document.createElement('button')
   b.type='button'
   b.textContent=label
   b.onclick=action
   list.append(b)
   return b
  }
  if(start)add('前の結果を表示',()=>{index=start-1;renderResults();query.focus()})
  for(let i=start;i<Math.min(hits.length,start+batch);i++){
   const hit=hits[i], caption=document.createElement('small')
   const context=hit.table?[hit.table.title,hit.table.columns[hit.col],(hit.row+1)+'行目'].join(' / '):hit.context
   caption.textContent=tabName(tabs[hit.chapter])+(context?'　/　'+context:'')
   const b=add('',()=>visit(i))
   b.dataset.hit=i
   b.append(caption)
   if(hit.table && hit.col>0){
    const prefix=hit.table.rows[hit.row].slice(0,Math.min(2,hit.col)).filter(Boolean).map(t=>t.slice(0,20)).join(' / ')
    if(prefix)b.append(prefix+'　')
   }
   b.append(...emphasize(hit))
  }
  if(start+batch<hits.length)add('次の結果を表示',()=>{index=start+batch;renderResults();query.focus()})
  select(index)
 }
 function search(){
  clearTimeout(timer)
  term=fold(query.value.trim())
  index=0
  hits=[]
  if(term){
   for(const item of content()){
    const text=fold(item.text)
    for(let pos=text.indexOf(term);pos>=0;pos=text.indexOf(term,pos+term.length)){
     hits.push({...item,start:pos,end:pos+term.length})
    }
   }
  }
  renderResults()
 }
 function rangeFor(node,hit){
  const range=document.createRange()
  const walker=document.createTreeWalker(node,NodeFilter.SHOW_TEXT)
  let offset=0,part=node.nodeType===3?node:walker.nextNode()
  while(part){
   const end=offset+part.length
   if(offset<=hit.start && hit.start<end)range.setStart(part,hit.start-offset)
   if(hit.end<=end){range.setEnd(part,hit.end-offset);return range}
   offset=end
   part=walker.nextNode()
  }
 }
 function restoreHit(){
  if(undo)undo()
  undo=null
  nav.hidden=true
 }
 function visit(n){
  clearTimeout(timer)
  if(box.open)box.close()
  restoreHit()
  index=n
  const hit=hits[index]
  selectTab(hit.chapter,false)
  const actions=[]
  let node=hit.node
  if(hit.sheet){
   const request={row:hit.row,col:hit.col}
   hit.sheet.dispatchEvent(new CustomEvent('shiryo-find',{detail:request}))
   actions.push(request.undo)
   node=request.target
  }
  let el=node.nodeType===3?node.parentElement:node
  const figure=el.closest('.viewer figure')
  if(figure){
   const viewer=figure.closest('.viewer')
   const controls=viewer.querySelector('.viewer-tools [role=group]')
   const button=controls.children[[...viewer.querySelectorAll('figure')].indexOf(figure)]
   if(figure.hidden){
    const old=controls.querySelector('[aria-pressed=true]')
    button.click()
    actions.push(()=>old?.click())
   }
   if(el.matches('h2'))node=el=button
  }
  for(let p=el.parentElement;p&&p!==report;p=p.parentElement){
   if(p.matches('details:not([open])')){
    p.open=true
    actions.push(()=>p.open=false)
   }
   if(p.scrollTop || p.scrollLeft || p.scrollHeight>p.clientHeight || p.scrollWidth>p.clientWidth){
    const x=p.scrollLeft,y=p.scrollTop
    actions.push(()=>p.scrollTo(x,y))
   }
  }
  const range=rangeFor(node,hit)
  if(range && CSS.highlights)CSS.highlights.set('shiryo-match',new Highlight(range))
  el.classList.add('find-hit')
  el.scrollIntoView({block:'center',inline:'center'})
  const rect=range?.getBoundingClientRect()
  const frame=el.closest('.st-viewport,pre,.changes,figcaption')
  const bounds=frame?.getBoundingClientRect()
  if(rect && (rect.top<80||rect.bottom>innerHeight-84||
     bounds && (rect.top<bounds.top+48||rect.bottom>bounds.bottom))){
   if(frame&&frame.scrollHeight>frame.clientHeight){
    frame.scrollTop+=rect.top-frame.getBoundingClientRect().top-frame.clientHeight/2
   }else window.scrollBy(0,rect.top-innerHeight/2)
  }
  undo=()=>{
   CSS.highlights?.delete('shiryo-match')
   el.classList.remove('find-hit')
   for(const action of actions.reverse())action()
  }
  nav.hidden=false
  again.textContent=query.value.trim()
  nav.querySelector('output').textContent=(index+1)+' / '+hits.length
  again.focus({preventScroll:true})
 }
 function open(){
  if(box.open){query.focus();query.select();return}
  if(document.querySelector('dialog[open],.viewer.expanded'))return
  if(!saved){
   const focus=document.activeElement
   const container=focus.closest('.st-viewport,.st-footer')
   const controls='button,input,select,[tabindex]'
   const offset=container?[...container.querySelectorAll(controls)].indexOf(focus):-1
   saved={tab:tabs.findIndex(t=>t.getAttribute('aria-selected')==='true'),y:scrollY,x:scrollX,
          focus:()=>focus.isConnected?focus:container?.querySelectorAll(controls)[offset]}
  }
  restoreHit()
  box.showModal()
  renderResults()
  query.focus()
  query.select()
 }
 function end(){
  if(!saved)return
  clearTimeout(timer)
  if(box.open)box.close()
  restoreHit()
  selectTab(saved.tab,false)
  saved.focus()?.focus({preventScroll:true})
  window.scrollTo(saved.x,saved.y)
  saved=null
  hits=[]
  query.value=term=''
  list.replaceChildren()
 }
 launch.onclick=again.onclick=open
 box.querySelector('button').onclick=exit.onclick=end
 box.oncancel=e=>{e.preventDefault();end()}
 nav.onclick=e=>e.stopPropagation()
 box.onclick=e=>{
  e.stopPropagation()
  if(e.target!==box)return
  const r=box.getBoundingClientRect()
  if(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom)end()
 }
 prev.onclick=()=>visit((index+hits.length-1)%hits.length)
 next.onclick=()=>visit((index+1)%hits.length)
 query.oninput=e=>{
  clearTimeout(timer)
  list.replaceChildren()
  if(!e.isComposing)timer=setTimeout(search,90)
 }
 query.addEventListener('compositionend',search)
 query.onkeydown=e=>{
  if(e.isComposing || e.keyCode===229 || !['ArrowDown','ArrowUp','Enter'].includes(e.key))return
  e.preventDefault()
  if(term!==fold(query.value.trim()))search()
  if(!hits.length)return
  if(e.key==='Enter'){visit(index);return}
  const n=(index+(e.key==='ArrowDown'?1:-1)+hits.length)%hits.length
  if(Math.floor(index/batch)!==Math.floor(n/batch)){index=n;renderResults()}
  else select(n)
 }
 document.addEventListener('keydown',e=>{
  if(e.isComposing||e.keyCode===229)return
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'&&!document.querySelector('.viewer.expanded,dialog[open]:not(#find-box)')){
   e.preventDefault()
   open()
  }else if(saved && e.key==='Escape'&&!document.querySelector('dialog[open]:not(#find-box)')){
   e.preventDefault()
   e.stopPropagation()
   end()
  }else if(!nav.hidden && nav.contains(e.target)){
   if(['ArrowDown','ArrowUp'].includes(e.key))e.preventDefault()
   if(e.key==='ArrowDown')next.click()
   if(e.key==='ArrowUp')prev.click()
  }
 },true)
 report.addEventListener('click',e=>{
  if(saved&&e.target.closest('[role=tab],.jump'))end()
 },true)
 addEventListener('hashchange',()=>{if(saved){end();restoreTab()}})
 report.addEventListener('shiryo-print',end)
 addEventListener('beforeprint',end,true)
})()
