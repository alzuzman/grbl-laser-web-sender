const vCanvas = document.getElementById('vecCanvas');
const vCtx = vCanvas.getContext('2d');
let vTool = 'line', vShapes = [], vDrawing = false, vStart = null, vCur = null;
let vSelIdx = -1, vDragOff = null, vIsGrid = false, vMinStep = 10, vMajStep = 50;

const VFONT = {
  'A': [[[0,0],[2,6],[4,0]], [[0.7,2],[3.3,2]]],
  'B': [[[0,0],[0,6],[3,6],[4,5],[4,4],[3,3],[0,3]], [[3,3],[4,2],[4,1],[3,0],[0,0]]],
  'C': [[[4,5],[3,6],[1,6],[0,5],[0,1],[1,0],[3,0],[4,1]]],
  'D': [[[0,0],[0,6],[2.5,6],[4,4.5],[4,1.5],[2.5,0],[0,0]]],
  'E': [[[4,6],[0,6],[0,0],[4,0]], [[0,3],[3,3]]],
  'F': [[[4,6],[0,6],[0,0]], [[0,3],[3,3]]],
  'G': [[[4,5],[3,6],[1,6],[0,5],[0,1],[1,0],[3,0],[4,1],[4,3],[2,3]]],
  'H': [[[0,0],[0,6]], [[4,0],[4,6]], [[0,3],[4,3]]],
  'I': [[[1,6],[3,6]], [[2,6],[2,0]], [[1,0],[3,0]]],
  'J': [[[4,6],[4,1],[3,0],[1,0],[0,1]]],
  'K': [[[0,0],[0,6]], [[4,6],[0,3],[4,0]]],
  'L': [[[0,6],[0,0],[4,0]]],
  'M': [[[0,0],[0,6],[2,3],[4,6],[4,0]]],
  'N': [[[0,0],[0,6],[4,0],[4,6]]],
  'O': [[[1,0],[3,0],[4,1],[4,5],[3,6],[1,6],[0,5],[0,1],[1,0]]],
  'P': [[[0,0],[0,6],[3,6],[4,5],[4,4],[3,3],[0,3]]],
  'R': [[[0,0],[0,6],[3,6],[4,5],[4,4],[3,3],[0,3]], [[2,3],[4,0]]],
  'S': [[[4,5],[3,6],[1,6],[0,5],[0,4],[1,3],[3,3],[4,2],[4,1],[3,0],[1,0],[0,1]]],
  'T': [[[0,6],[4,6]], [[2,6],[2,0]]],
  'U': [[[0,6],[0,1],[1,0],[3,0],[4,1],[4,6]]],
  'V': [[[0,6],[2,0],[4,6]]],
  'W': [[[0,6],[1,0],[2,3],[3,0],[4,6]]],
  'X': [[[0,6],[4,0]], [[0,0],[4,6]]],
  'Y': [[[0,6],[2,3],[4,6]], [[2,3],[2,0]]],
  'Z': [[[0,6],[4,6],[0,0],[4,0]]],
  '0': [[[1,0],[3,0],[4,1],[4,5],[3,6],[1,6],[0,5],[0,1],[1,0]]],
  '1': [[[1,4.5],[2,6],[2,0]], [[1,0],[3,0]]],
  '2': [[[0,5],[1,6],[3,6],[4,5],[4,3.5],[0,0],[4,0]]],
  '3': [[[0,5],[1,6],[3,6],[4,5],[4,4],[3,3],[1.5,3]], [[3,3],[4,2],[4,1],[3,0],[1,0],[0,1]]],
  '4': [[[3,0],[3,6],[0,2],[4,2]]],
  '5': [[[4,6],[0,6],[0,3.5],[3,3.5],[4,2.5],[4,1],[3,0],[1,0],[0,1]]],
  '6': [[[3,6],[1,6],[0,5],[0,1],[1,0],[3,0],[4,1],[4,2.5],[3,3.5],[0,3.5]]],
  '7': [[[0,6],[4,6],[1.5,0]]],
  '8': [[[1,3],[0,4],[0,5],[1,6],[3,6],[4,5],[4,4],[3,3],[1,3],[0,2],[0,1],[1,0],[3,0],[4,1],[4,2],[3,3]]],
  '9': [[[4,3],[1,3],[0,4],[0,5],[1,6],[3,6],[4,5],[4,1],[3,0],[1,0]]],
  '-': [[[0.5,3],[3.5,3]]], '+': [[[2,1.5],[2,4.5]], [[0.5,3],[3.5,3]]],
  '.': [[[1.8,0],[2.2,0],[2.2,0.4],[1.8,0.4],[1.8,0]]], ' ': []
};

