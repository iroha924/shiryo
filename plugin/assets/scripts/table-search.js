  // Reveal a single source cell without resetting the table's sort or selection.
  root.addEventListener('shiryo-find',event=>{
   const request=event.detail
   const {row,col}=request
   const savedPage=page, left=viewport.scrollLeft, top=viewport.scrollTop
   const values=[search,...filters].map(f=>f.value)
   const concealed=hidden.has(col), collapsed=tools.hidden
   const previous=scope.value
   const changed=concealed || (row!==null && !matches.includes(row))
   const hint=help.textContent
   if(changed){
    help.textContent='検索結果を一時表示中です。Esc で元の条件に戻るとコピーと CSV 出力が使えます。'
    for(const control of [scope,copy,download])control.inert=true
   }
   if(concealed){
    filters[col].value=''
    hidden.delete(col)
    choices[col].checked=true
   }
   if(row!==null && !matches.includes(row)){
    const [q,...termsByColumn]=terms()
    if(!visible().some(i=>rows[row][i].toLowerCase().includes(q)))search.value=''
    for(const i of visible()){
     if(!rows[row][i].toLowerCase().includes(termsByColumn[i]))filters[i].value=''
    }
   }
   refresh()
   page=row===null?savedPage:Math.floor(matches.indexOf(row)/limit)
   draw()
   const n=visible().indexOf(col)
   const target=row===null?table.querySelectorAll('.st-sort span')[n]:
      body.querySelector('tr[data-row="'+row+'"]').cells[n+1].querySelector('.st-value span')
   request.target=target
   request.undo=()=>{
    if(changed){
     help.textContent=hint
     for(const control of [scope,copy,download])control.inert=false
    }
    if(concealed){
     hidden.add(col)
     choices[col].checked=false
    }
    ;[search,...filters].forEach((input,i)=>input.value=values[i])
    refresh()
    page=Math.min(savedPage,Math.max(0,Math.ceil(matches.length/limit)-1))
    draw()
    if(previous==='matched'||selected.size){scope.value=previous;update()}
    setTools(!collapsed)
    viewport.scrollTo(left,top)
   }
  })
