
for (const note of report.querySelectorAll('.note, .timeline li p')) {
 // Keep a sentence together if it fits, while allowing long sentences to wrap.
 const walker = document.createTreeWalker(note, NodeFilter.SHOW_TEXT)
 const nodes = []
 while (walker.nextNode()) nodes.push(walker.currentNode)
 for (const node of nodes) {
  const parts = node.data.split(/(\n)|(?<=[。！？])(?![」』）】])/u).filter(Boolean)
  if (parts.length < 2) continue
  const fragment = document.createDocumentFragment()
  for (const part of parts) {
   if (!part.trim()) { fragment.append(part); continue }
   const span = document.createElement('span')
   span.className = 'sentence'
   span.textContent = part
   fragment.append(span)
  }
  node.replaceWith(fragment)
 }
}
