;(() => {
 const assets=JSON.parse(document.getElementById('shiryo-data').textContent).imageAssets
 const dialog=document.createElement('dialog')
 dialog.className='photo-view'
 dialog.setAttribute('aria-label','画像の拡大表示')
 const bar=document.createElement('div'), title=document.createElement('strong')
 bar.className='photo-bar'
 bar.append(title)
 const stage=document.createElement('div'), picture=new Image()
 stage.className='photo-stage'
 stage.tabIndex=0
 stage.setAttribute('aria-label','拡大した画像')
 stage.setAttribute('role','region')
 stage.append(picture)
 const legend=document.createElement('div')
 legend.className='photo-caption'
 dialog.append(bar,stage,legend)
 report.append(dialog)
 let origin, scale=1, fitted=true
 function button(text,label,action){
  const b=document.createElement('button')
  b.type='button'
  b.textContent=text
  b.title=label
  b.setAttribute('aria-label',label)
  b.onclick=action
  bar.append(b)
  return b
 }
 const less=button('−','縮小',()=>zoom(scale/1.25))
 const percent=document.createElement('output')
 bar.append(percent)
 const more=button('+','拡大',()=>zoom(scale*1.25))
 button('100%','原寸表示',()=>zoom(1))
 const fit=button('全体','画面に合わせる',()=>zoom(null))
 const close=button('×','閉じる',()=>dialog.close())
 function zoom(target){
  if(!dialog.open || !picture.naturalWidth)return
  const cx=(stage.scrollLeft+stage.clientWidth/2)/stage.scrollWidth
  const cy=(stage.scrollTop+stage.clientHeight/2)/stage.scrollHeight
  const ratio=Math.min(1,stage.offsetWidth/picture.naturalWidth,stage.offsetHeight/picture.naturalHeight)
  fitted=target===null
  scale=fitted?ratio:Math.min(4,Math.max(Math.min(.1,ratio),target))
  picture.style.width=scale*picture.naturalWidth+'px'
  picture.style.height=scale*picture.naturalHeight+'px'
  percent.textContent=Math.round(100*scale)+'%'
  fit.setAttribute('aria-pressed',String(fitted))
  less.disabled=scale<=Math.min(.1,ratio)
  more.disabled=scale>=4
  stage.scrollLeft=fitted?0:cx*stage.scrollWidth-stage.clientWidth/2
  stage.scrollTop=fitted?0:cy*stage.scrollHeight-stage.clientHeight/2
 }
 picture.onload=()=>zoom(null)
 new ResizeObserver(()=>{if(fitted)zoom(null)}).observe(stage)
 dialog.onkeydown=e=>{
  const action=new Map([['+',more],['=',more],['-',less],['0',fit]]).get(e.key)
  if(action&&!e.ctrlKey&&!e.metaKey&&!e.altKey){e.preventDefault();action.click()}
 }
 dialog.onclose=()=>{
  if(dialog.open)return
  picture.removeAttribute('src')
  origin.focus({preventScroll:true})
 }
 for(const opener of report.querySelectorAll('[data-photo]')){
  const preview=opener.querySelector('img')
  preview.src='data:image/png;base64,'+assets[sourceDoc.imageDigests[opener.dataset.photo]]
  opener.onclick=()=>{
   origin=opener
   const caption=opener.nextElementSibling
   title.textContent=caption?.firstChild?.nodeType===3?caption.firstChild.data:preview.alt
   title.title=title.textContent
   legend.textContent=caption?.querySelector('small')?.textContent||''
   legend.hidden=!legend.textContent
   picture.alt=preview.alt
   picture.src=preview.src
   fitted=true
   dialog.showModal()
   close.focus({preventScroll:true})
   zoom(null)
  }
 }
})()
