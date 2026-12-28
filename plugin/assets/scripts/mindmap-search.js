    if(el.closest('.mind-toggle'))continue
    if(el.closest('.mind-label')){
     const label=el.closest('.mind-label')
     if(processed.has(label))continue
     processed.add(label)
     const path=label.parentElement.getAttribute('aria-label')
     yield {chapter,node:label,text:label.textContent,context:path.slice(0,-label.textContent.length).replace(/ \/ $/,'')||'図・画像'}
     continue
    }
