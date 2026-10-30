import React, {useEffect, useRef, useState} from 'react';
import {Plus, Minus, Focus, LoaderCircle, ArrowUpRight, Info} from 'lucide-react';
import {nodeRanges, nodeAddress} from './allNodeLayout.js';

const VERTEX = `#version 300 es
precision highp float;
precision highp int;
uniform float uZoom;
uniform vec2 uPan;
uniform float uAspect;
uniform float uDpr;
uniform vec3 uColor;
uniform bool uPicking;
out vec4 vColor;
uint hash(uint v) { v ^= v >> 16; v *= 0x7feb352du; v ^= v >> 15; v *= 0x846ca68bu; return v ^ (v >> 16); }
void main() {
  uint id=uint(gl_VertexID);
  float angle=float(hash(id+1u))/4294967295.0*6.28318530718;
  float radius=sqrt(float(hash(id+173891u))/4294967295.0)*0.91;
  vec2 position=vec2(cos(angle),sin(angle))*radius;
  vec2 screen=position*uZoom+uPan;
  gl_Position=vec4(screen.x*uAspect,screen.y,0.0,1.0);
  gl_PointSize=clamp(sqrt(uZoom)*0.9,1.0,7.0)*uDpr;
  if(uPicking){ uint code=id+1u; vColor=vec4(float(code&255u),float((code>>8)&255u),float((code>>16)&255u),255.0)/255.0; }
  else { vColor=vec4(uColor,0.72); }
}`;
const FRAGMENT = `#version 300 es
precision highp float;
in vec4 vColor;
out vec4 color;
void main(){ if(distance(gl_PointCoord,vec2(0.5))>0.5) discard; color=vColor; }`;
const COLORS = {Account:[.18,.39,.62], Entity:[.55,.39,.68], Bank:[.18,.57,.45]};

function compile(gl,type,source) {
  const shader=gl.createShader(type);gl.shaderSource(shader,source);gl.compileShader(shader);
  if(!gl.getShaderParameter(shader,gl.COMPILE_STATUS)){const message=gl.getShaderInfoLog(shader);gl.deleteShader(shader);throw new Error(message);}
  return shader;
}

