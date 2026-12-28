// Shows chosen chapters one after another without the controls that only a reader needs.
;(()=>{
 const root=document.documentElement
 const launch=document.getElementById('present-open'), box=document.getElementById('present-box'), bar=document.getElementById('present-bar')
 const list=box.querySelector('ol'), start=box.querySelector('.present-start')
 const [prev,next,leave]=bar.querySelectorAll('button'), place=bar.querySelector('span')
 const name=i=>tabs[i].querySelector('span').textContent
 // Remembered while the report stays open.
 const order=tabs.map((tab,i)=>({i,on:true}))
 let show, step=0, saved, settle
 const lists=[...report.querySelectorAll('.cases:has(.case-tools)')]
 // The search fields are out of sight, so say that a list is not complete.
 const tell=lists.map(el=>{
  const note=document.createElement('p')
  note.className='case-filtered'
  note.setAttribute('role','status')
  note.hidden=true
  el.querySelector('.case-head').before(note)
  const update=()=>{
   const all=el.querySelectorAll('.case').length, shown=el.querySelectorAll('.case:not([hidden])').length
   note.hidden=!saved || shown===all
   note.textContent=note.hidden?'':'絞り込み中・'+(listedCases().withheld?'公開分':'')+all+'問中'+shown+'問を表示'
  }
  el.querySelector('.case-tools').addEventListener('input',update)
  el.addEventListener('shiryo-filter',update)
  return update
 })
 const keepFilters=()=>lists.map(el=>{
  const fields=[...el.querySelectorAll('.case-tools :is(input,select)')], values=fields.map(field=>field.value), change=el.dataset.change || ''
  return ()=>{
   fields.forEach((field,i)=>field.value=values[i])
   el.dataset.change=change
   el.dispatchEvent(new Event('shiryo-filter'))
  }
 })
 function draw(focus){
  list.replaceChildren(...order.map((item,n)=>{
   const row=document.createElement('li'), label=document.createElement('label'), check=document.createElement('input')
   check.type='checkbox'
   check.checked=item.on
   check.onchange=()=>{item.on=check.checked;ready()}
   label.append(check,name(item.i))
   row.append(label)
   for(const [word,move,path] of [['上へ',-1,'m6 15 6-6 6 6'],['下へ',1,'m6 9 6 6 6-6']]){
    const button=document.createElement('button')
    button.type='button'
    button.title=word
    button.setAttribute('aria-label',name(item.i)+'を'+word)
    button.innerHTML='<svg viewBox="0 0 24 24"><path d="'+path+'"/></svg>'
    button.disabled=!order[n+move]
    button.onclick=()=>{
     order.splice(n+move,0,...order.splice(n,1))
     draw([n+move,move<0?0:1])
    }
    row.append(button)
   }
   return row
  }))
  if(focus){
   const buttons=[...list.children[focus[0]].querySelectorAll('button')]
   ;(buttons[focus[1]].disabled?buttons[1-focus[1]]:buttons[focus[1]]).focus()
  }
  ready()
 }
 const ready=()=>start.disabled=!order.some(item=>item.on)
 function mark(){
  place.textContent=(step+1)+' / '+show.length+'　'+name(show[step])
  // A disabled button would swallow the arrow keys while it holds the focus.
  prev.setAttribute('aria-disabled',String(step===0))
  next.setAttribute('aria-disabled',String(step===show.length-1))
  const back=document.querySelector('.case-origin button')
  if(back)back.hidden=!show.includes(Number(back.dataset.from))
 }
 function go(n){
  if(n<0 || n>=show.length)return
  step=n
  selectTab(show[n],false)
  window.scrollTo(0,0)
  mark()
 }
 function begin(){
  box.close()
  report.dispatchEvent(new Event('shiryo-print'))
  show=order.filter(item=>item.on).map(item=>item.i)
  saved={tab:tabs.findIndex(tab=>tab.getAttribute('aria-selected')==='true'),x:scrollX,y:scrollY,hash:location.hash,
   places:typeof places==='undefined'?null:new Map(places),full:false,
   lists:[...keepFilters(),typeof keepOrigin==='undefined'?null:keepOrigin?.()]}
  root.classList.add('presenting')
  bar.hidden=false
  tell.forEach(update=>update())
  go(0)
  next.focus({preventScroll:true})
  // Some viewers refuse full screen; the presentation then fills the window.
  if(!document.fullscreenElement)root.requestFullscreen?.().then(()=>{if(saved)saved.full=true;else document.exitFullscreen()},()=>{})
 }
 function end(){
  if(!saved)return
  const {tab,x,y,hash,places:kept,full,lists:undo}=saved
  saved=show=null
  root.classList.remove('presenting')
  bar.hidden=true
  document.querySelector('.case-origin button')?.removeAttribute('hidden')
  selectTab(tab,false)
  undo.forEach(restore=>restore?.())
  if(kept){
   places.clear()
   for(const [key,value] of kept)places.set(key,value)
  }
  history.replaceState(null,'',hash || location.pathname+location.search)
  const back=()=>window.scrollTo(x,y)
  back()
  launch.focus({preventScroll:true})
  if(full && document.fullscreenElement){
   // The page may move once more while it leaves full screen, unless the reader has gone on by then.
   settle=back
   document.exitFullscreen().then(()=>requestAnimationFrame(()=>{settle?.();settle=null}),()=>{})
  }
 }
 for(const type of ['pointerdown','wheel','keydown'])addEventListener(type,()=>{settle=null},{capture:true,passive:true})
 report.addEventListener('chapter',()=>{settle=null})
 launch.onclick=()=>{draw();box.showModal()}
 box.querySelector('.present-cancel').onclick=()=>box.close()
 box.onclick=event=>{if(event.target===box)box.close()}
 start.onclick=begin
 prev.onclick=()=>go(step-1)
 next.onclick=()=>go(step+1)
 leave.onclick=end
 document.addEventListener('fullscreenchange',()=>{if(saved?.full && !document.fullscreenElement)end()})
 // Following a chart mark or its way back moves between chapters as well.
 report.addEventListener('chapter',()=>{
  if(!saved)return
  const now=show.indexOf(tabs.findIndex(tab=>tab.getAttribute('aria-selected')==='true'))
  if(now>=0){step=now;mark()}
 })
 function target(element){
  const jump=element.closest?.('.jump')
  if(jump)return sections.indexOf(jump.hash.slice(1))
  const back=element.closest?.('.case-origin button')
  if(back)return Number(back.dataset.from)
  if(element.closest?.('[data-drill]'))return Number(document.querySelector('.cases').closest('[role=tabpanel]').id.slice(4))
 }
 function follow(event){
  if(!saved)return
  const chapter=target(event.target)
  if(chapter===undefined || event.type==='keydown' && !['Enter',' '].includes(event.key))return
  const n=show.indexOf(chapter), jump=event.target.closest('.jump')
  if(n>=0 && !jump)return
  // A chapter that was not chosen stays out of sight.
  event.preventDefault()
  event.stopPropagation()
  if(n>=0)go(n)
 }
 addEventListener('click',follow,true)
 // The history of the browser may hold other chapters of this report.
 addEventListener('hashchange',()=>{
  if(!saved)return
  const n=show.indexOf(sections.indexOf(location.hash.slice(1)))
  if(n>=0)go(n)
 })
 // Whether the focused part uses the key itself.
 function busy(element,key){
  if(element.closest('input,select,textarea'))return true
  const pages=key.startsWith('Page')
  if(!pages && element.closest('.mind'))return true
  for(let p=element;p && p!==document.body;p=p.parentElement){
   const style=getComputedStyle(p)
   if(!/auto|scroll/.test(pages?style.overflowY:style.overflowX))continue
   if(pages?key==='PageUp'?p.scrollTop>0:p.scrollTop+p.clientHeight<p.scrollHeight-1:p.scrollWidth>p.clientWidth+1)return true
  }
  return false
 }
 addEventListener('keydown',event=>{
  if(!saved || event.isComposing || document.querySelector('dialog[open]'))return
  if((event.ctrlKey || event.metaKey) && event.key.toLowerCase()==='k'){event.preventDefault();event.stopPropagation();return}
  if(event.ctrlKey || event.metaKey || event.altKey || event.shiftKey)return
  if(event.key==='Escape'){event.preventDefault();end();return}
  const bottom=scrollY+innerHeight>=root.scrollHeight-2
  // Remote controls send the page keys: read a long chapter to its end first.
  const move={ArrowLeft:-1,ArrowRight:1,PageUp:scrollY<=0?-1:0,PageDown:bottom?1:0}[event.key]
  if(move && !busy(event.target,event.key)){event.preventDefault();event.stopPropagation();go(step+move);return}
  follow(event)
 },true)
})()
