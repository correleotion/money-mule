import React from 'react';
import {moneyFlows} from './moneyFlow.js';

const dollars = value => new Intl.NumberFormat('en-US', {notation:'compact',maximumFractionDigits:1,style:'currency',currency:'USD'}).format(value);
const positions = (rows, top=65, bottom=435) => rows.map((_, index) => rows.length === 1 ? 250 : top + index * (bottom-top)/(rows.length-1));

export default function MoneyFlow({elements, focal}) {
  const flows = moneyFlows(elements, focal.id);
  const labels = new Map(elements.map(({data}) => [data.id, data.label]));
  const incoming = flows.filter(flow => flow.direction === 'in').slice(0, 8);
  const outgoing = flows.filter(flow => flow.direction === 'out').slice(0, 8);
  const max = Math.max(1, ...flows.map(flow => flow.usd));
  const width = value => 3 + Math.sqrt(value/max)*27;
  const inY = positions(incoming), outY = positions(outgoing);

  if (!flows.length) return <div className="flow-empty"><strong>ไม่พบเส้นทางเงินในช่วงสังเกต</strong><span>บัญชีนี้อาจมีเฉพาะข้อมูลเจ้าของและธนาคาร</span></div>;
  return <div className="money-flow" role="img" aria-label={`เส้นทางเงินเข้าและออกของบัญชี ${focal.label}`}>
    <svg viewBox="0 0 900 500" preserveAspectRatio="xMidYMid meet">
      {incoming.map((flow,index)=><g key={flow.id} className="flow-in"><path className="flow-band" style={{strokeWidth:width(flow.usd)}} d={`M190 ${inY[index]} C310 ${inY[index]},330 250,420 250`}/><text x="180" y={inY[index]-8} textAnchor="end">{labels.get(flow.account)}</text><text className="flow-value" x="180" y={inY[index]+10} textAnchor="end">{dollars(flow.usd)} · {flow.count} ครั้ง</text></g>)}
      {outgoing.map((flow,index)=><g key={flow.id} className="flow-out"><path className="flow-band" style={{strokeWidth:width(flow.usd)}} d={`M480 250 C570 250,590 ${outY[index]},710 ${outY[index]}`}/><text x="720" y={outY[index]-8}>{labels.get(flow.account)}</text><text className="flow-value" x="720" y={outY[index]+10}>{dollars(flow.usd)} · {flow.count} ครั้ง</text></g>)}
      <g className="flow-focus"><rect x="395" y="218" width="110" height="64" rx="12"/><text x="450" y="246" textAnchor="middle">บัญชีที่เลือก</text><text x="450" y="266" textAnchor="middle">{focal.label}</text></g>
      <text className="flow-column" x="70" y="30">เงินเข้า</text><text className="flow-column" x="830" y="30" textAnchor="end">เงินออก</text>
    </svg>
    <div className="flow-note">ความหนาเส้น = ยอดเงินรวม USD · แสดงสูงสุด 8 คู่บัญชีต่อทิศทาง</div>
  </div>;
}
