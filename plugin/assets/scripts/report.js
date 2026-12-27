const report=document.querySelector('main')
const tooltip=document.getElementById('tooltip')
let activeMark
function hideTip(){
 tooltip.hidden=true
 activeMark=null
}
function showTip(mark,x,y){
 if(activeMark!==mark){
  tooltip.querySelector('span').textContent=mark.dataset.tip
  tooltip.querySelector('b').textContent=mark.dataset.value
  tooltip.hidden=false
  activeMark=mark
 }
 const rightEdge=document.documentElement.clientWidth-tooltip.offsetWidth-12
 const above=y-tooltip.offsetHeight-14
 tooltip.style.left=Math.max(12,Math.min(x-tooltip.offsetWidth/2,rightEdge))+'px'
 tooltip.style.top=Math.max(12,Math.min(innerHeight-tooltip.offsetHeight-12,above>12?above:y+16))+'px'
}
report.addEventListener('pointermove',event=>{
 const mark=event.target.closest('[data-tip]')
 if(mark)showTip(mark,event.clientX,event.clientY)
 else hideTip()
})
report.addEventListener('pointerleave',hideTip)
function showFocusedTip(mark){
 const bounds=mark.getBoundingClientRect()
 showTip(mark,bounds.left+bounds.width/2,bounds.top)
}
report.addEventListener('focusin',event=>{
 const mark=event.target.closest('[data-tip]')
 if(mark)showFocusedTip(mark)
})
report.addEventListener('focusout',hideTip)
document.addEventListener('keydown',event=>{
 if(event.key==='Escape')hideTip()
})
addEventListener('scroll',()=>{
 if(activeMark && activeMark===document.activeElement && activeMark.matches(':focus-visible')){
  const bounds=activeMark.getBoundingClientRect()
  if(bounds.top>=60 && bounds.bottom<=innerHeight){
   showFocusedTip(activeMark)
   return
  }
 }
 hideTip()
},true)
addEventListener('resize',hideTip)
function highlightFlow(flow,preview){
 const selected=flow.querySelector('[aria-pressed=true]')
 const active=(selected || preview)?.dataset.node
 const nodes=flow.querySelectorAll('.flow-node')
 const edges=flow.querySelectorAll('.flow-edge')
 const visible=new Set([active])
 for(const edge of edges){
  const {from,to}=edge.dataset
  const linked=from===active || to===active
  edge.classList.toggle('linked',linked)
  edge.classList.toggle('dim',Boolean(active) && !linked)
  if(linked){
   visible.add(from)
   visible.add(to)
  }
 }
 for(const node of nodes){
  node.classList.toggle('active',node.dataset.node===active)
  node.classList.toggle('dim',Boolean(active) && !visible.has(node.dataset.node))
 }
}
function selectFlowNode(node,flow=node?.closest('.flow')){
 if(!flow)return
 const previous=flow.querySelector('[aria-pressed=true]')
 if(previous)previous.setAttribute('aria-pressed','false')
 if(node)node.setAttribute('aria-pressed','true')
 highlightFlow(flow)
}
function arrowHeadFrames(route,length){
 const start=route.getPointAtLength(0)
 const first=route.getPointAtLength(1)
 function point(distance){
  if(distance>=0)return route.getPointAtLength(distance)
  return {
   x:start.x+distance*(first.x-start.x),
   y:start.y+distance*(first.y-start.y)
  }
 }
 // 先端と後端を別々に経路に沿わせ、急な角でも矢羽が外側へ跳ねないようにする。
 const steps=Math.ceil(length)
 const frames=[]
 for(let i=0;i<=steps;i++){
  const distance=length*i/steps
  const tip=point(distance)
  const base=point(distance-13)
  const notch=point(distance-10)
  const dx=tip.x-base.x
  const dy=tip.y-base.y
  const scale=7/Math.hypot(dx,dy)
  const wingX=-dy*scale
  const wingY=dx*scale
  frames.push(`M${tip.x} ${tip.y} L${base.x+wingX} ${base.y+wingY} L${notch.x} ${notch.y} L${base.x-wingX} ${base.y-wingY} Z`)
 }
 return frames.join(';')
}
function addMovingArrow(edge){
 const route=edge.querySelector('.route')
 const duration=edge.dataset.from==='check'?'2s':'1.45s'
 const tail=edge.dataset.from==='check'?38:48
 const length=route.getTotalLength()
 const shaftStart=tail+700/length
 const arrow=document.createElementNS(route.namespaceURI,'g')
 arrow.setAttribute('class','moving-arrow')
 arrow.setAttribute('aria-hidden','true')
 arrow.innerHTML=`
  <animate attributeName="opacity" values="0;1;1;0" keyTimes="0;0.14;0.84;1" dur="${duration}" repeatCount="indefinite"/>
  <use class="shaft" href="#${route.id}" stroke-dasharray="${tail} 200">
   <animate attributeName="stroke-dashoffset" from="${shaftStart}" to="${shaftStart-100}" dur="${duration}" repeatCount="indefinite"/>
  </use>
  <path class="tip">
   <animate attributeName="d" values="${arrowHeadFrames(route,length)}" dur="${duration}" repeatCount="indefinite"/>
  </path>`
 edge.append(arrow)
}
function setupFlow(flow){
 for(const edge of flow.querySelectorAll('.flow-edge'))addMovingArrow(edge)
 for(const node of flow.querySelectorAll('.flow-node')){
  node.addEventListener('pointerenter',()=>highlightFlow(flow,node))
  node.addEventListener('pointerleave',()=>highlightFlow(flow,flow.querySelector('.flow-node:focus-visible')))
  node.addEventListener('focus',()=>highlightFlow(flow,node))
  node.addEventListener('blur',()=>highlightFlow(flow,flow.querySelector('.flow-node:hover')))
  node.addEventListener('keydown',event=>{
   if(event.key==='Enter' || event.key===' '){
    event.preventDefault()
    selectFlowNode(node)
   }
  })
 }
}
const players=new Map()
function pauseHidden(){
 const expanded=report.querySelector('.viewer.expanded')
 for(const [panel,stop] of players){
  if(document.hidden || !panel.offsetWidth || (expanded && !expanded.contains(panel)))stop()
 }
}
document.addEventListener('visibilitychange',pauseHidden)
const visibility=new IntersectionObserver(entries=>{
 for(const entry of entries){
  if(!entry.isIntersecting)players.get(entry.target)?.()
 }
})
function setupSequence(panel){
 const messages=JSON.parse(panel.dataset.messages)
 const actorX=i=>70+170*i
 const messageY=i=>121+70*i
 const playIcon='M6 3L21 12L6 21Z'
 const pauseIcon='M5 4H10V20H5ZM14 4H19V20H14Z'
 const svg=panel.querySelector('.sequence')
 const people=[...svg.querySelectorAll('.actor')]
 const rows=[...svg.querySelectorAll('.message')]
 const pulse=svg.querySelector('.pulse')
 const controls=panel.querySelector('.player')
 const play=controls.querySelector('.play')
 const slider=controls.querySelector('input')
 const speed=controls.querySelector('select')
 const counter=controls.querySelector('output')
 const reduced=matchMedia('(prefers-reduced-motion: reduce)')
 const count=rows.length
 let position=0
 let playing=false
 let locked=null
 let preview=null
 let frame
 let previousTime
 let lastStep=-1

 function draw(){
  const step=Math.min(Math.floor(position),count-1)
  const focus=locked || (!playing && preview)
  const actor=people.indexOf(focus)
  const inProgress=playing || (position>0 && position<count)
  const current=focus?rows.indexOf(focus):(inProgress?step:-1)
  const message=messages[current]
  const phase=position-step
  const motion=inProgress && current===step && !focus && !reduced.matches && position<count
  const arriving=inProgress && !focus && phase>=.8
  rows.forEach((row,i)=>{
   const related=actor>=0 && (messages[i].from===actor || messages[i].to===actor)
   row.classList.toggle('current',i===current || related)
   row.classList.toggle('preview',focus===row)
   row.classList.toggle('muted',Boolean(focus) && i!==current && !related)
   row.classList.toggle('pending',!focus && current>=0 && i>current)
   row.classList.toggle('tracing',motion && i===current)
  })
  people.forEach((person,i)=>{
   const endpoint=message && (i===message.from || i===message.to)
   person.classList.toggle('involved',actor===i || Boolean(endpoint))
   person.classList.toggle('muted',current>=0 && !endpoint)
   person.classList.toggle('sending',inProgress && !focus && !arriving && i===message.from)
   person.classList.toggle('receiving',arriving && i===message.to)
   person.setAttribute('aria-pressed',String(person===locked))
  })
  pulse.classList.toggle('visible',motion)
  if(motion){
   const y=messageY(step)
   const start=step===0?64:messageY(step-1)
   const x=actorX(message.from)
   const advance=Math.min(1,phase/.24)
   const travel=Math.max(0,Math.min(1,(phase-.24)/.56))
   pulse.setAttribute('transform',`translate(${x+(actorX(message.to)-x)*travel} ${start+(y-start)*advance})`)
   pulse.style.color=message.from>message.to?'var(--green)':'var(--rust)'
   const packet=rows[step].querySelector('.packet')
   packet.setAttribute('transform',`translate(${Math.abs(actorX(message.to)-x)*travel} 0)`)
   packet.style.opacity=Math.min(1,Math.max(0,travel-.12)*9,(1-travel)*6)
  }
  slider.value=position
  const number=position===0 && !playing?0:step+1
  if(lastStep!==number){
   lastStep=number
   counter.textContent=`${number} / ${count}`
   slider.setAttribute('aria-valuetext',number?messages[step].label:'先頭')
   controls.querySelector('.prev').disabled=number===0
   controls.querySelector('.next').disabled=number===count
  }
 }
 function tick(now){
  if(previousTime!==undefined)position=Math.min(count,position+Math.max(0,now-previousTime)*Number(speed.value)/2000)
  previousTime=now
  if(position>=count){update(count,false);return}
  draw()
  frame=requestAnimationFrame(tick)
 }
 function update(value,run){
  cancelAnimationFrame(frame)
  position=Math.max(0,Math.min(value,count))
  playing=run
  locked=null
  preview=null
  previousTime=undefined
  play.title=playing?'一時停止':'再生'
  play.setAttribute('aria-label',play.title)
  play.querySelector('path').setAttribute('d',playing?pauseIcon:playIcon)
  draw()
  if(playing)frame=requestAnimationFrame(tick)
 }
 controls.querySelector('.reset').onclick=()=>update(0,false)
 controls.querySelector('.prev').onclick=()=>update(Math.floor(Math.min(position,count-1))-.5,false)
 controls.querySelector('.next').onclick=()=>update(position===0 && !playing?0.5:Math.floor(position)+1.5,false)
 play.onclick=()=>update(position===count?0:position,!playing)
 slider.oninput=()=>update(Number(slider.value),false)
 function activate(item){
  const index=rows.indexOf(item)
  if(index>=0){update(index,true);return}
  const selected=locked===item?null:item
  update(position,false)
  locked=selected
  draw()
 }
 for(const item of [...people,...rows]){
  item.onpointerenter=()=>{preview=item;draw()}
  item.onpointerleave=()=>{preview=null;draw()}
  item.onfocus=()=>{if(item.matches(':focus-visible')){preview=item;draw()}}
  item.onblur=()=>{preview=null;draw()}
  item.onclick=()=>activate(item)
  item.onkeydown=event=>{
   if(event.key==='Enter' || event.key===' '){
    event.preventDefault()
    activate(item)
   }
  }
 }
 players.set(panel,()=>{if(playing)update(position,false)})
 visibility.observe(panel)
 panel.addEventListener('click',event=>{
  if(locked && !event.target.closest('.actor'))update(position,false)
 })
 panel.onkeydown=event=>{
  if(event.key==='Escape')update(position,false)
 }
 draw()
}

