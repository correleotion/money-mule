export const NODE_KINDS = ['Account', 'Entity', 'Bank'];

export function nodeRanges(catalog) {
  let start = 0;
  return catalog.datasets.filter(d => d.available).flatMap(dataset => NODE_KINDS.map(kind => {
    const count = dataset[kind];
    if (!Number.isSafeInteger(count) || count < 0) throw new Error('Invalid source node count');
    const range = {dataset:dataset.dataset, kind, start, count};
    start += count;
    return range;
  }));
}

export function nodeAddress(ranges, index) {
  if (!Number.isSafeInteger(index) || index < 0) return null;
  const range = ranges.find(r => index >= r.start && index < r.start + r.count);
  return range ? {dataset:range.dataset, kind:range.kind, ordinal:index-range.start} : null;
}
