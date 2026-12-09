import {icon,art,portrait,family} from './art.js';

const $=s=>document.querySelector(s);
const $$=s=>[...document.querySelectorAll(s)];
const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nameOf=a=>a.name.replace(' (WIP)','');
const S={state:null,catalog:[],view:'arena',busy:false,engineReady:false,isOnline:false,isHost:false,session:null,guest:null,hostId:null,onlinePeer:false,gameStarted:false,selectedChar:{pid:0,kind:'player'},mode:'completed',name:localStorage.getItem('osja-name')||'You',libraryFilter:'all',librarySearch:'',sound:localStorage.getItem('osja-sound')==='on',picks:new Set(),skirmishes:new Set(),modalType:null};
let py=null,loadedMode=null,enginePromise=null,realtime=null,roomChannel=null,privateChannel=null,hostQueue=Promise.resolve(),botRunning=false,choiceCounter=0,toastTimer,autoScreen=null,guestWaitTimer;
const pendingRPC=new Map(),seenRPC=new Map();
const labels={Schnell:'Fast',Extra:'Extra',Passiv:'Passive',Einmalig:'Once',Zweimalig:'Twice',Dreimalig:'3 uses',Super3:'Super 3','nicht Schnell':'Slow','kein Schaden':'No damage','nicht konterbar':'Uncounterable','nicht veränderbar':'Fixed damage'};
const descriptions={
 'Alles oder nichts':'Remove one of your abilities. Resolve it twice at the end of the next opposing turn.',
 'Alles wird gut!':'Bring two random monsters back from your graveyard.',
 'Bitte extra!':'Counter an Extra ability on the stack.',
 'Feuerkobold':'Summon a 0 / 50 monster. Deal 50 damage.',
 'Feurige Waffen':'Gain 10 permanent Rage.',
 'Finale':'Deal 150 damage. Make it count.',
 'Finales Ritual':'Deal damage equal to all health lost during your own turns.',
 'Freund der Tiere':'Summon a 50 / 50 companion.',
 'Gedankenkontrolle':'Reveal your opponent’s abilities. Choose one and use it as if they played it.',
 'Geheime Mission':'Deal 90 damage. Cannot be countered.',
 'Gelbe Karte':'Deal 100 damage. The second resolved Yellow Card deals 250 instead.',
 'Geschenk des Lebens':'Give every friendly monster +50 current and maximum health.',
 'Gleichheit':'Set your opponent’s current and maximum health equal to yours.',
 'Hartes Training':'Gain 15 permanent Rage.',
 'Heilung':'Restore up to 100 health to a character.',
 'Immer vorbereitet':'Choose 3 additional skirmishes before the duel.',
 'Karnickel':'Summon three tiny 0 / 10 monsters.',
 'Konter':'Counter an unresolved ability on the stack.',
 'Langsam, aber sicher':'Deal 10 damage for each of your successfully resolved abilities, including this one.',
 'Lebender Baum':'Summon a sturdy 0 / 150 monster.',
 'Lebender Schild':'Give a character Taunt. Damage is redirected to a random ally with Taunt.',
 'Lebenslehre':'Teach one of your unrestricted abilities to another character.',
 'Lehren':'Give a character the 100-damage Schwertschlag ability.',
 'Letzte Chance':'Negate your next lethal hit and restore up to 50 health.',
 'Letzter Wille':'Deal 5 × 20 damage. Modifiers apply to each hit before the total is dealt.',
 'Meister der Magie':'Deal 30 damage for each secret you have triggered.',
 'Messerstich':'Deal 20 damage without using your normal ability slot.',
 'Messerwürfe':'Deal 4 × 20 damage. Modifiers apply to each hit before the total is dealt.',
 'Metallschild':'Reduce incoming attack damage by 15 per hit.',
 'Opfer':'Destroy a friendly monster. Give its remaining health to your player and surviving monsters.',
 'Prestige':'Regain the secrets this character has already triggered.',
 'Schild und Schwert':'Deal 50 damage and reduce a stack ability’s damage by 50.',
 'Schneesturm':'Each player ability that resolves costs the active player 10 health.',
 'Schnell':'Schedule a temporary Fast keyword for an ability near the end of this turn.',
 'Schneller':'Give an ability Fast and No damage until the next turn begins.',
 'Schwertschlag':'Deal 100 damage to a character.',
 'Seelenschlag':'Take 50 damage, then deal 120 damage to your target.',
 'Sichere und geheime Mission':'Deal exactly 60 damage. Fast, uncounterable and unaffected by damage modifiers.',
 'Sicherer Schlag':'Deal exactly 90 damage, unaffected by damage modifiers.',
 'Spiegelschild':'Reflect the next enemy hit back to its source.',
 'Verführerisches Angebot':'Start with 400 maximum health. Choose 6 core abilities instead of 4.',
 'Verrat':'Deal 80 damage. Fast enough to play in a reaction window.',
 'Vorbereitung':'Add 30 damage to your next damage calculation.',
 'Wachsames Auge':'Reveal the opposing loadout. Block one opposing ability for two turns.',
 'Waffen weg!':'Reveal the opposing loadout. Spend one use of limited abilities and restart Super cooldowns.',
 'Wand':'Summon a 0 / 50 wall with Taunt.',
 'Wut':'Add 20 damage to your next damage calculation. An Extra ability.',
 'Zauberkunststück':'Replace this pick with three reusable secret abilities. Preview their secrets each own turn.',
 'Zaubertrick':'Gain one random secret from all 10 secrets.',
 'Zellteilung':'Sacrifice a friendly monster. Summon two copies after your second next own turn.',
 'Zwei Wünsche':'Counter an unresolved ability. Two uses per duel.',
 'Zweite Chance':'Your limited-use abilities gain one additional use.',
 'Zyklus des Lebens':'When a non-Taunt monster dies, revive one from your graveyard instead of burying the dying one.',
 'Über dem Horizont':'Give a character +120 current and maximum health.',
 'Doppelter Spott':'Give Taunt to one or two opposing characters.',
 'Einen Schritt voraus':'Counter a counter ability on the stack.',
 'Geschwindigkeitstraining':'Permanently give an ability the Fast keyword.',
 'Grüne Karte':'Reduce the global resolved Yellow Card count by one.',
 'Grüne Wiese':'Abilities resolved outside their owner’s turn deal 20 less damage per hit.',
 'Gutes Auge':'Steal up to two random secrets from a character.',
 'Neu geboren':'Set your opponent’s current and maximum health to 500.',
 'Ruhe':'Permanently reduce all modifiable damage and healing by 30.',
 'Sandsturm':'Deal 50 damage to the opposing player and every opposing monster.',
 'Schuss und Schlag':'Deal 70 to the first target, then 30 plus unprevented overkill to an optional second target.',
 'Wieder normal':'Destroy a passive ability on a character.'
};
function description(a){
  if(a.name==='Heilung'&&a.type===1)return 'Restore up to 80 health to a character.';
  if(a.name==='Schwertschlag'&&a.type===1)return 'Deal 80 damage to a character.';
  if(a.name==='Gedankenkontrolle'&&a.type===1)return 'A chosen character deals 60 damage to itself.';
  if(a.name==='Wachsames Auge'&&a.type===1)return 'Reveal the opposing player’s abilities.';
  if(a.name==='Schaden')return a.text.replace('Schaden','damage');
  return descriptions[nameOf(a)]||a.text;
}
function keyword(k){return `<span class="keyword ${k==='Schnell'?'fast':k==='Passiv'?'passive':/malig|Super/.test(k)?'limit':k==='Extra'?'extra':''}" title="${escape(k)}">${escape(labels[k]||k)}</span>`;}
function card(a,context='hand',i=0){
  const keys=a.keywords||[],chosen=(a.type===1?S.skirmishes:S.picks).has(a.key),passive=keys.includes('Passiv');
  const playable=context==='hand'&&a.available&&!S.busy;
  const type=passive?'Passive':a.type===1?'Skirmish':family(a.name,keys)==='life'?'Restoration':family(a.name,keys)==='guard'?'Reaction':family(a.name,keys)==='summon'?'Summon':family(a.name,keys)==='utility'?'Utility':'Ability';
  const status=passive?'Always active':a.available?'Ready to play':a.limit&&a.used>=a.limit?'Uses spent':'Timing / cooldown';
  return `<button class="ability-card ${playable?'playable':''} ${context==='hand'&&!a.available?'unavailable':''} ${context==='deck'&&chosen?'chosen':''}" data-context="${context}" data-key="${escape(a.key||'')}" data-ab="${a.ab_id||''}" data-type="${a.type}" title="${escape(description(a))}" aria-label="${escape(nameOf(a))}${context==='deck'?(chosen?', selected':', select ability'):''}">
    <div class="card-top"><span class="card-type"><span class="diamond"></span>${type}</span>${context==='deck'&&chosen?'<span class="card-corner">✓</span>':`<span class="card-number">${a.limit?`${Math.max(0,a.limit-(a.used||0))} / ${a.limit}`:keys.includes('Super3')?'III':'✧'}</span>`}</div>
    <div class="card-art">${art(a.name,keys,context+i)}</div><div class="card-content"><h3>${escape(nameOf(a))}</h3><p class="card-description">${escape(description(a))}</p><div class="card-keywords">${keys.map(keyword).join('')}</div></div>${context==='hand'?`<div class="card-footer-state"><i></i>${status}</div>`:''}</button>`;
}
function fillIcons(root=document){root.querySelectorAll('[data-icon]').forEach(e=>e.innerHTML=icon(e.dataset.icon));}
function toast(text){clearTimeout(toastTimer);$('#toast').textContent=text;$('#toast').classList.remove('hidden');toastTimer=setTimeout(()=>$('#toast').classList.add('hidden'),5500);}
function showView(view){S.view=view;$$('.view').forEach(e=>e.classList.toggle('hidden',e.id!==view+'-view'));$$('[data-nav]').forEach(e=>e.classList.toggle('active',e.dataset.nav===view));if(view==='abilities')renderLibrary();window.scrollTo({top:0,behavior:'smooth'});}
function openModal(type,html,wide=false){S.modalType=type;const modal=$('#modal');modal.classList.toggle('wide-modal',wide);$('#modal-content').innerHTML=html;fillIcons($('#modal-content'));if(!modal.open)modal.showModal();}
function closeModal(){if(S.modalType==='target'&&S.cancelChoice){S.cancelChoice();return;}$('#modal').close();S.modalType=null;}
function modalHeader(title,sub='',close=true){return `<div class="modal-header"><div><h2>${title}</h2>${sub?`<p class="modal-subtitle">${sub}</p>`:''}</div>${close?'<button class="icon-button" data-close aria-label="Close dialog">'+icon('close')+'</button>':''}</div>`;}
document.addEventListener('click',e=>{if(e.target.closest('[data-close]'))closeModal();});
$('#modal').addEventListener('cancel',e=>{e.preventDefault();closeModal();});
function setConnection(text,offline=false){$('#connection-status').innerHTML='<i></i>'+escape(text);$('#connection-status').classList.toggle('offline',offline);}

