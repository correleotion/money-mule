import React, {useEffect, useRef, useState} from 'react';
import {Plus, Minus, Focus, LoaderCircle, ArrowUpRight, Info, Play, Pause} from 'lucide-react';
import {nodeRanges, nodeAddress, datasetBalls, bankTexels, parseLayout, vertexBanks, rotationMatrix, rotate, PERSPECTIVE_DISTANCE} from './allNodeLayout.js';

// One vertex per source node. Each node reads its bank's clump (centre + radius) from a texture:
// accounts fill the clump, the bank node is its centre, an entity sits in a shell around its primary bank.
// Membership (account -> bank) is real; where a clump sits inside its dataset ball is not graph structure.
const VERTEX = `#version 300 es
precision highp float;
precision highp int;
layout(location = 0) in int aBank;
uniform sampler2D uBanks;
uniform mat3 uRot;
uniform float uZoom;
uniform vec2 uPan;
uniform float uAspect;
uniform float uDpr;
uniform float uDist;
uniform vec3 uColor;
uniform float uAlpha;
uniform float uAlphaMul;
uniform float uSizeMul;
uniform int uMode;
uniform bool uPicking;
out vec4 vColor;
uint hash(uint v) { v ^= v >> 16; v *= 0x7feb352du; v ^= v >> 15; v *= 0x846ca68bu; return v ^ (v >> 16); }
float rnd(uint v) { return float(hash(v)) / 4294967295.0; }
void main() {
  uint id = uint(gl_VertexID);
  vec4 bank = texelFetch(uBanks, ivec2(aBank & 2047, aBank >> 11), 0);
  float cosT = rnd(id + 1u) * 2.0 - 1.0;
  float sinT = sqrt(max(0.0, 1.0 - cosT * cosT));
  float phi = rnd(id + 173891u) * 6.28318530718;
  float u3 = rnd(id + 99991u);
  float rad = uMode == 0 ? pow(u3, 0.3333333) * bank.w : (uMode == 1 ? bank.w * (1.1 + 0.6 * u3) : 0.0);
  vec3 p = uRot * (bank.xyz + vec3(sinT * cos(phi), cosT, sinT * sin(phi)) * rad);
  float persp = uDist / (uDist - p.z);
  vec2 xy = p.xy * persp * uZoom + uPan;
  gl_Position = vec4(xy.x * uAspect, xy.y, clamp(-p.z / 4.0, -0.99, 0.99), 1.0);
  float size = clamp(1.6 * persp * sqrt(uZoom) * uSizeMul, 1.0, 12.0);
  if (uPicking) {
    gl_PointSize = max(size, 3.0) * uDpr;
    uint code = id + 1u;
    vColor = vec4(float(code & 255u), float((code >> 8) & 255u), float((code >> 16) & 255u), 255.0) / 255.0;
  } else {
    gl_PointSize = size * uDpr;
    float fade = clamp(0.62 + 0.38 * p.z / 1.6, 0.3, 1.0);   // nearer = brighter
    vColor = vec4(uColor, min(1.0, uAlpha * uAlphaMul * fade));
  }
}`;
const FRAGMENT = `#version 300 es
precision highp float;
in vec4 vColor;
out vec4 color;
void main() { if (distance(gl_PointCoord, vec2(0.5)) > 0.5) discard; color = vColor; }`;
const COLORS = {Account: [.30, .64, 1.0], Entity: [.69, .55, 1.0], Bank: [.18, .88, .66]};
const CSS_COLORS = {Account: '#4da3ff', Entity: '#b18cff', Bank: '#2fe0a8'};
const HOME = {rx: -20, ry: 28, rz: 0};
const fmtNumber = n => new Intl.NumberFormat('en-US').format(n);

function compile(gl, type, source) {
  const shader = gl.createShader(type); gl.shaderSource(shader, source); gl.compileShader(shader);
  if (!gl.getShaderParameter(shader, gl.COMPILE_STATUS)) { const message = gl.getShaderInfoLog(shader); gl.deleteShader(shader); throw new Error(message); }
  return shader;
}
const wrap180 = value => ((value + 540) % 360) - 180;