export default function AllNodesCanvas({catalog,onExplore,onSelect}) {
  const canvasRef=useRef(null),controls=useRef(null),[error,setError]=useState(''),[selected,setSelected]=useState(null),[busy,setBusy]=useState(false),[zoom,setZoom]=useState(100),[drawn,setDrawn]=useState(0);
  const callbacks=useRef({onExplore,onSelect});callbacks.current={onExplore,onSelect};
  useEffect(()=>{
    if(!catalog||!canvasRef.current)return;
    const ranges=nodeRanges(catalog),total=ranges.reduce((s,r)=>s+r.count,0);
    if(total>16777214){setError('จำนวนโหนดเกินช่วงรหัสเลือกของ renderer นี้');return;}
    const canvas=canvasRef.current,gl=canvas.getContext('webgl2',{antialias:false,alpha:false,preserveDrawingBuffer:false});
    if(!gl){setError('อุปกรณ์นี้เปิด WebGL 2 ไม่ได้ จึงยังวาดทุกโหนดพร้อมกันไม่ได้ กรุณาใช้ Chrome ที่เปิด hardware acceleration');return;}
    let program,vertex,fragment,frame,texture,observer,raf=0,drag=null,requestController=null;
    let view={zoom:1,x:0,y:0};
    try {
      vertex=compile(gl,gl.VERTEX_SHADER,VERTEX);fragment=compile(gl,gl.FRAGMENT_SHADER,FRAGMENT);
      program=gl.createProgram();gl.attachShader(program,vertex);gl.attachShader(program,fragment);gl.linkProgram(program);
      if(!gl.getProgramParameter(program,gl.LINK_STATUS))throw new Error(gl.getProgramInfoLog(program));
      const uniforms=Object.fromEntries(['uZoom','uPan','uAspect','uDpr','uColor','uPicking'].map(name=>[name,gl.getUniformLocation(program,name)]));
      frame=gl.createFramebuffer();texture=gl.createTexture();
      function render(picking=false) {
        gl.bindFramebuffer(gl.FRAMEBUFFER,picking?frame:null);gl.viewport(0,0,canvas.width,canvas.height);
        if(picking){gl.disable(gl.BLEND);gl.disable(gl.DITHER);gl.clearColor(0,0,0,0);}else{gl.enable(gl.BLEND);gl.enable(gl.DITHER);gl.blendFunc(gl.SRC_ALPHA,gl.ONE_MINUS_SRC_ALPHA);gl.clearColor(1,1,1,1);}
        gl.clear(gl.COLOR_BUFFER_BIT);gl.useProgram(program);
        gl.uniform1f(uniforms.uZoom,view.zoom);gl.uniform2f(uniforms.uPan,view.x,view.y);
        gl.uniform1f(uniforms.uAspect,canvas.height/canvas.width);gl.uniform1f(uniforms.uDpr,Math.min(devicePixelRatio||1,2));gl.uniform1i(uniforms.uPicking,picking?1:0);
        for(const range of ranges){gl.uniform3fv(uniforms.uColor,COLORS[range.kind]);gl.drawArrays(gl.POINTS,range.start,range.count);}
        gl.bindFramebuffer(gl.FRAMEBUFFER,null);
      }
      function schedule(){cancelAnimationFrame(raf);raf=requestAnimationFrame(()=>{render();setZoom(Math.round(view.zoom*100));});}
      function resize(){const rect=canvas.getBoundingClientRect(),dpr=Math.min(devicePixelRatio||1,2);canvas.width=Math.max(1,Math.round(rect.width*dpr));canvas.height=Math.max(1,Math.round(rect.height*dpr));
        gl.bindTexture(gl.TEXTURE_2D,texture);gl.texImage2D(gl.TEXTURE_2D,0,gl.RGBA,canvas.width,canvas.height,0,gl.RGBA,gl.UNSIGNED_BYTE,null);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MIN_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_MAG_FILTER,gl.NEAREST);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_S,gl.CLAMP_TO_EDGE);gl.texParameteri(gl.TEXTURE_2D,gl.TEXTURE_WRAP_T,gl.CLAMP_TO_EDGE);
        gl.bindFramebuffer(gl.FRAMEBUFFER,frame);gl.framebufferTexture2D(gl.FRAMEBUFFER,gl.COLOR_ATTACHMENT0,gl.TEXTURE_2D,texture,0);
        if(gl.checkFramebufferStatus(gl.FRAMEBUFFER)!==gl.FRAMEBUFFER_COMPLETE)throw new Error('WebGL picking buffer unavailable');gl.bindFramebuffer(gl.FRAMEBUFFER,null);schedule();}
      function scale(factor,px,py){const rect=canvas.getBoundingClientRect(),x=(px??rect.width/2)-rect.width/2,y=rect.height/2-(py??rect.height/2);const next=Math.max(1,Math.min(1024,view.zoom*factor)),ratio=next/view.zoom;view.x=(2*x/rect.height)-(2*x/rect.height-view.x)*ratio;view.y=(2*y/rect.height)-(2*y/rect.height-view.y)*ratio;view.zoom=next;schedule();}
      function wheel(event){event.preventDefault();const rect=canvas.getBoundingClientRect();scale(Math.exp(-event.deltaY*.0015),event.clientX-rect.left,event.clientY-rect.top);}
      function down(event){canvas.setPointerCapture(event.pointerId);drag={x:event.clientX,y:event.clientY,originX:event.clientX,originY:event.clientY,moved:false};}
      function move(event){if(!drag)return;const h=canvas.getBoundingClientRect().height;const dx=event.clientX-drag.x,dy=event.clientY-drag.y;view.x+=2*dx/h;view.y-=2*dy/h;drag.moved ||= Math.hypot(event.clientX-drag.originX,event.clientY-drag.originY)>4;drag.x=event.clientX;drag.y=event.clientY;schedule();}
      async function up(event){if(!drag)return;const moved=drag.moved;drag=null;if(moved)return;
        const rect=canvas.getBoundingClientRect(),pixel=new Uint8Array(4);render(true);gl.bindFramebuffer(gl.FRAMEBUFFER,frame);gl.readPixels(Math.min(canvas.width-1,Math.max(0,Math.floor((event.clientX-rect.left)*canvas.width/rect.width))),Math.min(canvas.height-1,Math.max(0,Math.floor((rect.bottom-event.clientY)*canvas.height/rect.height))),1,1,gl.RGBA,gl.UNSIGNED_BYTE,pixel);gl.bindFramebuffer(gl.FRAMEBUFFER,null);render();
        const index=pixel[0]+pixel[1]*256+pixel[2]*65536-1,address=nodeAddress(ranges,index);if(!address)return;
        requestController?.abort();requestController=new AbortController();const activeRequest=requestController;setBusy(true);setSelected(null);
        try{const response=await fetch(`/api/node-at?dataset=${encodeURIComponent(address.dataset)}&kind=${address.kind}&ordinal=${address.ordinal}`,{signal:activeRequest.signal});const data=await response.json();if(!response.ok)throw Error(data.error);setSelected(data);callbacks.current.onSelect?.(data);}catch(e){if(e.name!=='AbortError')setError(e.message);}finally{if(activeRequest===requestController&&!activeRequest.signal.aborted)setBusy(false);}}
      function key(event){if(['+','=','-','Home','ArrowLeft','ArrowRight','ArrowUp','ArrowDown'].includes(event.key))event.preventDefault();if(event.key==='+'||event.key==='=')scale(1.5);if(event.key==='-')scale(1/1.5);if(event.key==='Home'){view={zoom:1,x:0,y:0};schedule();}if(event.key==='ArrowLeft')view.x+=.15;if(event.key==='ArrowRight')view.x-=.15;if(event.key==='ArrowUp')view.y-=.15;if(event.key==='ArrowDown')view.y+=.15;if(event.key.startsWith('Arrow'))schedule();}
      function cancel(){drag=null;}
      function lost(event){event.preventDefault();setError('WebGL context ถูกหยุด กรุณารีเฟรชหน้าเว็บ');}
      observer=new ResizeObserver(resize);observer.observe(canvas);resize();render();
      if(gl.getError()!==gl.NO_ERROR)throw Error('WebGL could not submit the complete node inventory');setDrawn(total);setError('');
      canvas.addEventListener('wheel',wheel,{passive:false});canvas.addEventListener('pointerdown',down);canvas.addEventListener('pointermove',move);canvas.addEventListener('pointerup',up);canvas.addEventListener('pointercancel',cancel);canvas.addEventListener('keydown',key);canvas.addEventListener('webglcontextlost',lost);
      controls.current={zoomIn:()=>scale(1.8),zoomOut:()=>scale(1/1.8),reset:()=>{view={zoom:1,x:0,y:0};schedule();}};
      return()=>{requestController?.abort();observer.disconnect();cancelAnimationFrame(raf);canvas.removeEventListener('wheel',wheel);canvas.removeEventListener('pointerdown',down);canvas.removeEventListener('pointermove',move);canvas.removeEventListener('pointerup',up);canvas.removeEventListener('pointercancel',cancel);canvas.removeEventListener('keydown',key);canvas.removeEventListener('webglcontextlost',lost);gl.deleteTexture(texture);gl.deleteFramebuffer(frame);gl.deleteProgram(program);gl.deleteShader(vertex);gl.deleteShader(fragment);controls.current=null;};
    } catch(e){setError(e.message);observer?.disconnect();if(program)gl.deleteProgram(program);if(vertex)gl.deleteShader(vertex);if(fragment)gl.deleteShader(fragment);if(frame)gl.deleteFramebuffer(frame);if(texture)gl.deleteTexture(texture);}
  },[catalog]);
  return <section className="all-nodes-panel"><header className="all-nodes-header"><div><h2>โหนดทั้งหมดในระบบ</h2><p>1 จุด = 1 โหนดต้นทาง · วาดครบ {new Intl.NumberFormat('en-US').format(drawn)} โหนด · ไม่มีโหนดกลุ่ม / ไม่สุ่มตัดตัวอย่าง</p></div><div className="all-nodes-types"><span><i style={{background:'#2e639e'}}/>Account</span><span><i style={{background:'#8c64ad'}}/>Entity</span><span><i style={{background:'#2e9173'}}/>Bank</span></div></header><div className="all-nodes-viewport"><canvas ref={canvasRef} tabIndex={0} role="img" aria-label="โหนดต้นทางทั้งหมด ใช้ล้อเมาส์ซูม ลากเพื่อเลื่อน หรือค้นหารายตัวจากทะเบียน"/><div className="all-nodes-help">ซูมเพื่อแยกจุด · ลากเพื่อเลื่อน · คลิกจุดเพื่อดูโหนดจริง</div><div className="zoom-controls"><button aria-label="ซูมโหนดทั้งหมดเข้า" onClick={()=>controls.current?.zoomIn()}><Plus size={17}/></button><span>{zoom}%</span><button aria-label="ซูมโหนดทั้งหมดออก" onClick={()=>controls.current?.zoomOut()}><Minus size={17}/></button><button aria-label="แสดงโหนดทั้งหมดพอดีจอ" onClick={()=>controls.current?.reset()}><Focus size={17}/></button></div>{busy&&<div className="point-inspector"><LoaderCircle className="spin" size={17}/> กำลังอ่านข้อมูลโหนด…</div>}{selected&&<div className="point-inspector"><b>{selected.kind} · {selected.label}</b><span>{selected.dataset}{selected.bank?` · Bank ${selected.bank}`:''}</span>{selected.name&&<span>{selected.name}</span>}{selected.kind==='Account'&&<button className="primary-button" onClick={()=>callbacks.current.onExplore(selected.dataset,selected.account,selected.bank)}>เปิดเครือข่ายบัญชี<ArrowUpRight size={15}/></button>}</div>}{error&&<div className="system-error all-nodes-error"><Info size={18}/><span>{error}</span></div>}</div><footer>ตำแหน่งใช้กระจายโหนดเพื่อสำรวจทะเบียน ไม่ใช่ community หรือระดับความเสี่ยง จุดอาจทับกันเมื่อซูมออกเพราะจำนวนโหนดมากกว่าพิกเซล เส้นความสัมพันธ์เปิดดูเมื่อเลือกบัญชี</footer></section>;
}
