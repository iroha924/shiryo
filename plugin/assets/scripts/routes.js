
;(()=>{
 for(const graph of report.querySelectorAll('.flow.routed')){
  const viewer=graph.closest('.viewer')
  const edges=[...graph.querySelectorAll('.flow-edge')]
  const nodes=[...graph.querySelectorAll('.flow-node')]
  const columns=[...graph.querySelectorAll('.er-column')]
  const notes=[...viewer.querySelectorAll('.changes li')]
  // Keep numbers and counts above the arrows that move along a selected route.
  for(const edge of edges)edge.append(...edge.querySelectorAll(':scope>:is(circle,rect,text)'))
  let pinned=null
  function mark(preview){
   const note=pinned || preview
   if(note){
    const ends=new Set()
    for(const edge of edges){
     const linked=edge.dataset.connection===note.dataset.connection
     edge.classList.toggle('linked',linked)
     edge.classList.toggle('dim',!linked)
     if(linked)ends.add(edge.dataset.from).add(edge.dataset.to)
    }
    for(const node of nodes){
     node.classList.remove('active')
     node.classList.toggle('dim',!ends.has(node.dataset.node))
    }
   }
   const shown=new Set(edges.filter(edge=>edge.matches('.linked')).map(edge=>edge.dataset.connection))
   for(const column of columns)column.classList.toggle('linked',column.dataset.connections.split(' ').some(i=>shown.has(i)))
   for(const item of notes){
    item.classList.toggle('linked',shown.has(item.dataset.connection))
    item.setAttribute('aria-pressed',String(item===pinned))
   }
  }
  function clear(){
   pinned=null
   highlightFlow(graph)
   mark()
  }
  for(const note of notes){
   note.tabIndex=0
   note.setAttribute('role','button')
   note.onpointerenter=note.onfocus=()=>{if(!graph.querySelector('[aria-pressed=true]'))mark(note)}
   note.onpointerleave=note.onblur=()=>{if(!pinned)clear()}
   note.onclick=()=>{
    selectFlowNode(null,graph)
    pinned=note
    mark()
   }
   note.onkeydown=event=>{
    if(event.key==='Enter' || event.key===' '){event.preventDefault();note.click()}
   }
  }
  for(const node of nodes){
   for(const event of ['pointerenter','pointerleave','focus','blur'])node.addEventListener(event,()=>mark())
  }
  viewer.addEventListener('click',event=>{
   if(!event.target.closest('.changes li,.viewer-tools'))clear()
  })
  viewer.addEventListener('keydown',event=>{
   if(event.key==='Escape' || (event.key==='Enter' || event.key===' ') && event.target.closest('.flow-node'))clear()
  })
  new MutationObserver(()=>{
   mark()
   const first=notes.find(note=>note.matches('.linked'))
   if(first && !pinned){
    const list=first.parentElement,a=first.getBoundingClientRect(),b=list.getBoundingClientRect()
    if(a.top<b.top || a.bottom>b.bottom)list.scrollTop+=a.top-b.top
   }
  }).observe(graph,{subtree:true,attributes:true,attributeFilter:['aria-pressed']})
  clear()
 }
})()