function vecSetTool(t) {
  vTool = t;
  document.querySelectorAll('#tabPane_editor .btn-tool').forEach(b => b.classList.remove('active'));
  document.getElementById('tool_' + t).classList.add('active');
}

function vecScale() {
  const bw = parseFloat(document.getElementById('vecBedW').value) || 100;
  const bh = parseFloat(document.getElementById('vecBedH').value) || 100;
  const pad = 24;
  return { bw, bh, pad, scale: Math.min((vCanvas.width - pad * 2) / bw, (vCanvas.height - pad * 2) / bh) };
}

function vecToMm(cx, cy) {
  const rect = vCanvas.getBoundingClientRect();
  if (rect.width > 0 && rect.height > 0) {
    cx = cx * (vCanvas.width / rect.width);
    cy = cy * (vCanvas.height / rect.height);
  }
  const { bh, pad, scale } = vecScale();
  let x = (cx - pad) / scale, y = bh - (cy - pad) / scale;
  if (document.getElementById('vecSnapGrid').checked) {
    const step = parseFloat(document.getElementById('vecGridStep').value) || 5;
    x = Math.round(x / step) * step; y = Math.round(y / step) * step;
  }
  return { x: +x.toFixed(2), y: +y.toFixed(2) };
}

function vecToPx(mx, my) {
  const { bh, pad, scale } = vecScale();
  return { x: pad + mx * scale, y: pad + (bh - my) * scale };
}
function vecDistSeg(px, py, x1, y1, x2, y2) {
  const l2 = (x2 - x1) ** 2 + (y2 - y1) ** 2;
  if (l2 === 0) return Math.hypot(px - x1, py - y1);
  let t = Math.max(0, Math.min(1, ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / l2));
  return Math.hypot(px - (x1 + t * (x2 - x1)), py - (y1 + t * (y2 - y1)));
}

function vecFindAt(mx, my) {
  const tol = 3.0;
  for (let i = vShapes.length - 1; i >= 0; i--) {
    const s = vShapes[i];
    if (s.type === 'point' && Math.hypot(mx - s.x, my - s.y) <= tol) return i;
    if (s.type === 'line' && vecDistSeg(mx, my, s.x1, s.y1, s.x2, s.y2) <= tol) return i;
    if (s.type === 'circle' && Math.abs(Math.hypot(mx - s.cx, my - s.cy) - s.r) <= tol) return i;
    if (s.type === 'rect') {
      const onX = (mx >= s.x1 - tol && mx <= s.x2 + tol) && (Math.abs(my - s.y1) <= tol || Math.abs(my - s.y2) <= tol);
      const onY = (my >= s.y1 - tol && my <= s.y2 + tol) && (Math.abs(mx - s.x1) <= tol || Math.abs(mx - s.x2) <= tol);
      if (onX || onY) return i;
    }
    if (s.type === 'text') {
      const w = s.text.length * (s.h / 6.0) * 5.2;
      if (mx >= s.x - tol && mx <= s.x + w + tol && my >= s.y - tol && my <= s.y + s.h + tol) return i;
    }
  }
  return -1;
}

function vecMoveTo(s, nx, ny) {
  if (s.type === 'point' || s.type === 'text') { s.x = +nx.toFixed(2); s.y = +ny.toFixed(2); }
  else if (s.type === 'circle') { s.cx = +nx.toFixed(2); s.cy = +ny.toFixed(2); }
  else if (s.type === 'line') {
    const dx = s.x2 - s.x1, dy = s.y2 - s.y1;
    s.x1 = +nx.toFixed(2); s.y1 = +ny.toFixed(2);
    s.x2 = +(nx + dx).toFixed(2); s.y2 = +(ny + dy).toFixed(2);
  } else if (s.type === 'rect') {
    const w = s.x2 - s.x1, h = s.y2 - s.y1;
    s.x1 = +nx.toFixed(2); s.y1 = +ny.toFixed(2);
    s.x2 = +(nx + w).toFixed(2); s.y2 = +(ny + h).toFixed(2);
  }
}

vCanvas.addEventListener('mousemove', e => {
  const r = vCanvas.getBoundingClientRect();
  const pt = vecToMm(e.clientX - r.left, e.clientY - r.top);
  document.getElementById('vecCursorMm').textContent = `${pt.x.toFixed(1)}, ${pt.y.toFixed(1)} мм`;
  if (vDrawing) {
    if (vTool === 'move' && vSelIdx >= 0 && vDragOff) {
      vecMoveTo(vShapes[vSelIdx], pt.x - vDragOff.dx, pt.y - vDragOff.dy);
      vecUpdateList();
    } else vCur = pt;
    vecDraw();
  }
});

