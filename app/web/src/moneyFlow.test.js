import test from 'node:test';
import assert from 'node:assert/strict';
import {moneyFlows} from './moneyFlow.js';

test('moneyFlows keeps focal transfers and preserves direction', () => {
  const elements = [
    {data:{id:'in',source:'a',target:'focus',relation:'TRANSFERRED_TO',total_usd:20,txn_count:2}},
    {data:{id:'out',source:'focus',target:'b',relation:'TRANSFERRED_TO',total_usd:40,txn_count:1}},
    {data:{id:'other',source:'a',target:'b',relation:'TRANSFERRED_TO',total_usd:99,txn_count:3}},
    {data:{id:'owner',source:'entity',target:'focus',relation:'OWNS'}},
  ];
  assert.deepEqual(moneyFlows(elements, 'focus'), [
    {id:'out',account:'b',direction:'out',usd:40,count:1},
    {id:'in',account:'a',direction:'in',usd:20,count:2},
  ]);
});
