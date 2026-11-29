export function moneyFlows(elements, focalId) {
  return elements
    .filter(({data}) => data.relation === 'TRANSFERRED_TO' && (data.source === focalId || data.target === focalId))
    .map(({data}) => ({
      id: data.id,
      account: data.source === focalId ? data.target : data.source,
      direction: data.target === focalId ? 'in' : 'out',
      usd: Number(data.total_usd) || 0,
      count: Number(data.txn_count) || 0,
    }))
    .sort((a, b) => b.usd - a.usd);
}
