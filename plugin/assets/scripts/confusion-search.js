if(el.closest('.cm-print'))continue
    const cell=el.closest('.confusion td:not(.cm-total)')
    if(cell){
     if(!processed.has(cell)){
      processed.add(cell)
      for(const part of cell.children){
       const context=part.matches('.cm-rate')?'割合':'件数'
       yield {chapter,node:part,text:part.textContent,context}
      }
     }
     continue
    }
