'use strict'
;(() => {
  const $ = id => document.getElementById(id)
  const data = window.bridgeData
  const colors = ['#1a3552','#185395','#008ed9','#5de2fa','#fff3ce','#ffad46','#fb5627','#ef0b50']
  const interpolate = (a, b, k) => Math.round(a * (1 - k) + b * k)
  const palette = colors.map(hex => hex.match(/[\da-f]{2}/gi).map(c => parseInt(c, 16)))
  const table = Array.from({ length: 1025 }, (_, i) => {
    const f = i * (palette.length - 1) / 1024
    const a = Math.min(palette.length - 2, Math.floor(f))
    return palette[a].map((v, n) => interpolate(v, palette[a + 1][n], f - a))
  })
  const cache = new Map()
  const num = (v, n = 3) => v.toFixed(n)
  const rect = [358, 2, 392, 39]
  const size = 24
  const px = v => (v - rect[0]) * size
  const py = v => (v - rect[1]) * size
  const white = '#f4fcff'
  function view() {
    const q = $('field').value === 'heat'
    const k = +$('amps').value / data.rms_A
    return { q, k, amp: k * data.rms_A, path: $('path').value, side: $('side').value,
      alt: $('case').value, limit: q ? .24 : 12, scale: q ? k * k : k, unit: q ? 'mW/mm²' : 'A/mm²' }
  }
  async function decode(layer) {
    if (!cache.has(layer)) {
      const img = new Image()
      img.src = 'data:image/png;base64,' + layer.data
      await img.decode()
      const buffer = document.createElement('canvas')
      buffer.width = img.width
      buffer.height = img.height
      const ctx = buffer.getContext('2d')
      ctx.drawImage(img, 0, 0)
      cache.set(layer, ctx.getImageData(0, 0, img.width, img.height))
    }
    return cache.get(layer)
  }
  function samples(slide, img) {
    const intensity = new Float32Array(img.width * img.height)
    const copy = new ImageData(img.width, img.height)
    for (let i = 0; i < img.data.length; i += 4) {
      if (!img.data[i + 2]) continue
      const value = slide.scale * (slide.q ? 1.6 : 40) * (img.data[i + (slide.q ? 1 : 0)] / 255) ** 2
      intensity[i >> 2] = value
      const index = Math.min(1024, Math.round(1024 * (slide.q ? Math.sqrt(value / slide.limit) : value / slide.limit)))
      const rgb = img.data[i + 2] === 2 ? [118,138,159] : table[index]
      copy.data[i] = rgb[0]
      copy.data[i + 1] = rgb[1]
      copy.data[i + 2] = rgb[2]
      copy.data[i + 3] = 255
    }
    const surface = document.createElement('canvas')
    surface.width = img.width
    surface.height = img.height
    surface.getContext('2d').putImageData(copy, 0, 0)
    return { surface, intensity, img }
  }
  function grid(c) {
    c.fillStyle = '#091826'
    c.fillRect(0, 0, c.canvas.width, c.canvas.height)
    c.beginPath()
    for (let x = 360; x < 392; x += 5) {
      c.moveTo(px(x), 0)
      c.lineTo(px(x), c.canvas.height)
    }
    for (let y = 5; y < 39; y += 5) {
      c.moveTo(0, py(y))
      c.lineTo(c.canvas.width, py(y))
    }
    c.strokeStyle = '#193244'
    c.lineWidth = 1.5
    c.stroke()
  }
  function line(c, x, y, txt, color = white) {
    c.lineJoin = 'round'
    c.strokeStyle = '#081724'
    c.lineWidth = 8
    c.fillStyle = color
    c.textAlign = 'center'
    c.font = 'bold 24px -apple-system,system-ui,sans-serif'
    c.strokeText(txt, px(x), py(y))
    c.fillText(txt, px(x), py(y))
  }
  function mark(c, slide, original, row) {
    for (const p of data.pads) {
      c.beginPath()
      c.arc(px(p.x), py(p.y), 6, 0, Math.PI * 2)
      c.fillStyle = '#0f2031'
      c.fill()
      c.strokeStyle = row.sequence.includes(p.id) ? white : '#7891a7'
      c.lineWidth = 3.2
      c.stroke()
    }
    const a = slide.path === 'bridge-a'
    for (const [x, y, ref, on] of [[371, 11.5, 'D203', !a], [381, 11.5, 'D204', a],
       [368.2, 37.7, 'D201', a], [384, 37.7, 'D202', !a], [376, 20.5, 'JC021', true]]) {
      line(c, x, y, ref, on ? white : '#829eb4')
    }
    if (original && !a) {
      c.beginPath()
      c.arc(px(387), py(32.125), 23, 0, Math.PI * 2)
      c.lineWidth = 4
      c.strokeStyle = '#ffc768'
      c.stroke()
      line(c, 387.5, 30.2, 'Via', '#ffc768')
    }
  }
  function showProbe(canvas, f, row, slide) {
    const [x0, y0, h] = row.grid
    canvas.onpointermove = e => {
      const r = canvas.getBoundingClientRect()
      const x = rect[0] + (e.clientX - r.left) / r.width * canvas.width / size
      const y = rect[1] + (e.clientY - r.top) / r.height * canvas.height / size
      const sx = Math.floor((x - x0) / h)
      const sy = Math.floor((y - y0) / h)
      const lead = data.pads.find(z => Math.hypot(x - z.x, y - z.y) < 1.4)
      let text = 'Outside the selected path'
      if (f && sx >= 0 && sx < f.img.width && sy >= 0 && sy < f.img.height) {
        const i = sy * f.img.width + sx
        const mask = f.img.data[4 * i + 2]
        if (mask === 1) text = '≈ ' + num(f.intensity[i], slide.q ? 4 : 2) + ' ' + slide.unit
        if (mask === 2) text = 'Terminal'
      }
      $('probe').textContent = [canvas.dataset.name, num(x, 2) + ', ' + num(y, 2) + ' mm', lead?.id, text].filter(Boolean).join('  ·  ')
    }
  }
  let generation = 0
  async function draw(id, key, slide, freeze) {
    const original = key === 'original'
    const row = data.results[key][slide.path]
    const result = row.fine
    const layer = row.layers.find(t => t.layer === slide.side)
    const f = layer && samples(slide, await decode(layer))
    if (freeze !== generation) return
    const canvas = $(id)
    canvas.dataset.name = {original:'Earlier route',now:'Revised route',thin:'Reduced copper'}[key]
    $(id + 'Title').textContent = canvas.dataset.name
    const c = canvas.getContext('2d')
    grid(c)
    if (f) {
      const [x, y, h] = row.grid
      c.imageSmoothingEnabled = false
      c.drawImage(f.surface, px(x), py(y), size * h * f.img.width, size * h * f.img.height)
    } else {
      line(c, 375, 17, 'No appreciable foil loss')
      line(c, 375, 18.5, 'on this face')
    }
    if ($('pins').checked) mark(c, slide, original, row)
    showProbe(canvas, f, row, slide)
    const mw = val => num(val * slide.k ** 2, 3) + ' mW'
    $(id + 'Total').textContent = mw(result.dissipation_mW)
    $(id + 'Details').textContent = num(result.resistance_mohm) + ' mΩ  ·  ' + num(result.voltage_mV * slide.k) + ' mV'
    $(id + 'Face').textContent = 'This face ' + mw(layer?.foil_mW || 0) + '  ·  Hole walls ' + mw(result.barrel_mW)
  }
  function update() {
    const s = view()
    const n = ++generation
    $('ampsV').textContent = num(s.amp, 2) + ' A'
    $('unit').textContent = s.q ? 'Foil loss in mW/mm²' : 'Current density in A/mm²'
    $('gradient').style.background = 'linear-gradient(to right,' + colors.join(',') + ')'
    $('ticks').replaceChildren(...[0,.25,.5,.75,1].map(x => {
      const el = document.createElement('span')
      el.textContent = num(s.limit * x ** (s.q ? 2 : 1), s.q ? 3 : 0) + (x === 1 ? '+' : '')
      return el
    }))
    $('breakdown').replaceChildren()
    const a = data.results.now[s.path].fine
    const b = data.results[s.alt][s.path].fine
    $('previous').textContent = s.alt === 'original' ? 'Earlier route' : 'Reduced copper'
    for (const net of Object.keys(a.leg_mohm)) {
      const tr = $('breakdown').insertRow()
      const loss = val => num(val * s.amp ** 2) + ' mW'
      for (const txt of [net, loss(a.leg_mohm[net]), loss(b.leg_mohm[net])]) tr.insertCell().textContent = txt
    }
    $('pathV').textContent = s.path === 'bridge-a' ? 'A  ·  D201 and D204' : 'B  ·  D202 and D203'
    Promise.all([draw('mainMap','now',s,n),draw('altMap',s.alt,s,n)]).then(() => {
      if (n === generation) document.body.dataset.drawn = String(n)
    })
  }
  document.querySelectorAll('#controls select, #controls input').forEach(e => e.addEventListener('input', update))
  update()
})()
