import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import test from 'node:test';
import {registerDuelTools} from '../public/duel-tools.js';

const app = readFileSync(new URL('../public/app.js', import.meta.url), 'utf8');
const createDuel = new Function('S','duelBusy','perform',`
  const description=a=>a.text;
  const stackText=a=>a.text;
  ${app.slice(app.indexOf('function chatDuel('),app.indexOf('async function boot('))}
  return chatDuel('ABCD2345');
`);

test('ordinary rooms and browsers without Site tools do not enable guest tools', () => {
  const getRoom = new Function(`${app.slice(app.indexOf('function siteToolRoom('),app.lastIndexOf('boot();'))}
    return siteToolRoom;`)();
  const context = {registerTool(){}};
  assert.equal(getRoom(new URLSearchParams('room=ABCD2345'),context),null);
  assert.equal(getRoom(new URLSearchParams('room=ABCD2345&chat=0'),context),null);
  assert.equal(getRoom(new URLSearchParams('room=ABCD2345&chat=1'),undefined),null);
  assert.equal(getRoom(new URLSearchParams('room=INVALID&chat=1'),context),null);
  assert.equal(getRoom(new URLSearchParams('room=abcd2345&chat=1'),context),'ABCD2345');
});

test('site tools play a guest ability and follow consecutive target prompts', async () => {
  const players = [
    {pid:0,kind:'player',attacks:[],secrets:[],monsters:[]},
    {pid:1,kind:'player',attacks:[{ab_id:4,available:true}],monsters:[
      {pid:1,kind:'monster',index:0,attacks:[{ab_id:9,available:true}]}
    ]}
  ];
  const S = {isOnline:true,isHost:false,onlinePeer:true,session:{room:'ABCD2345'},state:{
    phase:2,viewer:1,priority:1,players,stack:[],log:[]
  }};
  const setPrompt = (id, choose) => {
    S.targetControl={promptId:id,options:new Map([['character:0',{label:'Host',choose}]])};
    S.onGuestProgress('choice');
  };
  const duel = createDuel(S,()=>S.busy,async (action,data)=>{
    assert.equal(action,'play');
    assert.deepEqual(data,{char:{pid:1,kind:'monster',index:0},ab_id:9});
    S.busy=true;
    await new Promise(resolve=>setPrompt('first',()=>setPrompt('second',()=>{
      S.targetControl=null;
      S.busy=false;
      S.state.priority=0;
      S.onGuestProgress('state');
      resolve();
    })));
  });
  const tools = new Map();
  await registerDuelTools({registerTool(tool){tools.set(tool.name,tool);}},duel);
  assert.deepEqual([...tools.keys()],['osja_join','osja_board','osja_move','osja_target']);
  assert.equal(tools.get('osja_board').annotations.readOnlyHint,true);
  const run = (tool,input) => tools.get(tool).execute(input);
  const {revision} = run('osja_board');
  await assert.rejects(run('osja_move',{revision:revision-1,action:'pass'}),/board changed/);
  await assert.rejects(run('osja_move',{revision,action:'play',ability_id:10}),/currently available/);
  const first = await run('osja_move',{revision,action:'play',ability_id:9});
  assert.equal(first.target.prompt_id,'first');
  const second = await run('osja_target',{prompt_id:'first',option_id:'character:0'});
  assert.equal(second.target.prompt_id,'second');
  await assert.rejects(run('osja_target',{prompt_id:'first',option_id:'character:0'}),/no longer available/);
  const resolved = await run('osja_target',{prompt_id:'second',option_id:'character:0'});
  assert.equal(resolved.target,null);
  assert.deepEqual(resolved.actions,[]);
  S.isHost=true;
  assert.deepEqual(run('osja_board'),{room:'ABCD2345',status:'join_required'});
});
