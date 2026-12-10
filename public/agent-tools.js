// WebMCP tools for the opt-in guest page. No server credentials or host state.
export function choiceOptions(kind,state){
  const players=kind.startsWith('ability:')?[state.players[Number(kind.slice(8))]]:state.players;
  const chars=players.filter(Boolean).flatMap(p=>[{...p,kind:'player'},...p.monsters]);
  const char=p=>({pid:p.pid,kind:p.kind,...(p.kind==='monster'?{index:p.index}:{})});
  const label=p=>state.players[p.pid].name+(p.kind==='monster'?' · '+p.name:'');
  let options;
  if(kind.startsWith('character')){
    options=chars.map(p=>({label:label(p),hp:p.hp,max:p.max,taunt:p.spott,result:char(p)}));
    if(kind==='character-optional')options.push({label:'Skip second target',result:null});
  }else if(kind==='stack'){
    options=state.stack.filter(a=>a.status===0).map(a=>({label:a.owner_label+' · '+a.name,target:a.target,result:a.index}));
  }else if(kind==='ability'||kind.startsWith('ability:')||kind==='copy-ability'){
    const eligible=kind==='copy-ability'?new Set(state.copy_targets||[]):null;
    options=chars.flatMap(p=>p.attacks.filter(a=>!eligible||eligible.has(a.ab_id)).map(a=>({label:label(p)+' · '+a.name,ability:a.name,keywords:a.keywords,result:{char:char(p),ab_id:a.ab_id}})));
  }else throw new Error('Unsupported target prompt: '+kind);
  return options.map((o,index)=>({index,...o}));
}

const schema=(properties={},required=[])=>({type:'object',properties,required,additionalProperties:false});
const str={type:'string'};
const bool={type:'boolean'};
const integer={type:'integer'};
const keyList={type:'array',items:str,uniqueItems:true,maxItems:6};
const flags={type:'object',properties:{start:bool,end:bool,react:bool},required:['start','end','react'],additionalProperties:false};

export async function registerAgentTools(context,api){
  if(typeof context?.registerTool!=='function')return 0;
  const tools=[
    ['osja_join_room','Join the room in this page URL as the guest opponent named ChatGPT. Never join as the host.',schema(),false,()=>api.join()],
    ['osja_catalog','Read the OSJA ability catalog, including exact loadout keys and rules descriptions.',schema(),true,()=>api.catalog()],
    ['osja_board','Read only the guest player’s current legal view: health, monsters, revealed enemy abilities, own abilities, priority, stack, messages, and any pending target choice. Phase 0=loadout, 1=bid, 2=duel, 3=finished. Poll when waiting for the opponent.',schema(),true,()=>api.board()],
    ['osja_pick','Lock your own guest loadout. Select 4 core keys (6 with Verführerisches_Angebot) and 3 skirmish keys only with Immer_vorbereitet. Choose priority stops; enable reaction to play responses.',schema({base:keyList,skirmishes:keyList,flags},['base','skirmishes','flags']),false,a=>api.action('pick',a)],
    ['osja_bid','Submit your own opening HP bid, in multiples of five. Both players pay; higher bid starts.',schema({amount:{type:'integer',minimum:0,maximum:300}},['amount']),false,a=>api.action('bid',a)],
    ['osja_flags','Set your guest player’s turn-start, turn-end and reaction priority stops.',schema({start:bool,end:bool,react:bool},['start','end','react']),false,a=>api.action('flags',a)],
    ['osja_cast','Cast an available ability belonging to your guest mage or one of your monsters. Use the exact ab_id from osja_board. Subsequent target prompts are answered with osja_choose_target.',schema({ab_id:integer,monster_index:{type:'integer',minimum:0,description:'Omit for your mage; otherwise use the monster index from the current board.'}},['ab_id']),false,a=>api.cast(a)],
    ['osja_choose_target','Answer one pending target prompt using its exact choice_id and an option index returned by osja_board. Use cancel=true to cancel the ability instead. Repeat for subsequent prompts.',schema({choice_id:str,option:{type:'integer',minimum:0},cancel:bool},['choice_id']),false,a=>api.choose(a)],
    ['osja_pass','Pass your own current priority. May trigger a new target prompt. Do not pass when it is the opponent’s priority.',schema(),false,()=>api.action('pass',{})],
    ['osja_rematch','Request a rematch after the finished duel.',schema(),false,()=>api.action('rematch',{})],
    ['osja_draw','Offer, accept or withdraw a draw.',schema(),false,()=>api.action('draw',{})],
    ['osja_resign','Concede the current duel as the guest.',schema(),false,()=>api.action('resign',{})],
  ];
  for(const [name,description,inputSchema,readOnlyHint,execute] of tools){
    await context.registerTool({name,description,inputSchema,annotations:{readOnlyHint},execute:async(args={})=>{
      try{return await execute(args);}catch(e){return {ok:false,error:String(e?.message||e)};}
    }});
  }
  return tools.length;
}