vCanvas.addEventListener('mousedown', e => {
  if (e.button !== 0) return;
  const r = vCanvas.getBoundingClientRect();
  const pt = vecToMm(e.clientX - r.left, e.clientY - r.top);
  if (vTool === 'move') {
    vSelIdx = vecFindAt(pt.x, pt.y);
    if (vSelIdx >= 0) {
      const s = vShapes[vSelIdx];
      const bx = s.type === 'circle' ? s.cx : (s.x1 !== undefined ? s.x1 : s.x);
      const by = s.type === 'circle' ? s.cy : (s.y1 !== undefined ? s.y1 : s.y);
      vDragOff = { dx: pt.x - bx, dy: pt.y - by };
      vDrawing = true;
    }
    vecUpdateList(); vecDraw(); return;
  }
  if (vTool === 'point') { vShapes.push({ type: 'point', x: pt.x, y: pt.y }); vecUpdateList(); vecDraw(); return; }
  if (vTool === 'text') {
    const txt = prompt('Введите текст (латиница / цифры):', 'AUDIO');
    if (!txt) return;
    const hMm = parseFloat(prompt('Высота букв (мм):', '6')) || 6;
    vShapes.push({ type: 'text', x: pt.x, y: pt.y, text: txt.toUpperCase(), h: hMm });
    vecUpdateList(); vecDraw(); return;
  }
  vDrawing = true; vStart = pt; vCur = pt;
});

vCanvas.addEventListener('mouseup', () => {
  if (!vDrawing) return;
  vDrawing = false;
  if (vTool === 'move') { vDragOff = null; return; }
  if (!vStart || !vCur || (vStart.x === vCur.x && vStart.y === vCur.y)) return;
  if (vTool === 'line') vShapes.push({ type: 'line', x1: vStart.x, y1: vStart.y, x2: vCur.x, y2: vCur.y });
  else if (vTool === 'rect') vShapes.push({ type: 'rect', x1: Math.min(vStart.x, vCur.x), y1: Math.min(vStart.y, vCur.y), x2: Math.max(vStart.x, vCur.x), y2: Math.max(vStart.y, vCur.y) });
  else if (vTool === 'circle') {
    const r = +Math.hypot(vCur.x - vStart.x, vCur.y - vStart.y).toFixed(2);
    if (r > 0) vShapes.push({ type: 'circle', cx: vStart.x, cy: vStart.y, r });
  }
  vStart = null; vCur = null; vecUpdateList(); vecDraw();
});
function vecOnBedChange() { if (vIsGrid) vecBuildGrid(vMinStep, vMajStep); vecDraw(); }

function vecBuildGrid(minorStep, majorStep) {
  const bw = parseFloat(document.getElementById('vecBedW').value) || 300;
  const bh = parseFloat(document.getElementById('vecBedH').value) || 300;
  vShapes = []; vSelIdx = -1; vIsGrid = true;
  vShapes.push({ type: 'rect', x1: 0, y1: 0, x2: bw, y2: bh });
  for (let x = minorStep; x < bw; x += minorStep) vShapes.push({ type: 'line', x1: x, y1: 0, x2: x, y2: bh });
  for (let y = minorStep; y < bh; y += minorStep) vShapes.push({ type: 'line', x1: 0, y1: y, x2: bw, y2: y });
  for (let x = 0; x <= bw; x += majorStep) {
    const lx = (x === bw) ? Math.max(0, x - 9) : x + 1.2;
    vShapes.push({ type: 'text', x: +lx.toFixed(1), y: 1.5, text: String(x), h: 3.5 });
  }
  for (let y = majorStep; y <= bh; y += majorStep) {
    const ly = (y === bh) ? Math.max(0, y - 5) : y + 1.2;
    vShapes.push({ type: 'text', x: 1.2, y: +ly.toFixed(1), text: String(y), h: 3.5 });
  }
  document.getElementById('vecOutName').value = `spoilboard_grid_${bw}x${bh}.gcode`;
  vecUpdateList();
}

