import {useEffect, useRef, useState} from 'react';

// Colours encode node TYPE only, never risk or guilt.
export const COLORS = {
  account: '#4da3ff', entity: '#b18cff', bank: '#2fe0a8',
  transfer: '#38e1ff', text: '#e7eef9', muted: '#8fa3bf', faint: '#62758f',
  panel: '#0e1524', line: '#2a3a55', focal: '#ffffff',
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

/** Marching-dash "money flow" on transfer edges. Returns a stop function. */
export function startFlow(cy, selector = 'edge[relation="TRANSFERRED_TO"]') {
  if (reducedMotion()) return () => {};
  let raf = 0, last = 0, offset = 0;
  const tick = now => {
    raf = requestAnimationFrame(tick);
    if (now - last < 45 || cy.destroyed()) return;   // ~22 fps is enough and cheap
    last = now;
    offset = (offset - 1.4) % 1000;
    cy.edges(selector).style('line-dash-offset', offset);
  };
  raf = requestAnimationFrame(tick);
  return () => cancelAnimationFrame(raf);
}

/** Shared Cytoscape look: glowing nodes, luminous edges on a dark canvas. */
export function graphStyle({compact = false, plain = false} = {}) {
  const s = compact ? 0.82 : 1;
  const glow = (color, pad = 9, opacity = .28) =>
    ({'underlay-color': color, 'underlay-opacity': opacity, 'underlay-padding': pad, 'underlay-shape': 'ellipse'});
  return [
    {selector: 'node', style: {
      label: e => (compact || plain) ? e.data('label') : `${e.data('kind')}\n${e.data('label')}`,
      'font-size': compact ? 10 : 12, 'font-family': 'inherit', 'font-weight': 600,
      'text-wrap': 'wrap', 'text-valign': compact ? 'bottom' : 'center', 'text-halign': 'center',
      'text-margin-y': compact ? 7 : 0, color: COLORS.text, 'text-outline-width': 3, 'text-outline-color': '#060a12',
      'background-color': '#0f2036', 'background-opacity': 1, 'border-width': 2, 'border-color': COLORS.account,
      width: 104 * s, height: 54 * s, shape: 'round-rectangle', ...glow(COLORS.account)}},
    {selector: 'node[kind="Entity"]', style: {
      'background-color': '#1c1633', 'border-color': COLORS.entity, shape: compact ? 'diamond' : 'round-hexagon',
      width: 110 * s, height: 60 * s, ...glow(COLORS.entity)}},
    {selector: 'node[kind="Bank"]', style: {
      'background-color': '#0c2a26', 'border-color': COLORS.bank, shape: compact ? 'rectangle' : 'round-rectangle',
      width: 98 * s, height: 54 * s, ...glow(COLORS.bank)}},
    {selector: 'node[kind="Dataset"]', style: {
      'background-color': '#08283a', 'border-color': COLORS.transfer, width: 118 * s, height: 58 * s,
      ...glow(COLORS.transfer, 12, .34)}},
    {selector: 'node[?focal]', style: {
      'background-color': '#0b3a5c', 'border-color': COLORS.focal, 'border-width': 3.5,
      width: 124 * s, height: 70 * s, ...glow(COLORS.transfer, 16, .5)}},
    {selector: 'node:selected', style: {'border-color': COLORS.transfer, 'border-width': 4, 'underlay-opacity': .6, 'overlay-opacity': 0}},
    {selector: 'edge', style: {
      label: 'data(label)', 'curve-style': 'bezier', 'target-arrow-shape': 'triangle',
      'target-arrow-color': '#4a6285', 'line-color': '#33476a', width: 1.2, 'font-size': 9, color: COLORS.muted,
      'text-background-color': '#060a12', 'text-background-opacity': .85, 'text-background-padding': 3,
      'text-rotation': 'autorotate', 'text-margin-y': -6, 'arrow-scale': .8}},
    {selector: 'edge[relation="TRANSFERRED_TO"]', style: {
      'line-color': COLORS.transfer, 'target-arrow-color': COLORS.transfer, color: COLORS.transfer, width: 2.4,
      'line-style': 'dashed', 'line-dash-pattern': [7, 6], 'font-weight': 600,
      'underlay-color': COLORS.transfer, 'underlay-opacity': .22, 'underlay-padding': 4}},
    {selector: 'edge:selected', style: {'line-color': '#ffffff', 'target-arrow-color': '#ffffff', 'font-size': 11}},
    {selector: '.muted', style: {opacity: .14}},
    {selector: '.hidden', style: {display: 'none'}},
  ];
}
