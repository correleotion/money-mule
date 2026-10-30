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

import {datasetBalls, bankTexels, parseLayout, vertexBanks, rotationMatrix, rotate} from './allNodeLayout.js';

const catalog = {datasets: [{dataset: 'A', available: true, Account: 5, Entity: 2, Bank: 2}, {dataset: 'x', available: false}, {dataset: 'B', available: true, Account: 3, Entity: 1, Bank: 1}]};
const feed = (banks, entities, counts, primary) => new Int32Array([banks, entities, ...counts, ...primary]).buffer;

test('datasets become separate balls along X; bigger dataset, bigger ball; missing ones are skipped', () => {
  const balls = datasetBalls(catalog);
  assert.deepEqual(balls.map(b => b.dataset), ['A', 'B']);
  assert.ok(balls[0].center[0] < balls[1].center[0]);
  assert.ok(balls[0].radius > balls[1].radius);
});

test('bank clumps stay inside their dataset ball and grow with account count', () => {
  const ball = datasetBalls(catalog)[0], texels = bankTexels([4, 1], ball, 0);
  for (let i = 0; i < 2; i++) {
    const [x, y, z] = texels.subarray(i * 4, i * 4 + 3), distance = Math.hypot(x - ball.center[0], y - ball.center[1], z - ball.center[2]);
    assert.ok(distance <= ball.radius + 1e-6);
  }
  assert.ok(texels[3] > texels[7]);
  assert.deepEqual([...bankTexels([4, 1], ball, 0)], [...texels]);          // deterministic
});

test('layout feed is validated against the catalog', () => {
  const good = parseLayout(feed(2, 2, [3, 2], [0, 1]), {accounts: 5, entities: 2, banks: 2});
  assert.deepEqual([...good.counts], [3, 2]);
  assert.throws(() => parseLayout(feed(2, 2, [3, 1], [0, 1]), {accounts: 5, entities: 2, banks: 2}), /reconcile/);
  assert.throws(() => parseLayout(feed(2, 2, [3, 2], [0, 5]), {accounts: 5, entities: 2, banks: 2}), /out of range/);
  assert.throws(() => parseLayout(new Int32Array([2, 2, 3]).buffer, {accounts: 5, entities: 2, banks: 2}), /size/);
});

test('every vertex gets the right bank: accounts by contiguous runs, entities by primary bank, banks by ordinal', () => {
  const ranges = nodeRanges(catalog);
  const layouts = {A: parseLayout(feed(2, 2, [3, 2], [1, 0]), {accounts: 5, entities: 2, banks: 2}), B: parseLayout(feed(1, 1, [3], [0]), {accounts: 3, entities: 1, banks: 1})};
  const {banks, offsets, totalBanks} = vertexBanks(ranges, layouts);
  assert.equal(banks.length, 5 + 2 + 2 + 3 + 1 + 1);
  assert.deepEqual([...banks.subarray(0, 5)], [0, 0, 0, 1, 1]);           // A accounts: 3 at bank 0, 2 at bank 1
  assert.deepEqual([...banks.subarray(5, 7)], [1, 0]);                    // A entities: primary banks
  assert.deepEqual([...banks.subarray(7, 9)], [0, 1]);                    // A banks: identity
  assert.deepEqual([...banks.subarray(9, 12)], [2, 2, 2]);                // B accounts: global bank 2
  assert.equal(totalBanks, 3); assert.equal(offsets.B, 2);
});

test('rotation: 90 degrees about each axis and identity', () => {
  const near = (a, b) => a.every((v, i) => Math.abs(v - b[i]) < 1e-9);
  assert.ok(near(rotate(rotationMatrix(0, 0, 0).rows, [1, 2, 3]), [1, 2, 3]));
  assert.ok(near(rotate(rotationMatrix(90, 0, 0).rows, [0, 1, 0]), [0, 0, 1]));   // X: y -> z
  assert.ok(near(rotate(rotationMatrix(0, 90, 0).rows, [0, 0, 1]), [1, 0, 0]));   // Y: z -> x
  assert.ok(near(rotate(rotationMatrix(0, 0, 90).rows, [1, 0, 0]), [0, 1, 0]));   // Z: x -> y
});