function heroHTML(p,mine){
  const state=[];if(p.rage)state.push('+'+p.rage+' Rage');if(p.spott)state.push('Taunt');if(p.shields)state.push('Mirror shield');if(p.secret_count)state.push(p.secret_count+' secret'+(p.secret_count===1?'':'s'));
  return `<div class="hero-image">${portrait(!mine)}</div><div class="hero-info"><div class="hero-name">${escape(p.name)}${mine?'<span class="you-tag">YOU</span>':S.state?.practice?'<span class="bot-label">BOT</span>':''}</div><div class="hp-row">${Math.max(0,p.hp)} <small>/ ${p.max} HP</small></div><div class="hp-track"><div class="hp-fill" style="width:${Math.max(0,Math.min(100,p.hp/p.max*100))}%"></div></div><div class="hero-status">${state.map(escape).join(' · ')||'No active effects'}</div></div>`;
}
function renderState(state){
  if(!state)return;const old=S.state;S.state=state;S.mode=state.mode;
  const me=state.players[state.viewer],enemy=state.players[1-state.viewer];
  if(!me||!enemy)return;
  if(S.selectedChar.pid!==state.viewer)S.selectedChar={pid:state.viewer,kind:'player'};
  const selected=S.selectedChar.kind==='monster'?me.monsters[S.selectedChar.index]:me;
  if(!selected)S.selectedChar={pid:state.viewer,kind:'player'};
  $('#friend-hero').innerHTML=heroHTML(me,true);$('#enemy-hero').innerHTML=heroHTML(enemy,false);
  $('#profile-button').textContent=me.name[0]?.toUpperCase()||'Y';
  if(old){for(const [id,p] of [['friend-hero',me],['enemy-hero',enemy]])if(p.hp<old.players[p.pid]?.hp){const el=$('#'+id);el.classList.remove('damage-flash');void el.offsetWidth;el.classList.add('damage-flash');playSound('hit');}}
  for(const [side,p] of [['friend',me],['enemy',enemy]])$('#'+side+'-monsters').innerHTML=p.monsters.map((m,i)=>`<button class="monster-token ${S.selectedChar.kind==='monster'&&S.selectedChar.pid===p.pid&&S.selectedChar.index===i?'selected':''}" data-monster="${i}" data-pid="${p.pid}" title="${escape(m.name)} · ${m.hp} HP${m.spott?' · Taunt':''}"><span class="monster-icon">${m.spott?'⛨':'♧'}</span><span>${m.hp} HP${m.spott?' · T':''}</span></button>`).join('');
  $('#arena-mode').textContent=S.isOnline?'FRIEND DUEL':'PRACTICE DUEL';$('#ruleset-label').textContent=state.mode.toUpperCase();$('#turn-label').textContent='TURN '+String(Math.max(1,state.turn+1)).padStart(2,'0');
  const mine=state.priority===state.viewer,ready=state.phase===2;let title,detail;
  if(state.phase===0){title=state.picks_ready[state.viewer]?'Loadout locked':'Build your strategy';detail=state.picks_ready[state.viewer]?'Your opponent is choosing their abilities.':'Choose four abilities. Keep them a surprise.';}
  else if(state.phase===1){title=state.bid_ready[state.viewer]?'Bid locked':'Make your opening bid';detail=state.bid_ready[state.viewer]?'Waiting for the opposing bid.':'Pay a little health to seize the first move.';}
  else if(state.phase===3){title=state.winner==='Tie'?'An even match':state.winner===me.name?'Victory is yours':'A worthy opponent';detail='Every duel teaches you a new counter.';}
  else if(S.isOnline&&!S.onlinePeer){title='Opponent disconnected';detail='The duel pauses here. They can rejoin with this tab.';}
  else if(S.busy){title=state.reaction?'The counterplay begins':'Resolving your move';detail='Abilities resolve from the top of the stack.';}
  else if(state.reaction){title=mine?'Your chance to react':'A counter is coming';detail=mine?'Play a Fast ability, or pass to resolve the stack.':'Your opponent has a reaction window.';}
  else{title=mine?'Make your move':enemy.name+' has priority';detail=mine?'A well-timed ability can change everything.':'Your next counter might be the one.';}
  $('#prompt-title').textContent=title;$('#prompt-detail').textContent=detail;
  $('#setup-button').classList.toggle('hidden',state.phase===2);
  $('#setup-button').textContent=state.phase===0?'Choose abilities':state.phase===1?'Place your bid':'View result';
  $('#setup-button').disabled=(state.phase===0&&state.picks_ready[state.viewer])||(state.phase===1&&state.bid_ready[state.viewer]);
  $('#priority-pill').innerHTML='<i></i>'+escape(!ready?state.phase===0?'SECRET LOADOUTS':state.phase===1?'HEALTH BIDDING':'DUEL FINISHED':mine?'You have priority':enemy.name+' has priority');
  const phase=state.turntime<0?-1:state.turntime%5;
  $('#phase-steps').innerHTML=['Start I','Start II','Main phase','End I','End II'].map((p,i)=>`<span class="phase-step ${i===phase?'active':i<phase?'passed':''}">${p}</span>`).join('');
  $('#reaction-indicator').classList.toggle('hidden',!state.reaction);
  const character=selected||me;
  $('#hand').innerHTML=character.attacks.map((a,i)=>card(a,'hand',i)).join('');
  $('#hand-count').textContent=character.attacks.length;$('#hand-title').firstChild.textContent=S.selectedChar.kind==='monster'?character.name+'’s abilities ':'Your abilities ';
  $('#hand-help').textContent=S.selectedChar.kind==='monster'?'Click your portrait to return':mine?'Choose an ability to make your move':'Prepare your next counter';
  $('#pass-button').disabled=S.busy||!ready||!mine||(S.isOnline&&!S.onlinePeer);
  $('#pass-button').innerHTML=icon('pass')+(state.reaction?'Resolve stack':'Pass priority')+'<span class="keyboard-key">Space</span>';
  for(const f of ['start','end','react'])$('#flag-'+f).checked=!!me.flags[f];
  const pending=state.stack.filter(a=>a.status===0);$('#stack-count').textContent=pending.length;
  $('#stack-list').innerHTML=state.stack.length?state.stack.slice(-5).reverse().map(a=>`<div class="stack-item ${a.owner!==state.viewer?'enemy-item':''}"><span class="stack-status">${a.status===0?'Awaiting a reaction':a.status===2?'Countered':'Resolved'}</span><h3>${escape(a.name.replace(' (WIP)',''))}</h3><p>${escape(a.owner_label)}${a.target?' · '+escape(a.target):''}</p></div>`).join(''):'<div class="empty-stack"><div class="empty-symbol">'+icon('cards')+'</div><h3>The quiet before the counter.</h3><p>Played abilities appear here.<br>Choose your moment to react.</p></div>';
  const log=$('#battle-log'),atBottom=log.scrollHeight-log.scrollTop-log.clientHeight<50;log.innerHTML=state.log.map(t=>'<div class="log-entry">'+escape(t)+'</div>').join('');if(atBottom||state.log.length!==old?.log?.length)log.scrollTop=log.scrollHeight;
  $('#draw-button').textContent=state.draw_offer===state.viewer?'Withdraw draw':state.draw_offer!=null?'Accept draw':'Offer draw';
  $('#draw-button').disabled=S.busy||!ready;$('#resign-button').disabled=S.busy||state.phase===3;
  if(S.isOnline){$('#room-code').classList.remove('hidden');$('#room-code').textContent=S.session.room;}else $('#room-code').classList.add('hidden');
  const screenKey=state.phase+':'+(state.picks_ready?.[state.viewer]?'1':'0')+':'+(state.bid_ready?.[state.viewer]?'1':'0');
  if(autoScreen!==screenKey&&!S.busy){autoScreen=screenKey;if(state.phase===0&&!state.picks_ready[state.viewer])openDeck();else if(state.phase===1&&!state.bid_ready[state.viewer])openBid();else if(state.phase===3)openResult();else if(['deck','bid','waiting','result'].includes(S.modalType))closeModal();}
}
function renderLibrary(){
  const list=S.catalog.filter(a=>(S.libraryFilter==='all'||String(a.type)===S.libraryFilter||a.keywords.includes(S.libraryFilter))&&[a.name,a.text,description(a),...a.keywords.map(k=>labels[k]||k)].join(' ').toLowerCase().includes(S.librarySearch.toLowerCase()));
  $('#ability-library').innerHTML=list.length?list.map((a,i)=>card(a,'library',i)).join(''):'<p class="no-results">No abilities match your search.</p>';
  $('#library-count').textContent=S.catalog.length+' abilities to make your own';
}
function showDetail(a){
  if(!a)return;const wip=/WIP/.test(a.name),note=wip?(S.mode==='original'?'This ability has no effect in the original code. Choose Completed rules to use its finished effect.':nameOf(a)==='Zellteilung'?'Completed effect: copies return at full health with refreshed ability uses. Permanent stats and keywords are copied. The sacrifice follows the original death pipeline.':'Completed effect: the second target is optional. Surplus is the first target’s health lost beyond zero after prevention and immediate healing.'):a.keywords?.includes('Passiv')?'Passive abilities apply while held. They do not use an action and cannot be manually played.':'';
  openModal('detail',modalHeader(escape(nameOf(a)),a.type===1?'SKIRMISH ABILITY':'CORE ABILITY')+`<div class="detail-art">${art(a.name,a.keywords,'detail')}</div><div class="modal-body"><p class="detail-text">${escape(description(a))}</p><div class="detail-keywords">${(a.keywords||[]).map(keyword).join('')}</div><div class="detail-note"><strong>Original card text</strong><br>${escape(a.text)}</div>${note?'<div class="detail-note">'+escape(note)+'</div>':''}<div class="modal-footer"><button class="button secondary" data-close>Back to the arena</button></div></div>`);
}

