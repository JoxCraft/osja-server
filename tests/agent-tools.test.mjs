import test from 'node:test';
import assert from 'node:assert/strict';
import {choiceOptions,registerAgentTools} from '../public/agent-tools.js';

const ability=(id,name)=>({ab_id:id,name,keywords:[]});
const state={viewer:1,players:[
 {pid:0,name:'Host',hp:400,max:500,attacks:[ability(1,'Revealed')],monsters:[]},
 {pid:1,name:'ChatGPT',hp:450,max:500,attacks:[ability(2,'Schneller')],monsters:[{pid:1,kind:'monster',index:0,name:'Monster 1',hp:50,max:50,attacks:[ability(3,'Feuerkobold')]}]}
],stack:[{index:0,status:1,name:'Done'},{index:1,status:0,name:'Schwertschlag',owner_label:'Host'}],copy_targets:[3]};
test('target options mirror guest-visible scope and optional targets',()=>{
 assert.deepEqual(choiceOptions('ability:1',state).map(x=>x.result.ab_id),[2,3]);
 assert.deepEqual(choiceOptions('copy-ability',state).map(x=>x.result.ab_id),[3]);
 assert.deepEqual(choiceOptions('stack',state).map(x=>x.result),[1]);
 assert.equal(choiceOptions('character-optional',state).at(-1).result,null);
 assert.deepEqual(choiceOptions('character',state).at(-1).result,{pid:1,kind:'monster',index:0});
});
test('registration is optional and exposes actions without host state',async()=>{
 const tools=[];const calls=[];
 const api={join:()=>({joined:true}),catalog:()=>[],board:()=>state,action:(...a)=>calls.push(a),cast:a=>a,choose:a=>a};
 assert.equal(await registerAgentTools(null,api),0);
 assert.equal(await registerAgentTools({registerTool:t=>tools.push(t)},api),12);
 const board=tools.find(t=>t.name==='osja_board');
 assert.equal(board.annotations.readOnlyHint,true);
 assert.equal((await board.execute()).viewer,1);
 await tools.find(t=>t.name==='osja_pass').execute();
 assert.deepEqual(calls,[['pass',{}]]);
 assert.equal(tools.find(t=>t.name==='osja_cast').annotations.readOnlyHint,false);
});
