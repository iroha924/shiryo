
// Keep the original coordinates so moving between displays never compounds rounding.
function flowLayout(svg){
 const box=svg.viewBox.baseVal
 const width=box.width,height=box.height
 const tree=svg.hasAttribute('data-tree')
 const lanes=!tree && svg.classList.contains('network')
 const nodes=new Map()
 for(const group of svg.querySelectorAll('.flow-node')){
  const rect=group.querySelector('rect')
  const shape=rect || group.querySelector('path')
  const b=shape.getBBox()
  const original=group.getAttribute('transform') || ''
  const dy=original?group.transform.baseVal[0].matrix.f:0
  nodes.set(group.dataset.node,{group,rect,original,b,x:b.x+b.width/2,y:b.y+dy+b.height/2})
 }
 const edges=[...svg.querySelectorAll('.flow-edge')].map(edge=>{
  const path=edge.querySelector('.route')
  const label=edge.querySelector('text')
  const bounds=path.getBBox()
  return {edge,path,label,d:path.getAttribute('d'),bounds,
   a:path.getPointAtLength(0),b:path.getPointAtLength(path.getTotalLength()),
   from:nodes.get(edge.dataset.from),to:nodes.get(edge.dataset.to),
   labelX:label?.getAttribute('x'),labelY:label?.getAttribute('y')}
 })
 let lastWidth=width,lastHeight=height
 return (w,h)=>{
  if(w===lastWidth && h===lastHeight)return
  lastWidth=box.width=w
  lastHeight=box.height=h
  const reset=w===width && h===height
  const sx=w/width,sy=h/height
  for(const n of nodes.values()){
   const {group,rect,original,b,x,y}=n
   const dx=x*(sx-1),dy=y*(sy-1)
   if(reset && !original)group.removeAttribute('transform')
   else group.setAttribute('transform',reset?original:'translate('+dx+' '+dy+') '+original)
   n.rx=rect?Math.min(sx,1.15):1
   n.ry=rect?Math.min(sy,1.15):1
   if(rect){
    rect.setAttribute('x',b.x+b.width*(1-n.rx)/2)
    rect.setAttribute('y',b.y+b.height*(1-n.ry)/2)
    rect.setAttribute('width',b.width*n.rx)
    rect.setAttribute('height',b.height*n.ry)
   }
  }
  function port(n,p){
   return [n.x*sx+(p.x-n.x)*n.rx,n.y*sy+(p.y-n.y)*n.ry]
  }
  for(const {edge,path,label,d,bounds,a,b,from,to,labelX,labelY} of edges){
   const [x,y]=port(from,a),[z,end]=port(to,b)
   let route='M'+x+' '+y
   let tx=Number(labelX),ty=Number(labelY)
   if(reset)route=d
   else if(lanes){
    const side=Math.sign(a.x-from.x)
    const turn=(side>0?bounds.x+bounds.width:bounds.x)*sx
    const r=7*Math.sign(end-y)
    route+='H'+(turn-7*side)+'Q'+turn+' '+y+' '+turn+' '+(y+r)+'V'+(end-r)
    route+='Q'+turn+' '+end+' '+(turn-7*side)+' '+end+'H'+z
    tx=x+side*22
    ty=y+4
   }else if(Math.abs(z-x)<1){
    route+='L'+z+' '+end
    tx=x+14
    ty=(y+end)/2+4
   }else{
    const mid=tree?(y+end)/2:y
    const r=Math.min(6,Math.abs(z-x)/2)
    const delta=r*Math.sign(z-x)
    if(tree)route+='V'+(mid-r)+'Q'+x+' '+mid+' '+(x+delta)+' '+mid
    route+='H'+(z-delta)+'Q'+z+' '+mid+' '+z+' '+(mid+r)+'V'+end
    tx=tree?(x+z)/2:z+Math.sign(z-x)*36
    ty=tree?mid-7:(mid+end)/2+5
   }
   if(label){
    label.setAttribute('x',tx)
    label.setAttribute('y',ty)
   }
   if(route!==path.getAttribute('d')){
    path.setAttribute('d',route)
    edge.querySelector('.moving-arrow')?.remove()
    addMovingArrow(edge)
   }
  }
 }
}
