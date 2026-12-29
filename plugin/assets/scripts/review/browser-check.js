async function measure(window) {
  const {document, PointerEvent, MouseEvent, innerWidth} = window
  const failures = []
  const {generator:version, document:source} = JSON.parse(document.querySelector('#shiryo-data').textContent)
  const since = first => {
    const [a, b] = [version, first].map(value => value.split('.').map(Number))
    const at = a.findIndex((part, index) => part !== b[index])
    return at < 0 || a[at] > b[at]
  }
  const searchable = since('1.10.0')
  const interactive = ['1.4.0','1.4.1','1.4.2','1.5.0','1.6.0','1.7.0','1.8.0','1.8.1','1.9.0','1.9.1','1.9.2','1.9.3','1.9.4','1.9.5'].includes(version) || searchable
  const tabs = Array.from(document.querySelectorAll('[role=tab]'))
  const initial = tabs.find(tab => tab.getAttribute('aria-selected') === 'true')
  const sections = tabs.map(tab => tab.dataset.section)
  if (!initial) failures.push('No selected tab')
  await document.fonts.ready
  const responsive = version === '1.8.1' || ['1.9.0','1.9.1','1.9.2','1.9.3','1.9.4','1.9.5'].includes(version) || searchable
  const precise = responsive || version === '1.8.0'
  const modern = precise || version === '1.7.0'
  const current = modern || version === '1.6.0'
  const themed = current || version === '1.5.0'
  const kohaku = document.documentElement.dataset.theme === 'kohaku'
  const family = current ? document.documentElement.dataset.font : 'M PLUS 1p'
  const normalize = name => name.replace(/['"]/g,'')
  const fonts = [...document.fonts].filter(font => normalize(font.family) === family)
  if (!fonts.length || fonts.length !== document.fonts.size) failures.push('Fonts')
  if (themed) {
    const toggle = document.getElementById('mode')
    const label = document.querySelector('.meta span:last-child')
    if (current && label && window.scrollY === 0 && label.parentElement.offsetHeight <= 41) {
      const middle = el => el.getBoundingClientRect().top + el.getBoundingClientRect().height / 2
      if (Math.abs(middle(toggle.querySelector('svg')) - middle(label)) > 1) failures.push('mode alignment')
    }
    const systemDark = window.matchMedia('(prefers-color-scheme: dark)').matches
    const section = () => tabs.find(tab => tab.getAttribute('aria-selected') === 'true')
    for (const step of [0,1,2]) {
      if (step) toggle.click()
      const dark = step === 1 ? !systemDark : systemDark
      const style = window.getComputedStyle(document.body)
      const rect = toggle.getBoundingClientRect()
      const background = kohaku ? (dark ? 'rgb(36, 35, 32)' : 'rgb(245, 231, 193)') :
          (dark ? 'rgb(32, 31, 29)' : 'rgb(246, 241, 233)')
      const ink = kohaku ? (dark ? 'rgb(246, 231, 187)' : 'rgb(56, 46, 37)') :
          (dark ? 'rgb(245, 239, 229)' : 'rgb(50, 47, 43)')
      if (style.backgroundColor !== background || style.color !== ink ||
          toggle.getAttribute('aria-pressed') !== String(dark) || section() !== initial ||
          rect.width < 36 || rect.right > innerWidth || rect.top < 0) failures.push('color mode')
    }
  }
  if (current) {
    const elements = [...document.querySelectorAll('body,body *:not(script,style)')].filter(el =>
      el.matches('body,select,input,button') || [...el.childNodes].some(n => n.nodeType === 3 && n.data.trim()))
    const mismatch = [...elements].find(el => !el.closest('shiryo-formula') &&
      normalize(window.getComputedStyle(el).fontFamily) !== family)
    if (mismatch) failures.push('font mismatch ' + mismatch.tagName + ': ' + window.getComputedStyle(mismatch).fontFamily)
  }
  const ids = [...document.querySelectorAll('[id]')].map(el => el.id)
  if (ids.length !== new Set(ids).size) failures.push('Duplicate ID')
  for (const tab of tabs) {
    tab.click()
    // A chapter seen before continues where it was left; pressing its tab again shows the start.
    tab.click()
    const section = tab.dataset.section
    const panel = document.getElementById(tab.getAttribute('aria-controls'))
    if (!panel || panel.hidden || document.querySelectorAll('[role=tabpanel]:not([hidden])').length !== 1) {
      failures.push(section + ' tab')
      continue
    }
    await document.fonts.ready
    for (const formula of panel.querySelectorAll('shiryo-formula')) {
      const visible = formula.querySelector('math') || formula.querySelector('.formula-source')
      if (!visible.getBoundingClientRect().height || formula.offsetWidth > panel.clientWidth)
        failures.push(section + ' formula bounds')
    }
    for (const button of panel.querySelectorAll('[data-photo]')) {
      const image = button.querySelector('img')
      try {
        await image.decode()
        if (!image.alt.trim() || !image.getBoundingClientRect().width || image.offsetWidth > panel.clientWidth) failures.push(section+' image bounds')
        button.click()
        const viewer = document.querySelector('.photo-view')
        const large = viewer.querySelector('img')
        await large.decode()
        const rect = large.getBoundingClientRect()
        if (!rect.width || !rect.height || !viewer.open || large.src !== image.src || large.offsetHeight > viewer.clientHeight ||
            large.offsetWidth > viewer.clientWidth) failures.push(section+' image viewer')
        viewer.close()
        await new Promise(resolve => window.requestAnimationFrame(resolve))
      } catch {
        failures.push(section+' image decode')
        document.querySelector('.photo-view[open]')?.close()
      }
    }
    for (const sheet of panel.querySelectorAll('.sheet')) {
      const data = source.pages[section].blocks[sheet.dataset.block].table
      const count = () => sheet.querySelectorAll('tr[data-row]').length
      const search = sheet.querySelector('.st-search input')
      if (!search || count() !== Math.min(25, data.rows.length)) {
        failures.push(section + ' table initialization')
        continue
      }
      const original = () => [...sheet.querySelectorAll('tr[data-row]')].every((row,i) => Number(row.dataset.row) === i)
      for (const state of ['ascending','descending',null]) {
        sheet.querySelector('.st-sort').click()
        if ((sheet.querySelector('th[aria-sort]')?.getAttribute('aria-sort') ?? null) !== state)
          failures.push(section + ' table sort')
      }
      if (!original()) failures.push(section + ' table order')
      const first = sheet.querySelector('tr[data-row] input')
      if (first) first.click()
      search.value = 'shiryo-check'
      search.dispatchEvent(new window.Event('input'))
      const expected = data.rows.filter(row => row.some(value => value.toLowerCase().includes(search.value)))
      if (count() !== Math.min(25, expected.length)) failures.push(section + ' table search')
      if (first) {
        if (searchable) {
          const request = {row:data.rows.length - 1, col:0}
          sheet.dispatchEvent(new window.CustomEvent('shiryo-find', {detail:request}))
          if (Number(request.target?.closest('tr')?.dataset.row) !== request.row)
            failures.push(section + ' search filtered row')
          request.undo?.()
          if (search.value !== 'shiryo-check' || count() !== Math.min(25, expected.length))
            failures.push(section + ' search filter restore')
        }
        const included = expected.includes(data.rows[0])
        if (sheet.querySelector('.st-tools select').value !== 'selected' ||
            sheet.querySelector('.st-download').disabled === included) failures.push(section + ' table selection scope')
        sheet.querySelector('.st-remove').click()
        if (!sheet.querySelector('tr[data-row] input')?.checked) failures.push(section + ' table selection lost')
      }
      sheet.querySelector('.st-reset').click()
      if (count() !== Math.min(25, data.rows.length) || !original()) failures.push(section + ' table reset')
    }
    if (document.documentElement.scrollWidth > document.documentElement.clientWidth) failures.push(section + ' overflow')
    // Line icons are drawn by their stroke; a fill turns them into a dark blot.
    if (since('1.11.21') && [...panel.querySelectorAll('h2 .icon,h3 .icon')].some(icon => window.getComputedStyle(icon).fill !== 'none'))
      failures.push(section + ' filled icon')
    for (const link of panel.querySelectorAll('.jump')) {
      link.click()
      if (tabs.find(t=>t.getAttribute('aria-selected')==='true')?.dataset.section !== link.hash.slice(1)) {
        failures.push(section + ' card navigation')
      }
      tab.click()
    }
    const visible = el => {
      const r = el.getBoundingClientRect()
      return r.height > 0 && r.top >= -1 && r.bottom <= window.innerHeight+1 &&
        r.left >= -1 && r.right <= innerWidth+1
    }
    if (modern) {
      // Working through a long table scrolls the page; the heading is judged from the top, where a chapter opens.
      window.scrollTo({top:0, behavior:'instant'})
      const rail = document.getElementById('tabs')
      if (panel.getBoundingClientRect().top < rail.getBoundingClientRect().bottom-1 ||
          rail.scrollHeight > rail.clientHeight+1) failures.push(section+' heading obscured')
    }
    function checkDrawing(svg, anchor, limit) {
      const gap = svg.getBoundingClientRect().top - anchor
      if (gap < -1 || gap > limit) failures.push('drawing gap ' + Math.round(gap))
      const label = svg.querySelector('.flow-node text, .message text')
      if (label && parseFloat(window.getComputedStyle(label).fontSize)*svg.getScreenCTM().a > 14.1)
        failures.push('oversized diagram text')
    }
    function checkNumbers(figure, mode) {
      for (const badge of figure.querySelectorAll('.changes li > b')) {
        const range = document.createRange()
        range.selectNodeContents(badge)
        const box = badge.getBoundingClientRect()
        const digits = range.getBoundingClientRect()
        const dx = (digits.left + digits.right - box.left - box.right) / 2
        const dy = (digits.top + digits.bottom - box.top - box.bottom) / 2
        if (!digits.width || Math.abs(dx) > 1 || Math.abs(dy) > 1)
          failures.push(section + ' ' + mode + ' legend alignment ' + badge.textContent)
      }
    }
    const viewers = [...panel.querySelectorAll('.viewer')]
    const inputs = source.pages?.[section]?.blocks?.map(b=>b.diagram).filter(Boolean) || []
    if (inputs.map(d=>d.id).join() !== viewers.map(v=>v.dataset.diagram).filter(Boolean).join())
      failures.push(section+' diagram order')
    for (const viewer of viewers.length ? viewers : [null]) {
      const choices = viewer?.querySelectorAll('.viewer-tools [role=group] button')
      const id = viewer?.dataset.diagram
      if (id) {
        viewer.scrollIntoView({block:'center',behavior:'instant'})
        const link = viewer.querySelector('.tools a')
        if (!link?.hash.startsWith('#diagrams/item/'+id+'/')) failures.push(id+' diagram link')
        for (const edge of viewer.querySelectorAll('.flow-edge')) {
          const path = edge.querySelector('.route')
          if (edge.querySelector('use')?.getAttribute('href') !== '#'+path.id ||
              !edge.closest('.er,.mind') && !window.getComputedStyle(path).markerEnd.includes('#fig-'+id+'-arrow'))
            failures.push(id+' arrow reference')
        }
      }
      if (responsive && viewer) {
        viewer.classList.add('expanded')
        for (const button of choices) {
          button.click()
          const figure = viewer.querySelector('figure:not([hidden])')
          checkNumbers(figure, 'fullscreen')
          const rect = figure.getBoundingClientRect()
          if (rect.width < innerWidth*.92 || rect.height < window.innerHeight*.78 ||
              !visible(figure)) failures.push('fullscreen bounds')
          const frame = figure.querySelector('.diagram')
          const marks = [...frame.querySelectorAll('.flow-node, .message .wire')].map(n=>n.getBoundingClientRect())
          const height = Math.max(...marks.map(r=>r.bottom))-Math.min(...marks.map(r=>r.top))
          const columns = [...figure.querySelectorAll('.actor')].map(n=>n.getBoundingClientRect())
          if (columns.length && columns.at(-1).right-columns[0].left < frame.clientWidth*.7)
            failures.push('fullscreen actors too close')
          const system = frame.querySelector('.routed')
          const layered = frame.querySelector('[data-layers]')
          if (!system && !layered && marks.length>=5 && height < frame.clientHeight*.72) failures.push('fullscreen drawing height')
          if (frame.scrollWidth>frame.clientWidth+1 || frame.scrollHeight>frame.clientHeight+1)
            failures.push('fullscreen clipping')
          const label = frame.querySelector('.flow-node text, .message text')
          if (parseFloat(window.getComputedStyle(label).fontSize)*label.getScreenCTM().a > 18.1)
            failures.push('fullscreen type')
          if (layered) {
            const box = layered.getBoundingClientRect()
            if (box.width < frame.clientWidth*.9 && box.height < frame.clientHeight*.9 &&
                parseFloat(window.getComputedStyle(label).fontSize)*label.getScreenCTM().a < 16)
              failures.push('fullscreen branches size')
          }
          if (system) {
            const box = system.getBoundingClientRect()
            const list = figure.querySelector('.changes')
            if (!list && !system.matches('.gantt,.mind')) failures.push('missing connection list')
            if (box.width < frame.clientWidth*.9 && box.height < frame.clientHeight*.9 &&
                parseFloat(window.getComputedStyle(label).fontSize)*label.getScreenCTM().a < 12.9)
              failures.push('fullscreen system size')
            if (list && list.clientHeight < 100) failures.push('fullscreen connection list')
          }
        }
        viewer.classList.remove('expanded')
      }
      if (viewer) {
        choices[0].click()
        // From 1.11.13 the heading stays on the diagram tab, so a tall figure starts below the fold.
        if (id || since('1.11.13')) viewer.scrollIntoView({block:'center',behavior:'instant'})
        // From 1.11.23 a long connection list may pass the fold, but the drawing and its tools still fit the window.
        const rail = document.getElementById('tabs').offsetHeight
        const tall = since('1.11.23') && viewer.querySelector('.flow[data-wide]') && viewer.offsetHeight > window.innerHeight-rail
        if (tall) {
          viewer.scrollIntoView({block:'start',behavior:'instant'})
          window.scrollBy({top:-rail-8,behavior:'instant'})
        }
        const shown = tall ? visible(viewer.querySelector('.viewer-tools')) && visible(viewer.querySelector('.diagram')) : visible(viewer)
        if (!shown || viewer.querySelectorAll('figure:not([hidden])').length!==1) failures.push('viewer bounds')
        const link = viewer.querySelector('.tools a')
        if (!link || link.target!=='_blank' || !link.relList.contains('noopener') || !visible(link)) failures.push('new tab')
        const tree = viewer.querySelector('.flow')
        if (tree && (!visible(tree) || tree.parentElement.scrollHeight>tree.parentElement.clientHeight+1 || tree.parentElement.scrollWidth>tree.parentElement.clientWidth+1)) failures.push('tree overview')
        if (precise && tree) {
          const list = viewer.querySelector('.changes')
          const stacked = tree.hasAttribute('data-wide')
          if (stacked && (list.getBoundingClientRect().top < tree.getBoundingClientRect().bottom ||
              list.clientHeight < 100)) failures.push('connection list below')
          if (stacked && since('1.11.23') && list.scrollHeight > list.clientHeight+1) failures.push('connection list cut')
          checkDrawing(tree, (list && !stacked ? list : tree.parentElement).getBoundingClientRect().top, 8)
          if (tree.hasAttribute('data-tree') && [...tree.querySelectorAll('.route')].some(route => {
            const end = route.getTotalLength()
            return Math.abs(route.getPointAtLength(end).x - route.getPointAtLength(end-8).x) > .1
          })) failures.push('angled arrow landing')
        }
        const item = viewer.querySelector('.changes li')
        if (item) {
          if (precise) checkNumbers(viewer, 'overview')
          item.click()
          if (!viewer.querySelector('.flow-edge.linked') || !item.matches('.linked')) failures.push('legend')
          viewer.click()
          if (viewer.querySelector('.linked')) failures.push('legend clear')
        }
      }
      const sequence = (viewer || panel).querySelector('[data-messages]')
      if (sequence) {
        if (viewer) {
          choices[choices.length-1].click()
          if (!viewer.querySelector('.tools a').hash.startsWith(id ? '#diagrams/item/'+id+'/' : '#diagrams/sequence/')) failures.push('sequence link')
        }
        if (precise) {
          const body = sequence.querySelector('.diagram svg')
          checkDrawing(body, sequence.querySelector('.actor-strip').getBoundingClientRect().bottom, 5)
          const phases = (id ? inputs.find(d=>d.id===id) : source).sequence.phases
          if (body.querySelectorAll('.phase-rule').length !== (phases?.length || 1)-1) failures.push('phase rules')
          for (const [index, row] of [...body.querySelectorAll('.message')].entries()) {
            if (Number(row.querySelector('.step-index')?.textContent) !== index+1) failures.push('sequence numbering')
          }
        }
        const actors = sequence.querySelectorAll('.actor')
        const rows = sequence.querySelectorAll('.message')
        JSON.parse(sequence.dataset.messages).forEach(({from,to}, i) => {
          sequence.querySelector('.next').click()
          if (viewer) {
            const frame = sequence.querySelector('.diagram')
            const box = frame.getBoundingClientRect(), row = rows[i].getBoundingClientRect()
            if (!visible(sequence.querySelector('.player')) || !visible(actors[from]) || !visible(actors[to]) ||
                row.top < box.top-1 || row.bottom > box.bottom+1) failures.push('playback visibility ' + i)
            if (i===0 && (frame.scrollHeight > frame.clientHeight+1 || frame.scrollWidth > frame.clientWidth+1)) failures.push('sequence overview')
          }
          if (!rows[i]?.matches('.current') || !actors[from]?.matches('.sending') ||
              !actors[to]?.matches('.involved')) failures.push('sequence ' + i)
        })
        sequence.querySelector('.reset').click()
        if (viewer) choices[0].click()
      }
    }
    for (const svg of panel.querySelectorAll('.sequence, .flow:not(.network)')) {
      const frame = svg.parentElement
      if (frame.scrollWidth > frame.clientWidth + 1) failures.push(section + ' diagram overflow')
      const caption = frame.closest('figure').querySelector('figcaption')
      const last = svg.hasAttribute('data-wide') ? frame.nextElementSibling : frame
      if (svg.matches('.flow') && caption.getBoundingClientRect().top - last.getBoundingClientRect().bottom > 40)
        failures.push(section + ' flow caption gap')
    }
    if (['1.4.1','1.4.2','1.5.0','1.6.0','1.7.0','1.8.0','1.8.1','1.9.0','1.9.1','1.9.2','1.9.3','1.9.4','1.9.5'].includes(version) || searchable) {
      for (const li of panel.querySelectorAll('.timeline li')) {
        const marker = window.getComputedStyle(li,'::before')
        const title = li.querySelector('b')
        const center = title.getBoundingClientRect().top + parseFloat(window.getComputedStyle(title).lineHeight)/2
        const number = li.getBoundingClientRect().top + parseFloat(marker.top) + parseFloat(marker.height)/2
        if (Math.abs(center-number) > 1) failures.push(section + ' timeline alignment')
      }
      for (const note of panel.querySelectorAll('.note')) {
        if (window.getComputedStyle(note).textWrapStyle === 'balance') failures.push(section + ' note wrap')
      }
    }
    for (const label of tabs) {
      const icon = label.querySelector('svg').getBoundingClientRect()
      const name = label.querySelector('span').getBoundingClientRect()
      if (Math.abs(icon.y + icon.height/2 - name.y - name.height/2) > 2) failures.push('tab alignment ' + label.dataset.section)
    }
    for (const el of panel.querySelectorAll('.snippet, .cards li, .columns li, .timeline li, .copy')) {
      if (el.scrollWidth > el.clientWidth + 1) failures.push(section + ' clipped ' + el.className)
    }
    for (const code of panel.querySelectorAll('pre.code')) {
      if (!code.closest('.snippet')?.querySelector('.copy')) failures.push(section + ' copy')
      if (code.querySelector('.src-line') && code.scrollWidth > code.clientWidth + 1)
        failures.push(section + ' code overflow')
    }
    for (const p of panel.querySelectorAll('.content p, .cards p, .hero p, .article p, .note')) {
      const node = p.firstChild
      if (p.childNodes.length !== 1 || node?.nodeType !== 3 || node.length < 12 || node.data.includes('\n')) continue
      const range = document.createRange()
      range.setStart(node, node.length - 4)
      range.setEnd(node, node.length)
      const lines = [...range.getClientRects()]
      if (lines.length && lines.at(-1).top - lines[0].top > 8) failures.push(section + ' short last line: ' + node.data.slice(-10))
    }
    for (const graph of panel.querySelectorAll('.network,.routed')) {
      const nodes = [...graph.querySelectorAll('.flow-node')].map(node => {
        // The name under an architecture icon belongs to the service as well.
        const {x,y,width,height} = node.querySelector('rect').getBBox()
        return {x,y,width,height:Number(node.dataset.tall) || height}
      })
      for (const edge of graph.querySelectorAll('.flow-edge')) {
        const route = edge.querySelector('.route')
        const length = route.getTotalLength()
        const end = route.getPointAtLength(length)
        const target = nodes[Number(edge.dataset.to.slice(1))]
        if (!target || end.x < target.x-1 || end.x > target.x+target.width+1 ||
            end.y < target.y-1 || end.y > target.y+target.height+1 ||
            Math.min(Math.abs(end.x-target.x),Math.abs(end.x-target.x-target.width),
                     Math.abs(end.y-target.y),Math.abs(end.y-target.y-target.height))>1) failures.push('endpoint ' + route.id)
        for (let i = 2; i < length; i += 5) {
          const p = route.getPointAtLength(i)
          if (nodes.some(r => p.x > r.x+1 && p.x < r.x+r.width-1 && p.y > r.y && p.y < r.y+r.height)) {
            failures.push('edge intersects node ' + route.id)
            break
          }
        }
      }
    }
    const maps = (source.pages?.[section]?.blocks || []).map(b=>b.diagram?.mindmap).filter(Boolean)
    for (const node of panel.querySelectorAll('.flow-node')) {
      const mind = node.closest('.mind')
      node.dispatchEvent(mind ? new PointerEvent('pointerenter') : new MouseEvent('click', {bubbles:true}))
      const edges = [...node.closest('.flow').querySelectorAll('.flow-edge')]
      // Parents come from the input, since names may contain the separator of the spoken path.
      const parents = []
      const walk = (item, parent) => {
        const index = parents.push(parent) - 1
        for (const child of item.children || []) walk(child, index)
      }
      if (mind) walk(maps[[...panel.querySelectorAll('.mind')].indexOf(mind)].root, -1)
      const above = (index, child) => {
        for (let i = parents[child]; i >= 0; i = parents[i]) if (i === index) return true
        return false
      }
      const linked = edge => {
        if (!mind) return [edge.dataset.from, edge.dataset.to].includes(node.dataset.node)
        const own = Number(node.dataset.node.slice(1)), end = Number(edge.dataset.to.slice(1))
        return end === own || above(own, end) || above(end, own)
      }
      if (!node.matches(mind ? '.active:not([aria-pressed])' : '.active[aria-pressed=true]') || edges.some(edge => edge.matches('.linked') !== linked(edge))) {
        failures.push('flow ' + node.dataset.node)
      }
      const scope = node.closest('.viewer') || panel
      if (mind) node.dispatchEvent(new PointerEvent('pointerleave'))
      else scope.click()
      if (scope.querySelector('.flow-node.active')) failures.push('flow reset')
    }
    for (const text of panel.querySelectorAll('svg text')) {
      if (text.closest('[aria-expanded=true]>.mind-count')) continue
      const box = text.getBoundingClientRect()
      const svg = text.ownerSVGElement.getBoundingClientRect()
      if (box.left < svg.left-1 || box.right > svg.right+1 || box.bottom > svg.bottom+1 || box.top < svg.top-1) {
        failures.push(section + ' label: ' + text.textContent)
      }
    }
    if (interactive) {
      for (const chart of panel.querySelectorAll('figure,.box:has(> .bars)')) {
        if (chart.dataset.kind === 'confusion') {
          const index = [...panel.querySelectorAll('figure.plot')].indexOf(chart)
          const {labels,counts} = source.pages[section].blocks.filter(b=>b.chart)[index].chart
          const table = chart.querySelector('.scroll table')
          const headers = table.tHead.rows[0].cells
          const rows = table.tBodies[0].rows
          if (headers[0].textContent !== '正解 ↓　予測 →' || rows.length !== labels.length ||
              labels.some((name,i)=>headers[i+1]?.textContent !== name || rows[i]?.cells[0].textContent !== name))
            failures.push(section + ' confusion axes')
          const controls = chart.querySelectorAll('input[type=radio]')
          for (const mode of ['rate','count']) {
            const control = [...controls].find(el=>el.value===mode)
            control.click()
            counts.forEach((row,i)=>{
              const total = row.reduce((a,b)=>a+b,0)
              const cells = rows[i].cells
              if (cells[row.length+1].textContent !== String(total)) failures.push(section + ' confusion total')
              row.forEach((n,j)=>{
                const rounded = Math.round(n*10000/total)/100
                const rate = !total ? '—' : n && !rounded ? '<0.01%' :
                  n < total && rounded === 100 ? '>99.99%' : rounded+'%'
                const expected = mode === 'rate' ? rate : String(n)
                if (!control.checked || cells[j+1].innerText.trim() !== expected)
                  failures.push(section + ' confusion ' + mode + ' ' + i + ',' + j)
              })
            })
          }
          continue
        }
        const marks = chart.querySelectorAll('[data-tip]')
        if (!marks.length) {
          if (['histogram','waterfall','bubble','sankey'].includes(chart.dataset.kind)) failures.push(section + ' missing ' + chart.dataset.kind)
          continue
        }
        const targets = new Set([marks[0], marks[marks.length-1]])
        const plot = (['1.9.0','1.9.1','1.9.2','1.9.3','1.9.4','1.9.5'].includes(version) || searchable) && chart.matches('.plot')
        let points, bins
        if (plot) {
          const index = [...panel.querySelectorAll('figure.plot')].indexOf(chart)
          const input = source.pages[section].blocks.filter(block=>block.chart)[index].chart
          if (input.kind === 'sankey') {
            const rows = chart.querySelectorAll('details tbody tr')
            const links = chart.querySelectorAll('.sk-link')
            const bands = [...chart.querySelectorAll('.sk-band')]
            if (rows.length !== input.links.length || links.length !== rows.length)
              failures.push(section + ' sankey length')
            input.links.forEach(({from,to,value},i)=>{
              const cells = rows[i]?.cells
              const band = bands.filter(b=>b.dataset.rows === String(i))
              if (cells?.[0]?.textContent !== from || cells?.[1]?.textContent !== to ||
                  Number(cells?.[2]?.textContent) !== value ||
                  band.length !== Number(cells?.[3]?.textContent === '帯') ||
                  (value === 0 && band.length)) failures.push(section + ' sankey row ' + i)
              for (const mark of [links[i],...band]) {
                if (mark?.dataset.rows !== String(i) || mark.dataset.tip !== from+' → '+to ||
                    Number(mark.dataset.value.split(' ')[0]) !== value)
                  failures.push(section + ' sankey link ' + i)
                if (mark) targets.add(mark)
              }
            })
          }
          if (input.kind === 'waterfall') {
            const rows = chart.querySelectorAll('details tbody tr')
            if (marks.length !== input.steps.length || rows.length !== input.steps.length)
              failures.push(section + ' waterfall length')
            input.steps.forEach((step,i)=>{
              const mark = marks[i], cells = rows[i]?.cells
              if (mark?.dataset.rows !== String(i) || cells?.[0]?.textContent !== (i+1)+'　'+step.label ||
                  (step.kind === 'delta' && Number(cells?.[2]?.textContent) !== step.value))
                failures.push(section + ' waterfall row ' + i)
              if (mark) targets.add(mark)
            })
          }
          if (input.kind === 'histogram') {
            const {edges, values} = input
            bins = edges.slice(1).map((end,i)=>values.flatMap((value,row)=>
              value >= edges[i] && (value < end || (i === edges.length-2 && value === end)) ? [row] : []))
            const rows = chart.querySelectorAll(':scope > .scroll tbody tr')
            if (rows.length !== bins.length+1 || rows[bins.length]?.cells[1]?.textContent !== String(values.length))
              failures.push(section + ' histogram total')
            bins.forEach((indices,i)=>{
              const bar = chart.querySelector('[data-bin="'+i+'"]')
              if (rows[i]?.cells[1]?.textContent !== String(indices.length) ||
                  (indices.length ? bar?.dataset.value !== indices.length+'件' : !!bar))
                failures.push(section + ' histogram bin ' + i)
              if (bar) targets.add(bar)
            })
          }
          if (input.kind === 'radar') {
            for (const selector of ['.radar li b','.radar li>span']) {
              const left = [...chart.querySelectorAll(selector)].map(el=>el.getBoundingClientRect().left)
              if (left.length !== input.axes.length || Math.max(...left)-Math.min(...left)>1)
                failures.push(section + ' radar alignment')
            }
            const center = input.axes.flatMap((axis,i)=>{
              const start = axis.direction === 'higher' ? axis.min : axis.max
              const angle = 2*Math.PI*i/input.axes.length
              const atCenter = Object.values(input.series).some(values=>{
                const radius = 142*Math.abs(values[i]-start)/(axis.max-axis.min)
                return Math.max(Math.abs(Math.sin(angle)),Math.abs(Math.cos(angle)))*radius < 0.00005
              })
              return atCenter ? [i] : []
            })
            const dot = [...marks].find(m=>Number(m.getAttribute('cx'))===180 && Number(m.getAttribute('cy'))===180)
            if ((dot?.dataset.rows ?? '') !== center.join(',')) failures.push(section + ' radar center')
            if (dot) targets.add(dot)
            const headers = chart.querySelectorAll('details thead th')
            if (Object.keys(input.series).some((name,j)=>headers[j+4]?.textContent!==name))
              failures.push(section + ' radar series')
            const rows = chart.querySelectorAll('details tbody tr')
            input.axes.forEach((axis,i)=>{
              const cells = rows[i]?.cells
              if (!cells || !cells[0].textContent.includes(axis.name) ||
                  Object.values(input.series).some((values,j)=>Number(cells[j+4]?.textContent)!==values[i]))
                failures.push(section + ' radar values')
            })
          }
          if (input.kind === 'scatter' || input.kind === 'bubble') {
            points = input.points
            const grouped = chart.querySelector('[data-rows*=","]')
            if (grouped) targets.add(grouped)
          }
          if (input.kind === 'pie') {
            const series = Object.values(input.series)[0]
            const indices = series.flatMap((v,i)=>v ? [i] : [])
            if (indices.join(',') !== [...marks].map(m=>m.dataset.rows).join(','))
              failures.push(section + ' pie rows')
          }
        }
        for (const target of targets) {
          target.dispatchEvent(new MouseEvent('click',{bubbles:true}))
          if (target.matches('[data-drill]')) {
            const origin = document.querySelector('.case-origin')
            if (!origin.offsetHeight || !origin.querySelector('p').textContent.trim()) failures.push(section + ' question list')
            origin.querySelector('button').click()
            if (tab.getAttribute('aria-selected') !== 'true' || document.activeElement !== target) failures.push(section + ' return to chart')
            continue
          }
          const output = chart.querySelector('.readout:not([hidden]) output')
          if (!output?.textContent.includes(target.dataset.value) || !target.matches('[aria-pressed=true]'))
            failures.push(section + ' chart selection')
          if (!chart.matches('.box') && !panel.querySelector('tr.selected-row'))
            failures.push(section + ' selected row')
          if (plot) {
            const selected = [...chart.querySelectorAll('details tbody tr.selected-row')]
            let expected = bins ? bins[target.dataset.bin]?.join(',') : target.dataset.rows
            if (points) {
              const first = points[Number(expected.split(',')[0])]
              expected = points.flatMap((p,i)=>p.x===first.x && p.y===first.y ? [i] : []).join(',')
            }
            if (!selected.length || selected.map(row=>row.sectionRowIndex).join(',') !== expected)
              failures.push(section + ' wrong chart rows')
          }
          target.dispatchEvent(new window.KeyboardEvent('keydown',{key:'Escape',bubbles:true}))
          if (plot) {
            target.dispatchEvent(new window.KeyboardEvent('keydown',{key:'Enter',bubbles:true}))
            if (!target.matches('[aria-pressed=true]') || !chart.querySelector('tr.selected-row'))
              failures.push(section + ' chart keyboard')
            target.dispatchEvent(new window.KeyboardEvent('keydown',{key:'Escape',bubbles:true}))
          }
          if (target.matches('[aria-pressed=true]') || panel.querySelector('tr.selected-row'))
            failures.push(section + ' chart deselection')
        }
      }
    }
    for (const mark of panel.querySelectorAll('[data-tip]')) {
      mark.dispatchEvent(new PointerEvent('pointermove', {bubbles:true, clientX:100, clientY:120}))
      const tip = document.getElementById('tooltip')
      if (tip.hidden || tip.querySelector('b').textContent !== mark.dataset.value) failures.push(section + ' tooltip')
    }
  }
  if ([...document.fonts].some(font => font.status === 'error') ||
      fonts.some(font => font.status !== 'loaded')) failures.push('Font loading')
  initial?.click()
  if (searchable && initial) {
    const target = tabs.find(tab => tab !== initial) || initial
    const key = (el, name) => el.dispatchEvent(new window.KeyboardEvent('keydown', {key:name, bubbles:true, cancelable:true}))
    document.getElementById('find-open').click()
    const query = document.querySelector('#find-box input')
    query.value = target.querySelector('span').textContent
    query.dispatchEvent(new window.Event('compositionend'))
    const result = Array.from(document.querySelectorAll('.find-list [data-hit]')).find(b =>
      b.querySelector('small').textContent === query.value + '　/　章')
    if (result) result.click()
    else key(query, 'Enter')
    if (result && target.getAttribute('aria-selected') !== 'true') failures.push('search chapter')
    if (document.getElementById('find-nav').hidden || !document.querySelector('.find-hit')) failures.push('search jump')
    key(document, 'Escape')
    if (initial.getAttribute('aria-selected') !== 'true' || document.querySelector('.find-hit, #find-box[open], #find-nav:not([hidden])'))
      failures.push('search restore')
  }
  return {width:innerWidth, height:window.innerHeight, sections, failures}
}