const scriptPromises=new Map();
function loadScript(src){if(scriptPromises.has(src))return scriptPromises.get(src);const p=new Promise((resolve,reject)=>{const s=document.createElement('script');s.src=src;s.onload=resolve;s.onerror=()=>reject(new Error('Could not load the game runtime. Check your connection and retry.'));document.head.appendChild(s);});scriptPromises.set(src,p);return p;}
async function loadEngine(selectedMode='completed'){
  if(enginePromise){await enginePromise;if(loadedMode===selectedMode)return;}
  if(loadedMode===selectedMode&&S.engineReady)return;
  S.engineReady=false;
  enginePromise=(async()=>{
    if(!py){await loadScript('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js');py=await window.loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'});}
    const [engine,bridge]=await Promise.all([fetch('/py/'+(selectedMode==='original'?'engine.py':'engine_completed.py')).then(r=>r.text()),fetch('/py/bridge.py').then(r=>r.text())]);
    try{py.FS.mkdir('/osja');}catch{}
    py.FS.writeFile('/osja/engine.py',engine);py.FS.writeFile('/osja/bridge.py',bridge);
    await py.runPythonAsync("import sys, json, importlib\nif '/osja' not in sys.path: sys.path.insert(0, '/osja')\nsys.modules.pop('engine', None)\nsys.modules.pop('bridge', None)\nimportlib.invalidate_caches()\nimport bridge");
    loadedMode=selectedMode;S.engineReady=true;
  })();
  try{await enginePromise;}finally{enginePromise=null;}
}
async function pyCall(method,args={}){py.globals.set('_osja_request',JSON.stringify([method,args]));return JSON.parse(await py.runPythonAsync('await bridge.call(*json.loads(_osja_request))'));}
window.osjaBridge={choose:async(pid,kind,stateJSON)=>{
  const state=JSON.parse(stateJSON);
  if(state.practice&&pid===1)return JSON.stringify(botChoice(kind,state));
  if(S.isOnline&&pid===1&&S.isHost){
    const id=crypto.randomUUID();const packet={type:'choose',id,kind,state};S.waitingChoice=packet;
    const answer=new Promise((resolve,reject)=>{S.remoteChoice={id,resolve:v=>{S.waitingChoice=null;S.remoteChoice=null;resolve(JSON.stringify(v));},reject:e=>{S.waitingChoice=null;S.remoteChoice=null;reject(e);}};});
    await whisper(packet);
    return answer;
  }
  renderState(state);return JSON.stringify(await chooseUI(kind,state));
}};
function botChoice(kind,state){
  const me=state.players[1],enemy=state.players[0];
  if(kind==='stack')return state.stack.filter(a=>a.status===0&&a.owner===0).at(-1)?.index??state.stack.filter(a=>a.status===0).at(-1)?.index??0;
  if(kind==='ability'){const a=enemy.attacks.find(a=>!a.keywords.includes('Passiv'))||me.attacks[0];return {char:{pid:a===me.attacks[0]?1:0,kind:'player'},ab_id:a.ab_id};}
  const name=state.stack.at(-1)?.name||'';
  return {pid:/Heilung|Horizont|Schild/.test(name)?1:0,kind:'player'};
}
function chooseUI(kind,state){
  return new Promise((resolve,reject)=>{
    const finish=v=>{S.cancelChoice=null;$('#modal').close();S.modalType=null;resolve(v);};
    S.cancelChoice=()=>{S.cancelChoice=null;$('#modal').close();S.modalType=null;reject(new Error('Ability cancelled.'));};
    const me=state.players[state.viewer],enemy=state.players[1-state.viewer];let content='';
    const chars=[...state.players.flatMap(p=>[{...p,kind:'player'},...p.monsters])];
    if(kind.startsWith('character')){
      content='<div class="target-grid">'+chars.map((p,i)=>`<button class="target-button ${p.pid!==state.viewer?'enemy-target':''}" data-target="${i}">${portrait(p.pid!==state.viewer)}<div><h3>${escape(p.name)}${p.pid===state.viewer?' · ally':' · opponent'}</h3><p>${p.hp} / ${p.max} HP${p.spott?' · Taunt':''}</p></div></button>`).join('')+'</div>';
    }else if(kind==='stack'){
      content='<div class="target-ability-list">'+state.stack.filter(a=>a.status===0).reverse().map(a=>`<button class="target-button ${a.owner!==state.viewer?'enemy-target':''}" data-stack="${a.index}"><div><h3>${escape(a.name)}</h3><p>${escape(a.owner_label)} · ${escape(a.target||'No character target')}</p></div>${icon('bolt')}</button>`).join('')+'</div>';
      if(!state.stack.some(a=>a.status===0))content='<p class="form-hint">There are no unresolved abilities to target. Cancel and choose another ability.</p>';
    }else{
      content=chars.map((p,i)=>`<div class="target-side-label">${escape(p.name)}${p.pid===state.viewer?' · ally':' · opponent'}</div><div class="target-ability-list">${p.attacks.map(a=>`<button class="target-button ${p.pid!==state.viewer?'enemy-target':''}" data-ability-target="${a.ab_id}" data-character="${i}"><div><h3>${escape(nameOf(a))}</h3><p>${escape(description(a))}</p></div>${icon('cards')}</button>`).join('')||'<p class="form-hint">No revealed abilities.</p>'}</div>`).join('');
    }
    openModal('target',modalHeader(kind==='stack'?'Choose an ability on the stack':kind==='ability'?'Choose a character’s ability':'Choose your target','Your choice becomes part of this ability’s resolution.',false)+`<div class="modal-body">${content}<div class="modal-footer">${kind==='character-optional'?'<button class="button secondary" id="skip-target">Skip second target</button>':''}<button class="button secondary" id="cancel-target">Cancel ability</button></div></div>`);
    $$('[data-target]').forEach(b=>b.onclick=()=>{const p=chars[Number(b.dataset.target)];finish({pid:p.pid,kind:p.kind,index:p.index});});
    $$('[data-stack]').forEach(b=>b.onclick=()=>finish(Number(b.dataset.stack)));
    $$('[data-ability-target]').forEach(b=>b.onclick=()=>{const p=chars[Number(b.dataset.character)];finish({char:{pid:p.pid,kind:p.kind,index:p.index},ab_id:Number(b.dataset.abilityTarget)});});
    $('#cancel-target').onclick=()=>S.cancelChoice();if($('#skip-target'))$('#skip-target').onclick=()=>finish(null);
  });
}
async function syncState(){
  const own=await pyCall('snapshot',{viewer:0});renderState(own);
  if(S.isOnline&&S.isHost&&S.guest)await whisper({type:'state',state:await pyCall('snapshot',{viewer:1})});
}
async function saveCheckpoint(){
  if(!S.isOnline||!S.isHost)return;
  const graph=await pyCall('checkpoint');
  try{sessionStorage.setItem('osja-checkpoint',JSON.stringify({room:S.session.room,guest:S.guest,graph}));}catch{toast('This browser could not save a reconnect checkpoint. Keep the host tab open.');}
}
async function executeHost(pid,action,data={}){
  if(S.isOnline&&S.gameStarted&&!S.onlinePeer&&!['flags','resign'].includes(action))throw new Error('Wait for your opponent to reconnect.');
  S.busy=true;if(S.state)renderState(S.state);
  const saved=await pyCall('checkpoint');
  try{await pyCall('dispatch',{pid,action,data});await syncState();await saveCheckpoint();playSound('play');}
  catch(e){await pyCall('restore',saved);await syncState();throw e;}
  finally{S.busy=false;if(S.state)renderState(S.state);}
}
async function perform(action,data={}){
  if(S.busy)return;S.busy=true;if(S.state)renderState(S.state);
  try{
    if(S.isOnline&&!S.isHost){
      if(!S.onlinePeer)throw new Error('The host is reconnecting. Your duel will resume.');
      const id=crypto.randomUUID();
      const reply=new Promise((resolve,reject)=>{const timer=setTimeout(()=>{pendingRPC.delete(id);reject(new Error('The host has not confirmed this action. Reconnect before trying again.'));},30000);pendingRPC.set(id,{resolve,reject,timer});});
      await roomChannel.publish('rpc',{id,action,data});await reply;
    }else{
      const task=()=>executeHost(0,action,data);hostQueue=hostQueue.then(task,task);await hostQueue;
      if(!S.isOnline)await pumpBot();
    }
  }catch(e){console.error(e);toast(cleanError(e));}
  finally{S.busy=false;if(S.state)renderState(S.state);}
}
function cleanError(e){const msg=e.message||String(e);if(msg.includes('Ability cancelled')||msg.includes('Selection cancelled'))return 'Ability cancelled. Your move was restored.';return msg.split('\n').filter(Boolean).at(-1)||'Something interrupted the move. Please try again.';}
async function pumpBot(){
  if(botRunning||S.isOnline)return;botRunning=true;
  try{let steps=0;while(S.state?.phase===2&&S.state.priority===1&&steps++<20){
    await new Promise(r=>setTimeout(r,450));
    // Bot options are obtained privately from the same Python availability logic.
    const bot=await pyCall('snapshot',{viewer:1}),own=bot.players[1],opts=own.attacks.filter(a=>a.available);
    let a=own.hp<280?opts.find(a=>a.name==='Heilung'):null;
    a=a||opts.find(a=>a.name==='Schwertschlag')||opts.find(a=>a.name==='Seelenschlag')||opts.find(a=>a.name==='Wand')||opts[0];
    if(a&&!bot.reaction)await executeHost(1,'play',{char:{pid:1,kind:'player'},ab_id:a.ab_id});
    else await executeHost(1,'pass');
  }}finally{botRunning=false;}
}
async function startPractice(selectedMode='completed'){
  if(S.busy)return;S.busy=true;S.isOnline=false;S.session=null;S.guest=null;S.onlinePeer=false;S.gameStarted=false;S.mode=selectedMode;S.selectedChar={pid:0,kind:'player'};autoScreen=null;
  clearTimeout(guestWaitTimer);realtime?.close();realtime=null;sessionStorage.removeItem('osja-session');sessionStorage.removeItem('osja-checkpoint');
  setConnection('Preparing the arena');$('#prompt-title').textContent='Preparing your abilities';$('#prompt-detail').textContent='Loading the original game engine. First visits take a moment.';$('#setup-button').disabled=true;
  try{await loadEngine(selectedMode);await pyCall('start',{names:[S.name,'The Wanderer'],selected_mode:selectedMode,is_practice:true});S.busy=false;await syncState();setConnection('Practice arena');closeModal();showView('arena');}
  catch(e){S.busy=false;setConnection('Runtime unavailable',true);$('#setup-button').classList.remove('hidden');$('#setup-button').textContent='Retry loading';$('#setup-button').disabled=false;toast(cleanError(e));}
}

function openOnline(action='create'){
  if(S.isOnline){openWaiting();return;}
  openModal('online',modalHeader('A good duel takes two.','Create a private room, share the code, and outplay a friend.')+`<div class="modal-body"><div class="room-tabs"><button data-room-tab="create" class="${action==='create'?'active':''}">Create a room</button><button data-room-tab="join" class="${action==='join'?'active':''}">Join a friend</button></div><form id="room-form"><label class="form-label" for="player-name">Your name</label><input id="player-name" class="form-input" maxlength="24" required value="${escape(S.name==='You'?'':S.name)}" placeholder="What should we call you?" autocomplete="nickname">${action==='join'?'<label class="form-label" for="join-code">Room code</label><input class="form-input code-input" id="join-code" minlength="8" maxlength="8" required placeholder="ABCD2345" value="'+escape(new URL(location.href).searchParams.get('room')||'')+'">':'<label class="form-label" for="room-rules">Ruleset</label><select class="form-select" id="room-rules"><option value="completed">Completed — both unfinished abilities implemented</option><option value="original">Original — exact submitted Python engine</option></select><p class="form-hint">Both players use the host’s ruleset. Each player’s unrevealed abilities stay hidden in the interface.</p>'}<div id="room-error"></div><div class="modal-footer"><button type="button" class="button secondary" data-close>Back</button><button type="submit" class="button primary" id="room-submit">${action==='create'?'Create room':'Join room'}</button></div></form></div>`);
  $$('[data-room-tab]').forEach(b=>b.onclick=()=>{const name=$('#player-name').value;if(name.trim())S.name=name.trim();openOnline(b.dataset.roomTab);});
  $('#room-form').onsubmit=async e=>{e.preventDefault();const button=$('#room-submit');button.disabled=true;button.textContent='Connecting…';const name=$('#player-name').value.trim();try{const session=await post('/api/room',{action,name,code:$('#join-code')?.value,mode:$('#room-rules')?.value});S.name=name;localStorage.setItem('osja-name',name);await connectOnline(session);}catch(err){$('#room-error')?.replaceChildren();if($('#room-error'))$('#room-error').innerHTML='<div class="error-message">'+escape(cleanError(err))+'</div>';else toast(cleanError(err));button.disabled=false;button.textContent=action==='create'?'Create room':'Join room';}};
}
async function post(path,data){const r=await fetch(path,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(data)});const body=await r.json();if(!r.ok)throw new Error(body.error||'Room service unavailable');return body;}
function whisper(packet,id=S.guest?.id){if(!id)return Promise.resolve();return realtime.channels.get('osja:'+S.session.room+':'+id).publish('packet',packet);}
async function connectOnline(session,resuming=false){
  S.isOnline=true;S.isHost=session.role==='host';S.session=session;S.mode=session.mode;S.guest=null;S.gameStarted=false;S.onlinePeer=false;S.busy=false;autoScreen=null;S.hostId=S.isHost?session.id:null;
  sessionStorage.setItem('osja-session',JSON.stringify(session));setConnection('Connecting to room');showView('arena');
  await loadScript('https://cdn.ably.com/lib/ably.min-2.js');
  realtime?.close();realtime=new Ably.Realtime({clientId:session.id,authCallback:(_,cb)=>post('/api/token',{proof:session.proof}).then(t=>cb(null,t),e=>cb(e,null))});
  realtime.connection.on(change=>{if(change.current==='connected'){setConnection(S.onlinePeer?'Friend connected':'Room '+session.room);if(!S.isHost&&roomChannel)roomChannel.publish('hello',{name:session.name}).catch(()=>{});}else if(['disconnected','suspended','failed'].includes(change.current)){S.onlinePeer=false;setConnection('Reconnecting…',true);if(S.state)renderState(S.state);}});
  const connected=new Promise((resolve,reject)=>{if(realtime.connection.state==='connected')return resolve();const timer=setTimeout(()=>reject(new Error('Realtime connection timed out. Check your connection.')),20000);realtime.connection.once('connected',()=>{clearTimeout(timer);resolve();});realtime.connection.once('failed',change=>{clearTimeout(timer);reject(new Error(change.reason?.message||'Ably rejected the connection. The API key may need replacing.'));});});
  await connected;
  const prefix='osja:'+session.room+':';roomChannel=realtime.channels.get(prefix+'room');privateChannel=realtime.channels.get(prefix+session.id);
  await privateChannel.subscribe('packet',handlePacket);
  if(S.isHost){
    setConnection('Preparing room');await loadEngine(session.mode);
    if(resuming){try{const saved=JSON.parse(sessionStorage.getItem('osja-checkpoint'));if(saved?.room===session.room){await pyCall('restore',saved.graph);S.guest=saved.guest;S.gameStarted=true;await syncState();}}catch(e){toast('The last checkpoint could not be restored. Create a fresh room.');}}
    await roomChannel.subscribe('hello',async message=>{
      if(!message.clientId?.startsWith('guest-'))return;
      // Rejoining a target prompt must not queue behind the action awaiting it.
      if(S.guest?.id===message.clientId&&S.waitingChoice){
        S.onlinePeer=true;
        await whisper({type:'welcome',hostId:session.id,mode:session.mode});
        await whisper(S.waitingChoice);
        return;
      }
      const task=async()=>{
        if(S.guest&&S.guest.id!==message.clientId){await whisper({type:'error',message:'This room already has two duelists.'},message.clientId);return;}
        if(!S.guest){const name=String(message.data?.name||'Opponent').trim().slice(0,24);S.guest={id:message.clientId,name:name===session.name?name+' II':name};}
        S.onlinePeer=true;
        if(!S.gameStarted){await pyCall('start',{names:[session.name,S.guest.name],selected_mode:session.mode,is_practice:false});S.gameStarted=true;}
        await whisper({type:'welcome',hostId:session.id,mode:session.mode});await syncState();await saveCheckpoint();if(S.waitingChoice)await whisper(S.waitingChoice);setConnection('Friend connected');
      };hostQueue=hostQueue.then(task,task);hostQueue.catch(e=>toast(cleanError(e)));
    });
    await roomChannel.subscribe('rpc',message=>{
      if(message.clientId!==S.guest?.id)return;const req=message.data||{};
      if(typeof req.id!=='string'||!['pick','bid','flags','pass','play','resign','draw','rematch'].includes(req.action))return;
      if(seenRPC.has(req.id)){const result=seenRPC.get(req.id);if(result)whisper(result);return;}
      seenRPC.set(req.id,null);
      const task=async()=>{let packet;try{await executeHost(1,req.action,req.data);packet={type:'ack',id:req.id,ok:true};}catch(e){packet={type:'ack',id:req.id,ok:false,error:cleanError(e)};}seenRPC.set(req.id,packet);if(seenRPC.size>200)seenRPC.delete(seenRPC.keys().next().value);await whisper(packet);};
      hostQueue=hostQueue.then(task,task);hostQueue.catch(e=>toast(cleanError(e)));
    });
    await roomChannel.subscribe('answer',message=>{if(message.clientId!==S.guest?.id||message.data?.id!==S.remoteChoice?.id)return;if(message.data.cancelled)S.remoteChoice.reject(new Error('Ability cancelled.'));else S.remoteChoice.resolve(message.data.result);});
  }
  await roomChannel.presence.subscribe(()=>{roomChannel.presence.get().then(members=>{const id=S.isHost?S.guest?.id:S.hostId;S.onlinePeer=!!id&&members.some(m=>m.clientId===id);setConnection(S.onlinePeer?'Friend connected':S.gameStarted?'Opponent reconnecting':'Room '+session.room,!S.onlinePeer&&S.gameStarted);if(S.gameStarted&&S.state)renderState(S.state);}).catch(()=>{});});
  await roomChannel.presence.enter({name:session.name});
  if(S.isHost){if(!S.gameStarted)openWaiting();else await syncState();}
  else {openWaiting();await roomChannel.publish('hello',{name:session.name});guestWaitTimer=setTimeout(()=>{if(!S.gameStarted)toast('No host response yet. Check the code and ask your friend to keep their host tab open.');},15000);}
}
async function handlePacket(message){
  if(!message.clientId?.startsWith('host-')||S.isHost)return;
  if(S.hostId&&S.hostId!==message.clientId)return;
  const packet=message.data;
  if(packet.type==='welcome'){S.hostId=message.clientId;S.mode=packet.mode;S.onlinePeer=true;setConnection('Friend connected');}
  else if(packet.type==='state'){clearTimeout(guestWaitTimer);S.hostId=message.clientId;S.onlinePeer=true;S.gameStarted=true;renderState(packet.state);setConnection('Friend connected');}
  else if(packet.type==='ack'){const req=pendingRPC.get(packet.id);if(!req)return;clearTimeout(req.timer);pendingRPC.delete(packet.id);packet.ok?req.resolve():req.reject(new Error(packet.error));}
  else if(packet.type==='choose'){S.gameStarted=true;S.busy=false;renderState(packet.state);try{const result=await chooseUI(packet.kind,packet.state);S.busy=true;renderState(S.state);await roomChannel.publish('answer',{id:packet.id,result});}catch{await roomChannel.publish('answer',{id:packet.id,cancelled:true});}}
  else if(packet.type==='error'){toast(packet.message);closeModal();}
}
function openWaiting(){
  const host=S.isHost;
  openModal('waiting',modalHeader(S.gameStarted?'Your duel room':host?'Your opponent is one code away.':'Entering the arena…',host?'Send this code or an invite link to your friend.':'Waiting for the host to welcome you into the duel.')+`<div class="modal-body"><div class="waiting-code">${escape(S.session.room)}</div>${!S.gameStarted?'<div class="waiting-animation"></div>':''}<p class="waiting-message">${S.gameStarted?'Both duelists are in. Keep this tab open to stay in the match.':host?'Your friend can join from another browser or device.<br>Keep this host tab open while you play.':'The room host needs to keep their tab open.<br>Check the code if the room does not appear.'}</p><div class="modal-footer"><button class="button secondary" id="leave-room">Leave room</button><button class="button primary" id="copy-invite">${icon('copy')}Copy invite link</button>${S.gameStarted?'<button class="button secondary" data-close>Back to duel</button>':''}</div></div>`);
  $('#copy-invite').onclick=copyInvite;$('#leave-room').onclick=()=>{closeModal();startPractice(S.mode);};
}
async function copyInvite(){const link=location.origin+'/?room='+S.session.room;try{await navigator.clipboard.writeText(link);toast('Invite link copied. Your friend can join with '+S.session.room+'.');}catch{toast('Room code: '+S.session.room);}}

