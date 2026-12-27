
{
 const box = report.querySelector('.compare')
 const input = box.querySelector('input')
 const status = box.querySelector('[role=status]')
 const body = box.querySelector('.compare-body')
 const list = body.querySelector('dl')
 const [before,after,forget] = body.querySelectorAll('button')
 const labels = {
  summary:'要約',title:'タイトル',subtitle:'副題',text:'本文',note:'注記',heading:'見出し',
  evaluation:'評価',methods:'方式',rows:'行',items:'項目',discussion:'考察',pages:'タブ',
  blocks:'ブロック',chart:'グラフ',table:'表',columns:'列',labels:'ラベル',series:'系列',
  flow:'フロー',network:'フロー',sequence:'シーケンス',cards:'カード',source:'出典',
  date:'日付',order:'順序',code:'コード',list:'項目',label:'タブ名'
 }
 let differences = []
 let request = 0
 function compare(old, current, path) {
  if (old === current) return
  const pair = [old,current]
  if (pair.some(value=>value && typeof value === 'object')) {
   const names = new Set(pair.flatMap(value=>value && typeof value === 'object' ? Object.keys(value) : []))
   const nested = pair.every(value=>value === undefined || (value && typeof value === 'object'))
   if (nested && names.size) {
    for (const key of names) {
     const next = pair.map(value=>value && Object.hasOwn(value,key) ? value[key] : undefined)
     const name = pair.some(Array.isArray) ? String(Number(key)+1) :
       (Object.hasOwn(labels,key) ? labels[key] : key)
     compare(...next,[...path,name])
    }
    return
   }
  }
  differences.push({path:path.join('　›　'),pair})
 }
 function show(index) {
  before.setAttribute('aria-pressed',String(index===0))
  after.setAttribute('aria-pressed',String(index===1))
  const fragment = document.createDocumentFragment()
  for (const item of differences) {
   const term = document.createElement('dt')
   const description = document.createElement('dd')
   term.textContent = item.path
   const value = item.pair[index]
   description.textContent = value === undefined ? 'この版にはありません' :
      typeof value === 'object' ? JSON.stringify(value) : String(value)
   fragment.append(term,description)
  }
  list.replaceChildren(fragment)
 }
 function clear(){
  request++
  differences = []
  list.replaceChildren()
  status.textContent = ''
  body.hidden = true
  input.value = ''
 }
 before.onclick = ()=>show(0)
 after.onclick = ()=>show(1)
 forget.onclick = ()=>{clear(); input.focus()}
 window.addEventListener('pagehide',clear)
 input.onchange = async ()=>{
  const file = input.files[0]
  clear()
  if (!file) return
  const current = request
  status.textContent = '前のファイルを確認しています'
  try {
   const bytes = await file.arrayBuffer()
   const digest = await crypto.subtle.digest('SHA-256',bytes)
   if (request !== current) return
   const hash = [...new Uint8Array(digest)].map(n=>n.toString(16).padStart(2,'0')).join('')
   if (hash !== sourceDoc.previous_sha256) {
    status.textContent = '更新元と一致しません。更新時に使った HTML を選んでください。'
    return
   }
   const html = new TextDecoder('utf-8',{fatal:true}).decode(bytes)
   const marker = '<script id="shiryo-data" ' + 'type="application/json">'
   const start = html.indexOf(marker) + marker.length
   const end = html.indexOf('<'+'/script>', start)
   const old = JSON.parse(html.slice(start,end)).document
   if (old.id !== sourceDoc.id) throw new Error()
   for (const [,path] of sourceDoc.revision) {
    const keys = path.slice(1).split('/')
    const read = doc=>keys.reduce((v,k)=>v && Object.hasOwn(v,k) ? v[k] : undefined, doc)
    compare(read(old),read(sourceDoc),keys.map(k=>Object.hasOwn(labels,k) ? labels[k] : k))
   }
   show(1)
   status.textContent = '前のファイルと照合しました。配列は記載順に比較します。'
   body.hidden = false
  } catch {
   if (request !== current) return
   clear()
   status.textContent = '比較できません。下の変更一覧を参照してください。'
  }
 }
}
