import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import assert from 'node:assert/strict';
const source=readFileSync(new URL('../public/app.js',import.meta.url),'utf8');
const update=new Function(source.slice(source.indexOf('function updateStackDrawer('),source.indexOf('function renderState('))+'\nreturn updateStackDrawer;')();
const hit=new Function(source.slice(source.indexOf('function characterHit('),source.indexOf("$('.arena-panel').addEventListener('click'"))+'\nreturn characterHit;')();
const drawer=()=>({open:false,dataset:{}});
test('auto-open stack closes after resolution; manually opened stack stays open',()=>{
 const s=drawer(),m=drawer();m.open=true;
 update(1,0,s,m);assert.equal(s.open,true);assert.equal(m.open,false);assert.equal(s.dataset.autoOpened,'true');
 update(0,1,s,m);assert.equal(s.open,false);assert.equal(s.dataset.autoOpened,undefined);
 s.open=true;update(1,0,s,m);update(0,1,s,m);assert.equal(s.open,true);
});
test('character clicks resolve both mages and monsters from either perspective',()=>{
 const element=(hero,monster=null)=>({closest:s=>s.startsWith('[data-monster]')?monster:hero?{id:hero}:null});
 for(const viewer of [0,1]){
  assert.deepEqual(hit(element('friend-hero'),viewer),{pid:viewer,kind:'player'});
  assert.deepEqual(hit(element('enemy-hero'),viewer),{pid:1-viewer,kind:'player'});
  assert.deepEqual(hit(element(null,{dataset:{pid:String(viewer),monster:'2'}}),viewer),{pid:viewer,kind:'monster',index:2});
  assert.equal(hit(element(null),viewer),null);
 }
});