function openDeck(){
  if(!S.state||S.state.phase!==0||S.state.picks_ready[S.state.viewer])return;
  const own=S.state.own_picks||{};if(own.base?.length)S.picks=new Set(own.base);
  openModal('deck',modalHeader('Build your strategy.','Choose 4 core abilities. Your opponent only sees passives until you use or reveal the rest.')+'<div class="modal-body"><div class="deck-toolbar"><label class="search-field">'+icon('search')+'<input id="deck-search" placeholder="Find your next move…" aria-label="Search loadout abilities"></label><span class="deck-counter" id="deck-counter"></span><div class="deck-slots" id="deck-slots"></div></div><div class="deck-pool" id="deck-pool"></div><div class="deck-bottom"><p id="deck-note"></p><button class="button primary" id="lock-deck">Lock in abilities</button></div></div>',true);
  renderDeck();$('#deck-search').oninput=renderDeck;
  $('#lock-deck').onclick=async()=>{const data={base:[...S.picks],skirmishes:S.picks.has('Immer_vorbereitet')?[...S.skirmishes]:[]};closeModal();await perform('pick',data);};
}
function renderDeck(){
  const max=S.picks.has('Verführerisches_Angebot')?6:4,needSkirmishes=S.picks.has('Immer_vorbereitet'),query=$('#deck-search')?.value.toLowerCase()||'';
  const match=a=>[a.name,description(a),...a.keywords].join(' ').toLowerCase().includes(query);
  let html=S.catalog.filter(a=>a.type===0&&match(a)).map((a,i)=>card(a,'deck',i)).join('');
  if(needSkirmishes)html+='<h3 class="deck-divider">Always prepared · choose 3 skirmishes</h3>'+S.catalog.filter(a=>a.type===1&&match(a)).map((a,i)=>card(a,'deck',i+100)).join('');
  $('#deck-pool').innerHTML=html||'<p class="no-results">No abilities match your search.</p>';
  $('#deck-counter').textContent=S.picks.size+' / '+max+(needSkirmishes?' · '+S.skirmishes.size+' / 3':'');
  $('#deck-slots').innerHTML=Array.from({length:max},(_,i)=>'<span class="deck-slot '+(i<S.picks.size?'filled':'')+'">'+(i<S.picks.size?'✧':'')+'</span>').join('');
  $('#deck-note').textContent=S.picks.size>max?'Remove '+(S.picks.size-max)+' core abilities to continue.':needSkirmishes?'Your skirmishes are extra picks, included with Immer vorbereitet.':S.picks.has('Verführerisches_Angebot')?'A tempting offer: 6 abilities, but only 400 starting health.':'Try a damage ability, a counter, healing, and an Extra.';
  $('#lock-deck').disabled=S.picks.size!==max||(needSkirmishes&&S.skirmishes.size!==3)||S.busy;
}
function openBid(){
  if(!S.state||S.state.phase!==1||S.state.bid_ready[S.state.viewer])return;
  const me=S.state.players[S.state.viewer],max=me.hp-200;
  openModal('bid',modalHeader('How much is the first move worth?','Both bids are paid. The higher bidder starts; ties are random.')+`<div class="modal-body"><div class="bid-number"><strong id="bid-amount">0</strong><span> HP</span></div><p class="bid-preview">You’ll enter the duel with <strong id="bid-health">${me.hp}</strong> / ${me.max} health.</p><input class="bid-slider" type="range" id="bid-range" min="0" max="${max}" step="5" value="0" aria-label="Health bid"><div class="bid-labels"><span>Keep all your health</span><span>Bid ${max} HP</span></div><p class="form-hint">Bids use multiples of 5. You always keep at least 200 health. Your bid stays hidden until both players lock in.</p><div class="modal-footer"><button class="button primary" id="lock-bid">Lock in bid</button></div></div>`);
  $('#bid-range').oninput=()=>{$('#bid-amount').textContent=$('#bid-range').value;$('#bid-health').textContent=me.hp-Number($('#bid-range').value);};
  $('#lock-bid').onclick=()=>{const amount=Number($('#bid-range').value);closeModal();perform('bid',{amount});};
}
function openResult(){
  if(!S.state||S.state.phase!==3)return;const state=S.state,me=state.players[state.viewer],won=state.winner===me.name,tie=state.winner==='Tie';
  openModal('result',`<div class="modal-body"><div class="result-symbol">${won?'✧':tie?'◇':'⛨'}</div><h2 class="result-title">${won?'A beautifully played victory.':tie?'Perfectly matched.':'Every loss has a lesson.'}</h2><p class="result-desc">${tie?'Both duelists agreed to a draw.':escape(state.winner)+' wins the duel.'}<br>One more round. One different strategy.</p><div class="result-stats"><div><strong>${Math.max(1,state.turn+1)}</strong><span>TURNS PLAYED</span></div><div><strong>${me.attacks_used}</strong><span>ABILITIES RESOLVED</span></div><div><strong>${Math.max(0,me.hp)}</strong><span>HEALTH LEFT</span></div></div><div class="modal-footer"><button class="button secondary" data-close>Review duel</button><button class="button primary" id="rematch-button" ${state.rematches.includes(state.viewer)?'disabled':''}>${state.rematches.includes(state.viewer)?'Waiting for opponent':'Play again'}</button></div></div>`);
  $('#rematch-button').onclick=()=>{S.picks.clear();S.skirmishes.clear();autoScreen=null;closeModal();perform('rematch');};playSound(won?'win':'play');
}
function openSettings(){
  openModal('settings',modalHeader('Make the arena yours.','Sound, names and the rules you play by.')+`<div class="modal-body"><label class="form-label" for="settings-name">Your name</label><input id="settings-name" class="form-input" maxlength="24" value="${escape(S.name)}"><label class="switch-row"><span>Subtle game sounds</span><input id="settings-sound" type="checkbox" ${S.sound?'checked':''}><span class="switch"></span></label><p class="form-hint">Keyboard: Space to pass priority, 1–9 to play an ability, Esc to close a dialog. Names update in your next duel.</p><div class="mode-note"><p>Current rules: <strong>${S.mode==='original'?'Original':'Completed'}</strong>. To switch rules, start a new practice duel or choose a ruleset when creating a room.</p></div><div class="modal-footer"><button class="button secondary" id="practice-original">Original practice</button><button class="button primary" id="save-settings">Save preferences</button></div></div>`);
  $('#save-settings').onclick=()=>{const name=$('#settings-name').value.trim().slice(0,24);if(name){S.name=name;localStorage.setItem('osja-name',name);}S.sound=$('#settings-sound').checked;localStorage.setItem('osja-sound',S.sound?'on':'off');$('#sound-toggle').setAttribute('aria-label',S.sound?'Disable sound':'Enable sound');closeModal();toast('Preferences saved.');};
  $('#practice-original').onclick=()=>{closeModal();startPractice('original');};
}
let audio;
function playSound(type){if(!S.sound)return;try{audio=audio||new (window.AudioContext||window.webkitAudioContext)();const osc=audio.createOscillator(),gain=audio.createGain();osc.connect(gain);gain.connect(audio.destination);osc.type='sine';const now=audio.currentTime;osc.frequency.setValueAtTime(type==='hit'?180:type==='win'?660:420,now);osc.frequency.exponentialRampToValueAtTime(type==='hit'?80:240,now+.15);gain.gain.setValueAtTime(.035,now);gain.gain.exponentialRampToValueAtTime(.001,now+.18);osc.start(now);osc.stop(now+.2);}catch{}}

