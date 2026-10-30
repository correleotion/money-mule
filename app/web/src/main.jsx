import React, {useEffect, useRef, useState} from 'react';
import {createRoot} from 'react-dom/client';
import cytoscape from 'cytoscape';
import {Network, Search, ArrowUpRight, ArrowDownLeft, ChevronRight, SlidersHorizontal, Focus, Plus, Minus, Download, Building2, UserRound, WalletCards, Layers3, Info, LoaderCircle, X, ArrowRight, List, RotateCcw} from 'lucide-react';
import './style.css';
import SystemOverview from './SystemOverview.jsx';

const number = value => new Intl.NumberFormat('en-US', {maximumFractionDigits:0}).format(value ?? 0);
const money = value => new Intl.NumberFormat('en-US', {maximumFractionDigits:2}).format(value ?? 0);
const typeNames = {Entity:'เจ้าของบัญชี', Account:'บัญชี', Bank:'ธนาคาร'};
const icons = {Entity:UserRound, Account:WalletCards, Bank:Building2};
async function request(path, signal) {
  const response = await fetch(path, {signal});
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || 'ไม่สามารถโหลดข้อมูลได้');
  return data;
}
function download(filename, data, type='application/json') {
  const link=document.createElement('a'); const url=URL.createObjectURL(new Blob([data],{type}));
  link.href=url; link.download=filename; link.click(); setTimeout(()=>URL.revokeObjectURL(url),1000);
}

