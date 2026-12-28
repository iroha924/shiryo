

;(()=>{
 // Rows cover the whole chart, so a drag that starts on one pans and a click selects.
 for(const graph of report.querySelectorAll('.flow.gantt')){
  const frame=graph.closest('.diagram')
  let start=null,moved=false
  frame.addEventListener('pointerdown',e=>{
   const node=e.target.closest('.flow-node')
   moved=false
   start=e.button || !node?null:{x:e.clientX,y:e.clientY,left:frame.scrollLeft,top:frame.scrollTop,node}
  })
  frame.addEventListener('pointermove',e=>{
   if(!start)return
   // A button released outside the frame is only noticed when the pointer returns.
   if(!(e.buttons&1)){start=null;return}
   if(!moved){
    if(Math.hypot(e.clientX-start.x,e.clientY-start.y)<=4)return
    moved=true
    frame.setPointerCapture(e.pointerId)
    if(start.node.getAttribute('aria-pressed')!=='true')start.node.blur()
   }
   frame.scrollTo(start.left+start.x-e.clientX,start.top+start.y-e.clientY)
  })
  for(const event of ['pointerup','pointercancel','lostpointercapture'])frame.addEventListener(event,()=>start=null)
  frame.addEventListener('click',e=>{
   if(moved)e.stopPropagation()
   moved=false
  },true)
 }
})()
