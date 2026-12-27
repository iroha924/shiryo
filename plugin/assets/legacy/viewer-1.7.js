
;(()=>{
 const viewer=report.querySelector('.viewer')
 const bar=document.getElementById('tabs')
 function chapter(){
  const tab=bar.querySelector('[aria-selected=true]')
  const reading=tab.dataset.section==='diagrams' && !!viewer
  report.classList.toggle('reading',reading)
  const bounds=tab.getBoundingClientRect(), rail=bar.getBoundingClientRect()
  bar.scrollLeft+=Math.min(0,bounds.left-rail.left)+Math.max(0,bounds.right-rail.right)
  document.documentElement.style.scrollPaddingTop=(bar.offsetHeight+10)+'px'
  if(reading || scrollY>0) window.scrollTo(0,0)
  if(reading) fit()
 }
 report.addEventListener('chapter',chapter)
 if(!viewer){chapter();return}
 const note=viewer.nextElementSibling
 if(note?.matches('.note')){
  const info=document.createElement('details')
  const label=document.createElement('summary')
  label.textContent='補足'
  info.className='diagram-info'
  info.append(label,note)
  viewer.append(info)
  document.addEventListener('click',e=>{if(!info.contains(e.target))info.open=false})
  document.addEventListener('keydown',e=>{if(e.key==='Escape')info.open=false})
 }
 const figures=[...viewer.querySelectorAll('figure')]
 const toolbar=document.createElement('div')
 toolbar.className='viewer-tools'
 toolbar.innerHTML='<div role="group" aria-label="図の切り替え"></div><div class="tools"></div>'
 viewer.prepend(toolbar)
 const tools=toolbar.lastChild
 const info=viewer.querySelector('.diagram-info')
 if(info)tools.append(info)
 let zoom=1, active=figures[0]
 const choices=figures.map(figure=>{
  const button=document.createElement('button')
  button.append(...figure.querySelector('h2').cloneNode(true).childNodes)
  toolbar.firstChild.append(button)
  button.onclick=()=>show(figure)
  const frame=figure.querySelector('.diagram')
  frame.tabIndex=0
  let drag
  frame.addEventListener('pointerdown',e=>{
   if(e.button || e.target.closest('[role=button]'))return
   drag=[frame.scrollLeft+e.clientX,frame.scrollTop+e.clientY]
   frame.setPointerCapture(e.pointerId)
  })
  frame.addEventListener('pointermove',e=>{
   if(drag)frame.scrollTo(drag[0]-e.clientX,drag[1]-e.clientY)
  })
  frame.addEventListener('lostpointercapture',()=>drag=null)
  return button
 })
 function show(figure){
  pauseSequence?.()
  active=figure
  updateLink()
  figures.forEach((f,i)=>{
   f.hidden=f!==active
   choices[i].setAttribute('aria-pressed',String(!f.hidden))
  })
  zoom=1
  fit()
 }
 function tool(label,path,action){
  const btn=document.createElement('button')
  btn.title=label
  btn.setAttribute('aria-label',label)
  btn.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path/></svg>'
  btn.querySelector('path').setAttribute('d',path)
  btn.onclick=action
  tools.append(btn)
  return btn
 }
 const minus=tool('縮小','M5 12H19',()=>resize(-.25))
 const scale=document.createElement('output')
 tools.append(scale)
 const plus=tool('拡大','M5 12H19M12 5V19',()=>resize(.25))
 tool('全体を表示','M3 4H21V20H3ZM7 12H17M12 7V17',()=>{zoom=1;fit();active.querySelector('.diagram').scrollTo(0,0)})
 const expand=document.createElement('a')
 expand.target='_blank'
 expand.rel='noopener'
 expand.title='新しいタブで全画面表示'
 expand.setAttribute('aria-label',expand.title)
 expand.innerHTML='<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" aria-hidden="true"><path d="M3 9V3H9M15 3H21V9M21 15V21H15M9 21H3V15"/></svg>'
 tools.append(expand)
 const mode=document.getElementById('mode')
 const home=mode.nextSibling
 function updateLink(){
  const kind=active.querySelector('[data-messages]')?'sequence':'flow'
  expand.href='#diagrams/'+kind+'/'+document.documentElement.dataset.mode
 }
 new MutationObserver(updateLink).observe(document.documentElement,{attributes:true,attributeFilter:['data-mode']})
 function route(){
  const [,kind,color]=location.hash.split('/')
  const target=figures.find(f=>f.querySelector(kind==='sequence'?'[data-messages]':'.flow'))
  const full=Boolean(target && /^#diagrams\/(flow|sequence)(\/|$)/.test(location.hash))
  viewer.classList.toggle('expanded',full)
  if(full){
   tools.append(mode)
   if(['dark','light'].includes(color) && color!==document.documentElement.dataset.mode)mode.click()
   show(target)
   document.title=target.querySelector('h2').textContent.trim()+' | '+sourceDoc.title
  }else{
   if(mode.parentElement===tools)report.insertBefore(mode,home)
   document.title=sourceDoc.title
  }
  chapter()
 }
 addEventListener('hashchange',route)
 function resize(delta){
  zoom+=delta
  fit()
  follow()
 }
 function fit(){
  if(!viewer.offsetWidth)return
  viewer.style.setProperty('--space',Math.floor(innerHeight-viewer.getBoundingClientRect().top-10)+'px')
  const frame=active.querySelector('.diagram')
  const box=frame.querySelector('svg').viewBox.baseVal
  const seq=active.querySelector('.actor-strip')
  const height=seq?active.querySelector('[data-messages]').clientHeight-active.querySelector('.player').offsetHeight-8:frame.offsetHeight
  const ratio=Math.min((frame.offsetWidth-3)/box.width,(height-4)/(box.height+(seq?38:0)),1.6)
  const width=Math.floor(box.width*Math.max(.01,ratio)*zoom)
  active.style.setProperty('--drawing',width+'px')
  scale.textContent=Math.round(zoom*100)+'%'
  minus.disabled=zoom<=.5
  plus.disabled=zoom>=5
 }
 const sequence=viewer.querySelector('[data-messages]')
 function follow(){
  if(!sequence?.offsetWidth)return
  const frame=sequence.querySelector('.diagram')
  const row=sequence.querySelector('.message.current')
  if(!row){frame.scrollTop=0;return}
  const r=row.getBoundingClientRect(), f=frame.getBoundingClientRect()
  if(r.top<f.top || r.bottom>f.top+frame.clientHeight)frame.scrollTop+=r.top-f.top-frame.clientHeight/3
  if(r.left<f.left || r.right>f.left+frame.clientWidth)frame.scrollLeft+=(r.left+r.right)/2-f.left-frame.clientWidth/2
 }
 if(sequence){
  const frame=sequence.querySelector('.diagram')
  const svg=frame.querySelector('svg')
  const strip=document.createElement('div')
  strip.className='actor-strip'
  const pitch=sequence.querySelectorAll('.actor').length<=3?270:170
  const messages=JSON.parse(sequence.dataset.messages)
  svg.viewBox.baseVal.width=140+pitch*(sequence.querySelectorAll('.actor').length-1)
  const head=svg.cloneNode(false)
  head.setAttribute('viewBox','0 0 '+svg.viewBox.baseVal.width+' 38')
  strip.append(head)
  frame.before(strip)
  const rows=svg.querySelectorAll('.message')
  const height=rows.length*31+8
  svg.viewBox.baseVal.height=height
  for(const [i,actor] of [...svg.querySelectorAll('.actor')].entries()){
   actor.transform.baseVal[0].matrix.e=70+i*pitch
   const line=actor.querySelector('line')
   line.setAttribute('x1',actor.transform.baseVal[0].matrix.e)
   line.setAttribute('x2',line.getAttribute('x1'))
   line.setAttribute('y1',0)
   line.setAttribute('y2',height)
   const lane=document.createElementNS(svg.namespaceURI,'g')
   lane.setAttribute('class','lifeline')
   lane.append(line)
   svg.prepend(lane)
   actor.transform.baseVal[0].matrix.f=2
   actor.querySelector('rect').setAttribute('height',34)
   actor.querySelector('text').setAttribute('y',22)
   head.append(actor)
  }
  rows.forEach((row,i)=>{
   const {from,to}=messages[i]
   const span=Math.abs(to-from)*pitch
   row.transform.baseVal[0].matrix.e=70+from*pitch
   row.querySelector('text').setAttribute('x',(to-from)*pitch/2)
   row.querySelector('.wire').setAttribute('d','M0 0H'+(span-12))
   row.querySelector('.wire+path').setAttribute('d','M'+(span-1)+' 0l-13 -6v12Z')
   row.querySelector('.hit').setAttribute('width',span)
   row.transform.baseVal[0].matrix.f=29+31*i
   row.querySelector('text').setAttribute('y',-8)
   row.querySelector('.hit').setAttribute('y',-26)
   row.querySelector('.hit').setAttribute('height',31)
  })
  frame.addEventListener('scroll',()=>strip.scrollLeft=frame.scrollLeft)
  sequence.addEventListener('stepchange',follow)
 }
 const phases=sourceDoc.sequence?.phases
 if(phases){
  const jump=document.createElement('select')
  jump.setAttribute('aria-label','工程から再生')
  jump.append(new Option('工程から再生',''))
  for(const [start,label] of phases)jump.append(new Option(start+'  '+label,start))
  jump.onchange=()=>{
   const index=Number(jump.value)-1
   if(index>=0)sequence.querySelectorAll('.message')[index].dispatchEvent(new MouseEvent('click',{bubbles:true}))
   jump.value=''
  }
  sequence.previousElementSibling.append(jump)
 }
 const graph=viewer.querySelector('.network')
 if(graph){
  const edges=[...graph.querySelectorAll('.flow-edge')]
  const notes=[...viewer.querySelectorAll('.changes li')]
  const nodes=[...graph.querySelectorAll('.flow-node')]
  let pinned=null
  function mark(edge){
   const selected=pinned || edge
   if(selected){
    for(const e of edges){
     e.classList.toggle('linked',e===selected)
     e.classList.toggle('dim',e!==selected)
    }
    for(const n of nodes)n.classList.toggle('dim',![selected.dataset.from,selected.dataset.to].includes(n.dataset.node))
   }
   notes.forEach((note,i)=>{
    note.classList.toggle('linked',edges[i].matches('.linked'))
    note.setAttribute('aria-pressed',String(edges[i]===pinned))
   })
  }
  function clear(){
   pinned=null
   highlightFlow(graph)
   mark()
  }
  notes.forEach((note,i)=>{
   const [a,b,label]=sourceDoc.network.edges[i]
   const title=document.createElement('strong')
   title.textContent=sourceDoc.network.nodes[a]+' → '+sourceDoc.network.nodes[b]
   note.querySelector('span').replaceChildren(title,label)
   note.tabIndex=0
   note.setAttribute('role','button')
   note.onpointerenter=note.onfocus=()=>{
    if(!graph.querySelector('[aria-pressed=true]'))mark(edges[i])
   }
   note.onpointerleave=note.onblur=()=>{if(!pinned){highlightFlow(graph);mark()}}
   note.onclick=()=>{
    selectFlowNode(null)
    pinned=edges[i]
    mark()
   }
   note.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();note.click()}}
  })
  for(const node of nodes){
   for(const event of ['pointerenter','pointerleave','focus','blur'])node.addEventListener(event,()=>mark())
  }
  document.addEventListener('click',e=>{
   if(e.target.closest('.viewer .changes li'))return
   pinned=null
   if(e.target.closest('.flow-node'))mark()
   else clear()
  })
  document.addEventListener('keydown',e=>{if(e.key==='Escape')clear()})
  new MutationObserver(()=>{
   mark()
   const first=notes.find(n=>n.matches('.linked'))
   if(first && !pinned && !first.parentElement.matches(':hover')){
    const list=first.parentElement, a=first.getBoundingClientRect(), b=list.getBoundingClientRect()
    if(a.top<b.top || a.bottom>b.bottom)list.scrollTop+=a.top-b.top
   }
  }).observe(graph,{subtree:true,attributes:true,attributeFilter:['aria-pressed']})
 }
 show(active)
 route()
 addEventListener('resize',()=>{fit();follow()})
 document.fonts.ready.then(()=>{fit();follow()})
})()
