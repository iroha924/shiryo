;(()=>{
 const formulas=Array.from(report.querySelectorAll('shiryo-formula:has(math)'))
 function fit(){
  for(const el of formulas){
   const math=el.querySelector('math')
   if(!el.clientWidth || !math.getClientRects().length)continue
   const wide=math.getBoundingClientRect().width>el.clientWidth+1
   el.classList.toggle('wide',wide)
   if(wide)el.tabIndex=0
   else el.removeAttribute('tabindex')
  }
 }
 const observer=new ResizeObserver(fit)
 for(const el of formulas)observer.observe(el)
 addEventListener('beforeprint',fit)
 matchMedia('print').addEventListener('change',fit)
 fit()
})()