function vecGenGrid() {
  const m1 = parseFloat(prompt('Шаг мелкой сетки (мм):', '10')) || 10;
  const m2 = parseFloat(prompt('Шаг крупной сетки с подписями (мм):', '50')) || 50;
  if (vShapes.length > 0 && !vIsGrid && !confirm('Заменить текущие элементы сеткой стола?')) return;
  vMinStep = m1; vMajStep = m2;
  vecBuildGrid(m1, m2); vecDraw();
}

function vecUndo() { vShapes.pop(); vecUpdateList(); vecDraw(); }
function vecRemove(i) { vShapes.splice(i, 1); vecUpdateList(); vecDraw(); }
function vecClear() { if (confirm('Очистить холст редактора?')) { vShapes = []; vIsGrid = false; vecUpdateList(); vecDraw(); } }

function vecUpdateList() {
  document.getElementById('vecShapeCount').textContent = vShapes.length;
  const list = document.getElementById('vecShapeList');
  list.innerHTML = '';
  vShapes.forEach((s, i) => {
    let d = s.type === 'line' ? `Линия (${s.x1},${s.y1})→(${s.x2},${s.y2})`
          : s.type === 'rect' ? `Прямоуг. ${(s.x2-s.x1).toFixed(1)}×${(s.y2-s.y1).toFixed(1)} мм`
          : s.type === 'circle' ? `Круг Ø${(s.r*2).toFixed(1)} мм`
          : s.type === 'point' ? `Точка (${s.x}, ${s.y})`
          : `Текст "${s.text}"`;
    const div = document.createElement('div');
    div.className = 'shape-item';
    div.onclick = () => { vSelIdx = i; vecDraw(); };
    div.innerHTML = `<span>${i + 1}. ${d}</span><button type="button" onclick="event.stopPropagation(); vecRemove(${i})" style="padding:2px 6px;">✕</button>`;
    list.appendChild(div);
  });
}

function vecDrawOne(s, color) {
  vCtx.strokeStyle = color; vCtx.fillStyle = color; vCtx.lineWidth = 2;
  if (s.type === 'line') {
    const p1 = vecToPx(s.x1, s.y1), p2 = vecToPx(s.x2, s.y2);
    vCtx.beginPath(); vCtx.moveTo(p1.x, p1.y); vCtx.lineTo(p2.x, p2.y); vCtx.stroke();
  } else if (s.type === 'rect') {
    const p1 = vecToPx(s.x1, s.y2), p2 = vecToPx(s.x2, s.y1);
    vCtx.strokeRect(p1.x, p1.y, p2.x - p1.x, p2.y - p1.y);
  } else if (s.type === 'circle') {
    const c = vecToPx(s.cx, s.cy), { scale } = vecScale();
    vCtx.beginPath(); vCtx.arc(c.x, c.y, s.r * scale, 0, Math.PI * 2); vCtx.stroke();
  } else if (s.type === 'point') {
    const p = vecToPx(s.x, s.y);
    vCtx.beginPath(); vCtx.arc(p.x, p.y, 3.5, 0, Math.PI * 2); vCtx.fill();
  } else if (s.type === 'text') {
    const k = s.h / 6.0; let cx = s.x;
    for (const ch of s.text) {
      for (const poly of (VFONT[ch] || VFONT[' '])) {
        vCtx.beginPath();
        poly.forEach((pt, idx) => {
          const p = vecToPx(cx + pt[0] * k, s.y + pt[1] * k);
          if (idx === 0) vCtx.moveTo(p.x, p.y); else vCtx.lineTo(p.x, p.y);
        });
        vCtx.stroke();
      }
      cx += 5.2 * k;
    }
  }
}

