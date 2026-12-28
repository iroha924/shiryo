;(() => {
 const paths = {
  search:'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0M15 15l6 6',
  filter:'M3 5h18l-7 8v5l-4 2v-7Z', columns:'M3 4h18v16H3zM10 4v16M16 4v16',
  density:'M3 5h18M3 12h18M3 19h18', reset:'M4 11a8 8 0 1 1 2 7M4 4v7h7',
  expand:'M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6',
  close:'M5 5l14 14M5 19L19 5', copy:'M9 9h12v12H9zM15 6V3H3v12h3',
  download:'M12 3v12m-5-5 5 5 5-5M4 15v6h16v-6',
  next:'M9 5l7 7-7 7', prev:'M15 5l-7 7 7 7', down:'M5 9l7 7 7-7',
  sort:'M8 9l4-5 4 5M8 15l4 5 4-5', up:'M5 15l7-7 7 7',
  options:'M4 7h5m4 0h7M4 17h9m4 0h3M9 4v6M17 14v6'
 }
 function el(tag,cls='',text=''){
  const node=document.createElement(tag)
  if(cls) node.className=cls
  if(text) node.textContent=text
  return node
 }
 function icon(key){
  const svg=document.createElementNS('http://www.w3.org/2000/svg','svg')
  const path=document.createElementNS(svg.namespaceURI,'path')
  svg.setAttribute('viewBox','0 0 24 24')
  svg.setAttribute('aria-hidden','true')
  path.setAttribute('d',paths[key])
  svg.append(path)
  return svg
 }
 function button(key,label,action,show=false){
  const b=el('button','st-'+key)
  b.type='button'
  b.title=label
  b.setAttribute('aria-label',label)
  b.append(icon(key))
  if(show)b.append(label)
  b.onclick=action
  return b
 }
 function field(type,label){
  const input=el('input')
  input.type=type
  input.setAttribute('aria-label',label)
  if(type==='search')input.placeholder=label
  return input
 }
 const collator=new Intl.Collator('ja')
 const blank=v=>!v.trim()
 const safeNumber=/^[+-]?(?:0|[1-9][0-9]*)(?:\.[0-9]+)?$/
 function protect(value,csv){
  if(!csv)value=value.replace(/[\r\n\t]/g,' ')
  const start=value.normalize('NFKC').replace(/^[\s\p{Cc}\p{Cf}]+/u,'')
  if(!safeNumber.test(value) && (/^[=+@-]/.test(start)||/^[\t\r\n]/.test(value))){
   value=(csv?'\t':"'")+value
  }
  return csv?'"'+value.replaceAll('"','""')+'"':value
 }
 function mount(root,data){
  const {columns,rows,rules=[]}=data
  const types=root.dataset.types.split(' ')
  const ids=rows.map((_,i)=>i), cols=columns.map((_,i)=>i)
  const label=i=>columns[i].trim()||'列 '+(i+1)
  const small=rows.length<=10
  const selected=new Set(), opened=new Set(), hidden=new Set()
  const widths=[], filters=[], choices=[]
  let sort=-1, direction=0, page=0, limit=25, matches=ids, dense=false, timer
  const shell=el('div','st-shell'), title=el('div','st-title'), tools=el('div','st-tools')
  const status=el('span','st-count'), notice=el('span','st-notice')
  status.setAttribute('role','status')
  notice.setAttribute('role','status')
  const viewport=el('div','st-viewport'), table=el('table'), body=el('tbody')
  viewport.tabIndex=0
  table.setAttribute('aria-label',data.title)
  viewport.append(table)
  const footer=el('div','st-footer'), options=el('div','st-options')
  const modal=el('dialog','st-modal')
  modal.setAttribute('aria-label',data.title)
  const full=button('expand','全画面表示',()=>{
   if(modal.open){modal.close();return}
   modal.append(shell)
   modal.showModal()
   full.replaceChildren(icon('close'))
   full.title='全画面を閉じる'
   full.setAttribute('aria-label',full.title)
   full.focus()
  })
  modal.onclose=()=>{
   root.prepend(shell)
   full.replaceChildren(icon('expand'))
   full.title='全画面表示'
   full.setAttribute('aria-label',full.title)
   full.focus({preventScroll:true})
  }
  const search=field('search','表内を検索'), finder=el('label','st-search')
  finder.append(icon('search'),search)
  const removeFilters=button('reset','検索・絞り込みを解除',()=>{
   search.value=''
   filters.forEach(f=>f.value='')
   refresh()
   search.focus()
  },true)
  removeFilters.className='st-remove'
  const menu=button('options','表の操作',()=>setTools(tools.hidden))
  const help=el('div','st-help','コピー・CSVは表示列のみ。印刷は絞り込み後の全件・全列が対象です。')
  function setTools(show){
   help.hidden=!show
   tools.hidden=!show
   menu.setAttribute('aria-expanded',String(show))
   if(!show)setPanel(null)
  }
  const filterPanel=el('div','st-fields'), colPanel=el('div','st-fields')
  const filterBtn=button('filter','絞り込み',()=>toggle(filterPanel),true)
  const colBtn=button('columns','表示列',()=>toggle(colPanel),true)
  const pin=field('checkbox','先頭の表示列を固定')
  pin.checked=true
  pin.onchange=()=>shell.classList.toggle('st-free',!pin.checked)
  const pinLabel=el('label')
  pinLabel.append(pin,'先頭の表示列を固定')
  colPanel.append(pinLabel)
  function setPanel(active){
   options.hidden=!active
   filterPanel.hidden=active!==filterPanel
   colPanel.hidden=active!==colPanel
   filterBtn.setAttribute('aria-expanded',String(!filterPanel.hidden))
   colBtn.setAttribute('aria-expanded',String(!colPanel.hidden))
  }
  function toggle(panel){setPanel(panel.hidden?panel:null)}
  for(const i of cols){
   const input=field('search',label(i)+' で絞り込み')
   const box=field('checkbox',label(i)+' を表示')
   const f=el('label','',label(i)), c=el('label')
   f.append(input)
   c.append(box,label(i))
   filterPanel.append(f)
   colPanel.append(c)
   filters.push(input)
   choices.push(box)
   box.checked=true
   box.onchange=()=>{
    if(box.checked)hidden.delete(i)
    else hidden.add(i)
    if(hidden.has(i) && sort===i){sort=-1;direction=0}
    if(hidden.has(i))input.value=''
    refresh()
   }
   input.oninput=()=>refresh()
  }
  const density=button('density','コンパクト表示',()=>{
   dense=!dense
   shell.classList.toggle('st-dense',dense)
   density.setAttribute('aria-pressed',String(dense))
  })
  density.setAttribute('aria-pressed','false')
  const reset=button('reset','リセット',()=>{
   search.value=''
   filters.forEach(f=>f.value='')
   choices.forEach(c=>c.checked=true)
   hidden.clear(); selected.clear(); opened.clear()
   widths.length=0;manual.clear()
   sort=-1; direction=0; limit=25
   if(dense)density.click()
   pin.checked=true;pin.onchange()
   viewport.scrollLeft=0
   notice.textContent=''
   setPanel(null)
   setTools(!small)
   refresh()
   if(small)menu.focus()
  })
  const scope=el('select')
  scope.setAttribute('aria-label','出力範囲')
  const copy=button('copy','表示列をコピー',()=>output(false))
  const download=button('download','CSV',()=>output(true),true)
  const gap=el('span','st-gap')
  tools.append(finder,filterBtn,colBtn,density,reset,gap,scope,copy,download)
  const clear=button('close','選択を解除',()=>{selected.clear();drawRows();update();all.focus()})
  title.append(el('strong','',data.title),status,clear,notice)
  if(small)title.append(menu)
  title.append(removeFilters,full)
  options.append(filterPanel,colPanel)
  shell.append(title,tools,options,help,viewport,footer)
  root.replaceChildren(shell,modal)
  setPanel(null)
  setTools(!small)
  search.oninput=()=>refresh()
  function info(message){
   clearTimeout(timer)
   notice.textContent=message
   timer=setTimeout(()=>notice.textContent='',4500)
  }
  const visible=()=>cols.filter(i=>!hidden.has(i))
  async function write(text){
   try{await navigator.clipboard.writeText(text);info('コピーしました')}
   catch{info('ブラウザがコピーを許可していません')}
  }
  function line(values,csv){
   return visible().map(i=>protect(values[i],csv)).join(csv?',':'\t')
  }
  function output(csv){
   const chosen=scope.value==='selected'?matches.filter(id=>selected.has(id)):matches
   if(!chosen.length)return
   const text=[columns,...chosen.map(id=>rows[id])].map(row=>line(row,csv)).join('\r\n')
   if(!csv)return write(text)
   const link=el('a')
   link.href=URL.createObjectURL(new Blob(['\uFEFF',text,'\r\n'],{type:'text/csv;charset=utf-8'}))
   link.download='shiryo-'+scope.value+'.csv'
   link.click()
   setTimeout(()=>URL.revokeObjectURL(link.href),30000)
   info(chosen.length+'件を出力しました')
  }
  function cmp(a,b,type){
   if(type==='number')return Number(a)-Number(b)
   if(type==='date')return a<b?-1:a>b?1:0
   return collator.compare(a,b)
  }
  const terms=()=>[search,...filters].map(f=>f.value.trim().toLowerCase())
  function refresh(){
   const [q,...needles]=terms(), shown=visible()
   const active=shown.filter(i=>needles[i])
   filters.forEach((f,i)=>f.parentNode.hidden=hidden.has(i))
   choices.forEach(c=>c.disabled=c.checked&&shown.length===1)
   filterBtn.classList.toggle('st-applied',!!active.length)
   matches=ids.filter(id=>{
    const row=rows[id]
    return (!q||shown.some(i=>row[i].toLowerCase().includes(q))) &&
           active.every(i=>row[i].toLowerCase().includes(needles[i]))
   })
   removeFilters.hidden=!q&&!active.length
   if(direction)matches.sort((a,b)=>{
    const x=rows[a][sort],y=rows[b][sort]
    if(blank(x)||blank(y))return Number(blank(x))-Number(blank(y))
    return direction*cmp(x,y,types[sort])
   })
   page=0
   draw()
  }
  function decorate(cell,i,value){
   if(types[i]==='number')cell.classList.add('st-num')
   if(blank(value))return
   for(const rule of rules){
    if(rule.column!==i)continue
    const n=cmp(value,rule.value,types[i])
    if({eq:value===rule.value||types[i]==='number'&&n===0,lt:n<0,lte:n<=0,gt:n>0,gte:n>=0}[rule.op]){
     cell.classList.add('st-'+rule.tone)
     break
    }
   }
  }
  function highlight(node,value,i){
   const words=[search,filters[i]].map(f=>f.value.trim()).filter(Boolean)
   if(!words.length){node.textContent=value;return}
   const low=value.toLowerCase()
   if(low.length!==value.length){node.textContent=value;return}
   let offset=0
   while(offset<value.length){
    let start=-1,length=0
    for(const word of words){
     const pos=low.indexOf(word.toLowerCase(),offset)
     if(pos!==-1&&(start===-1||pos<start)){start=pos;length=word.length}
    }
    if(start<0)break
    node.append(value.slice(offset,start),el('mark','',value.slice(start,start+length)))
    offset=start+length
   }
   node.append(value.slice(offset))
  }
  const all=field('checkbox','このページを全選択')
  const slice=()=>matches.slice(page*limit,(page+1)*limit)
  all.onchange=()=>{
   for(const id of slice())all.checked?selected.add(id):selected.delete(id)
   drawRows()
   update(true)
  }
  function update(preferSelection=false){
   const count=slice().filter(id=>selected.has(id)).length
   all.checked=count>0&&count===slice().length
   all.indeterminate=count>0&&!all.checked
   all.disabled=!matches.length
   const n=selected.size, included=matches.filter(id=>selected.has(id)).length
   clear.hidden=!n
   status.textContent=(matches.length===rows.length?'':matches.length+' / ')+rows.length+'件'+(n?'　選択 '+n+'件':'')
   const last=scope.value
   scope.replaceChildren(new Option('該当 '+matches.length+'件','matched'))
   if(n)scope.add(new Option('選択 '+included+'件','selected'))
   if(n&&(preferSelection||last==='selected'))scope.value='selected'
   scope.disabled=!matches.length
   download.disabled=copy.disabled=!(scope.value==='selected'?included:matches.length)
   if(n>included)status.textContent+='（該当 '+included+'件）'
   const note='表示中の'+visible().length+'列と見出しを出力'
   scope.title=note
   for(const b of [copy,download]){
    b.title=(b===copy?'コピー':'CSV')+' / '+scope.selectedOptions[0].text+' / '+note
    b.setAttribute('aria-label',b.title)
   }
   if(n)setTools(true)
  }
  scope.onchange=()=>update()
  function drawRows(){
   const shown=visible(), content=document.createDocumentFragment()
   for(const id of slice()){
    const values=rows[id], tr=el('tr')
    tr.dataset.row=id
    const check=field('checkbox',(id+1)+'行目を選択')
    check.checked=selected.has(id)
    tr.classList.toggle('st-selected',check.checked)
    check.onchange=()=>{
     check.checked?selected.add(id):selected.delete(id)
     tr.classList.toggle('st-selected',check.checked)
     update(true)
    }
    const details=el('tr','st-extra')
    const expand=button('next',(id+1)+'行目の詳細',()=>{
     opened.has(id)?opened.delete(id):opened.add(id)
     if(opened.has(id))show()
     else details.remove()
     expand.setAttribute('aria-expanded',String(opened.has(id)))
    })
    expand.setAttribute('aria-expanded',String(opened.has(id)))
    function show(){
     const cell=el('td'), list=el('dl')
     cell.colSpan=shown.length+2
     for(const i of cols){
      const desc=el('dd')
      highlight(desc,values[i],i)
      list.append(el('dt','',label(i)),desc)
     }
     cell.append(list)
     details.replaceChildren(cell)
     tr.after(details)
    }
    const left=el('td','st-control')
    left.append(check,expand)
    tr.append(left)
    for(const i of shown){
     const cell=el('td'), wrap=el('div','st-value')
     decorate(cell,i,values[i])
     const text=el('span')
     highlight(text,values[i],i)
     wrap.append(text,button('copy',label(i)+' のセルをコピー',()=>write(values[i].split(/([\r\n\t])/).map((v,j)=>j%2?v:protect(v,false)).join(''))))
     cell.append(wrap)
     tr.append(cell)
    }
    const right=el('td','st-control')
    right.append(button('copy','この行の表示列をコピー',()=>write(line(values,false))))
    tr.append(right)
    content.append(tr)
    if(opened.has(id))show()
   }
   if(!matches.length){
    const tr=el('tr'),td=el('td','st-empty',rows.length?'該当する行がありません':'データはありません')
    td.colSpan=shown.length+2
    tr.append(td);content.append(tr)
   }
   body.replaceChildren(content)
  }
  const manual=new Set()
  function fit(){
   const shown=visible()
   const total=shown.reduce((n,j)=>n+widths[j],0)
   const spare=Math.max(0,viewport.clientWidth-108-total)
   const flexible=shown.filter(j=>!manual.has(j))
   const grow=flexible.length?flexible:[shown.at(-1)]
   const group=table.querySelector('colgroup')
   table.style.minWidth=(108+total)+'px'
   shown.forEach((j,index)=>{
    const width=widths[j]+(grow.includes(j)?spare/grow.length:0)
    group.children[index+1].style.width=width+'px'
    if(index===0)shell.classList.toggle('st-wide',width>viewport.clientWidth-240)
   })
  }
  let observedWidth=0
  // Fitting columns can change row height and trigger another delivery in the same frame.
  new ResizeObserver(()=>{
   const width=viewport.clientWidth
   if(width===observedWidth)return
   observedWidth=width
   if(width)requestAnimationFrame(()=>{
    if(viewport.clientWidth===width)fit()
   })
  }).observe(viewport)
  function draw(){
   const group=el('colgroup'), head=el('thead'), tr=el('tr')
   const shown=visible()
   const left=el('th','st-control')
   left.append(all)
   tr.append(left)
   group.append(el('col','st-left'))
   for(const i of shown){
    const col=el('col'), th=el('th')
    th.scope='col'
    if(sort===i)th.setAttribute('aria-sort',direction===1?'ascending':'descending')
    const sortBtn=button('sort',label(i)+' を並べ替え',()=>{
     direction=sort!==i?1:direction===1?-1:0
     sort=direction?i:-1
     refresh()
     table.querySelectorAll('.st-sort')[shown.indexOf(i)].focus({preventScroll:true})
    })
    sortBtn.replaceChildren(el('span','',label(i)),icon(sort===i?(direction===1?'up':'down'):'sort'))
    const handle=el('span','st-resize')
    handle.tabIndex=0
    handle.setAttribute('role','separator')
    handle.setAttribute('aria-orientation','vertical')
    handle.setAttribute('aria-label',label(i)+' の列幅')
    handle.setAttribute('aria-valuemin','100')
    handle.setAttribute('aria-valuemax','800')
    const autoWidth=Math.min(310,Math.max(100,46+label(i).length*12,types[i]==='date'?145:0,
        ...rows.slice(0,30).map(r=>Math.min(310,44+r[i].length*(types[i]==='text'?14:9)))))
    function resize(px,custom=true){
     widths[i]=Math.round(Math.min(800,Math.max(100,px)))
     handle.setAttribute('aria-valuenow',widths[i])
     if(custom){manual.add(i);fit()}
    }
    resize(widths[i]||autoWidth,false)
    handle.onpointerdown=e=>{
     e.preventDefault()
     const start=e.clientX
     const initial=th.offsetWidth
     handle.setPointerCapture(e.pointerId)
     handle.onpointermove=move=>resize(initial+move.clientX-start)
    }
    handle.onlostpointercapture=()=>handle.onpointermove=null
    handle.ondblclick=()=>{manual.delete(i);resize(autoWidth,false);fit()}
    handle.onkeydown=e=>{
     if(['ArrowLeft','ArrowRight'].includes(e.key)){
      e.preventDefault()
      resize(th.offsetWidth+(e.key==='ArrowLeft'?-20:20))
     }
    }
    th.append(sortBtn,handle)
    tr.append(th);group.append(col)
   }
   const right=el('th','st-control')
   right.setAttribute('aria-label','行をコピー')
   tr.append(right)
   group.append(el('col','st-right'))
   head.append(tr)
   table.replaceChildren(group,head,body)
   fit()
   drawRows()
   viewport.scrollTop=0
   update()
   const size=el('select'), jump=el('select')
   size.setAttribute('aria-label','1ページの件数')
   jump.setAttribute('aria-label','ページ移動')
   for(const n of [10,25,50,100])size.add(new Option(n+'件ずつ',n,false,n===limit))
   size.onchange=()=>{limit=Number(size.value);page=0;draw();footer.querySelector('select').focus()}
   const total=Math.max(1,Math.ceil(matches.length/limit))
   for(let n=0;n<total;n++)jump.add(new Option((n+1)+' / '+total,n,false,n===page))
   function go(n,selector){
    page=n;draw()
    const target=footer.querySelector(selector)
    footer.querySelector(target.disabled?'.st-jump':selector).focus({preventScroll:true})
   }
   jump.className='st-jump'
   jump.onchange=()=>go(Number(jump.value),'.st-jump')
   const prev=button('prev','前のページ',()=>go(page-1,'.st-prev'))
   const next=button('next','次のページ',()=>go(page+1,'.st-next'))
   prev.disabled=!page
   next.disabled=page+1===total
   footer.hidden=small
   footer.replaceChildren(el('span','',matches.length?(page*limit+1)+' - '+Math.min(matches.length,(page+1)*limit)+' 件目':'0 件'),size,prev,jump,next)
  }
  const paper=el('div','st-paper')
  root.append(paper)
  function print(){
   if(paper.firstChild)return
   const wide=cols.length>7
   const grid=el('table'), head=grid.createTHead().insertRow(), rowsOut=grid.createTBody()
   grid.createCaption().textContent=data.title+'　'+matches.length+'件'
   for(const name of wide?['元の行','項目','内容']:cols.map(label))head.append(el('th','',name))
   for(const id of matches){
    if(wide){
     for(const i of cols)rowsOut.appendChild(el('tr')).append(el('td','',String(id+1)),el('th','',label(i)),el('td','',rows[id][i]))
    }else{
     const tr=rowsOut.appendChild(el('tr'))
     for(const i of cols)tr.append(el('td','',rows[id][i]))
    }
   }
   paper.replaceChildren(grid)
  }
  addEventListener('beforeprint',print)
  matchMedia('print').addEventListener('change',e=>{
   if(e.matches)print()
   else paper.replaceChildren()
  })
  addEventListener('afterprint',()=>paper.replaceChildren())
  refresh()
 }
 for(const root of document.querySelectorAll('.sheet')){
  const tab=document.getElementById(root.closest('[role=tabpanel]').getAttribute('aria-labelledby'))
  mount(root,sourceDoc.pages[tab.dataset.section].blocks[root.dataset.block].table)
 }
})()