const tabs=[...document.querySelectorAll('[role=tab]')]
const sections=tabs.map(tab=>tab.dataset.section)
for(const flow of report.querySelectorAll('.flow')){
 setupFlow(flow)
 const viewer=flow.closest('.viewer')
 viewer.addEventListener('click',event=>{
  if(event.target.closest('.viewer-tools,.changes li'))return
  selectFlowNode(event.target.closest('.flow-node'),flow)
 })
 viewer.addEventListener('keydown',event=>{
  if(event.key==='Escape')selectFlowNode(null,flow)
 })
}
document.addEventListener('click',event=>{
 if(event.target.closest('.viewer,button,a,select,input'))return
 for(const viewer of report.querySelectorAll('.viewer:has(.flow-node[aria-pressed=true],.changes li[aria-pressed=true])')){
  viewer.dispatchEvent(new Event('click'))
 }
})
for(const panel of report.querySelectorAll('[data-messages]'))setupSequence(panel)
function selectTab(i,focus=true){
 const tabs=document.getElementById('tabs')
 const pinned=tabs.getBoundingClientRect().top<=0
 document.querySelectorAll('[role=tab]').forEach((tab,j)=>{
 tab.setAttribute('aria-selected',i===j)
 tab.tabIndex=i===j?0:-1
 document.getElementById('page'+j).hidden=i!==j
 if(i===j && focus)tab.focus({preventScroll:true})
 })
 pauseHidden()
 hideTip()
 if(pinned)document.getElementById('page'+i).scrollIntoView({block:'start'})
 if(focus)history.replaceState(null,'','#'+sections[i])
}
report.addEventListener('click',e=>{if(e.target.matches('[role=tab]'))selectTab(Number(e.target.dataset.index))})
report.addEventListener('keydown',e=>{
 if(!e.target.matches('[role=tab]'))return
 const index=Number(e.target.dataset.index)
 const count=tabs.length
 const keys={Home:0,End:count-1,ArrowLeft:(index+count-1)%count,ArrowRight:(index+1)%count}
 if(Object.hasOwn(keys,e.key)){e.preventDefault();selectTab(keys[e.key])}
})
let collapsed=[]
addEventListener('beforeprint',()=>{
 collapsed=[...document.querySelectorAll('details:not([open])')]
 collapsed.forEach(item=>item.open=true)
})
addEventListener('afterprint',()=>collapsed.forEach(item=>item.open=false))
function restoreTab(){
 selectTab(Math.max(0,sections.indexOf(location.hash.slice(1))),false)
}
addEventListener('hashchange',restoreTab)
restoreTab()
if(document.getElementById('trees')){
  document.getElementById('trees').innerHTML=[ [339,236,43],[361,234,66],[381,226,49],[405,224,94],[429,218,68],[451,217,123],[478,216,96],[497,216,145] ].map(([x,y,h])=>`<g transform="translate(${x} ${y}) scale(${h/100})"><path d="M-2 0V-25H2V0Z"/>${Array.from({length:11},(_,i)=>`<path d="M0 ${-100+i*7}l${-5-i*1.6} ${14+i}l${5+i*1.6} -5l${5+i*1.6} 5Z"/>`).join('')}</g>`).join('')
}