document.addEventListener('click',e=>{
  const nav=e.target.closest('[data-nav]');if(nav)showView(nav.dataset.nav);
  const c=e.target.closest('.ability-card');if(c){
    const context=c.dataset.context;
    if(context==='deck'){const set=c.dataset.type==='1'?S.skirmishes:S.picks;if(set.has(c.dataset.key))set.delete(c.dataset.key);else{const max=c.dataset.type==='1'?3:S.picks.has('Verführerisches_Angebot')||c.dataset.key==='Verführerisches_Angebot'?6:4;if(set.size>=max){toast('Remove a selected ability before adding another.');return;}set.add(c.dataset.key);}renderDeck();}
    else if(context==='library')showDetail(S.catalog.find(a=>a.key===c.dataset.key));
    else if(S.state){const me=S.state.players[S.state.viewer],owner=S.selectedChar.kind==='monster'?me.monsters[S.selectedChar.index]:me,a=owner?.attacks.find(a=>a.ab_id===Number(c.dataset.ab));if(a?.available&&!S.busy)perform('play',{char:S.selectedChar,ab_id:a.ab_id});else showDetail(a);}
  }
  const monster=e.target.closest('[data-monster]');if(monster&&S.state){if(Number(monster.dataset.pid)===S.state.viewer){S.selectedChar={pid:S.state.viewer,kind:'monster',index:Number(monster.dataset.monster)};renderState(S.state);}else{const p=S.state.players[1-S.state.viewer].monsters[Number(monster.dataset.monster)];toast(p.name+': '+p.hp+' HP · '+p.attacks.map(a=>a.name).join(', '));}}
});
$('#friend-hero').onclick=()=>{if(S.state){S.selectedChar={pid:S.state.viewer,kind:'player'};renderState(S.state);}};
$('#pass-button').onclick=()=>perform('pass');$('#online-button').onclick=()=>openOnline();$('#practice-button').onclick=()=>{if(S.state?.phase===2){openModal('practice',modalHeader('A fresh start?','Start a new practice duel with a new ruleset.')+'<div class="modal-body"><p class="form-hint">Starting practice leaves your current duel. Keep an online host tab open for your friend if you plan to continue.</p><div class="modal-footer"><button class="button secondary" data-close>Keep playing</button><button class="button secondary" id="start-classic">Original</button><button class="button primary" id="start-completed">Completed</button></div></div>');$('#start-classic').onclick=()=>{closeModal();startPractice('original');};$('#start-completed').onclick=()=>{closeModal();startPractice('completed');};}else startPractice(S.mode);};
$('#setup-button').onclick=()=>{if(!S.engineReady&&!S.isOnline)startPractice(S.mode);else if(S.state?.phase===0)openDeck();else if(S.state?.phase===1)openBid();else if(S.state?.phase===3)openResult();else startPractice(S.mode);};
$('#settings-button').onclick=openSettings;$('#profile-button').onclick=openSettings;$('#quick-rules').onclick=()=>showView('rules');$('#stack-help').onclick=()=>{toast('Abilities resolve last played first. Turn on “Opponent’s ability” to take priority and answer with a Fast ability.');};
$('#room-code').onclick=copyInvite;
$('#sound-toggle').onclick=()=>{S.sound=!S.sound;localStorage.setItem('osja-sound',S.sound?'on':'off');$('#sound-toggle').setAttribute('aria-label',S.sound?'Disable sound':'Enable sound');toast(S.sound?'Sound enabled.':'Sound muted.');playSound('play');};
$('#library-search').oninput=e=>{S.librarySearch=e.target.value;renderLibrary();};$$('[data-filter]').forEach(b=>b.onclick=()=>{S.libraryFilter=b.dataset.filter;$$('[data-filter]').forEach(x=>x.classList.toggle('active',x===b));renderLibrary();});
for(const flag of ['start','end','react'])$('#flag-'+flag).onchange=()=>{if(S.state)perform('flags',{start:$('#flag-start').checked,end:$('#flag-end').checked,react:$('#flag-react').checked});};
$('#draw-button').onclick=()=>{if(S.state?.practice){toast('The Wanderer accepts your draw. Try a new strategy.');(async()=>{await perform('draw');await executeHost(1,'draw');})();}else perform('draw');};
$('#resign-button').onclick=()=>{if(!S.state||S.busy)return;openModal('resign',modalHeader('Concede this duel?','Your opponent will win this round. A rematch is always an option.')+'<div class="modal-body"><div class="modal-footer"><button class="button secondary" data-close>Keep playing</button><button class="button primary" id="confirm-resign">Concede duel</button></div></div>');$('#confirm-resign').onclick=()=>{closeModal();perform('resign');};};
document.addEventListener('keydown',e=>{if($('#modal').open||/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName))return;if(e.code==='Space'){e.preventDefault();if(!$('#pass-button').disabled)perform('pass');}else if(/^[1-9]$/.test(e.key)){const c=$$('#hand .ability-card')[Number(e.key)-1];c?.click();}});

