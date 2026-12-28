
function arrowTip(tip,back){
 const angle=Math.atan2(tip.y-back.y,tip.x-back.x)
 const dx=Math.cos(angle),dy=Math.sin(angle)
 const x=tip.x-8*dx,y=tip.y-8*dy
 return `M${tip.x} ${tip.y}L${x-4*dy} ${y+4*dx}L${x+4*dy} ${y-4*dx}Z`
}

;(()=>{
 const bar=document.getElementById('tabs')
 const mode=document.getElementById('mode')
 const home=mode.nextSibling
 const diagrams=new Map()
 for(const page of Object.values(sourceDoc.pages || {})){
  for(const {diagram} of page.blocks)if(diagram)diagrams.set(diagram.id,diagram)
 }
 function setupViewer(viewer){
  const id=viewer.dataset.diagram
  const data=id?diagrams.get(id):sourceDoc
  const note=viewer.nextElementSibling
  if(!id && note?.matches('.note')){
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
  const scales=new Map()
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
   // Releasing a drag also fires a click; keep the selection while panning.
   let press
   frame.addEventListener('pointerdown',e=>{press=e.target.closest('[role=button]')?null:[e.clientX,e.clientY]})
   frame.addEventListener('click',e=>{
    if(press && Math.hypot(e.clientX-press[0],e.clientY-press[1])>4)e.stopPropagation()
    press=null
   },true)
   return button
  })
  function show(figure){
   scales.set(active,zoom)
   active=figure
   updateLink()
   figures.forEach((f,i)=>{
    f.hidden=f!==active
    choices[i].setAttribute('aria-pressed',String(!f.hidden))
   })
   zoom=scales.get(active) || 1
   pauseHidden()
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
  function updateLink(){
   const kind=active.querySelector('[data-messages]')?'sequence':'flow'
   expand.href='#diagrams/'+(id?'item/'+id:kind)+'/'+document.documentElement.dataset.mode
  }
  new MutationObserver(updateLink).observe(document.documentElement,{attributes:true,attributeFilter:['data-mode']})
  function resize(delta){
   zoom+=delta
   fit()
   follow()
  }
  let layoutFlow,baseFlow
  function fit(){
   if(!viewer.offsetWidth || matchMedia('print').matches)return
   const available=id?Math.min(innerHeight-bar.offsetHeight-40,760):innerHeight-viewer.getBoundingClientRect().top-10
   viewer.style.setProperty('--space',Math.floor(available)+'px')
   const frame=active.querySelector('.diagram')
   const box=frame.querySelector('svg').viewBox.baseVal
   const seq=active.querySelector('.actor-strip')
   const body=active.querySelector('.network-wrap,[data-messages]') || frame
   const outside=active.offsetHeight-body.offsetHeight
   const controls=active.querySelector('.player')
   const player=controls?controls.offsetHeight+parseFloat(getComputedStyle(controls).marginTop):0
   const style=getComputedStyle(viewer)
   const maxHeight=viewer.clientHeight-parseFloat(style.paddingTop)-parseFloat(style.paddingBottom)
     -toolbar.offsetHeight-parseFloat(style.gap)-outside-player
   const full=viewer.classList.contains('expanded')
   const fontScale=full?Math.min(18/14,Math.max(1,Math.min(innerWidth/1440,innerHeight/900))):1
   const roomWidth=frame.offsetWidth-4,roomHeight=maxHeight-5
   if(seq)spaceRows(maxHeight,full,fontScale,roomWidth)
   else{
    if(!layoutFlow){
     baseFlow={width:box.width,height:box.height}
     layoutFlow=flowLayout(frame.querySelector('svg'))
    }
    const {width,height}=baseFlow
    const factor=Math.min(fontScale,roomWidth/width,roomHeight/height)
    if(full && factor>0){
     const chain=frame.querySelector('.network:not([data-tree])') || width<=250
     layoutFlow(Math.max(width,Math.min(roomWidth/factor,chain?width*2.4:frame.querySelector('.network')?Infinity:width*1.7)),
                Math.max(height,roomHeight/factor))
    }else layoutFlow(width,height)
   }
   const natural=box.height+(seq?38:0)
   const items=active.querySelector('.changes')?.children
   const last=items?.[items.length-1]
   const listed=last?last.offsetTop+last.offsetHeight-items[0].offsetTop:0
   const cap=seq?natural:Math.max(natural,listed)
   const extent=Math.ceil(outside+player+cap+5)
   active.style.setProperty('--extent',extent+'px')
   if(id && !full)viewer.style.setProperty('--space',Math.min(available,extent+toolbar.offsetHeight+parseFloat(style.gap))+'px')
   const height=body.clientHeight-player
   const ratio=Math.min((frame.offsetWidth-3)/box.width,(height-4)/natural,fontScale)
   const width=Math.floor(box.width*Math.max(.01,ratio)*zoom)
   active.style.setProperty('--drawing',width+'px')
   scale.textContent=Math.round(zoom*100)+'%'
   minus.disabled=zoom<=.5
   plus.disabled=zoom>=5
  }
  let spaceRows
  const sequence=viewer.querySelector('[data-messages]')
  function follow(){
   if(!sequence?.offsetWidth)return
   const frame=sequence.querySelector('.diagram')
   const row=sequence.querySelector('.message.current')
   if(!row){frame.scrollTop=0;return}
   const r=row.querySelector('.hit').getBoundingClientRect(), f=frame.getBoundingClientRect()
   if(r.top<f.top || r.bottom>f.top+frame.clientHeight)frame.scrollTop+=r.top-f.top-frame.clientHeight/3
   if(r.left<f.left || r.right>f.left+frame.clientWidth)frame.scrollLeft+=(r.left+r.right)/2-f.left-frame.clientWidth/2
  }
  if(sequence){
   const frame=sequence.querySelector('.diagram')
   const svg=frame.querySelector('svg')
   const strip=document.createElement('div')
   strip.className='actor-strip'
   const count=sequence.querySelectorAll('.actor').length
   const basePitch=count===2?410:count===3?300:count===4?225:170
   const messages=JSON.parse(sequence.dataset.messages)
   const lanes=[]
   const head=svg.cloneNode(false)
   head.setAttribute('viewBox','0 0 '+svg.viewBox.baseVal.width+' 38')
   strip.append(head)
   frame.before(strip)
   const rows=svg.querySelectorAll('.message')
   for(const [i,actor] of [...svg.querySelectorAll('.actor')].entries()){
    const line=actor.querySelector('line')
    lanes.push({actor,line})
    line.setAttribute('y1',0)
    line.setAttribute('y2','100%')
    const lane=document.createElementNS(svg.namespaceURI,'g')
    lane.setAttribute('class','lifeline')
    lane.append(line)
    svg.prepend(lane)
    actor.transform.baseVal[0].matrix.f=2
    actor.querySelector('rect').setAttribute('height',34)
    actor.querySelector('rect').setAttribute('rx',6)
    actor.querySelector('text').setAttribute('y',22)
    head.append(actor)
   }
   rows.forEach((row,i)=>{
    const band=document.createElementNS(svg.namespaceURI,'rect')
    band.setAttribute('class','row-bg')
    band.setAttribute('rx',5)
    const index=document.createElementNS(svg.namespaceURI,'text')
    index.setAttribute('class','step-index')
    index.setAttribute('aria-hidden','true')
    index.setAttribute('y',-4)
    index.textContent=String(i+1).padStart(2,'0')
    row.prepend(band)
    row.append(index)
    if(i && data.sequence.phases?.some(([start])=>start===i+1)){
     const rule=document.createElementNS(svg.namespaceURI,'path')
     rule.setAttribute('class','phase-rule')
     row.prepend(rule)
    }
    row.querySelector('text').setAttribute('y',-8)
    row.querySelector('.packet').setAttribute('d','M0 0L-9 -4.5V-1H-26V1H-9V4.5Z')
   })
   spaceRows=(available,full=false,fontScale=1,room=0)=>{
    const minWidth=200+basePitch*(count-1)
    const factor=Math.min(fontScale,room/minWidth,(available-50)/(rows.length*31))
    const expanded=full && factor>0
    const width=expanded?Math.max(minWidth,room/factor):minWidth
    const pitch=(width-200)/(count-1)
    const step=expanded?Math.max(31,((available-5)/factor-46)/rows.length)
                       :Math.min(45,Math.max(31,Math.floor((available-50)/rows.length)))
    head.viewBox.baseVal.width=svg.viewBox.baseVal.width=width
    svg.viewBox.baseVal.height=rows.length*step+8
    lanes.forEach(({actor,line},i)=>{
     const x=120+i*pitch
     actor.transform.baseVal[0].matrix.e=x
     line.setAttribute('x1',x)
     line.setAttribute('x2',x)
    })
    rows.forEach((row,i)=>{
     const {from,to}=messages[i]
     const span=Math.abs(to-from)*pitch
     row.transform.baseVal[0].matrix.e=120+from*pitch
     row.querySelector('text').setAttribute('x',(to-from)*pitch/2)
     row.style.setProperty('--span',(span-1)+'px')
     row.querySelector('.wire').setAttribute('d','M0 0H'+(span-8))
     row.querySelector('.wire+path').setAttribute('d','M'+(span-1)+' 0l-8 -4v8Z')
     row.querySelector('.hit').setAttribute('width',span)
     const x=120+from*pitch
     row.querySelector('.step-index').setAttribute('x',22-x)
     row.querySelector('.phase-rule')?.setAttribute('d','M'+(4-x)+' 0h'+(width-8))
     const offset=Math.floor((step+18)/2)
     row.transform.baseVal[0].matrix.f=4+offset+step*i
     const band=row.querySelector('.row-bg')
     band.setAttribute('x',4-x)
     band.setAttribute('width',width-8)
     band.setAttribute('y',1-offset)
     band.setAttribute('height',step-2)
     row.querySelector('.phase-rule')?.setAttribute('transform','translate(0 '+(-offset)+')')
     const hit=row.querySelector('.hit')
     hit.setAttribute('y',-offset)
     hit.setAttribute('height',step)
    })
   }
   spaceRows(0)
   frame.addEventListener('scroll',()=>strip.scrollLeft=frame.scrollLeft)
   sequence.addEventListener('stepchange',follow)
  }
  const phases=data.sequence?.phases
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
  const flow=viewer.querySelector('.flow')
  if(flow){
   const marker=flow.querySelector('marker')
   marker.setAttribute('markerUnits','userSpaceOnUse')
   marker.setAttribute('markerWidth',9)
   marker.setAttribute('markerHeight',9)
   marker.setAttribute('refX',10)
   for(const node of flow.querySelectorAll('.flow-node')){
    const exits=[...flow.querySelectorAll('.flow-edge')].filter(edge=>edge.dataset.from===node.dataset.node)
    node.classList.toggle('branch',exits.length>1)
    node.classList.toggle('terminal',exits.length===0)
    node.querySelector('rect')?.setAttribute('rx',6)
   }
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
    const [a,b,label]=data.network.edges[i]
    const title=document.createElement('strong')
    title.textContent=data.network.nodes[a]+' → '+data.network.nodes[b]
    note.querySelector('span').replaceChildren(title,label)
    note.tabIndex=0
    note.setAttribute('role','button')
    note.onpointerenter=note.onfocus=()=>{
     if(!graph.querySelector('[aria-pressed=true]'))mark(edges[i])
    }
    note.onpointerleave=note.onblur=()=>{if(!pinned){highlightFlow(graph);mark()}}
    note.onclick=()=>{
     selectFlowNode(null,graph)
     pinned=edges[i]
     mark()
    }
    note.onkeydown=e=>{if(e.key==='Enter'||e.key===' '){e.preventDefault();note.click()}}
   })
   for(const node of nodes){
    for(const event of ['pointerenter','pointerleave','focus','blur'])node.addEventListener(event,()=>mark())
   }
   viewer.addEventListener('click',e=>{
    if(e.target.closest('.changes li,.viewer-tools'))return
    clear()
   })
   viewer.addEventListener('keydown',e=>{
    if(e.key==='Escape' || (e.key==='Enter' || e.key===' ') && e.target.closest('.flow-node'))clear()
   })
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
  return {viewer,id,figures,tools,show,fit,follow}
 }
 const views=[...report.querySelectorAll('.viewer')].map(setupViewer)
 function layout(){
  for(const view of views)if(view.viewer.offsetWidth){view.fit();view.follow()}
 }
 function chapter(){
  const tab=bar.querySelector('[aria-selected=true]')
  const reading=tab.dataset.section==='diagrams'
  report.classList.toggle('reading',reading)
  const bounds=tab.getBoundingClientRect(), rail=bar.getBoundingClientRect()
  bar.scrollLeft+=Math.min(0,bounds.left-rail.left)+Math.max(0,bounds.right-rail.right)
  document.documentElement.style.scrollPaddingTop=(bar.offsetHeight+10)+'px'
  if(reading || scrollY>0)window.scrollTo(0,0)
  layout()
 }
 const notice=document.createElement('p')
 notice.setAttribute('role','status')
 notice.hidden=true
 notice.textContent='指定した図が見つからないため、要約を表示しています。'
 bar.after(notice)
 report.addEventListener('chapter',()=>{notice.hidden=true;chapter()})
 function route(){
  const item=location.hash.match(/^#diagrams\/item\/([a-z][a-z0-9_-]{0,63})(?:\/(dark|light))?$/)
  const old=location.hash.match(/^#diagrams\/(flow|sequence)(?:\/(dark|light))?$/)
  const view=views.find(v=>item?v.id===item[1]:old && !v.id)
  const target=item?view?.figures[0]:view?.figures.find(f=>f.querySelector(old[1]==='sequence'?'[data-messages]':'.flow'))
  for(const v of views)v.viewer.classList.toggle('expanded',!!target && v===view)
  if(target){
   const panel=view.viewer.closest('[role=tabpanel]')
   selectTab(Number(panel.id.slice(4)),false)
   view.tools.append(mode)
   const color=(item || old)[2]
   if(color && color!==document.documentElement.dataset.mode)mode.click()
   view.show(target)
   document.title=target.querySelector('h2').textContent.trim()+' | '+sourceDoc.title
  }else{
   if(mode.parentElement!==report)report.insertBefore(mode,home)
   document.title=sourceDoc.title
   if(location.hash.startsWith('#diagrams/item/')){
    selectTab(sections.indexOf('summary'),false)
    notice.hidden=false
   }
  }
  chapter()
  pauseHidden()
 }
 addEventListener('hashchange',route)
 route()
 addEventListener('resize',layout)
 matchMedia('print').addEventListener('change',layout)
 document.fonts.ready.then(layout)
})()
