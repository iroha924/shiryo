

;(()=>{
 const GAP=6,SPLIT=12,RADIUS=14
 for(const graph of report.querySelectorAll('.flow.mind')){
  const viewer=graph.closest('.viewer')
  const frame=graph.closest('.diagram')
  const nodes=new Map()
  for(const el of graph.querySelectorAll('.flow-node')){
   const rect=el.querySelector('rect')
   const [x,w,h]=['x','width','height'].map(name=>Number(rect.getAttribute(name)))
   nodes.set(el.dataset.node,{el,rect,shape:el.querySelector('.mind-shape'),text:el.querySelector('.mind-label'),count:el.querySelector('.mind-count'),x,w,h,parent:nodes.get(el.dataset.parent),children:[],closed:false})
  }
  for(const node of nodes.values())node.parent?.children.push(node)
  const edges=[...graph.querySelectorAll('.flow-edge')].map(el=>
   ({el,path:el.querySelector('.route'),from:nodes.get(el.dataset.from),to:nodes.get(el.dataset.to)}))
  const lines=graph.querySelector('.mind-lines')
  const branches=[...nodes.values()].filter(node=>node.count)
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
   const x=a.x+a.w,y=a.y+a.h/2,z=b.x,w=b.y+b.h/2,middle=(x+z)/2
   return `M${x} ${y}C${middle} ${y} ${middle} ${w} ${z} ${w}`
  }
  // A closed branch grows to the right to hold the number of hidden topics.
  function outline(node){
   const w=node.w+(node.closed?3+7*node.count.textContent.length:0),h=node.h
   const r=Math.min(RADIUS,h/2),turn=`A${r} ${r} 0 0 1 `
   node.rect.setAttribute('width',w)
   node.shape.setAttribute('d',`M${r} 0H${w-r}${turn}${w} ${r}V${h}H${r}${turn}0 ${h-r}V${r}${turn}${r} 0Z`)
  }
  function draw(){
   graph.viewBox.baseVal.height=place(root,1)+1
   for(const node of nodes.values()){
    const shown=visible(node)
    node.el.classList.toggle('folded',!shown)
    if(node.count){
     node.el.setAttribute('aria-expanded',String(!node.closed))
     outline(node)
    }
    if(shown){
     node.rect.setAttribute('y',node.y)
     node.shape.setAttribute('transform',`translate(${node.x} ${node.y})`)
     node.text.setAttribute('y',node.y+17)
     node.count?.setAttribute('y',node.y+node.h/2+4)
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
   }
   for(const {el,from,to} of edges){
    const linked=near.has(from) && near.has(to)
    el.classList.toggle('linked',linked)
    el.classList.toggle('dim',Boolean(active) && !linked)
   }
   // Siblings share the line from their parent, so the highlighted one has to be drawn last.
   const order=[...edges.filter(edge=>!edge.el.matches('.linked')),...edges.filter(edge=>edge.el.matches('.linked'))]
   if(order.some((edge,i)=>lines.children[i]!==edge.el))lines.append(...order.map(edge=>edge.el))
  }
  // Highlight what the pointer is on, or what the keyboard has reached, whichever was used last.
  let hovered=null,keyed=false,point=[]
  function sync(){
   if(hovered && !visible(hovered))hovered=null
   const focused=nodes.get(graph.querySelector('.flow-node:not(.folded):focus-visible')?.dataset.node)
   highlightFlow(graph,(keyed?focused || hovered:hovered || focused)?.el)
   mark()
  }
  // A redraw also reports pointer events, so only a real movement counts.
  function moved(event){
   if(event.clientX===point[0] && event.clientY===point[1])return
   point=[event.clientX,event.clientY]
   if(!keyed)return
   keyed=false
   sync()
  }
  const refit=()=>viewer.dispatchEvent(new Event('shiryo-fit'))
  const center=()=>graph.style.margin=''
  // Keep the branch under the pointer while the drawing changes size.
  function hold(anchor,before,pointer){
   const now=anchor.getBoundingClientRect(),box=graph.getBoundingClientRect()
   let dx=before.left-now.left,dy=before.top+before.height/2-now.top-now.height/2
   if(pointer){
    // A branch that became smaller still has to reach the pointer.
    const inside=(at,start,size)=>Math.max(0,at-start-size+Math.min(3,size/4))-Math.max(0,start+Math.min(3,size/4)-at)
    dx+=inside(pointer[0],now.left+dx,now.width)
    dy+=inside(pointer[1],now.top+dy,now.height)
   }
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
  function update(anchor,action,pointer){
   const before=anchor?.getBoundingClientRect()
   action()
   draw()
   sync()
   center()
   refit()
   if(anchor && graph.getClientRects().length)hold(anchor,before,pointer)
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

  function toggle(node,closed,pointer){
   if(node.count && node.closed!==closed)update(node.el,()=>node.closed=closed,pointer)
  }
  // Pressing opens or closes a branch. Unlike other diagrams, it never pins the highlight.
  graph.addEventListener('click',event=>{
   const node=nodes.get(event.target.closest('.flow-node')?.dataset.node)
   if(node)toggle(node,!node.closed,event.detail?[event.clientX,event.clientY]:null)
  })
  graph.addEventListener('keydown',event=>{
   const node=nodes.get(event.target.closest('.flow-node')?.dataset.node)
   if(!node)return
   const press=event.key==='Enter' || event.key===' '
   // The shared handler would select the topic.
   if(press)event.stopPropagation()
   if(event.altKey || event.ctrlKey || event.metaKey || event.shiftKey)return
   if(!press && !['ArrowLeft','ArrowRight'].includes(event.key))return
   keyed=true
   if(!node.count)return
   // Arrows on a branch never scroll, whatever its state, so holding one has a single meaning.
   event.preventDefault()
   if(!press || !event.repeat)toggle(node,press?!node.closed:event.key==='ArrowLeft')
  },true)
  addEventListener('pointermove',moved,true)
  for(const node of nodes.values()){
   node.el.addEventListener('pointerenter',event=>{
    moved(event)
    // A touch leaves no pointer behind to end the highlight.
    hovered=event.pointerType==='touch'?null:node
    sync()
   })
   node.el.addEventListener('pointerleave',()=>{
    if(hovered===node)hovered=null
    sync()
   })
   node.el.addEventListener('focus',()=>{
    keyed=node.el.matches(':focus-visible')
    sync()
   })
   node.el.addEventListener('blur',sync)
  }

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
  addEventListener('resize',center)
  viewer.querySelector('.viewer-tools').addEventListener('click',center)
  draw()
  refit()
 }
})()