async function boot(){
  fillIcons();
  try{
    const [catalog,rules]=await Promise.all([fetch('/catalog.json').then(r=>r.json()),fetch('/rules.html').then(r=>r.text())]);S.catalog=catalog;$('#rules-view').innerHTML=rules;fillIcons($('#rules-view'));renderLibrary();
    const initial=S.catalog.filter(a=>['Schwertschlag','Konter','Heilung','Messerstich'].includes(a.key));$('#hand').innerHTML=initial.map((a,i)=>card(a,'hand',i)).join('');
    const fake={name:S.name,hp:500,max:500,secret_count:0};$('#friend-hero').innerHTML=heroHTML(fake,true);$('#enemy-hero').innerHTML=heroHTML({...fake,name:'The Wanderer'},false);
    $('#phase-steps').innerHTML=['Start I','Start II','Main phase','End I','End II'].map((p,i)=>'<span class="phase-step '+(i===2?'active':'')+'">'+p+'</span>').join('');
    $('#stack-list').innerHTML='<div class="empty-stack"><div class="empty-symbol">'+icon('cards')+'</div><h3>The quiet before the counter.</h3><p>Played abilities appear here.<br>Choose your moment to react.</p></div>';
    $('#battle-log').innerHTML='<div class="log-entry">Welcome to OSJA. Your first counter is waiting.</div>';
    const saved=sessionStorage.getItem('osja-session'),room=new URL(location.href).searchParams.get('room');
    if(saved){try{await connectOnline(JSON.parse(saved),true);return;}catch(e){sessionStorage.removeItem('osja-session');S.isOnline=false;toast(cleanError(e));}}
    if(room){openOnline('join');return;}
    await startPractice();
  }catch(e){toast(cleanError(e));setConnection('Could not start arena',true);}
}
boot();