export default function AllNodesCanvas({catalog, onExplore, onSelect}) {
  const canvasRef = useRef(null), controls = useRef(null), labelRefs = useRef([]), viewport = useRef(null);
  const [error, setError] = useState(''), [selected, setSelected] = useState(null), [busy, setBusy] = useState(false);
  const [zoom, setZoom] = useState(100), [drawn, setDrawn] = useState(0), [angles, setAngles] = useState(HOME);
  const [auto, setAuto] = useState(false), [clusters, setClusters] = useState([]), [layouts, setLayouts] = useState(null);
  const callbacks = useRef({onExplore, onSelect}); callbacks.current = {onExplore, onSelect};

  useEffect(() => {   // real account -> bank membership for every available dataset
    if (!catalog) return;
    const controller = new AbortController(); setLayouts(null); setError('');
    Promise.all(catalog.datasets.filter(d => d.available).map(async d => {
      const response = await fetch(`/api/layout?dataset=${encodeURIComponent(d.dataset)}`, {signal: controller.signal});
      if (!response.ok) { let message = 'โหลดผังธนาคารไม่สำเร็จ'; try { message = (await response.json()).error || message; } catch { /* keep default */ } throw Error(message); }
      return [d.dataset, parseLayout(await response.arrayBuffer(), {accounts: d.Account, entities: d.Entity, banks: d.Bank})];
    })).then(entries => setLayouts(Object.fromEntries(entries))).catch(e => { if (e.name !== 'AbortError') setError(e.message); });
    return () => controller.abort();
  }, [catalog]);

  useEffect(() => {
    if (!catalog || !layouts || !canvasRef.current) return;
    const ranges = nodeRanges(catalog), balls = datasetBalls(catalog), total = ranges.reduce((s, r) => s + r.count, 0);
    setClusters(balls);
    if (total > 16777214) { setError('จำนวนโหนดเกินช่วงรหัสเลือกของ renderer นี้'); return; }
    const canvas = canvasRef.current, gl = canvas.getContext('webgl2', {antialias: false, alpha: false, preserveDrawingBuffer: false});
    if (!gl) { setError('อุปกรณ์นี้เปิด WebGL 2 ไม่ได้ จึงยังวาดทุกโหนดพร้อมกันไม่ได้ กรุณาใช้ Chrome ที่เปิด hardware acceleration'); return; }
    let program, vertex, fragment, frame, texture, depth, vao, vbo, bankTexture, observer, raf = 0, drag = null, requestController = null, spin = 0;
    const view = {...HOME, zoom: 1, x: 0, y: 0, auto: false};
    try {
      vertex = compile(gl, gl.VERTEX_SHADER, VERTEX); fragment = compile(gl, gl.FRAGMENT_SHADER, FRAGMENT);
      program = gl.createProgram(); gl.attachShader(program, vertex); gl.attachShader(program, fragment); gl.linkProgram(program);
      if (!gl.getProgramParameter(program, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(program));
      const names = ['uBanks', 'uRot', 'uZoom', 'uPan', 'uAspect', 'uDpr', 'uDist', 'uColor', 'uAlpha', 'uAlphaMul', 'uSizeMul', 'uMode', 'uPicking'];
      const uniforms = Object.fromEntries(names.map(name => [name, gl.getUniformLocation(program, name)]));
      frame = gl.createFramebuffer(); texture = gl.createTexture(); depth = gl.createRenderbuffer();
      // Bank attribute (one int per vertex) and bank clump texture (RGBA32F: centre xyz + radius).
      const {banks, offsets, totalBanks} = vertexBanks(ranges, layouts);
      const textureWidth = 2048, textureRows = Math.max(1, Math.ceil(totalBanks / textureWidth)), texels = new Float32Array(textureWidth * textureRows * 4);
      balls.forEach((ball, index) => texels.set(bankTexels(layouts[ball.dataset].counts, ball, index), offsets[ball.dataset] * 4));
      vao = gl.createVertexArray(); gl.bindVertexArray(vao); vbo = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, vbo);
      gl.bufferData(gl.ARRAY_BUFFER, banks, gl.STATIC_DRAW); gl.enableVertexAttribArray(0); gl.vertexAttribIPointer(0, 1, gl.INT, 0, 0);
      bankTexture = gl.createTexture(); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, bankTexture);
      gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA32F, textureWidth, textureRows, 0, gl.RGBA, gl.FLOAT, texels);
      for (const [pname, value] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, pname, value);
      gl.activeTexture(gl.TEXTURE0);

      function draw(picking) {
        const {glColumnMajor} = rotationMatrix(view.rx, view.ry, view.rz);
        gl.bindFramebuffer(gl.FRAMEBUFFER, picking ? frame : null); gl.viewport(0, 0, canvas.width, canvas.height);
        if (picking) { gl.disable(gl.BLEND); gl.disable(gl.DITHER); gl.enable(gl.DEPTH_TEST); gl.depthFunc(gl.LESS); gl.clearColor(0, 0, 0, 0); }
        else { gl.disable(gl.DEPTH_TEST); gl.enable(gl.BLEND); gl.enable(gl.DITHER); gl.blendFunc(gl.SRC_ALPHA, gl.ONE); gl.clearColor(.0196, .0353, .0706, 1); }
        gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT); gl.useProgram(program);
        gl.uniformMatrix3fv(uniforms.uRot, false, glColumnMajor);
        gl.uniform1f(uniforms.uZoom, view.zoom); gl.uniform2f(uniforms.uPan, view.x, view.y);
        gl.uniform1f(uniforms.uAspect, canvas.height / canvas.width); gl.uniform1f(uniforms.uDpr, Math.min(devicePixelRatio || 1, 2));
        gl.uniform1f(uniforms.uDist, PERSPECTIVE_DISTANCE); gl.uniform1f(uniforms.uAlpha, Math.min(.7, .0042 * view.zoom)); gl.uniform1i(uniforms.uPicking, picking ? 1 : 0);
        gl.bindVertexArray(vao); gl.activeTexture(gl.TEXTURE1); gl.bindTexture(gl.TEXTURE_2D, bankTexture); gl.activeTexture(gl.TEXTURE0); gl.uniform1i(uniforms.uBanks, 1);
        for (const range of ranges) {
          const mode = {Account: 0, Entity: 1, Bank: 2}[range.kind];
          gl.uniform3fv(uniforms.uColor, COLORS[range.kind]); gl.uniform1i(uniforms.uMode, mode);
          gl.uniform1f(uniforms.uSizeMul, mode === 2 ? 2.4 : 1); gl.uniform1f(uniforms.uAlphaMul, mode === 2 ? 9 : 1);
          gl.drawArrays(gl.POINTS, range.start, range.count);
        }
        gl.bindFramebuffer(gl.FRAMEBUFFER, null);
      }
      function placeLabels() {   // same projection as the vertex shader, applied to cluster centres
        const rect = canvas.getBoundingClientRect(), {rows} = rotationMatrix(view.rx, view.ry, view.rz), aspect = rect.height / rect.width;
        balls.forEach((cluster, i) => {
          const element = labelRefs.current[i]; if (!element) return;
          const p = rotate(rows, cluster.center), persp = PERSPECTIVE_DISTANCE / (PERSPECTIVE_DISTANCE - p[2]);
          const sx = ((p[0] * persp * view.zoom + view.x) * aspect * .5 + .5) * rect.width;
          const sy = (.5 - (p[1] * persp * view.zoom + view.y) * .5) * rect.height;
          element.style.transform = `translate(${sx.toFixed(1)}px, ${sy.toFixed(1)}px) translate(-50%, -50%)`;
          element.style.opacity = String(Math.max(.25, Math.min(1, .65 + .35 * p[2] / 1.6)));
          element.style.display = view.zoom > 28 ? 'none' : '';
        });
      }
      function render() { draw(false); placeLabels(); setZoom(Math.round(view.zoom * 100)); setAngles({rx: Math.round(view.rx), ry: Math.round(view.ry), rz: Math.round(view.rz)}); }
      function schedule() { cancelAnimationFrame(raf); raf = requestAnimationFrame(render); }
      function tick() { if (!view.auto) return; view.ry = wrap180(view.ry + .35); render(); spin = requestAnimationFrame(tick); }
      function resize() {
        const rect = canvas.getBoundingClientRect(), dpr = Math.min(devicePixelRatio || 1, 2);
        canvas.width = Math.max(1, Math.round(rect.width * dpr)); canvas.height = Math.max(1, Math.round(rect.height * dpr));
        gl.bindTexture(gl.TEXTURE_2D, texture); gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA, canvas.width, canvas.height, 0, gl.RGBA, gl.UNSIGNED_BYTE, null);
        for (const [pname, value] of [[gl.TEXTURE_MIN_FILTER, gl.NEAREST], [gl.TEXTURE_MAG_FILTER, gl.NEAREST], [gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE], [gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE]]) gl.texParameteri(gl.TEXTURE_2D, pname, value);
        gl.bindRenderbuffer(gl.RENDERBUFFER, depth); gl.renderbufferStorage(gl.RENDERBUFFER, gl.DEPTH_COMPONENT16, canvas.width, canvas.height);
        gl.bindFramebuffer(gl.FRAMEBUFFER, frame); gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0, gl.TEXTURE_2D, texture, 0);
        gl.framebufferRenderbuffer(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.RENDERBUFFER, depth);
        if (gl.checkFramebufferStatus(gl.FRAMEBUFFER) !== gl.FRAMEBUFFER_COMPLETE) throw new Error('WebGL picking buffer unavailable');
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); schedule();
      }
      function scale(factor, px, py) {
        const rect = canvas.getBoundingClientRect(), aspect = rect.height / rect.width;
        const ux = ((px ?? rect.width / 2) / rect.width * 2 - 1) / aspect, uy = 1 - (py ?? rect.height / 2) / rect.height * 2;
        const next = Math.max(.5, Math.min(600, view.zoom * factor)), ratio = next / view.zoom;
        view.x = ux - (ux - view.x) * ratio; view.y = uy - (uy - view.y) * ratio; view.zoom = next; schedule();
      }
      const stopSpin = () => { if (view.auto) { view.auto = false; setAuto(false); } };
      function wheel(event) { event.preventDefault(); const rect = canvas.getBoundingClientRect(); scale(Math.exp(-event.deltaY * .0015), event.clientX - rect.left, event.clientY - rect.top); }
      function down(event) {
        event.preventDefault(); canvas.setPointerCapture(event.pointerId); canvas.focus(); stopSpin();
        drag = {x: event.clientX, y: event.clientY, originX: event.clientX, originY: event.clientY, moved: false, mode: event.altKey ? 'pan' : (event.shiftKey || event.button === 2) ? 'roll' : 'orbit'};
      }
      function move(event) {
        if (!drag) return; const rect = canvas.getBoundingClientRect(), dx = event.clientX - drag.x, dy = event.clientY - drag.y;
        if (drag.mode === 'pan') { view.x += dx / rect.width * 2 / (rect.height / rect.width); view.y -= dy / rect.height * 2; }
        else if (drag.mode === 'roll') view.rz = wrap180(view.rz + dx * .4);
        else { view.ry = wrap180(view.ry + dx * .4); view.rx = Math.max(-180, Math.min(180, view.rx + dy * .4)); }
        drag.moved ||= Math.hypot(event.clientX - drag.originX, event.clientY - drag.originY) > 4; drag.x = event.clientX; drag.y = event.clientY; schedule();
      }
      async function up(event) {
        if (!drag) return; const moved = drag.moved; drag = null; if (moved) return;
        const rect = canvas.getBoundingClientRect(), pixel = new Uint8Array(4); draw(true); gl.bindFramebuffer(gl.FRAMEBUFFER, frame);
        gl.readPixels(Math.min(canvas.width - 1, Math.max(0, Math.floor((event.clientX - rect.left) * canvas.width / rect.width))),
          Math.min(canvas.height - 1, Math.max(0, Math.floor((rect.bottom - event.clientY) * canvas.height / rect.height))), 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, pixel);
        gl.bindFramebuffer(gl.FRAMEBUFFER, null); draw(false);
        const index = pixel[0] + pixel[1] * 256 + pixel[2] * 65536 - 1, address = nodeAddress(ranges, index); if (!address) return;
        requestController?.abort(); requestController = new AbortController(); const active = requestController; setBusy(true); setSelected(null);
        try {
          const response = await fetch(`/api/node-at?dataset=${encodeURIComponent(address.dataset)}&kind=${address.kind}&ordinal=${address.ordinal}`, {signal: active.signal});
          const data = await response.json(); if (!response.ok) throw Error(data.error);
          setSelected(data); callbacks.current.onSelect?.(data);
        } catch (e) { if (e.name !== 'AbortError') setError(e.message); }
        finally { if (active === requestController && !active.signal.aborted) setBusy(false); }
      }
      function key(event) {
        const handled = ['+', '=', '-', 'Home', 'ArrowLeft', 'ArrowRight', 'ArrowUp', 'ArrowDown'].includes(event.key); if (handled) event.preventDefault();
        if (event.key === '+' || event.key === '=') scale(1.5); if (event.key === '-') scale(1 / 1.5);
        if (event.key === 'Home') { Object.assign(view, HOME, {zoom: 1, x: 0, y: 0}); schedule(); }
        if (event.key === 'ArrowLeft') view.ry = wrap180(view.ry - 5); if (event.key === 'ArrowRight') view.ry = wrap180(view.ry + 5);
        if (event.key === 'ArrowUp') view.rx = Math.max(-180, view.rx - 5); if (event.key === 'ArrowDown') view.rx = Math.min(180, view.rx + 5);
        if (event.key.startsWith('Arrow')) schedule();
      }
      const noMenu = event => event.preventDefault();
      function lost(event) { event.preventDefault(); setError('WebGL context ถูกหยุด กรุณารีเฟรชหน้าเว็บ'); }
      observer = new ResizeObserver(resize); observer.observe(canvas); resize(); render();
      if (gl.getError() !== gl.NO_ERROR) throw Error('WebGL could not submit the complete node inventory'); setDrawn(total); setError('');
      canvas.addEventListener('wheel', wheel, {passive: false}); canvas.addEventListener('pointerdown', down); canvas.addEventListener('pointermove', move);
      canvas.addEventListener('pointerup', up); canvas.addEventListener('pointercancel', () => { drag = null; }); canvas.addEventListener('keydown', key);
      canvas.addEventListener('contextmenu', noMenu); canvas.addEventListener('webglcontextlost', lost);
      controls.current = {
        zoomIn: () => scale(1.8), zoomOut: () => scale(1 / 1.8),
        reset: () => { Object.assign(view, HOME, {zoom: 1, x: 0, y: 0}); schedule(); },
        setAngle: (axis, value) => { view[axis] = wrap180(value); schedule(); },
        preset: (rx, ry, rz = 0) => { view.rx = rx; view.ry = ry; view.rz = rz; schedule(); },
        toggleAuto: () => { view.auto = !view.auto; setAuto(view.auto); cancelAnimationFrame(spin); if (view.auto) spin = requestAnimationFrame(tick); },
      };
      return () => {
        requestController?.abort(); observer.disconnect(); cancelAnimationFrame(raf); cancelAnimationFrame(spin); view.auto = false;
        canvas.removeEventListener('wheel', wheel); canvas.removeEventListener('pointerdown', down); canvas.removeEventListener('pointermove', move);
        canvas.removeEventListener('pointerup', up); canvas.removeEventListener('keydown', key); canvas.removeEventListener('contextmenu', noMenu); canvas.removeEventListener('webglcontextlost', lost);
        gl.deleteTexture(texture); gl.deleteTexture(bankTexture); gl.deleteBuffer(vbo); gl.deleteVertexArray(vao); gl.deleteRenderbuffer(depth); gl.deleteFramebuffer(frame); gl.deleteProgram(program); gl.deleteShader(vertex); gl.deleteShader(fragment); controls.current = null;
      };
    } catch (e) {
      setError(e.message); observer?.disconnect();
      if (program) gl.deleteProgram(program); if (vertex) gl.deleteShader(vertex); if (fragment) gl.deleteShader(fragment);
      if (frame) gl.deleteFramebuffer(frame); if (texture) gl.deleteTexture(texture); if (bankTexture) gl.deleteTexture(bankTexture); if (vbo) gl.deleteBuffer(vbo); if (vao) gl.deleteVertexArray(vao); if (depth) gl.deleteRenderbuffer(depth);
    }
  }, [catalog, layouts]);

  // Axis gizmo: rotated unit vectors, same rotation as the scene.
  const {rows} = rotationMatrix(angles.rx, angles.ry, angles.rz);
  const axes = [['X', [1, 0, 0], '#ff7a8a', 'ชุดข้อมูล'], ['Y', [0, 1, 0], '#7dff9d', 'Entity→Account→Bank'], ['Z', [0, 0, 1], '#6db8ff', 'ความลึก']].map(([name, v, color, hint]) => {
    const p = rotate(rows, v); return {name, color, hint, x: 40 + p[0] * 30, y: 40 - p[1] * 30, depth: p[2]};
  });
  return <section className="all-nodes-panel">
    <header className="all-nodes-header"><div><h2>โหนดทั้งหมดในระบบ · มุมมอง 3 มิติ</h2><p>1 จุด = 1 โหนดต้นทาง · วาดครบ {fmtNumber(drawn)} โหนด · ไม่มีโหนดกลุ่ม / ไม่สุ่มตัดตัวอย่าง</p></div>
      <div className="all-nodes-types"><span><i style={{background: CSS_COLORS.Account, color: CSS_COLORS.Account}}/>Account</span><span><i style={{background: CSS_COLORS.Entity, color: CSS_COLORS.Entity}}/>Entity</span><span><i style={{background: CSS_COLORS.Bank, color: CSS_COLORS.Bank}}/>Bank</span></div></header>
    <div className="all-nodes-viewport" ref={viewport}>
      <canvas ref={canvasRef} tabIndex={0} role="img" aria-label="โหนดต้นทางทั้งหมดแบบ 3 มิติ ลากเพื่อหมุน Shift ลากเพื่อหมุนแกน Z ล้อเมาส์เพื่อซูม คลิกจุดเพื่อดูโหนดจริง หรือใช้แถบเลื่อน X Y Z"/>
      <div className="cluster-labels" aria-hidden="true">{clusters.map((ball, i) => <span key={ball.dataset} className="cluster-label" ref={element => { labelRefs.current[i] = element; }}><b>{ball.dataset}</b> {fmtNumber(ball.accounts)} บัญชี · {fmtNumber(ball.banks)} ธนาคาร</span>)}</div>
      <div className="all-nodes-help">ลาก = หมุน X/Y · Shift+ลาก = หมุน Z · Alt+ลาก = เลื่อน · ล้อเมาส์ = ซูม · คลิกจุด = ดูโหนดจริง</div>
      <div className="rotation-panel" role="group" aria-label="หมุนมุมมองตามแกน">
        <svg className="axis-gizmo" viewBox="0 0 80 80" aria-hidden="true">{[...axes].sort((a, b) => a.depth - b.depth).map(a => <g key={a.name}><line x1="40" y1="40" x2={a.x} y2={a.y} stroke={a.color} strokeWidth="2" strokeLinecap="round" opacity={.55 + .45 * (a.depth + 1) / 2}/><text x={a.x + (a.x >= 40 ? 3 : -9)} y={a.y + 3} fill={a.color} fontSize="10" fontWeight="700">{a.name}</text></g>)}</svg>
        {[['rx', 'X'], ['ry', 'Y'], ['rz', 'Z']].map(([axis, name]) => <label key={axis}><span>{name}</span><input type="range" min="-180" max="180" step="1" value={angles[axis]} onChange={event => controls.current?.setAngle(axis, Number(event.target.value))} aria-label={`หมุนรอบแกน ${name}`}/><output>{angles[axis]}°</output></label>)}
        <div className="rotation-presets"><button onClick={() => controls.current?.preset(0, 0)}>หน้า</button><button onClick={() => controls.current?.preset(90, 0)}>บน</button><button onClick={() => controls.current?.preset(0, 90)}>ข้าง</button><button onClick={() => controls.current?.reset()}>รีเซ็ต</button>
          <button className={auto ? 'on' : ''} aria-pressed={auto} onClick={() => controls.current?.toggleAuto()}>{auto ? <Pause size={12}/> : <Play size={12}/>}หมุนเอง</button></div>
      </div>
      <div className="zoom-controls"><button aria-label="ซูมโหนดทั้งหมดเข้า" onClick={() => controls.current?.zoomIn()}><Plus size={17}/></button><span>{zoom}%</span><button aria-label="ซูมโหนดทั้งหมดออก" onClick={() => controls.current?.zoomOut()}><Minus size={17}/></button><button aria-label="แสดงโหนดทั้งหมดพอดีจอ" onClick={() => controls.current?.reset()}><Focus size={17}/></button></div>
      {catalog && !layouts && !error && <div className="point-inspector"><LoaderCircle className="spin" size={17}/> กำลังเตรียมผังธนาคาร…</div>}
      {busy && <div className="point-inspector"><LoaderCircle className="spin" size={17}/> กำลังอ่านข้อมูลโหนด…</div>}
      {selected && <div className="point-inspector"><b>{selected.kind} · {selected.label}</b><span>{selected.dataset}{selected.bank ? ` · Bank ${selected.bank}` : ''}</span>{selected.name && <span>{selected.name}</span>}{selected.kind === 'Account' && <button className="primary-button" onClick={() => callbacks.current.onExplore(selected.dataset, selected.account, selected.bank)}>เปิดเครือข่ายบัญชี<ArrowUpRight size={15}/></button>}</div>}
      {error && <div className="system-error all-nodes-error"><Info size={18}/><span>{error}</span></div>}
    </div>
    <footer>การจัดวาง: 1 ก้อนเล็ก = 1 ธนาคาร · จุดสีเขียวสว่างตรงกลางคือธนาคาร · จุดสีน้ำเงินรอบๆ คือบัญชีที่เปิดที่ธนาคารนั้น (ข้อมูลจริง) · จุดสีม่วงคือเจ้าของบัญชีที่วางไว้ใกล้ธนาคารที่เขามีบัญชีมากที่สุด (32–38% ของเจ้าของมีบัญชีหลายธนาคาร จึงแสดงเพียงธนาคารเดียวต่อรายในภาพนี้) · ชุดข้อมูลแยกเป็นลูกบอลตามแกน X · ตำแหน่งของแต่ละธนาคารภายในลูกบอลเป็นการกระจายคงที่ ไม่ใช่ community หรือโครงสร้างกราฟ และไม่ใช่ระดับความเสี่ยง · เส้นความสัมพันธ์จริงเปิดดูเมื่อเลือกบัญชี</footer>
  </section>;
}
