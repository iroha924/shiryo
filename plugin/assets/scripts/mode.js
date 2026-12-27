
{
 const button=document.getElementById('mode')
 const preference=matchMedia('(prefers-color-scheme: dark)')
 function applyMode(dark){
  document.documentElement.dataset.mode=dark?'dark':'light'
  button.setAttribute('aria-pressed',String(dark))
  button.title=(dark?'ライト':'ダーク')+'モードに切り替える'
 }
 function followSystem(){ applyMode(preference.matches) }
 followSystem()
 preference.addEventListener('change',followSystem)
 button.addEventListener('click',()=>{
  preference.removeEventListener('change',followSystem)
  applyMode(button.getAttribute('aria-pressed')!=='true')
 })
}