function vecDraw() {
  const { bw, bh, pad, scale } = vecScale();
  vCtx.fillStyle = '#07090d'; vCtx.fillRect(0, 0, vCanvas.width, vCanvas.height);
  const step = parseFloat(document.getElementById('vecGridStep').value) || 5;
  vCtx.lineWidth = 1;
  for (let gx = 0; gx <= bw; gx += step) {
    const p = vecToPx(gx, 0);
    vCtx.strokeStyle = (gx % 10 === 0) ? '#1e293b' : '#111622';
    vCtx.beginPath(); vCtx.moveTo(p.x, pad); vCtx.lineTo(p.x, pad + bh * scale); vCtx.stroke();
  }
  for (let gy = 0; gy <= bh; gy += step) {
    const p = vecToPx(0, gy);
    vCtx.strokeStyle = (gy % 10 === 0) ? '#1e293b' : '#111622';
    vCtx.beginPath(); vCtx.moveTo(pad, p.y); vCtx.lineTo(pad + bw * scale, p.y); vCtx.stroke();
  }
  vCtx.strokeStyle = '#3b82f6'; vCtx.strokeRect(pad, pad, bw * scale, bh * scale);
  const z = vecToPx(0, 0); vCtx.fillStyle = '#ef4444';
  vCtx.beginPath(); vCtx.arc(z.x, z.y, 4, 0, Math.PI * 2); vCtx.fill();

  vShapes.forEach((s, i) => vecDrawOne(s, i === vSelIdx ? '#3b82f6' : '#10b981'));
  if (vDrawing && vStart && vCur) {
    if (vTool === 'line') vecDrawOne({ type: 'line', x1: vStart.x, y1: vStart.y, x2: vCur.x, y2: vCur.y }, '#f59e0b');
    if (vTool === 'rect') vecDrawOne({ type: 'rect', x1: Math.min(vStart.x, vCur.x), y1: Math.min(vStart.y, vCur.y), x2: Math.max(vStart.x, vCur.x), y2: Math.max(vStart.y, vCur.y) }, '#f59e0b');
    if (vTool === 'circle') vecDrawOne({ type: 'circle', cx: vStart.x, cy: vStart.y, r: +Math.hypot(vCur.x - vStart.x, vCur.y - vStart.y).toFixed(2) }, '#f59e0b');
  }
}

async function vecTransferToSender() {
  if (vShapes.length === 0) { alert('Нарисуйте хотя бы один элемент!'); return; }
  const feed = parseInt(document.getElementById('vecFeed').value) || 800;
  const power = parseInt(document.getElementById('vecPower').value) || 800;
  const passes = parseInt(document.getElementById('vecPasses').value) || 1;
  const name = document.getElementById('vecOutName').value.trim() || 'vector_cut.gcode';
  const lines = ['; Vector G-code generated by GRBL Laser Sender', 'G21', 'G90', 'G54', 'M4 S0'];

  for (let pass = 0; pass < passes; pass++) {
    for (const s of vShapes) {
      if (s.type === 'line') {
        lines.push(`G0 X${s.x1.toFixed(3)} Y${s.y1.toFixed(3)}`, `G1 X${s.x2.toFixed(3)} Y${s.y2.toFixed(3)} S${power} F${feed}`, 'G1 S0');
      } else if (s.type === 'rect') {
        lines.push(`G0 X${s.x1.toFixed(3)} Y${s.y1.toFixed(3)}`, `G1 X${s.x2.toFixed(3)} Y${s.y1.toFixed(3)} S${power} F${feed}`, `G1 X${s.x2.toFixed(3)} Y${s.y2.toFixed(3)} S${power} F${feed}`, `G1 X${s.x1.toFixed(3)} Y${s.y2.toFixed(3)} S${power} F${feed}`, `G1 X${s.x1.toFixed(3)} Y${s.y1.toFixed(3)} S${power} F${feed}`, 'G1 S0');
      } else if (s.type === 'circle') {
        const segs = Math.max(24, Math.round(2 * Math.PI * s.r * 3));
        for (let i = 0; i <= segs; i++) {
          const a = (i / segs) * Math.PI * 2;
          const px = (s.cx + s.r * Math.cos(a)).toFixed(3), py = (s.cy + s.r * Math.sin(a)).toFixed(3);
          lines.push(i === 0 ? `G0 X${px} Y${py}` : `G1 X${px} Y${py} S${power} F${feed}`);
        }
        lines.push('G1 S0');
      } else if (s.type === 'point') {
        lines.push(`G0 X${s.x.toFixed(3)} Y${s.y.toFixed(3)}`, `M3 S${power}`, 'G4 P0.35', 'M4 S0');
      } else if (s.type === 'text') {
        const k = s.h / 6.0; let cx = s.x;
        for (const ch of s.text) {
          for (const poly of (VFONT[ch] || VFONT[' '])) {
            poly.forEach((pt, idx) => {
              const px = (cx + pt[0] * k).toFixed(3), py = (s.y + pt[1] * k).toFixed(3);
              lines.push(idx === 0 ? `G0 X${px} Y${py}` : `G1 X${px} Y${py} S${power} F${feed}`);
            });
            lines.push('G1 S0');
          }
          cx += 5.2 * k;
        }
      }
    }
  }
  lines.push('M5', 'G0 X0 Y0');
  const content = lines.join('\n');

  await fetch('/api/save_generated', {
    method: 'POST', headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify({ name, content })
  });
  loadLibrary();
  handleFile(new File([new Blob([content])], name, { type: 'text/plain' }));
  switchTab('files');
}
