

;(()=>{
 const GAP=6,SPLIT=12,TRUNK=16
 for(const graph of report.querySelectorAll('.flow.mind')){
  const viewer=graph.closest('.viewer')
  const frame=graph.closest('.diagram')
  const nodes=new Map()
  for(const el of graph.querySelectorAll('.flow-node')){
   const rect=el.querySelector('rect')
   const [x,w,h]=['x','width','height'].map(name=>Number(rect.getAttribute(name)))
   nodes.set(el.dataset.node,{el,rect,text:el.querySelector('text'),x,w,h,parent:nodes.get(el.dataset.parent),children:[],closed:false})
  }
  for(const node of nodes.values())node.parent?.children.push(node)
  for(const el of graph.querySelectorAll('.mind-toggle'))nodes.get(el.dataset.owner).toggle=el
  const edges=[...graph.querySelectorAll('.flow-edge')].map(el=>
   ({el,path:el.querySelector('.route'),from:nodes.get(el.dataset.from),to:nodes.get(el.dataset.to)}))
  const lines=graph.querySelector('.mind-lines')
  const branches=[...nodes.values()].filter(node=>node.toggle)
  const root=nodes.values().next().value
  const visible=node=>!node.parent || !node.parent.closed && visible(node.parent)
  const open=node=>node.closed?[]:node.children

  // The same placement as mindmap.py, limited to the open branches.
  function place(node,top){
   const children=open(node)
   if(!children.length){node.y=top;return top+node.h}
   let bottom=top
   children.forEach((child,i)=>{
    if(i)bottom+=open(children[i-1]).length || open(child).length?SPLIT:GAP
    bottom=place(child,bottom)
   })
   const first=children[0],last=children[children.length-1]
   node.y=(first.y+first.h/2+last.y+last.h/2-node.h)/2
   if(node.y<top){
    const shift=top-node.y,queue=[node]
    while(queue.length){
     const item=queue.pop()
     item.y+=shift
     queue.push(...open(item))
    }
    bottom+=shift
   }
   return Math.max(bottom,node.y+node.h)
  }
  function link(a,b){
   return `M${a.x+a.w} ${a.y+a.h/2}H${b.x-TRUNK}V${b.y+b.h/2}H${b.x}`
  }
  function draw(){
   graph.viewBox.baseVal.height=place(root,1)+1
   for(const node of nodes.values()){
    const shown=visible(node)
    node.el.classList.toggle('folded',!shown)
    if(node.toggle){
     node.toggle.classList.toggle('folded',!shown)
     node.toggle.setAttribute('aria-expanded',String(!node.closed))
     node.toggle.setAttribute('transform',`translate(${node.x+node.w+5} ${node.y+node.h/2})`)
    }
    if(shown){
     node.rect.setAttribute('y',node.y)
     node.text.setAttribute('y',node.y+16)
    }
   }
   for(const edge of edges){
    const shown=visible(edge.to)
    edge.el.classList.toggle('folded',!shown)
    if(shown)edge.path.setAttribute('d',link(edge.from,edge.to))
   }
   expand.disabled=!branches.some(node=>node.closed)
   collapse.disabled=branches.every(node=>node.closed)
  }
  // Follow one topic from the root and through everything below it.
  function mark(){
   const active=nodes.get(graph.querySelector('.flow-node.active')?.dataset.node)
   const near=new Set()
   for(let node=active;node;node=node.parent)near.add(node)
   const queue=active?[active]:[]
   while(queue.length){
    const node=queue.pop()
    near.add(node)
    queue.push(...node.children)
   }
   for(const node of nodes.values()){
    node.el.classList.toggle('dim',Boolean(active) && !near.has(node))
    node.toggle?.classList.toggle('dim',Boolean(active) && !near.has(node))
   }
   for(const {el,from,to} of edges){
    const linked=near.has(from) && near.has(to)
    el.classList.toggle('linked',linked)
    el.classList.toggle('dim',Boolean(active) && !linked)
   }
   // Siblings share the line from their parent, so the selected one has to be drawn last.
   const order=[...edges.filter(edge=>!edge.el.matches('.linked')),...edges.filter(edge=>edge.el.matches('.linked'))]
   if(order.some((edge,i)=>lines.children[i]!==edge.el))lines.append(...order.map(edge=>edge.el))
  }
  let settling=false
  function refit(){
   settling=true
   dispatchEvent(new Event('resize'))
   settling=false
  }
  const center=()=>graph.style.margin=''
  // Keep the control under the pointer while the drawing changes size.
  function hold(anchor,before){
   const now=anchor.getBoundingClientRect(),box=graph.getBoundingClientRect()
   const dx=before.left-now.left,dy=before.top+before.height/2-now.top-now.height/2
   const spare=frame.clientWidth-box.width,below=frame.clientHeight-box.height
   if(spare>0)graph.style.marginLeft=Math.min(spare,Math.max(0,spare/2+dx))+'px'
   else frame.scrollLeft-=dx
   if(viewer.matches('.expanded') && below>0){
    graph.style.marginTop=Math.min(below,Math.max(0,dy))+'px'
    return
   }
   const old=frame.scrollTop
   frame.scrollTop-=dy
   if(!viewer.matches('.expanded'))window.scrollBy({top:old-frame.scrollTop-dy,behavior:'instant'})
  }
  function update(anchor,action){
   const before=anchor?.getBoundingClientRect()
   action()
   const pressed=nodes.get(graph.querySelector('.flow-node[aria-pressed=true]')?.dataset.node)
   let holder=pressed
   while(holder && !visible(holder))holder=holder.parent
   draw()
   if(holder!==pressed)selectFlowNode(holder.el,graph)
   else highlightFlow(graph)
   mark()
   center()
   refit()
   if(anchor && graph.getClientRects().length)hold(anchor,before)
  }
  const actions=document.createElement('div')
  actions.className='mind-actions'
  function button(label,action){
   const el=document.createElement('button')
   el.type='button'
   el.textContent=label
   el.onclick=event=>{
    event.stopPropagation()
    update(null,action)
   }
   actions.append(el)
   return el
  }
  const expand=button('すべて開く',()=>branches.forEach(node=>node.closed=false))
  const collapse=button('最上位だけ表示',()=>branches.forEach(node=>node.closed=true))
  if(branches.length)frame.before(actions)

  function toggle(node,closed=!node.closed){
   if(!node.toggle || node.closed===closed)return
   update(node.toggle,()=>node.closed=closed)
  }
  for(const node of branches){
   node.toggle.addEventListener('click',event=>{
    event.stopPropagation()
    toggle(node)
   })
   node.toggle.addEventListener('keydown',event=>{
    if(event.key==='Enter' || event.key===' '){
     event.preventDefault()
     toggle(node)
    }
   })
  }
  graph.addEventListener('keydown',event=>{
   const el=event.target.closest('.flow-node,.mind-toggle')
   if(!el || !['ArrowLeft','ArrowRight'].includes(event.key))return
   event.preventDefault()
   toggle(nodes.get(el.dataset.node || el.dataset.owner),event.key==='ArrowLeft')
  })
  for(const {el} of nodes.values()){
   for(const event of ['pointerenter','pointerleave','focus','blur'])el.addEventListener(event,mark)
  }
  for(const event of ['click','keydown'])viewer.addEventListener(event,mark)
  new MutationObserver(mark).observe(graph,{subtree:true,attributes:true,attributeFilter:['aria-pressed']})

  graph.addEventListener('shiryo-find',event=>{
   const saved=branches.filter(node=>node.closed)
   let node=nodes.get(event.detail.node)?.parent
   const path=[]
   for(;node;node=node.parent)if(node.closed)path.push(node)
   if(!path.length)return
   update(null,()=>path.forEach(node=>node.closed=false))
   event.detail.undo=()=>update(null,()=>branches.forEach(node=>node.closed=saved.includes(node)))
  })
  let paused=null
  function print(on){
   if(on===Boolean(paused))return
   if(on){
    paused=branches.filter(node=>node.closed)
    branches.forEach(node=>node.closed=false)
   }else{
    branches.forEach(node=>node.closed=paused.includes(node))
    paused=null
   }
   center()
   draw()
   mark()
   if(!on)refit()
  }
  addEventListener('beforeprint',()=>print(true))
  addEventListener('afterprint',()=>print(false))
  matchMedia('print').addEventListener('change',event=>print(event.matches))
  addEventListener('resize',()=>{if(!settling)center()})
  viewer.querySelector('.viewer-tools').addEventListener('click',center)
  draw()
  refit()
 }
})()
