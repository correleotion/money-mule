import React, {useEffect, useRef, useState} from 'react';
import cytoscape from 'cytoscape';
import {ArrowUpRight, RefreshCw} from 'lucide-react';
import {graphStyle, startFlow} from './theme.js';

export default function KnowledgeGraphPanel({dataset}) {
  const container = useRef(null);
  const [graph, setGraph] = useState(null), [error, setError] = useState(''), [reload,setReload] = useState(0);
  useEffect(() => {
    const controller = new AbortController();
    setGraph(null); setError('');
    fetch(`/api/kg-preview?dataset=${encodeURIComponent(dataset)}`, {signal:controller.signal})
      .then(async response => {const data = await response.json(); if (!response.ok) throw Error(data.error); return data;})
      .then(setGraph).catch(error => {if (error.name !== 'AbortError') setError(error.message);});
    return () => controller.abort();
  }, [dataset,reload]);
  useEffect(() => {
    if (!graph || !container.current) return;
    const cy = cytoscape({container:container.current, elements:graph.elements,
      style:graphStyle({compact:true}),
      layout:{name:'cose',animate:false,padding:45,nodeRepulsion:()=>18000},wheelSensitivity:.2});
    const observer = new ResizeObserver(() => cy.resize()); observer.observe(container.current);
    const stopFlow = startFlow(cy);
    return () => {stopFlow(); observer.disconnect(); cy.destroy();};
  }, [graph]);
  const query = graph ? `MATCH p=(a:Account {dataset: ${JSON.stringify(dataset)}, bank: ${JSON.stringify(graph.seed.bank)}, account: ${JSON.stringify(graph.seed.account)}})-[*1..2]-(n) RETURN p LIMIT 200` : 'CALL db.schema.visualization()';
  const browser = graph?.browser_url ? graph.browser_url+'?cmd=edit&arg='+encodeURIComponent(query) : null;
  return <section className="kg-tool-panel"><div className="section-heading"><div><h2>Knowledge Graph · {graph?.source === 'catalog' ? 'ดัชนีในเครื่อง' : 'Neo4j'}</h2><p>{graph?.source === 'catalog' ? 'ความสัมพันธ์จริงจากดัชนีในเครื่อง (ไม่ได้เปิด Neo4j)' : 'เส้นความสัมพันธ์จริงจากฐานข้อมูลกราฟ'} · {dataset}</p></div><button className="icon-button" aria-label="โหลด Knowledge Graph ใหม่" onClick={()=>setReload(value=>value+1)}><RefreshCw size={16}/></button>{browser && <a className="export-button" href={browser} target="_blank" rel="noreferrer">เปิด Neo4j Browser <ArrowUpRight size={16}/></a>}</div>
    {graph && <p className="kg-summary">ฐานข้อมูลครบ {(graph.counts.Account+graph.counts.Entity+graph.counts.Bank).toLocaleString()} โหนด · OWNS / HELD_AT / TRANSFERRED_TO · ภาพนี้แสดงเครือข่ายย่อยสูงสุด 20 บัญชีข้างเคียง</p>}
    {error ? <p className="system-error">ฐานข้อมูลกราฟยังไม่พร้อม: {error}</p> : !graph ? <p className="scope-note">กำลังอ่านกราฟจาก Neo4j…</p> : null}
    <div ref={container} className="kg-tool-canvas" role="region" aria-label="Knowledge Graph จาก Neo4j พร้อมเส้นความสัมพันธ์จริง"/>
    <p className="scope-note">สีแสดงชนิดข้อมูล ไม่ใช่ความเสี่ยง: น้ำเงิน = Account · ม่วง = Entity · เขียว = Bank · เส้นฟ้าที่ไหลคือการโอนเงิน · ลากโหนดและซูมเพื่อสำรวจ กราฟด้านล่างยังแสดงทะเบียนโหนดครบทุกตัว ส่วน Neo4j Browser ใช้ค้นหาและขยายความสัมพันธ์ในฐานข้อมูลทั้งหมด</p>
  </section>;
}
