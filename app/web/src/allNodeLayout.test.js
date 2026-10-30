import test from 'node:test';
import assert from 'node:assert/strict';
import {nodeRanges,nodeAddress} from './allNodeLayout.js';

test('each source ordinal has exactly one global vertex; missing datasets add none',()=>{
  const ranges=nodeRanges({datasets:[{dataset:'A',available:true,Account:2,Entity:1,Bank:1},{dataset:'missing',available:false},{dataset:'B',available:true,Account:3,Entity:0,Bank:1}]});
  assert.equal(ranges.reduce((n,r)=>n+r.count,0),8);
  const addresses=Array.from({length:8},(_,i)=>nodeAddress(ranges,i));
  assert.equal(new Set(addresses.map(a=>JSON.stringify(a))).size,8);
  assert.deepEqual(addresses[0],{dataset:'A',kind:'Account',ordinal:0});
  assert.deepEqual(addresses[7],{dataset:'B',kind:'Bank',ordinal:0});
  assert.equal(nodeAddress(ranges,8),null);assert.equal(nodeAddress(ranges,-1),null);
});
test('the complete local inventory fits the exact 24-bit GPU picking range',()=>{
  const ranges=nodeRanges({datasets:[{dataset:'Small',available:true,Account:518581,Entity:166207,Bank:30470},{dataset:'LI',available:true,Account:712688,Entity:224931,Bank:41815},{dataset:'Large',available:true,Account:2126855,Entity:670231,Bank:122333}]});
  const total=ranges.reduce((n,r)=>n+r.count,0);
  assert.equal(total,4614111);assert.ok(total<16777215);
  assert.deepEqual(nodeAddress(ranges,total-1),{dataset:'Large',kind:'Bank',ordinal:122332});
});
