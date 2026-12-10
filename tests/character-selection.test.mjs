import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import assert from 'node:assert/strict';
const source=readFileSync(new URL('../public/app.js',import.meta.url),'utf8');
const update=new Function(source.slice(source.indexOf('function updateStackDrawer('),source.indexOf('function renderState('))+'\nreturn updateStackDrawer;')();
const hit=new Function(source.slice(source.indexOf('function characterHit('),source.indexOf("$('.arena-panel').addEventListener('click'"))+'\nreturn characterHit;')();
const {stackEntryName,stackTarget}=new Function(
 source.slice(source.indexOf('function stackEntryName('),source.indexOf('function stackKeywords('))+
 '\nreturn {stackEntryName,stackTarget};')();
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

test('stack targets identify the exact copy and keep character targets',()=>{
 const stack=[
  {index:0,name:'Schwertschlag',owner_label:'Alpha'},
  {index:1,name:'Konter',owner_label:'Beta',target_stack_index:0},
  {index:2,name:'Konter',owner_label:'Beta',target_stack_index:1},
 ];
 assert.equal(stackTarget(stack[1],stack),'#1 Schwertschlag (Alpha)');
 assert.equal(stackTarget(stack[2],stack),'#2 Konter (Beta)');
 assert.equal(stackTarget({name:'Schild und Schwert',target:'Alpha',target_stack_index:2},stack),
  'Alpha · #3 Konter (Beta)');
 assert.equal(stackTarget({name:'Lebenslehre',second_target:'Alpha · Monster 1',target_ability:'Schwertschlag'},stack),
  'Alpha · Monster 1 · Schwertschlag');
});

test('a monster target stays pending while the player reviews the board',async()=>{
 const nodes=new Map();
 const $=selector=>nodes.get(selector);
 const makeNode=(selector,props={})=>nodes.set(selector,props);
 const target={dataset:{target:'1'}};
 makeNode('#modal',{close(){}});
 for(const selector of ['#target-review','#target-review-label','#resume-target',
  '#online-button','#settings-button','#profile-button','#flag-start','#flag-end','#flag-react']){
  makeNode(selector,{focus(){}});
 }
 const state={viewer:0,players:[
  {pid:0,monsters:[{pid:0,kind:'monster',index:0,name:'Monster 1',hp:30,max:50}]},
  {pid:1,monsters:[]},
 ]};
 const S={state,view:'arena'};
 let renderCount=0;
 const createPicker=new Function('env',`
  const {$,$$,S,openModal,modalHeader,renderState,escape,portrait}=env;
  let resumeTargetChoice=null;
  ${source.slice(source.indexOf('function chooseUI('),source.indexOf('async function syncState('))}
  return chooseUI;
 `);
 const choose=createPicker({
  $,$$:selector=>selector==='[data-target]'?[target]:[],S,
  openModal(type,html){
   S.modalType=type;
   assert.match(html,/Review board/);
   makeNode('#review-board',{focus(){}});
   makeNode('#cancel-target');
  },
  modalHeader:title=>title,renderState:()=>renderCount++,escape:String,portrait:()=>'',
 });
 const answer=choose('character',state);
 $('#review-board').onclick();
 assert.equal($('#target-review').hidden,false);
 assert.equal($('#flag-react').disabled,true);
 assert.equal(renderCount,1);
 $('#resume-target').onclick();
 assert.equal($('#target-review').hidden,true);
 target.onclick();
 assert.deepEqual(await answer,{pid:0,kind:'monster',index:0});
});

test('the resolved board releases a guest target prompt independently of a local action',async()=>{
 const createHandler=new Function('S','chooseUI','roomChannel','renderState','setConnection','guestWaitTimer',
  source.slice(source.indexOf('async function handlePacket('),source.indexOf('function openWaiting('))+'\nreturn handlePacket;');
 for(const busy of [false,true]){
  for(const cancelled of [false,true]){
   const S={isHost:false,hostId:'host-test',busy,guestChoicePending:false};
   const sent=[],rendered=[];
   const handle=createHandler(S,async()=>{
    if(cancelled)throw new Error('Ability cancelled');
    return {pid:1,kind:'monster',index:0};
   },{publish:async(type,body)=>sent.push({type,body})},
   state=>rendered.push({state,busy:S.busy,pending:S.guestChoicePending}),()=>{},null);
   const packet=data=>handle({clientId:'host-test',data});
   const choosing={phase:2},resolved={phase:2,priority:1};
   await packet({type:'choose',id:'target',kind:'character',state:choosing});
   assert.deepEqual(sent,[{type:'answer',body:{id:'target',
    ...(cancelled?{cancelled:true}:{result:{pid:1,kind:'monster',index:0}})}}]);
   assert.equal(S.guestChoicePending,true);
   await packet({type:'state',state:resolved});
   assert.deepEqual(rendered,[{state:choosing,busy,pending:true},{state:resolved,busy,pending:false}]);
  }
 }
});
