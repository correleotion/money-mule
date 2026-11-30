import React, {useEffect, useRef, useState} from 'react';
import cytoscape from 'cytoscape';
import {ArrowUpRight, RefreshCw} from 'lucide-react';
import {graphStyle, startFlow} from './theme.js';
import BankFlow from './BankFlow.jsx';

export default function KnowledgeGraphPanel({dataset}) {
  const container = useRef(null);
  const [graph, setGraph] = useState(null), [flow,setFlow] = useState(null), [mode,setMode] = useState('flow'), [error, setError] = useState(''), [reload,setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setGraph(null); setFlow(null); setError('');
    const get=async path=>{const response=await fetch(path,{signal:controller.signal});const data=await response.json();if(!response.ok)throw Error(data.error);return data;};
    Promise.all([get(`/api/kg-preview?dataset=${encodeURIComponent(dataset)}`),get(`/api/bank-flows?dataset=${encodeURIComponent(dataset)}&limit=12`)])
      .then(([nextGraph,nextFlow])=>{setGraph(nextGraph);setFlow(nextFlow);}).catch(error => {if (error.name !== 'AbortError') setError(error.message);});
    return () => controller.abort();
  }, [dataset,reload]);
  useEffect(() => {
    if (!graph || mode !== 'relations' || !container.current) return;
    const cy = cytoscape({container:container.current, elements:graph.elements,
      style:graphStyle({compact:true}),
      layout:{name:'cose',animate:false,padding:45,nodeRepulsion:()=>18000},wheelSensitivity:.2});
    const observer = new ResizeObserver(() => cy.resize()); observer.observe(container.current);
    const stopFlow = startFlow(cy);
    return () => {stopFlow(); observer.disconnect(); cy.destroy();};
  }, [graph,mode]);
  const query = graph ? `MATCH p=(a:Account {dataset: ${JSON.stringify(dataset)}, bank: ${JSON.stringify(graph.seed.bank)}, account: ${JSON.stringify(graph.seed.account)}})-[*1..2]-(n) RETURN p LIMIT 200` : 'CALL db.schema.visualization()';
  const browser = graph?.browser_url ? graph.browser_url+'?cmd=edit&arg='+encodeURIComponent(query) : null;
  return <section className="kg-tool-panel"><div className="section-heading"><div><h2>Knowledge Graph · {graph?.source === 'catalog' ? 'ดัชนีในเครื่อง' : 'Neo4j'}</h2><p>{graph?.source === 'catalog' ? 'ความสัมพันธ์จริงจากดัชนีในเครื่อง (ไม่ได้เปิด Neo4j)' : 'เส้นความสัมพันธ์จริงจากฐานข้อมูลกราฟ'} · {dataset}</p></div><button className="icon-button" aria-label="โหลด Knowledge Graph ใหม่" onClick={()=>setReload(value=>value+1)}><RefreshCw size={16}/></button>{browser && <a className="export-button" href={browser} target="_blank" rel="noreferrer">เปิด Neo4j Browser <ArrowUpRight size={16}/></a>}</div>
    {graph && <div className="kg-summary"><span>ฐานข้อมูลครบ {(graph.counts.Account+graph.counts.Entity+graph.counts.Bank).toLocaleString()} โหนด · {mode==='flow'?'เส้นทางหลักระหว่างธนาคารทั้ง HI-Small':'เครือข่ายย่อย OWNS / HELD_AT / TRANSFERRED_TO'}</span><div className="graph-mode" aria-label="รูปแบบ Knowledge Graph"><button className={mode==='flow'?'active':''} onClick={()=>setMode('flow')}>ทั้งระบบ</button><button className={mode==='relations'?'active':''} onClick={()=>setMode('relations')}>ความสัมพันธ์บัญชี</button></div></div>}
    {error ? <p className="system-error">ฐานข้อมูลกราฟยังไม่พร้อม: {error}</p> : !graph ? <p className="scope-note">กำลังอ่านกราฟจาก Neo4j…</p> : null}
    <div ref={mode==='relations'?container:null} className="kg-tool-canvas" role="region" aria-label={mode==='flow'?'เส้นทางเงินระหว่างธนาคารทั้งระบบ':'Knowledge Graph พร้อมเส้นความสัมพันธ์จริง'}>{mode==='flow'&&flow?<BankFlow data={flow}/>:null}</div>
    <p className="scope-note">{mode==='flow'?'รวมธุรกรรมทั้งช่วงสังเกตและแสดง 12 คู่ธนาคารที่มียอด USD สูงสุด ความหนาเส้นไม่ใช่ระดับความเสี่ยง':'ภาพความสัมพันธ์บัญชีเป็นเครือข่ายย่อยเพื่อให้อ่านได้: ขาว = Account · เทาอ่อน = Entity · เทาเข้ม = Bank'}</p>
  </section>;
}
