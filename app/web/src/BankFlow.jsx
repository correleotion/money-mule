import React from 'react';

const dollars = value => new Intl.NumberFormat('en-US', {notation:'compact',maximumFractionDigits:1,style:'currency',currency:'USD'}).format(value);
const positions = rows => new Map(rows.map((value,index) => [value, rows.length === 1 ? 250 : 55 + index*390/(rows.length-1)]));

export default function BankFlow({data}) {
  const sources = [...new Set(data.flows.map(flow => flow.source))];
  const targets = [...new Set(data.flows.map(flow => flow.target))];
  const sourceY = positions(sources), targetY = positions(targets);
  const max = Math.max(1, ...data.flows.map(flow => flow.total_usd));
  const width = value => 2 + Math.sqrt(value/max)*24;
  if (!data.flows.length) return <div className="flow-empty"><strong>ไม่พบเส้นทางระหว่างธนาคาร</strong></div>;
  return <div className="money-flow bank-flow" role="img" aria-label={`เส้นทางเงินระหว่างธนาคาร ${data.displayed} เส้นทางหลัก`}>
    <svg viewBox="0 0 900 500" preserveAspectRatio="xMidYMid meet">
      {data.flows.map((flow,index)=><path key={`${flow.source}-${flow.target}`} className="flow-band" style={{strokeWidth:width(flow.total_usd)}} d={`M230 ${sourceY.get(flow.source)} C390 ${sourceY.get(flow.source)},510 ${targetY.get(flow.target)},670 ${targetY.get(flow.target)}`}><title>{flow.source_name} → {flow.target_name}: {dollars(flow.total_usd)} · {flow.txn_count.toLocaleString()} ครั้ง</title></path>)}
      {sources.map(bank=>{const flow=data.flows.find(row=>row.source===bank);return <g key={`source-${bank}`}><rect className="bank-node" x="215" y={sourceY.get(bank)-13} width="15" height="26"/><text x="205" y={sourceY.get(bank)-2} textAnchor="end">{flow.source_name}</text><text className="flow-value" x="205" y={sourceY.get(bank)+13} textAnchor="end">Bank {bank}</text></g>;})}
      {targets.map(bank=>{const flow=data.flows.find(row=>row.target===bank);return <g key={`target-${bank}`}><rect className="bank-node" x="670" y={targetY.get(bank)-13} width="15" height="26"/><text x="695" y={targetY.get(bank)-2}>{flow.target_name}</text><text className="flow-value" x="695" y={targetY.get(bank)+13}>Bank {bank}</text></g>;})}
      <text className="flow-column" x="70" y="25">ธนาคารต้นทาง</text><text className="flow-column" x="830" y="25" textAnchor="end">ธนาคารปลายทาง</text>
    </svg>
    <div className="flow-note">Top {data.displayed} เส้นทางตามยอดรวม USD · {data.transaction_count.toLocaleString()} ธุรกรรมในช่วงสังเกต</div>
  </div>;
}
