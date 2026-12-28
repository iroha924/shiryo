    const formula=el.closest('shiryo-formula')
    if(formula){
     if(!processed.has(formula)){
      processed.add(formula)
      const text=formula.querySelector('.formula-source span').textContent
      yield {chapter,node:formula,text,formula:true,context:'数式'}
     }
     continue
    }