function App() {
  const [page,setPage]=useState('overview'),[dataset,setDataset]=useState('HI-Small'),[accountBank,setAccountBank]=useState('');
  const [queue,setQueue]=useState(null), [search,setSearch]=useState(''), [account,setAccount]=useState('812A09D40');
  const [payload,setPayload]=useState(null), [selected,setSelected]=useState(null), [loading,setLoading]=useState(true);
  const [error,setError]=useState(''), [queueError,setQueueError]=useState(''), [limit,setLimit]=useState(12);
  const [layout,setLayout]=useState('preset'), [showOwners,setShowOwners]=useState(true), [showBanks,setShowBanks]=useState(true);
  const [view,setView]=useState('graph'), [about,setAbout]=useState(false), [zoom,setZoom]=useState(100);
  const graphRef=useRef(null), cyRef=useRef(null), dialogRef=useRef(null);
  useEffect(()=>{
    if(!about)return;
    const previous=document.activeElement;
    dialogRef.current?.focus();
    const close=event=>{if(event.key==='Escape')setAbout(false);};
    document.addEventListener('keydown',close);
    return ()=>{document.removeEventListener('keydown',close);previous?.focus();};
  },[about]);
  useEffect(()=>{
    const controller=new AbortController();
    if(page!=='investigation')return;
    setQueue(null);
    const timer=setTimeout(()=>request(`/api/queue?dataset=${encodeURIComponent(dataset)}&q=${encodeURIComponent(search)}`,controller.signal).then(data=>{setQueue(data);setQueueError('');}).catch(e=>{if(e.name!=='AbortError')setQueueError(e.message);}),200);
    return ()=>{clearTimeout(timer);controller.abort();};
  },[search,dataset,page]);
  useEffect(()=>{
    if(page!=='investigation')return;
    const controller=new AbortController();setLoading(true);setError('');setSelected(null);setPayload(null);
    request(`/api/network?dataset=${encodeURIComponent(dataset)}&account=${encodeURIComponent(account)}&bank=${encodeURIComponent(accountBank)}&limit=${limit}`,controller.signal)
      .then(data=>{setPayload(data);setSelected(data.elements.find(e=>e.data.focal)?.data ?? null);})
      .catch(e=>{if(e.name!=='AbortError')setError(e.message);})
      .finally(()=>{if(!controller.signal.aborted)setLoading(false);});
    return ()=>controller.abort();
  },[account,accountBank,dataset,limit,page]);
  useEffect(()=>{
    if(page!=='investigation' || !payload || view!=='graph' || !graphRef.current)return;
    const kinds=['Entity','Account','Bank'];
    const groups=kinds.map(kind=>payload.elements.filter(e=>e.data.kind===kind));
    const rows=Math.max(...groups.map(group=>group.length));
    const positions=new Map();
    groups.forEach((group,column)=>group.forEach((element,row)=>positions.set(element.data.id,{x:column*245,y:(row+(rows-group.length)/2)*105})));
    const elements=payload.elements.map(element=>positions.has(element.data.id)?{...element,position:positions.get(element.data.id)}:element);
    const cy=cytoscape({container:graphRef.current,elements,minZoom:.15,maxZoom:3,wheelSensitivity:.2,
      style:[
        {selector:'node',style:{label:e=>`${e.data('kind')}\n${e.data('label')}`,'font-size':13,'font-family':'Arial, sans-serif','font-weight':600,'text-wrap':'wrap','text-valign':'center','text-halign':'center','background-color':'#edf2f7',color:'#274058',width:108,height:58,'border-width':1.5,'border-color':'#bad0df',shape:'round-rectangle','text-outline-width':0}},
        {selector:'node[kind="Entity"]',style:{'background-color':'#f4efff','border-color':'#c8b5ec',color:'#74539e',shape:'round-hexagon',width:112,height:62}},
        {selector:'node[kind="Bank"]',style:{'background-color':'#edf6f1','border-color':'#a6cbbb',color:'#35735d',shape:'round-rectangle',width:100,height:58}},
        {selector:'node[?focal]',style:{'background-color':'#173d65',color:'#ffffff','border-color':'#86aacc','border-width':4,width:126,height:72}},
        {selector:'node:selected',style:{'border-color':'#0969b0','border-width':4,'overlay-opacity':0}},
        {selector:'edge',style:{label:'data(label)','curve-style':'bezier','target-arrow-shape':'triangle','target-arrow-color':'#adb7b2','line-color':'#bbc6d0',width:1.3,'font-size':10,color:'#657687','text-background-color':'#ffffff','text-background-opacity':.95,'text-background-padding':4,'text-rotation':'autorotate','text-margin-y':-6,'arrow-scale':.8}},
        {selector:'edge[relation="TRANSFERRED_TO"]',style:{'line-color':'#3676a6','target-arrow-color':'#3676a6',color:'#285d85',width:2.5,'font-weight':600,'font-size':10}},
        {selector:'edge:selected',style:{'line-color':'#0c548c','target-arrow-color':'#0c548c','font-size':12}},
        {selector:'.muted',style:{opacity:.15}},
        {selector:'.hidden',style:{display:'none'}}
      ],layout:{name:layout,animate:false,padding:45,randomize:true,nodeRepulsion:()=>6500,idealEdgeLength:()=>90,gravity:1,componentSpacing:60,avoidOverlap:true}});
    cyRef.current=cy;
    cy.on('tap','node',event=>{setSelected(event.target.data());cy.elements().removeClass('muted');cy.elements().difference(event.target.closedNeighborhood()).addClass('muted');});
    cy.on('tap','edge',event=>{setSelected({...event.target.data(),kind:'Transfer'});cy.elements().removeClass('muted');});
    cy.on('tap',event=>{if(event.target===cy)cy.elements().removeClass('muted');});
    cy.on('zoom',()=>setZoom(Math.round(cy.zoom()*100)));
    const observer=new ResizeObserver(()=>cy.resize());observer.observe(graphRef.current);
    setZoom(Math.round(cy.zoom()*100));
    return ()=>{observer.disconnect();cy.destroy();cyRef.current=null;};
  },[payload,layout,view,page]);
  useEffect(()=>{
    const cy=cyRef.current;if(!cy)return;
    cy.elements().removeClass('hidden');
    for(const [kind,show] of [['Entity',showOwners],['Bank',showBanks]]){
      if(!show){const nodes=cy.nodes().filter(n=>n.data('kind')===kind);nodes.addClass('hidden');nodes.connectedEdges().addClass('hidden');}
    }
  },[showOwners,showBanks,payload,layout,view]);
  const focal=payload?.elements.find(e=>e.data.focal)?.data;
  const nodes=payload?.elements.filter(e=>!e.data.source) ?? [];
  const transfers=payload?.elements.filter(e=>e.data.relation==='TRANSFERRED_TO') ?? [];
  const Icon=icons[selected?.kind] ?? ArrowRight;
  const changeAccount=(id,bank='')=>{setAccount(id);setAccountBank(bank);setView('graph');};
  if(page==='overview')return <div className="overview-shell"><header className="topbar"><div className="wordmark">AML<small>ตรวจสอบความสัมพันธ์บัญชี</small></div><span className="snapshot-label">ทะเบียนทุกชุดข้อมูลในเครื่อง</span></header><SystemOverview onExplore={(nextDataset,id,bank)=>{setDataset(nextDataset);setAccount(id);setAccountBank(bank);setSearch('');setPage('investigation');}}/></div>;
  return <div className="workspace">
    <nav className="rail" aria-label="เมนูหลัก"><button className="rail-button" aria-label="กลับหน้าหลักทุกโหนด" title="ภาพรวมทุกโหนด" onClick={()=>setPage('overview')}><Building2 size={25}/></button><span className="rail-line"/><button className={view==='graph'?'rail-button active':'rail-button'} title="Knowledge Graph" aria-label="Knowledge Graph" onClick={()=>setView('graph')}><Network size={22}/></button><button className={view==='activity'?'rail-button active':'rail-button'} title="รายการธุรกรรม" aria-label="รายการธุรกรรม" onClick={()=>setView('activity')}><List size={22}/></button><button className="rail-button bottom" title="เกี่ยวกับข้อมูล" aria-label="เกี่ยวกับข้อมูล" onClick={()=>setAbout(true)}><Info size={21}/></button><div className="rail-caption">AML</div></nav>
    <div className="shell"><header className="topbar"><div className="wordmark">AML<small>ตรวจสอบความสัมพันธ์บัญชี</small></div><div className="top-right"><span className="environment"><i/> ข้อมูลวิจัย</span><span className="divider"/><span className="snapshot-label">{dataset} / {payload?.split ?? 'ข้อมูลต้นทาง'}</span><button className="icon-button" aria-label="ข้อจำกัดข้อมูล" onClick={()=>setAbout(true)}><Info size={18}/></button></div></header>
      <div className="breadcrumb"><button className="breadcrumb-home" onClick={()=>setPage('overview')}>ภาพรวมทุกโหนด</button> <ChevronRight size={13}/> บัญชีและความสัมพันธ์ <ChevronRight size={13}/><strong>{view==='graph'?'กราฟความสัมพันธ์':'รายการธุรกรรม'}</strong><span className="dataset-period">{payload?.coverage.observation_start?.slice(0,10)} — {payload?.coverage.observation_end?.slice(0,10)}</span></div>
      <main className="main-grid"><aside className="queue-panel"><div className="panel-eyebrow">บัญชีในชุดข้อมูล <span>{number(queue?.total)}</span></div><h2>เลือกบัญชี</h2><p className="subtle">รวมบัญชีที่มีและไม่มีคะแนนโมเดล</p><label className="search"><Search size={17}/><input aria-label="ค้นหาบัญชี" placeholder="ค้นหารหัสบัญชี…" value={search} onChange={e=>setSearch(e.target.value)}/>{search&&<button aria-label="ล้างการค้นหา" onClick={()=>setSearch('')}><X size={14}/></button>}</label><div className="queue-heading"><span>บัญชี / อันดับ</span><span>คะแนนจัดลำดับ</span></div>
        <div className="queue-scroll">{queueError?<p className="error">{queueError}</p>:!queue?<div className="small-loading"><LoaderCircle className="spin"/> โหลดคิวบัญชี…</div>:queue.accounts.length===0?<div className="empty-state"><Search/><p>ไม่พบบัญชีที่ตรงคำค้น</p><small>ลองพิมพ์รหัสบัญชีเพียงบางส่วน</small></div>:queue.accounts.map(row=><button className={`queue-item ${account===row.account_id?'selected':''}`} key={row.account_id} onClick={()=>changeAccount(row.account_id,row.bank)}><span className="queue-rank">{number(row.rank).padStart(2,'0')}</span><span className="queue-id">{row.account_id}<small>เข้า {(row.inbound_txn_count==null?'—':number(row.inbound_txn_count))} · ออก {(row.outbound_txn_count==null?'—':number(row.outbound_txn_count))}</small></span><span className="queue-score">{row.score==null?'—':row.score.toFixed(3)}<span className="score-track"><i style={{width:`${Math.min(100,(row.score??0)*100)}%`}}/></span></span></button>)}</div><div className="queue-footer"><span className="status-dot"/>แสดง {queue?.accounts.length ?? 0} / {number(queue?.matches)} บัญชี<small>คะแนนใช้จัดลำดับ ไม่ใช่ความน่าจะเป็น</small></div>
      </aside>
      <section className="explorer"><div className="explorer-heading"><div><div className="panel-eyebrow">เครือข่ายความสัมพันธ์</div><h1>{view==='graph'?'กราฟความสัมพันธ์':'รายการธุรกรรม'}</h1><p>สำรวจเส้นทางเงินและบริบทของบัญชี</p></div><button className="export-button" disabled={!payload||loading} onClick={()=>download(`kg-${account}.json`,JSON.stringify(payload,null,2))}><Download size={15}/> ส่งออก JSON</button></div>
        <div className="context-strip"><span className="context-icon"><WalletCards size={17}/></span><strong>{account}</strong><span className="context-tag">บัญชีที่เลือก</span><span className="context-separator"/><span>{loading?'กำลังโหลด…':`${payload?.coverage.displayed_accounts ?? 0} บัญชี`}</span><span className="context-count">{nodes.length} โหนด · {transfers.length} เส้นโอนเงิน</span></div>
        <div className="view-toolbar"><div className="view-tabs"><button className={view==='graph'?'active':''} onClick={()=>setView('graph')}><Network size={15}/> กราฟ</button><button className={view==='activity'?'active':''} onClick={()=>setView('activity')}><List size={15}/> ธุรกรรม <span>{payload?.transaction_count ?? '—'}</span></button></div><div className="graph-options">{view==='graph'&&<><label><SlidersHorizontal size={14}/><select aria-label="จำนวนบัญชีในกราฟ" value={limit} onChange={e=>setLimit(Number(e.target.value))}><option value={6}>6 บัญชี</option><option value={12}>12 บัญชี</option><option value={24}>24 บัญชี</option><option value={30}>30 บัญชี</option></select></label><label><Layers3 size={14}/><select aria-label="รูปแบบการจัดกราฟ" value={layout} onChange={e=>setLayout(e.target.value)}><option value="preset">แยกชนิดโหนด</option><option value="cose">กระจาย</option><option value="circle">วงกลม</option><option value="breadthfirst">ลำดับชั้น</option></select></label></>}</div></div>
        <div className="canvas-wrap">
          {view==='graph'?<><div ref={graphRef} className="graph-canvas" role="region" aria-label="Knowledge Graph ของบัญชีที่เลือก"/><div className="graph-legend"><span><i className="legend-account"/>Account</span><button className={!showOwners?'off':''} aria-pressed={showOwners} onClick={()=>setShowOwners(v=>!v)}><i className="legend-entity"/>Entity</button><button className={!showBanks?'off':''} aria-pressed={showBanks} onClick={()=>setShowBanks(v=>!v)}><i className="legend-bank"/>Bank</button><span className="legend-transfer">→ โอนเงิน</span></div><div className="canvas-hint">ลากโหนดเพื่อจัดตำแหน่ง · คลิกเพื่อดูรายละเอียด</div><div className="zoom-controls"><button aria-label="ซูมเข้า" onClick={()=>{const cy=cyRef.current;if(cy)cy.zoom({level:cy.zoom()*1.2,renderedPosition:{x:cy.width()/2,y:cy.height()/2}});}}><Plus size={17}/></button><span>{zoom}%</span><button aria-label="ซูมออก" onClick={()=>{const cy=cyRef.current;if(cy)cy.zoom({level:cy.zoom()/1.2,renderedPosition:{x:cy.width()/2,y:cy.height()/2}});}}><Minus size={17}/></button><button aria-label="แสดงกราฟพอดีจอ" onClick={()=>cyRef.current?.fit(cyRef.current.elements(':visible'),55)}><Focus size={17}/></button><button aria-label="ยกเลิกการเน้นโหนด" onClick={()=>{cyRef.current?.elements().removeClass('muted');setSelected(focal);}}><RotateCcw size={15}/></button></div></>:<div className="activity-view"><div className="activity-title"><h3>ธุรกรรมของบัญชี {account}</h3><span>{number(payload?.transaction_count)} รายการในช่วงสังเกต</span></div><table><thead><tr><th>วันและเวลา</th><th>ทิศทาง / คู่ธุรกรรม</th><th>ยอดที่ผู้ส่งจ่าย</th><th>ช่องทาง</th></tr></thead><tbody>{payload?.transactions.map((t,i)=><tr key={i}><td>{t.timestamp}</td><td><span className={`direction ${t.direction}`}>{t.direction==='in'?<ArrowDownLeft size={14}/>:<ArrowUpRight size={14}/>}</span>{t.direction==='in'?t.sender:t.receiver}</td><td>{money(t.amount)}<small>{t.currency}</small></td><td>{t.format}</td></tr>)}</tbody></table>{payload?.transaction_count>100&&<p className="subtle">แสดง 100 รายการล่าสุดจาก {number(payload.transaction_count)} รายการ</p>}</div>}
          {payload?.ownership_only&&!loading&&<div className="ownership-notice">บัญชีนี้ไม่มีธุรกรรมในช่วงเวลาที่แสดง — แสดงเจ้าของและธนาคารจากทะเบียนต้นทาง</div>}{loading&&<div className="loading-overlay"><div className="loading-emblem"><Network size={29}/></div><h3>กำลังเชื่อมความสัมพันธ์</h3><p>อ่านธุรกรรมและเจ้าของบัญชีในช่วงสังเกต</p><LoaderCircle className="spin" size={21}/><small>ครั้งแรกอาจใช้เวลาสักครู่ในการโหลดข้อมูล</small></div>}
          {error&&<div className="loading-overlay"><Info size={32}/><h3>ยังเปิดบัญชีนี้ไม่ได้</h3><p>{error}</p><small>เลือกบัญชีอื่นในคิวด้านซ้ายเพื่อดำเนินการต่อ</small></div>}
        </div><footer className="graph-footer"><span><i className="status-dot"/>{payload?`${payload.coverage.displayed_accounts} / ${payload.coverage.available_accounts} บัญชีในเครือข่ายตรง`:'Observation-window graph'}</span><span>{payload?.coverage.omitted_accounts>0?`ซ่อน ${payload.coverage.omitted_accounts} บัญชี · เลือกจากยอดโอนรวม USD สูงสุด`:'ความสัมพันธ์ตรง · เฉพาะช่วงสังเกต'}</span></footer>
      </section>
      <aside className="inspector"><div className="panel-eyebrow">รายละเอียด <span><Focus size={14}/></span></div><label className="node-selector">เลือกโหนดเพื่อดูรายละเอียด<select aria-label="เลือกโหนด" value={selected?.id ?? ''} onChange={e=>{const item=nodes.find(n=>n.data.id===e.target.value);if(item)setSelected(item.data);}}><option value="" disabled>เลือกโหนดบนกราฟ</option>{nodes.map(n=><option key={n.data.id} value={n.data.id}>{n.data.kind} · {n.data.label}</option>)}</select></label>
        {selected?<><div className={`detail-icon ${selected.kind.toLowerCase()}`}><Icon size={25}/></div><span className="detail-type">{typeNames[selected.kind] ?? 'การโอนเงิน'}</span><h2 className="detail-id">{selected.label ?? selected.relation}</h2><p className="detail-name">{selected.name || (selected.focal?'บัญชีที่กำลังตรวจสอบ':selected.kind==='Account'?'บัญชีคู่ธุรกรรมในช่วงสังเกต':'ความสัมพันธ์จากข้อมูลต้นทาง')}</p><div className="detail-divider"/>
          {selected.kind==='Account'?<><div className="score-card"><div>Ranking score <Info size={13}/></div><strong>{selected.score==null?'—':selected.score.toFixed(4)}</strong><span>{selected.rank?`อันดับ ${number(selected.rank)} ในชุดที่มีคะแนนโมเดล`:'บัญชีนี้ไม่ได้อยู่ในคิวประเมิน'}</span><small>คะแนนโมเดล ไม่ใช่โอกาสทำผิด</small></div><dl><div><dt>Bank ID</dt><dd>{selected.bank}</dd></div><div><dt>Dataset</dt><dd>{dataset}</dd></div><div><dt>Snapshot</dt><dd>{payload?.split}</dd></div></dl><button className="primary-button" disabled={loading||selected.focal} onClick={()=>changeAccount(selected.label,selected.bank)}>{selected.focal?'กำลังตรวจสอบบัญชีนี้':'สำรวจเครือข่ายบัญชีนี้'}<ArrowUpRight size={16}/></button></>:selected.kind==='Transfer'?<dl><div><dt>รายการโอน</dt><dd>{number(selected.txn_count)}</dd></div><div><dt>Sender-paid USD</dt><dd>${money(selected.total_usd)}</dd></div></dl>:<dl><div><dt>ชนิดโหนด</dt><dd>{selected.kind}</dd></div><div><dt>แหล่งข้อมูล</dt><dd>Accounts file</dd></div></dl>}
          <div className="evidence-note"><span><Layers3 size={15}/> อ่านกราฟอย่างไร</span><p><b>OWNS</b> เป็นเจ้าของบัญชี<br/><b>HELD_AT</b> เปิดบัญชีที่ธนาคาร<br/><b>ลูกศรสีน้ำเงิน</b> โอนเงินระหว่างบัญชี</p><small>สีโหนดแสดงชนิดข้อมูล ไม่ใช่ความเสี่ยง ยอดบนเส้นโอนใช้ USD ที่แปลงด้วยอัตราตรึงจาก Train</small></div></>:<div className="empty-state"><Focus/><p>คลิกโหนดหรือเส้นบนกราฟ</p><small>รายละเอียดความสัมพันธ์จะแสดงที่นี่</small></div>}
      </aside></main>
      <footer className="workspace-footer"><span><span className="status-dot"/> ข้อมูลสังเคราะห์ · สำหรับงานวิจัยและการตรวจสอบโดยคน</span><button onClick={()=>setAbout(true)}>ข้อจำกัดและที่มาของข้อมูล <ArrowUpRight size={12}/></button></footer>
    </div>
    {about&&<div className="modal-backdrop" onClick={()=>setAbout(false)}><section ref={dialogRef} tabIndex={-1} className="about-dialog" role="dialog" aria-modal="true" aria-labelledby="about-title" onClick={e=>e.stopPropagation()}><button className="dialog-close icon-button" aria-label="ปิดข้อจำกัด" onClick={()=>setAbout(false)}><X/></button><span className="panel-eyebrow">ข้อมูลและข้อจำกัด</span><h2 id="about-title">ตรวจความสัมพันธ์ ไม่ใช่ตัดสินบุคคล</h2><p>Research prototype using synthetic data and proxy labels. A high score indicates similarity to simulated suspicious intermediary behavior; it does not establish that an account or person is a money mule or has committed wrongdoing. Human review is required.</p><ul><li>หน้าหลักนับ ownership ทั้งไฟล์ของแต่ละ dataset; กราฟธุรกรรมใช้เฉพาะช่วงสังเกตที่ระบุ ไม่ฝึกโมเดลหรือประเมิน Test ใหม่</li><li>ไฟล์ Small ในเครื่องมี checksum ต่างจากชุดอ้างอิงผลหลัก ยังไม่ยืนยันความเทียบเท่าของ artifacts</li><li>Ownership เป็นข้อมูลสังเคราะห์ที่ไม่มีเวลา ทะเบียนอาจรวมบัญชีที่ไม่พบธุรกรรมในช่วงสังเกต</li><li>เครือข่ายหนึ่งทอดและจำกัดจำนวนบัญชี ไม่ใช่บัญชีทั้งหมดของเจ้าของรายนั้น</li><li>คะแนนที่บันทึกไว้ใช้จัดลำดับ ไม่ใช่ความน่าจะเป็นที่ปรับเทียบแล้ว ไม่มีการฝึกโมเดลในหน้านี้</li></ul><button className="primary-button" onClick={()=>setAbout(false)}>เข้าใจแล้ว กลับไปสำรวจ<ArrowRight size={16}/></button></section></div>}
  </div>;
}
createRoot(document.getElementById('root')).render(<App/>);
