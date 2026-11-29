import {useEffect, useRef, useState} from 'react';

// Colours encode node TYPE only, never risk or guilt.
export const COLORS = {
  account: '#f5f5f5', entity: '#a8a8a8', bank: '#666666',
  transfer: '#ffffff', text: '#ffffff', muted: '#aaaaaa', faint: '#777777',
  panel: '#0a0a0a', line: '#555555', focal: '#ffffff',
};

export const reducedMotion = () =>
  typeof window !== 'undefined' && window.matchMedia?.('(prefers-reduced-motion: reduce)').matches;

/** Animate a number from its previous value to `target`. Respects reduced motion. */
export function useCountUp(target, duration = 1400) {
  const [value, setValue] = useState(0);
  const from = useRef(0);
  useEffect(() => {
    if (!Number.isFinite(target)) return;
    if (reducedMotion() || target === 0) { setValue(target); from.current = target; return; }
    const start = performance.now(), begin = from.current;
    let raf = 0;
    const tick = now => {
      const t = Math.min(1, (now - start) / duration), eased = 1 - Math.pow(1 - t, 4);
      const next = Math.round(begin + (target - begin) * eased);
      setValue(next); from.current = next;
      if (t < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [target, duration]);
  return value;
}

/** Transfer edges stay static so the evidence remains easy to read. */
export function startFlow() { return () => {}; }

/** Shared Cytoscape look for the investigation workspace. */
export function graphStyle({compact = false, plain = false} = {}) {
  const s = compact ? 0.82 : 1;
  return [
    {selector: 'node', style: {
      label: e => (compact || plain) ? e.data('label') : `${e.data('kind')}\n${e.data('label')}`,
      'font-size': compact ? 10 : 12, 'font-family': 'inherit', 'font-weight': 600,
      'text-wrap': 'wrap', 'text-valign': compact ? 'bottom' : 'center', 'text-halign': 'center',
      'text-margin-y': compact ? 7 : 0, color: COLORS.text, 'text-outline-width': 3, 'text-outline-color': '#000000',
      'background-color': '#111111', 'background-opacity': 1, 'border-width': 2, 'border-color': COLORS.account,
      width: 104 * s, height: 54 * s, shape: 'round-rectangle'}},
    {selector: 'node[kind="Entity"]', style: {
      'background-color': '#0c0c0c', 'border-color': COLORS.entity, shape: compact ? 'diamond' : 'round-hexagon',
      width: 110 * s, height: 60 * s}},
    {selector: 'node[kind="Bank"]', style: {
      'background-color': '#080808', 'border-color': COLORS.bank, shape: compact ? 'rectangle' : 'round-rectangle',
      width: 98 * s, height: 54 * s}},
    {selector: 'node[kind="Dataset"]', style: {
      'background-color': '#111111', 'border-color': COLORS.transfer, width: 118 * s, height: 58 * s}},
    {selector: 'node[?focal]', style: {
      'background-color': '#181818', 'border-color': COLORS.focal, 'border-width': 3.5,
      width: 124 * s, height: 70 * s}},
    {selector: 'node:selected', style: {'border-color': COLORS.transfer, 'border-width': 4, 'overlay-opacity': 0}},
    {selector: 'edge', style: {
      label: 'data(label)', 'curve-style': 'bezier', 'target-arrow-shape': 'triangle',
      'target-arrow-color': '#666666', 'line-color': '#555555', width: 1.2, 'font-size': 9, color: COLORS.muted,
      'text-background-color': '#000000', 'text-background-opacity': .9, 'text-background-padding': 3,
      'text-rotation': 'autorotate', 'text-margin-y': -6, 'arrow-scale': .8}},
    {selector: 'edge[relation="TRANSFERRED_TO"]', style: {
      'line-color': COLORS.transfer, 'target-arrow-color': COLORS.transfer, color: COLORS.transfer, width: 2.4,
      'line-style': 'dashed', 'line-dash-pattern': [7, 6], 'font-weight': 600}},
    {selector: 'edge:selected', style: {'line-color': '#ffffff', 'target-arrow-color': '#ffffff', 'font-size': 11}},
    {selector: '.muted', style: {opacity: .14}},
    {selector: '.hidden', style: {display: 'none'}},
  ];
}
