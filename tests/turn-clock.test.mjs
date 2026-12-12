import test from 'node:test';
import assert from 'node:assert/strict';
import {newClock,settleClock,clockWindow} from '../public/turn-clock.js';
const state=turn=>({phase:2,turn});
test('shares time across windows, charging only the player with priority',()=>{
  let c=clockWindow(null,state(0),0,1000);
  settleClock(c,61000);assert.deepEqual(c.remaining,[60000,120000]);
  clockWindow(c,state(0),1,61000);
  clockWindow(c,state(0),0,91000);
  settleClock(c,101000);assert.deepEqual(c.remaining,[50000,90000]);
});
test('consumes three automatic refills and then expires',()=>{
  const c=clockWindow(null,state(0),0,0);
  assert.equal(settleClock(c,120000),true);
  assert.deepEqual(c.glasses,[2,3]);assert.equal(c.remaining[0],120000);
  settleClock(c,480000);assert.deepEqual(c.glasses,[0,3]);assert.equal(c.remaining[0],0);
  clockWindow(c,state(0),0,500000);settleClock(c,510000);assert.equal(c.remaining[0],0);
  clockWindow(c,state(1),0,510000);assert.deepEqual(c.remaining,[120000,120000]);assert.deepEqual(c.glasses,[0,3]);
});
test('pause, finish and rematch do not accidentally spend time',()=>{
  let c=clockWindow(null,state(0),0,0);
  clockWindow(c,state(0),null,10000);
  settleClock(c,1000000);assert.equal(c.remaining[0],110000);
  clockWindow(c,state(0),1,1000000);settleClock(c,1005000);assert.equal(c.remaining[1],115000);
  c=clockWindow(c,{phase:3,turn:0},null,1005000);assert.equal(c.pid,null);
  assert.equal(clockWindow(c,{phase:0,turn:0},null,1005000),null);
});
