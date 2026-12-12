import {icon,art,portrait,mages} from './art.js';
import {fighter,monsterArt,creatureKind} from './scene.js';
import {builds} from './comps.js';
import {settleClock,clockWindow} from './turn-clock.js';

const $=s=>document.querySelector(s);
const $$=s=>[...document.querySelectorAll(s)];
const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const nameOf=a=>a.name.replace(' (WIP)','').replace(/^Zauberkunst(?:st)?ück - Teil /,'Zauberkunststück - Part ');
const S={state:null,catalog:[],view:'arena',busy:false,guestChoicePending:false,engineReady:false,isOnline:false,isHost:false,session:null,guest:null,hostId:null,onlinePeer:false,gameStarted:false,selectedChar:{pid:0,kind:'player'},mode:'completed',name:localStorage.getItem('osja-name')||'You',libraryFilter:'all',librarySearch:'',sound:localStorage.getItem('osja-sound')==='on',picks:new Set(),skirmishes:new Set(),modalType:null};
let py=null,loadedMode=null,enginePromise=null,realtime=null,roomChannel=null,privateChannel=null,hostQueue=Promise.resolve(),botRunning=false,choiceCounter=0,toastTimer,autoScreen=null,guestWaitTimer;
let loadedEngineSources=null;
const pendingRPC=new Map(),seenRPC=new Map();
let resumeTargetChoice=null;
const duelBusy=()=>S.busy||S.guestChoicePending||resumeTargetChoice!==null;
let clockPassPending=false;
const clockHost=()=>!S.isOnline||S.isHost;
function setClockWindow(state,pid){S.clock=clockWindow(S.clock,state,pid,Date.now());if(!S.clock&&S.isHost)try{sessionStorage.removeItem('osja-live-clock');}catch{}}
function pauseClock(){if(S.clock){settleClock(S.clock,Date.now());S.clock.pid=null;persistClock();}}
function clockSnapshot(){if(!S.clock)return null;settleClock(S.clock,Date.now());const {turn,remaining,glasses,pid}=S.clock;return {turn,remaining:[...remaining],glasses:[...glasses],pid};}
let lastClockPersist=0;
function persistClock(){if(!S.isOnline||!S.isHost||!S.session||!S.clock)return;try{sessionStorage.setItem('osja-live-clock',JSON.stringify({room:S.session.room,clock:clockSnapshot()}));}catch{}}
function acceptClock(clock){S.clockView=clock?{...clock,received:Date.now()}:null;}
function publishClock(){const clock=clockSnapshot();if(S.isOnline&&S.isHost&&S.guest)whisper({type:'clock',clock}).catch(()=>{});}
function displayedClock(){if(clockHost())return clockSnapshot();const c=S.clockView;if(!c)return null;const predicted={...c,remaining:[...c.remaining],glasses:[...c.glasses],since:c.received};settleClock(predicted,Date.now());return predicted;}
const hourglassIcon='<svg viewBox="0 0 16 16" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.25" stroke-linecap="round" stroke-linejoin="round"><path d="M4 2h8M4 14h8M5 2v2.2c0 1.4 1.5 2.5 3 3.8-1.5 1.3-3 2.4-3 3.8V14m6-12v2.2c0 1.4-1.5 2.5-3 3.8 1.5 1.3 3 2.4 3 3.8V14"/><path class="hourglass-sand" d="M6.5 4.5h3L8 6.4zM6.4 12.4 8 10.1l1.6 2.3z" fill="currentColor" stroke="none"/></svg>';
function clockMarkup(p){return '<span class="clock-display"><span class="turn-clock" data-clock-pid="'+p.pid+'" aria-label="Turn time"></span><span class="hourglasses" data-glasses-pid="'+p.pid+'"></span></span>';}
function paintClock(){const c=displayedClock();for(const el of $$('[data-clock-pid]')){const p=Number(el.dataset.clockPid),seconds=Math.ceil((c?.remaining[p]??120000)/1000);const label=Math.floor(seconds/60)+':'+String(seconds%60).padStart(2,'0');if(el.textContent!==label)el.textContent=label;el.classList.toggle('clock-low',seconds<=15);el.classList.toggle('clock-running',c?.pid===p);el.parentElement.classList.toggle('clock-active',c?.pid===p);}for(const el of $$('[data-glasses-pid]')){const n=c?.glasses[Number(el.dataset.glassesPid)]??3;if(el.dataset.count!==String(n)){el.dataset.count=String(n);el.innerHTML=Array.from({length:3},(_,i)=>'<span class="hourglass '+(i<n?'':'spent')+'" aria-hidden="true">'+hourglassIcon+'</span>').join('');}el.title=n+' of 3 hourglasses remaining';el.setAttribute('aria-label',el.title);}}
function clockTick(){if(S.state?.phase!==2&&!S.clockTimeout)return;if(clockHost()&&S.clock){const spent=settleClock(S.clock,Date.now());if(spent)publishClock();if(spent||Date.now()-lastClockPersist>=1000){lastClockPersist=Date.now();persistClock();}const p=S.clock.pid;if(p!==null&&S.clock.remaining[p]===0){if(S.clockTimeout){const timeout=S.clockTimeout;S.clockTimeout=null;timeout();}else if(!duelBusy()&&!clockPassPending&&(!S.isOnline||S.onlinePeer)&&S.state.priority===p){const turn=S.clock.turn;clockPassPending=true;const task=async()=>{try{if(S.state?.phase===2&&S.state.turn===turn&&S.state.priority===p&&S.clock?.remaining[p]===0)await executeHost(p,'pass');if(!S.isOnline)await pumpBot();}catch(e){toast(cleanError(e));}finally{clockPassPending=false;}};hostQueue=hostQueue.then(task,task);}}}paintClock();}
setInterval(clockTick,200);
const labels={Schnell:'Fast',Extra:'Extra',Passiv:'Passive',Einmalig:'Once',Zweimalig:'Twice',Dreimalig:'3 uses',Super2:'Super 2',Super3:'Super 3','nicht Schnell':'Slow','kein Schaden':'No damage','nicht konterbar':'Uncounterable','nicht veränderbar':'Fixed damage'};
const descriptions={
 'Alles oder nichts':'Remove one of the caster’s abilities (no limited-use or Super keyword). Choose its targets now; resolve it twice after the next opposing turn.',
 'Alles wird gut!':'Bring two random monsters back from your graveyard.',
 'Bitte extra!':'Counter an Extra ability on the stack.',
 'Feuerkobold':'Summon a 0 / 50 monster. Deal 50 damage.',
 'Feurige Waffen':'Gain 10 permanent Rage.',
 'Finale':'Deal 150 damage.',
 'Finales Ritual':'Deal damage equal to all health lost during your own turns.',
 'Freund der Tiere':'Summon a 50 / 50 monster.',
 'Gedankenkontrolle':'Reveal your opponent’s abilities. Choose one and use it as if they played it.',
 'Geheime Mission':'Deal 90 damage.',
 'Gelbe Karte':'Deal 100 damage. The second resolved Yellow Card deals 250 instead.',
 'Geschenk des Lebens':'Give every friendly monster +50 current and maximum health.',
 'Gleichheit':'Set your opponent’s current and maximum health equal to yours.',
 'Hartes Training':'Gain 20 permanent Rage.',
 'Heilung':'Restore up to 100 health to a character.',
 'Immer vorbereitet':'Choose 3 additional skirmishes before the duel.',
 'Karnickel':'Summon three 0 / 10 monsters.',
 'Konter':'Counter an unresolved ability on the stack.',
 'Langsam, aber sicher':'Deal 10 damage for each of your successfully resolved abilities, including this one.',
 'Lebender Baum':'Summon a 0 / 150 monster.',
 'Lebender Schild':'Give a character Taunt. Damage is redirected to a random ally with Taunt.',
 'Lebenslehre':'Teach a monster one of the caster’s abilities without a limited-use or Super keyword.',
 'Lehren':'Give a character the 100-damage Schwertschlag ability.',
 'Letzte Chance':'Negate your next lethal hit and restore up to 50 health.',
 'Letzter Wille':'Deal 5 × 20 damage. Modifiers apply to each hit before the total is dealt.',
 'Meister der Magie':'Deal 30 damage for each secret you have triggered.',
 'Messerstich':'Deal 20 damage.',
 'Messerwürfe':'Deal 4 × 20 damage. Modifiers apply to each hit before the total is dealt.',
 'Metallschild':'Reduce incoming attack damage by 15 per hit.',
 'Opfer':'Destroy a friendly monster. Give its remaining health to your player and surviving monsters.',
 'Prestige':'Regain the secrets this character has already triggered.',
 'Schild und Schwert':'Deal 50 damage. Reduce a pending stack ability’s damage by 50, if available.',
 'Schneesturm':'Each player ability that resolves costs the active player 10 health.',
 'Schnell':'At the start of the next end phase, give a friendly character’s ability Fast until that turn ends.',
 'Schneller':'Give a friendly character’s ability Fast and No damage until the next turn begins.',
 'Schwertschlag':'Deal 100 damage to a character.',
 'Seelenschlag':'Take 50 damage, then deal 120 damage to your target.',
 'Sichere und geheime Mission':'Deal 60 damage.',
 'Sicherer Schlag':'Deal 90 damage.',
 'Spiegelschild':'Reflect the next enemy hit back to its source.',
 'Verführerisches Angebot':'Start with 400 maximum health. Choose 6 core abilities instead of 4.',
 'Verrat':'Deal 80 damage.',
 'Vorbereitung':'Add 30 damage to your next damage calculation.',
 'Wachsames Auge':'Reveal the opposing loadout. Block one opposing ability for two turns.',
 'Waffen weg!':"Reveal all of your opponent's abilities. Remove one use from each of their limited-use abilities and put all their Super abilities on cooldown.",
 'Wand':'Summon a 0 / 50 wall with Taunt.',
 'Wut':'Add 20 damage to your next damage calculation.',
 'Zauberkunststück':'Replace this pick with three reusable secret abilities. Preview their secrets each own turn.',
 'Zaubertrick':'Gain one random secret from all 10 secrets.',
 'Zellteilung':'Sacrifice a friendly monster. Summon two copies after your second next own turn.',
 'Zwei Wünsche':'Counter an unresolved ability.',
 'Zweite Chance':'Your limited-use abilities gain one additional use.',
 'Zyklus des Lebens':"When one of your non-Taunt monsters dies and your graveyard isn't empty, revive a random monster from it instead of burying the dying monster. The revived monster loses Taunt.",
 'Über dem Horizont':'Give a character +120 current and maximum health.',
 'Doppelter Spott':'Give Taunt to one or two opposing characters.',
 'Einen Schritt voraus':'Counter an opposing counter that targets one of your pending abilities.',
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
  if(a.name==='Hartes Training'&&S.mode==='original')return 'Gain 15 permanent Rage.';
  if(/^Zauberkunststück - Part [123]\/3$/.test(nameOf(a)))return a.secret_preview?`Gain Secret ${a.secret_preview.number}: ${a.secret_preview.description}`:'Gain one of Secrets 1–7. Its current effect is known to the owner.';
  if(a.name==='Heilung'&&a.type===1)return 'Restore up to 80 health to a character.';
  if(a.name==='Schwertschlag'&&a.type===1)return 'Deal 80 damage to a character.';
  if(a.name==='Gedankenkontrolle'&&a.type===1)return 'A chosen character deals 60 damage to itself.';
  if(a.name==='Gedankenkontrolle'&&(S.mode!=='original'||a.key))return descriptions[a.name]+' Gedankenkontrolle cannot be chosen.';
  if(a.name==='Wachsames Auge'&&a.type===1)return 'Reveal the opposing player’s abilities.';
  if(a.name==='Schaden')return a.text.replace('Schaden','damage');
  return descriptions[nameOf(a)]||a.text;
}
function keyword(k){return `<span class="keyword ${k==='Schnell'?'fast':k==='Passiv'?'passive':/malig|Super/.test(k)?'limit':k==='Extra'?'extra':''}" title="${escape(k)}">${escape(labels[k]||k)}</span>`;}
const lockIcon='<svg viewBox="0 0 32 32" aria-hidden="true"><rect x="7" y="13" width="18" height="14" rx="1" fill="none" stroke="currentColor" stroke-width="2"/><path d="M11 13V9a5 5 0 0 1 10 0v4" fill="none" stroke="currentColor" stroke-width="2"/><path d="M16 19v4" stroke="currentColor" stroke-width="2"/></svg>';
function abilityCounters(a,context){
 const live=context==='hand'||context==='inspect';
 const limited=live&&Number.isFinite(a.limit),remaining=limited?Math.max(0,a.limit-(a.used||0)):null;
 const isSuper=(a.keywords||[]).some(k=>/^Super\d*$/.test(k));
 const watch=live?Math.max(0,Number(a.watch_lock)||0):0;
 const superCooldown=live&&isSuper?Math.max(0,Number(a.cooldown)||0):0;
 const cooldown=Math.max(watch,superCooldown);
 const parts=[],status=[];
 if(limited){const label=remaining+' of '+a.limit+' uses remaining';parts.push('<span class="use-counter '+(remaining===0?'uses-exhausted':'')+'" title="'+label+'">'+remaining+'/'+a.limit+'</span>');status.push(label);}
 let overlay='';
 if(cooldown>0){
  const source=watch>0?(superCooldown>0?'Wachsames Auge / Super cooldown':'Wachsames Auge'):'Super cooldown';
  const label=source+' · '+cooldown+' cycle'+(cooldown===1?'':'s')+' remaining at current slot';
  overlay='<span class="card-lock-overlay" aria-hidden="true"><span class="card-lock-mark"><svg viewBox="0 0 24 24"><rect x="5" y="10" width="14" height="11" rx="1.5"/><path d="M8 10V6a4 4 0 0 1 8 0v4"/><path d="M12 14v3"/></svg><strong>'+cooldown+'</strong></span></span>';
  status.push(label);
 }
 return {html:parts.length?'<span class="card-counters">'+parts.join('')+'</span>':'',overlay,status:status.join(' · ')};
}
function card(a,context='hand',i=0){
  const keys=a.keywords||[],chosen=(a.type===1?S.skirmishes:S.picks).has(a.key),passive=keys.includes('Passiv');
  const playable=context==='hand'&&a.available&&(displayedClock()?.remaining[S.state?.viewer]??1)>0&&!duelBusy()&&(!S.isOnline||S.onlinePeer);
  const counters=abilityCounters(a,context);
  const status=passive?'Always active':a.available?'Ready to play':a.limit&&a.used>=a.limit?'Uses spent':'Timing / cooldown';
  return `<button class="ability-card ${context==='inspect'?'inspected-card':''} ${counters.overlay?'cooldown-locked':''} ${playable?'playable':''} ${context==='hand'&&!a.available?'unavailable':''} ${context==='deck'&&chosen?'chosen':''}" data-context="${context}" data-key="${escape(a.key||'')}" data-ab="${a.ab_id||''}" data-type="${a.type}" title="${context==='hand'||context==='inspect'?'':escape(description(a)+(keys.length?'\n'+keys.map(k=>labels[k]||k).join(' · '):''))}" data-preview-name="${escape(nameOf(a))}" data-preview-text="${escape(description(a))}" data-preview-keys="${escape(JSON.stringify(keys))}" data-preview-status="${escape(counters.status)}" aria-label="${escape(nameOf(a))}${counters.status?', '+escape(counters.status):''}${context==='deck'?(chosen?', selected':', select ability'):''}">
    <div class="card-top">${a.type===1?'<span class="card-type">Skirmish</span>':''}${context==='deck'&&chosen?'<span class="card-corner">✓</span>':counters.html}</div>
    <div class="card-art">${art(a)}</div><div class="card-content"><h3>${escape(nameOf(a))}</h3><p class="card-description">${escape(description(a))}</p>${keys.length?'<div class="card-keywords">'+keys.map(keyword).join('')+'</div>':''}</div>${context==='hand'?`<div class="card-footer-state"><i></i>${status}</div>`:''}${counters.overlay}</button>`;
}
function fillIcons(root=document){root.querySelectorAll('[data-icon]').forEach(e=>e.innerHTML=icon(e.dataset.icon));}
function toast(text){clearTimeout(toastTimer);$('#toast').textContent=text;$('#toast').classList.remove('hidden');toastTimer=setTimeout(()=>$('#toast').classList.add('hidden'),5500);}
function showView(view){S.view=view;$$('.view').forEach(e=>e.classList.toggle('hidden',e.id!==view+'-view'));$$('[data-nav]').forEach(e=>e.classList.toggle('active',e.dataset.nav===view));if(view==='abilities')renderLibrary();if(view==='rules'||view==='categories')renderGuide();if(view==='comps')renderComps();window.scrollTo({top:0,behavior:'smooth'});}
function openModal(type,html,wide=false){hidePreview();S.modalType=type;const modal=$('#modal');modal.classList.toggle('wide-modal',wide);modal.dataset.kind=type;$('#modal-content').innerHTML='<div id="modal-disconnect" class="disconnect-banner" role="status" hidden></div>'+html;fillIcons($('#modal-content'));if(!modal.open)modal.showModal();modal.scrollTop=0;updateDisconnect();}
function closeModal(){if(S.modalType==='online')stopLobby();if(S.modalType==='target'&&S.cancelChoice){S.cancelChoice();return;}$('#modal').close();S.modalType=null;}
function modalHeader(title,sub='',close=true){return `<div class="modal-header"><div><h2>${title}</h2>${sub?`<p class="modal-subtitle">${sub}</p>`:''}</div>${close?'<button class="icon-button" data-close aria-label="Close dialog">'+icon('close')+'</button>':''}</div>`;}
document.addEventListener('click',e=>{if(e.target.closest('[data-close]'))closeModal();});
$('#modal').addEventListener('cancel',e=>{e.preventDefault();closeModal();});
function setConnection(text,offline=false){$('#connection-status').innerHTML='<i></i>'+escape(text);$('#connection-status').classList.toggle('offline',offline);}

function heroInfo(p,mine){
 const effects=[];if(p.rage)effects.push('+'+p.rage+' Rage');if(p.spott)effects.push('Taunt');if(p.shields)effects.push(p.shields+' shield');
 return '<div class="hero-name">'+escape(p.name)+(mine?'<span class="you-tag">YOU</span>':'')+'</div><div class="hp-row">'+Math.max(0,p.hp)+' <small>/ '+p.max+' HP</small></div><div class="hp-track"><div class="hp-fill" style="width:'+Math.max(0,Math.min(100,p.hp/p.max*100))+'%"></div></div><div class="hero-clock-row">'+clockMarkup(p)+'</div><div class="hero-status">'+effects.map(escape).join(' · ')+'</div>';
}
function updateHero(p,mine){
 const el=$(mine?'#friend-hero':'#enemy-hero'),id=mine?myMage():validMage(S.peerMage);
 if(el.dataset.mage!==id||!el.querySelector('button.fighter-sprite')){
  el.dataset.mage=id;
  el.innerHTML='<div class="hero-info"></div><button type="button" class="fighter-sprite">'+fighter(id,!mine)+'</button><span class="fighter-shadow"></span>';
 }
 const info=heroInfo(p,mine);
 if(el.dataset.info!==info||!el.querySelector('.hero-info').innerHTML){
  el.querySelector('.hero-info').innerHTML=info;
  el.dataset.info=info;
 }
}
function updateMonsters(side,p){const lane=$('#'+side+'-monsters'),existing=new Map([...lane.children].map(e=>[e.dataset.visual,e]));const present=new Set();for(const [j,m] of p.monsters.entries()){const id=String(m.visual_id??p.pid+'-'+j);present.add(id);let el=existing.get(id);const kind=creatureKind(m);if(!el){el=document.createElement('button');el.className='monster-token';el.dataset.visual=id;el.innerHTML='<span class="monster-sprite">'+monsterArt(kind)+'</span><span class="monster-stats"></span>';lane.append(el);if(S.state?.phase===2)el.classList.add('summoning');}if(el.classList.contains('dying')){clearTimeout(el.deathTimer);el.classList.remove('dying');el.disabled=false;}if(el.dataset.kind!==kind){el.querySelector('.monster-sprite').innerHTML=monsterArt(kind);el.dataset.kind=kind;}el.dataset.monster=j;el.dataset.pid=p.pid;el.classList.toggle('selected',S.selectedChar.kind==='monster'&&S.selectedChar.pid===p.pid&&S.selectedChar.index===j);const stats=Math.max(0,m.hp)+'/'+m.max+(m.spott?' · Taunt':'');const secrets=m.secret_count??0;el.title=m.name+' · '+stats+(secrets?' · '+secrets+' secrets':'');const label=el.querySelector('.monster-stats');const html='<span class="monster-stat-name">'+escape(m.name)+'</span><span class="monster-stat-hp">'+escape(stats)+(secrets?' <span class="monster-secret-count" aria-label="'+secrets+' secrets" title="'+secrets+' secrets">◇ '+secrets+'</span>':'')+'</span>';if(label.innerHTML!==html)label.innerHTML=html;}
 for(const [id,el] of existing)if(!present.has(id)&&!el.classList.contains('dying')){el.classList.add('dying');el.disabled=true;el.removeAttribute('data-monster');el.deathTimer=setTimeout(()=>el.remove(),500);}
}
function resolveSelection(state){
 const s=S.selectedChar,player=state.players[s?.pid];
 if(player&&s.kind==='player')return player;
 if(player&&s.kind==='monster'){
  const index=s.visualId!=null?player.monsters.findIndex(m=>String(m.visual_id)===String(s.visualId)):s.index;
  const monster=player.monsters[index];
  if(monster){S.selectedChar={pid:player.pid,kind:'monster',index,visualId:monster.visual_id};return monster;}
 }
 S.selectedChar={pid:state.viewer,kind:'player'};return state.players[state.viewer];
}
function selectCharacter(pid,kind='player',index){
 if(!S.state)return;
 const player=S.state.players[pid];if(!player)return;
 if(kind==='monster'){const m=player.monsters[index];if(!m)return;S.selectedChar={pid,kind,index,visualId:m.visual_id};}
 else S.selectedChar={pid,kind:'player'};
 hidePreview();renderHand(S.state);
 $('#hand').scrollLeft=0;
}
function hiddenCount(character){return Math.max(0,(character.attack_count??character.attacks.length)-character.attacks.length);}
function lockedCard(){return '<div class="locked-card" role="img" aria-label="Unknown ability">'+lockIcon+'<span>Unknown</span></div>';}
function renderHand(state){
 const character=resolveSelection(state),own=character.pid===state.viewer,monster=S.selectedChar.kind==='monster';
 const unknown=own?0:hiddenCount(character),hand=$('#hand');
 hand.classList.toggle('opponent-hand',!own);
 hand.innerHTML=character.attacks.map((ability,i)=>card(ability,own?'hand':'inspect',i)).join('')+lockedCard().repeat(unknown);
 if(!character.attacks.length&&!unknown)hand.innerHTML='<span class="hand-empty">No abilities</span>';
 $('#hand-count').textContent=own?character.attacks.length:character.attacks.length+' / '+(character.attacks.length+unknown);
 $('#hand-title').firstChild.textContent=own&&!monster?'Your abilities ':monster?state.players[character.pid].name+' · '+character.name+' ':character.name+'’s abilities ';
 $('#hand-help').textContent=own?(monster?'Ally':''):'Opponent · read-only';
 $('#hand-help').classList.toggle('opponent-label',!own);
 const used=character.attacks_used??0,triggered=character.secrets_triggered??0;
 $('#action-hint').innerHTML=state.phase>=2?('<span class="character-counter" title="Abilities used"><span class="counter-label">Abilities used</span> <strong>'+used+'</strong></span><span class="character-counter secret-stat" title="Secrets currently held"><span class="counter-label">Secrets</span> <strong>'+Number(character.secret_count??0)+'</strong></span>'+(triggered>0?'<span class="character-counter" title="Secrets triggered"><span class="counter-label">Triggered</span> <strong>'+triggered+'</strong></span>':'')):'';

 for(const [side,p] of [['friend',state.players[state.viewer]],['enemy',state.players[1-state.viewer]]]){
  const el=$('#'+side+'-hero'),sprite=el.querySelector('.fighter-sprite'),active=!monster&&p.pid===character.pid;
  el.classList.toggle('character-selected',active);if(sprite){sprite.setAttribute('aria-label','View '+p.name+'’s abilities');sprite.setAttribute('aria-pressed',String(active));}
  for(const token of $('#'+side+'-monsters').querySelectorAll('[data-monster]')){
   const index=Number(token.dataset.monster),selected=monster&&p.pid===character.pid&&index===S.selectedChar.index;
   token.classList.toggle('selected',selected);token.setAttribute('aria-pressed',String(selected));
   token.setAttribute('aria-label','View '+p.name+'’s '+p.monsters[index].name.toLowerCase()+' abilities');
  }
 }
}
function renderHeldSecrets(characters){
 const panel=$('#held-secrets'),list=$('#held-secret-list');
 const html=characters.map((character,index)=>(character.secrets||[]).map(secret=>{
  const name=typeof secret==='string'?'Secret':secret.name;
  const effect=typeof secret==='string'?secret:secret.description;
  return `<li><strong>${escape(name)}${index?' · '+escape(character.name):''}</strong> ${escape(effect)}</li>`;
 }).join('')).join('');
 if(list.innerHTML!==html)list.innerHTML=html;
 panel.hidden=!html;
}
function updateStackDrawer(pending,previously,stack,match){
 if(pending===0&&stack.dataset.autoOpened==='true'){
  stack.open=false;delete stack.dataset.autoOpened;
 }
 if(pending>previously&&!stack.open){
  match.open=false;stack.dataset.autoOpened='true';stack.open=true;
 }
}
function renderState(state){
  if(!state)return;hidePreview();const old=S.state;S.state=state;S.mode=state.mode;
  const me=state.players[state.viewer],enemy=state.players[1-state.viewer];
  if(!me||!enemy)return;
  if(!old||old.viewer!==state.viewer||(state.phase===0&&old.phase!==0))S.selectedChar={pid:state.viewer,kind:'player'};
  resolveSelection(state);
  document.body.classList.add('in-duel');$('#practice-button').hidden=true;updateHero(me,true);updateHero(enemy,false);
  $('#profile-button').innerHTML=portrait(false,myMage());
  for(const [side,p] of [['friend',me],['enemy',enemy]])updateMonsters(side,p);
  syncBattleAuras(state);
  if(old&&old.phase===2&&state.phase===2)animateChanges(old,state);
  $('#arena-mode').textContent=state.practice?'PRACTICE':'DUEL';
  const mine=state.priority===state.viewer,ready=state.phase===2;let title,detail;
  const yourTurn=state.active===state.viewer,turnLabel=$('#turn-label');
  const turnNumber='Turn '+Math.max(1,state.turn+1);
  const turnText=ready?turnNumber+' · '+(yourTurn?'Your turn':'Opponent’s turn'):state.phase===3?turnNumber:'';
  if(turnLabel.textContent!==turnText)turnLabel.textContent=turnText;
  turnLabel.classList.toggle('your-turn',ready&&yourTurn);
  turnLabel.classList.toggle('opponent-turn',ready&&!yourTurn);
  $('#friend-hero').classList.toggle('active-turn',ready&&yourTurn);
  $('#enemy-hero').classList.toggle('active-turn',ready&&!yourTurn);
  if(state.phase===0){title=state.picks_ready[state.viewer]?'Waiting for opponent':'Choose abilities';detail='';}
  else if(state.phase===1){title=state.bid_ready[state.viewer]?'Waiting for opponent':'Opening bid';detail='';}
  else if(state.phase===3){title=state.winner==='Tie'?'Draw':state.winner===me.name?'Victory':'Defeat';detail='';}
  else if(S.isOnline&&!S.onlinePeer){title='Opponent disconnected';detail='Waiting for reconnect';}
  else if(duelBusy()){title='Resolving';detail='';}
  else if(state.reaction){title=mine?'Your reaction':'Opponent reacting';detail='';}
  else{title=mine?'Your priority':enemy.name+' has priority';detail='';}
  $('#prompt-title').textContent=title;$('#prompt-detail').textContent=detail;
  $('#setup-button').classList.toggle('hidden',state.phase===2);
  $('#setup-button').textContent=state.phase===0?'Choose abilities':state.phase===1?'Place your bid':'View result';
  $('#setup-button').disabled=(state.phase===0&&state.picks_ready[state.viewer])||(state.phase===1&&state.bid_ready[state.viewer]);
  $('#priority-pill').textContent=ready?(state.reaction?(mine?'Your reaction':'Opponent reacting'):(mine?'Your priority':'Opponent’s priority')):'';$('#priority-pill').classList.toggle('own-priority',ready&&mine);updateDisconnect();
  const phase=state.turntime<0?-1:state.turntime%5;
  $('#phase-steps').innerHTML=['Start I','Start II','Main phase','End I','End II'].map((p,i)=>`<span class="phase-step ${i===phase?'active':i<phase?'passed':''}">${p}</span>`).join('');
  $('#reaction-indicator').classList.toggle('hidden',!state.reaction);
  renderHand(state);
  renderHeldSecrets([me,...me.monsters]);paintClock();
  $('#pass-button').disabled=duelBusy()||!ready||!mine||(S.isOnline&&!S.onlinePeer);
  $('#pass-button').innerHTML=icon('pass')+(state.reaction?'Resolve stack':'Pass priority')+'<span class="keyboard-key">Space</span>';
  for(const f of ['start','end','react'])$('#flag-'+f).checked=!!me.flags[f];
  const pending=state.stack.filter(a=>a.status===0);$('#stack-count').textContent=pending.length;const previously=old?.stack.filter(a=>a.status===0).length||0;updateStackDrawer(pending.length,previously,$('#stack-drawer'),$('#match-drawer'));$('#stack-drawer').classList.toggle('pending',pending.length>0);fitDrawers();
  const latest=state.stack.at(-1);$('#stack-preview').textContent=latest?latest.name:'';
  const expanded=new Set([...$('#stack-list').querySelectorAll('details[open]')].map(d=>d.dataset.stackDetail));
  $('#stack-list').innerHTML=state.stack.length?state.stack.slice(-30).reverse().map(a=>{
    const target=stackTarget(a,state.stack);
    return '<details class="stack-item '+(a.owner!==state.viewer?'enemy-item':'')+'" data-stack-detail="'+a.index+'" '+(expanded.has(String(a.index))?'open':'')+'><summary><span class="stack-status">'+(a.status===0?'Pending':a.status===2?'Countered':'Resolved')+'</span><strong>'+escape(stackEntryName(a))+'</strong><span>'+escape(a.owner_label)+(target?' → '+escape(target):'')+'</span></summary><p>'+escape(stackText(a))+'</p>'+previewKeywords(stackKeywords(a))+'</details>';
  }).join(''):'<p class="empty-stack">Empty</p>';
  const log=$('#battle-log'),atBottom=log.scrollHeight-log.scrollTop-log.clientHeight<50;log.innerHTML=state.log.map(t=>'<div class="log-entry">'+escape(t)+'</div>').join('');if(atBottom||state.log.length!==old?.log?.length)log.scrollTop=log.scrollHeight;
  $('#draw-button').textContent=state.draw_offer===state.viewer?'Withdraw draw':state.draw_offer!=null?'Accept draw':'Offer draw';
  $('#draw-button').disabled=duelBusy()||!ready;$('#resign-button').disabled=duelBusy()||state.phase===3;
  if(S.isOnline){$('#room-code').classList.remove('hidden');$('#room-code').textContent=S.session.room;}else $('#room-code').classList.add('hidden');
  const screenKey=state.phase+':'+(state.picks_ready?.[state.viewer]?'1':'0')+':'+(state.bid_ready?.[state.viewer]?'1':'0');
  if(autoScreen!==screenKey&&!duelBusy()){autoScreen=screenKey;if(state.phase===0&&!state.picks_ready[state.viewer])openDeck();else if(state.phase===1&&!state.bid_ready[state.viewer])openBid();else if(state.phase===3)openResult();else if(['deck','bid','waiting','result'].includes(S.modalType))closeModal();}
}
const SECRET_REFERENCE=[["Before damage","Before an opposing ability deals damage to you.","Deal 100 damage to a chosen character."],["No damage · attack","At the end of the opponent's turn if you took no ability damage during it.","Deal 100 damage to a chosen character."],["After damage · heal","After taking damage from an opposing ability.","Heal a chosen character for 100 HP."],["No damage · heal","At the end of the opponent's turn if you took no ability damage during it.","Heal a chosen character for 100 HP."],["After damage · summon","After taking damage from an opposing ability.","Summon a 50/50 monster."],["No damage · summon","At the end of the opponent's turn if you took no ability damage during it.","Summon a 50/50 monster."],["Damage prevention","When an opposing ability would deal modifiable damage to you.","Prevent up to 150 of that damage."],["New secret","At the start of your turn.","Gain a random secret."],["Lethal protection","When an opposing ability would deal lethal damage to you.","Prevent that damage."],["Redirection","When an opposing ability would damage you.","Redirect that damage to a chosen character."]].map(([name,trigger,effect],i)=>({number:i+1,name,trigger,effect}));
function secretReference(query=''){const q=query.trim().toLowerCase(),list=SECRET_REFERENCE.filter(s=>[s.number,s.name,s.trigger,s.effect,'secret geheimnis'].join(' ').toLowerCase().includes(q));return list.length?'<div class="secret-reference">'+list.map(s=>'<article class="secret-entry"><span class="secret-number">'+s.number+'</span><div><h3>'+escape(s.name)+'</h3><p class="secret-trigger">'+escape(s.trigger)+'</p><p>'+escape(s.effect)+'</p></div></article>').join('')+'</div>':'<p class="no-results">No secrets match your search.</p>';}

function renderLibrary(){
  if(S.libraryFilter==='secrets'){$('#ability-library').innerHTML=secretReference(S.librarySearch);$('#library-count').textContent=SECRET_REFERENCE.length+' secrets';return;}
  const list=S.catalog.filter(a=>(S.libraryFilter==='all'||String(a.type)===S.libraryFilter||a.keywords.includes(S.libraryFilter))&&[a.name,a.text,description(a),...a.keywords.map(k=>labels[k]||k)].join(' ').toLowerCase().includes(S.librarySearch.toLowerCase()));
  $('#ability-library').innerHTML=list.length?list.map((a,i)=>card(a,'library',i)).join(''):'<p class="no-results">No abilities match your search.</p>';
  $('#library-count').textContent=S.catalog.length+' abilities';
}
function showDetail(a){if(!a)return;openModal('detail',modalHeader(escape(nameOf(a)),a.type===1?'Skirmish':'')+'<div class="detail-art">'+art(a)+'</div><div class="modal-body"><p class="detail-text">'+escape(description(a))+'</p><div class="detail-keywords">'+(a.keywords||[]).map(keyword).join('')+'</div>'+(abilityCounters(a,'inspect').status?'<p class="preview-status">'+escape(abilityCounters(a,'inspect').status)+'</p>':'')+'</div>');}
function stackText(a){const known=S.catalog.find(c=>c.name===a.name&&c.type===a.type);return description(known||a);}
function stackEntryName(a){return '#'+(a.index+1)+' '+a.name.replace(' (WIP)','');}
function stackTarget(a,stack){
 if(a.name==='Lebenslehre'&&a.second_target)return [a.second_target,a.target_ability].filter(Boolean).join(' · ');
 const characters=[[a.target,a.target_ability].filter(Boolean).join(' · '),a.second_target].filter(Boolean).join(' and ');
 const entry=stack[a.target_stack_index];
 return [characters,entry&&`${stackEntryName(entry)} (${entry.owner_label})`].filter(Boolean).join(' · ');
}
function stackKeywords(a){return a.keywords??S.catalog.find(c=>c.name===a.name&&c.type===a.type)?.keywords??[];}
function previewKeywords(keys=[]){return keys.length?'<div class="card-keywords preview-keywords">'+keys.map(keyword).join('')+'</div>':'';}
const guideGroups={"Damage":["Feuerkobold","Finale","Finales_Ritual","Geheime_Mission","Gelbe_Karte","Langsam_aber_sicher","Letzter_Wille","Meister_der_Magie","Messerstich","Messerwürfe","Schild_und_Schwert","Schneesturm","Schwertschlag","Seelenschlag","Sichere_und_geheime_Mission","Sicherer_Schlag","Verrat","Gedankenkontrolle2","Sandsturm","Schuss_und_Schlag","Schwertschlag2"],"Multiple hits / targets":["Letzter_Wille","Messerwürfe","Sandsturm","Schuss_und_Schlag"],"Summon / revive":["Alles_wird_gut","Feuerkobold","Freund_der_Tiere","Karnickel","Lebender_Baum","Wand","Zellteilung","Zyklus_des_Lebens"],"Monster support":["Geschenk_des_Lebens","Lebender_Schild","Lebenslehre","Lehren","Opfer","Zellteilung","Doppelter_Spott"],"Damage prevention / reduction":["Letzte_Chance","Metallschild","Schild_und_Schwert","Spiegelschild","Grüne_Wiese","Ruhe","Lebender_Schild","Wand","Doppelter_Spott"],"Healing / health changes":["Geschenk_des_Lebens","Gleichheit","Heilung","Heilung2","Letzte_Chance","Opfer","Über_dem_Horizont","Neu_geboren","Verführerisches_Angebot"],"Counters":["Bitte_extra","Konter","Zwei_Wünsche","Einen_Schritt_voraus"],"Rage":["Feurige_Waffen","Hartes_Training"],"Damage modifiers":["Wut","Vorbereitung","Metallschild","Grüne_Wiese","Ruhe","Schild_und_Schwert","Schneller"],"Secrets":["Meister_der_Magie","Prestige","Zauberkunststück","Zaubertrick","Gutes_Auge"],"Timing / uses":["Alles_oder_nichts","Schnell_Atk","Schneller","Zweite_Chance","Geschwindigkeitstraining","Waffen_weg"],"Reveal / control / disable":["Gedankenkontrolle","Gedankenkontrolle2","Wachsames_Auge","Wachsames_Auge2","Waffen_weg","Wieder_normal"],"Special":["Gelbe_Karte","Grüne_Karte","Gleichheit","Immer_vorbereitet","Verführerisches_Angebot","Neu_geboren","Sichere_und_geheime_Mission","Sicherer_Schlag","Geheime_Mission"]};
function renderGuide(){const sections=Object.entries(guideGroups).map(([name,ids])=>[name,S.catalog.filter(a=>ids.includes(a.key))]);for(const [name,test] of [['Once',a=>a.keywords.includes('Einmalig')],['Limited uses',a=>a.keywords.some(k=>/malig|Super/.test(k))],['Fast',a=>a.keywords.includes('Schnell')],['Extra',a=>a.keywords.includes('Extra')],['Passive',a=>a.keywords.includes('Passiv')],['Super',a=>a.keywords.some(k=>/^Super\d+$/.test(k))]])sections.push([name,S.catalog.filter(test)]);$('#rules-view').innerHTML='<div class="page-heading"><h1>Rules</h1></div>'+"<div class=\"rules-sections\"><section class=\"guide-rule\"><h2>1. Setup and win</h2><p>Choose 4 different core abilities. Verführerisches Angebot allows 6, including itself, but starts you at 400 instead of 500 HP. Immer vorbereitet adds 3 skirmishes. Both players bid HP in multiples of 5 (maximum 300, or 200 with Verführerisches Angebot); both pay. Higher bid starts, ties are random. Reduce the opponent to zero HP. In Completed mode, a duel that has no winner at the end of turn 50 automatically ends in a draw, regardless of remaining HP.</p></section><section class=\"guide-rule\"><h2>2. Timing &amp; priority</h2><p>Every turn has five windows. A is the active player; B is the opponent.</p><div class=\"timing-guide\"><div><strong>Start I</strong><span>Player A</span><small>Fast</small></div><div><strong>Start II</strong><span>Player B</span><small>Fast</small></div><div><strong>Main</strong><span>Player A</span><small>Normal + Fast</small></div><div><strong>End I</strong><span>Player B</span><small>Fast</small></div><div><strong>End II</strong><span>Player A</span><small>Fast</small></div></div><p>Start and end stops are optional; enable them under Match. The main phase is always offered. You can only cast when you have priority. Extra does not mean Fast. Pass advances to the next enabled window or resolves a reaction. Each player has two minutes of decision time per turn, shared across all five windows and reactions. Each of three match-long hourglasses automatically restores two minutes when time runs out. After the last refill is exhausted, remaining priority windows are passed automatically until the next turn. Automatic effects still resolve.</p><h3>Normal ability slots</h3><p>Each character has one normal ability slot per own-turn cycle, not one per window. If you skip your normal play in your turn, you may spend that unused slot on a Fast ability in the opponent's turn. A further Fast normal ability during the opponent's turn can spend your upcoming slot; then you cannot play another normal ability in your next own turn. If you already used your own slot, a normal Fast response in the opponent's turn spends the next slot immediately.</p><div class=\"slot-example\"><strong>Example</strong><span>Your turn: Schwertschlag → slot spent.</span><span>Opponent's turn: Verrat → next slot spent.</span><span>Your next turn: normal abilities unavailable; eligible Extras still work.</span></div><h3>Extra abilities and reuse</h3><p>Extra plays do not spend normal slots. In your own turn an ability cannot be repeatedly reused. In the opponent's turn, once your old slot is spent but the next slot is still unused, an eligible Fast Extra may be played repeatedly, subject to its own use limits. Spending the next slot changes its reuse timing. The game highlights legal plays.</p></section><section class=\"guide-rule\"><h2>3. The stack</h2><p>Played abilities go onto the stack. If the opponent enables reactions, they get priority to answer with an eligible Fast ability. You can respond to their response. Passing in a reaction resolves the pending stack newest first. A countered ability spends its use and slot, but does not count as successfully resolved. Targeted abilities are public as soon as selected, even if the cast is countered. They remain known for the duel. Schild und Schwert can deal damage without a pending stack target.</p><div class=\"stack-example\"><div><strong>3. Konter</strong><small>Resolves first; counters the opponent's Konter</small></div><div><strong>2. Konter</strong><small>Countered</small></div><div><strong>1. Schwertschlag</strong><small>Resolves for 100 damage before modifiers</small></div></div></section><section class=\"guide-rule\"><h2>4. Keywords</h2><div class=\"keyword-rules\"><div><strong>Fast<small>Schnell</small></strong><p>Playable outside your own main phase, including reactions, if you have priority and satisfy your slot and reuse limits.</p></div><div><strong>Extra<small></small></strong><p>Does not spend a normal ability slot. Still obeys timing, reuse and cooldown rules.</p></div><div><strong>Passive<small>Passiv</small></strong><p>Applies automatically while held; cannot be manually played.</p></div><div><strong>Once<small>Einmalig</small></strong><p>One use per duel.</p></div><div><strong>Twice<small>Zweimalig</small></strong><p>Two uses per duel.</p></div><div><strong>3 uses<small>Dreimalig</small></strong><p>Three uses per duel. Zweite Chance adds one use to each limited-use ability. Countered plays count.</p></div><div><strong>Super 2 / Super 3<small>Super2 / Super3</small></strong><p>Two or three own-turn cycles between uses, adjusted for the slot used during the opposing turn. Alles oder nichts and Lebenslehre cannot copy Super abilities.</p></div><div><strong>Slow<small>nicht Schnell</small></strong><p>Only your own main phase, outside reactions. Overrides Fast.</p></div><div><strong>No damage<small>kein Schaden</small></strong><p>The modifiable damage calculation returns zero; fixed-damage handlers bypass it.</p></div><div><strong>Uncounterable<small>nicht konterbar</small></strong><p>Counter effects cannot cancel this ability.</p></div><div><strong>Fixed damage<small>nicht veränderbar</small></strong><p>Bypasses normal damage modifiers, including Rage and reductions. Taunt, reflection and other protection can still apply.</p></div></div></section><section class=\"guide-rule\"><h2>5. Damage &amp; monsters</h2><p>Rage permanently increases modifiable damage per hit. Temporary damage bonuses are consumed by the first damage calculation. Multiple hits apply modifiers per hit, then resolve as one combined damage event. Healing restores HP up to maximum; gaining health increases both current and maximum HP. Monsters have individual abilities and slots. Taunt redirects character-targeted damage to a random ally with Taunt unless the chosen target already has it. Area damage does not redirect. Secrets trigger automatically when their conditions are met.</p></section></div>"+'<section class="guide-rule secret-rules"><h2>6. Secrets</h2><p>Secrets are hidden until triggered and consumed on activation. Zaubertrick can grant any of the ten; Zauberkunststück uses secrets 1–7. Prestige restores triggered secrets. Some secrets require a target when triggered.</p>'+secretReference()+'</section>';$('#categories-view').innerHTML='<div class="page-heading"><h1>Categories</h1></div>'+'<div class="guide-grid">'+sections.map(([name,items])=>'<details class="guide-group"><summary>'+escape(name)+' <span>'+items.length+'</span></summary><div class="guide-stack">'+items.map(a=>'<details class="guide-card"><summary><span class="guide-art">'+art(a)+'</span><strong>'+escape(nameOf(a))+'</strong>'+(a.type===1?'<small>Skirmish</small>':'')+'</summary><p>'+escape(description(a))+'</p>'+previewKeywords(a.keywords)+'</details>').join('')+'</div></details>').join('')+'</div>';}

const myMage=()=>mages.some(m=>m.id===localStorage.getItem('osja-mage'))?localStorage.getItem('osja-mage'):'ember';
const validMage=id=>mages.some(m=>m.id===id)?id:'frost';
const BUILD_STORAGE='osja-custom-builds-v1';
function favoriteKey(x,custom){return custom?'local:'+x.id:'example:'+x.name;}
function favorites(){try{return new Set(JSON.parse(localStorage.getItem('osja-favorites')||'[]'));}catch{return new Set();}}
function isFavorite(x,custom){return favorites().has(favoriteKey(x,custom));}
function toggleFavorite(x,custom){const f=favorites(),key=favoriteKey(x,custom);if(f.has(key))f.delete(key);else f.add(key);try{localStorage.setItem('osja-favorites',JSON.stringify([...f]));}catch{toast('Could not save favorite.');}return isFavorite(x,custom);}
function favoriteIcon(){return '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m12 2.8 2.8 5.9 6.5.9-4.7 4.6 1.1 6.5-5.7-3.1-5.7 3.1 1.1-6.5-4.7-4.6 6.5-.9Z"/></svg>';}
function favoriteLabel(active){return active?'Remove from favorites':'Add to favorites';}

function readCustomBuilds(){try{const rows=JSON.parse(localStorage.getItem(BUILD_STORAGE)||'[]');return Array.isArray(rows)?rows.filter(x=>x&&typeof x.id==='string'&&typeof x.name==='string'&&Array.isArray(x.core)&&Array.isArray(x.skirmish)).slice(0,100):[];}catch{return [];}}
function writeCustomBuilds(rows){try{localStorage.setItem(BUILD_STORAGE,JSON.stringify(rows));return true;}catch{toast('Could not save to this browser.');return false;}}
function validBuild(x){if(!x||!Array.isArray(x.core)||!Array.isArray(x.skirmish))return 'Invalid loadout format.';const n=x.core.includes('Verführerisches_Angebot')?6:4,sk=x.core.includes('Immer_vorbereitet')?3:0;if(x.core.length!==n||new Set(x.core).size!==n||x.core.some(k=>!S.catalog.some(a=>a.key===k&&a.type===0)))return 'Choose '+n+' distinct core abilities.';if(x.skirmish.length!==sk||new Set(x.skirmish).size!==sk||x.skirmish.some(k=>!S.catalog.some(a=>a.key===k&&a.type===1)))return sk?'Choose exactly 3 distinct skirmishes.':'Skirmishes require Immer vorbereitet.';return '';}
function serializeBuild(x){return 'OSJA1:'+JSON.stringify({name:x.name||'Loadout',core:x.core,skirmish:x.skirmish,strategy:x.strategy||''});}
function parseBuild(str){if(str.length>30000)throw Error('Loadout code is too long.');let x;try{x=JSON.parse(str.trim().replace(/^OSJA1:/,''));}catch{throw Error('Invalid OSJA loadout code.');}const err=validBuild(x);if(err)throw Error(err);return {name:String(x.name||'Imported build').slice(0,80),strategy:String(x.strategy||'').slice(0,600),core:x.core,skirmish:x.skirmish};}
async function copyBuild(x){const code=serializeBuild(x);try{await navigator.clipboard.writeText(code);toast('Loadout copied.');}catch{openModal('copy-build',modalHeader('Copy loadout')+'<div class="modal-body"><textarea class="form-input build-code" id="copy-build-code" readonly>'+escape(code)+'</textarea><p class="form-hint">Select and copy the code.</p></div>');$('#copy-build-code').select();}}
function renderComps(){
  const view=$('#comps-view'),saved=readCustomBuilds();
  const abilityRows=items=>items.map(key=>{
    const ability=S.catalog.find(card=>card.key===key);
    if(!ability)return '';
    return `<details class="build-card"><summary>${art(ability)}<span>${escape(nameOf(ability))}</span></summary>
      <p>${escape(description(ability))}</p>${previewKeywords(ability.keywords)}</details>`;
  }).join('');
  const buildRows=(items,custom)=>items.map((build,index)=>{
    const local=Number(custom),starred=isFavorite(build,custom),label=favoriteLabel(starred);
    return `<div class="build-row">
      <button type="button" class="favorite-build${starred?' starred':''}" data-favorite="${index}" data-local="${local}"
        aria-label="${label}: ${escape(build.name)}" title="${label}" aria-pressed="${starred}">${favoriteIcon()}</button>
      <details class="build">
        <summary><strong>${escape(build.name)}</strong></summary>
        <div class="build-content">
          ${build.strategy?`<p>${escape(build.strategy)}</p>`:''}
          <div class="build-actions">
            <button class="button secondary" data-build-copy="${index}" data-local="${local}">Copy code</button>
            <button class="button secondary" data-build-edit="${index}" data-local="${local}">${custom?'Edit':'Make a copy'}</button>
            ${custom?`<button class="text-button delete-build" data-build-delete="${index}">Delete</button>`:''}
          </div>
          <div class="build-label">Abilities</div>${abilityRows(build.core)}
          ${build.skirmish.length?`<div class="build-label">Skirmishes</div>${abilityRows(build.skirmish)}`:''}
        </div>
      </details>
    </div>`;
  }).join('');
  view.innerHTML=`<div class="page-heading"><h1>Compositions</h1><div class="build-actions">
      <button id="new-build" class="button primary">New build</button>
      <button id="import-build" class="button secondary">Import</button>
    </div></div>
    <h2 class="build-heading">My builds</h2>
    ${saved.length?`<div class="build-list">${buildRows(saved,true)}</div>`:'<p class="local-empty">No saved builds.</p>'}
    <h2 class="build-heading">Example builds</h2><div class="build-list">${buildRows(builds,false)}</div>`;

  $$('[data-favorite]').forEach(button=>button.onclick=()=>{
    const custom=button.dataset.local==='1';
    const build=(custom?saved:builds)[Number(button.dataset.favorite)];
    const active=toggleFavorite(build,custom),label=favoriteLabel(active);
    button.className='favorite-build'+(active?' starred':'');
    button.setAttribute('aria-pressed',String(active));
    button.setAttribute('aria-label',label+': '+build.name);
    button.title=label;
  });
  $('#new-build').onclick=()=>openBuildEditor();
  $('#import-build').onclick=()=>openBuildImport();
  $$('[data-build-copy]').forEach(button=>button.onclick=()=>{
    copyBuild((button.dataset.local==='1'?saved:builds)[Number(button.dataset.buildCopy)]);
  });
  $$('[data-build-edit]').forEach(button=>button.onclick=()=>{
    const custom=button.dataset.local==='1';
    openBuildEditor((custom?saved:builds)[Number(button.dataset.buildEdit)],custom);
  });
  $$('[data-build-delete]').forEach(button=>button.onclick=()=>{
    const build=saved[Number(button.dataset.buildDelete)];
    openModal('delete-build',modalHeader('Delete '+escape(build.name)+'?')+
      '<div class="modal-body"><div class="modal-footer"><button class="button secondary" data-close>Cancel</button><button class="button primary" id="confirm-delete-build">Delete</button></div></div>');
    $('#confirm-delete-build').onclick=()=>{
      if(writeCustomBuilds(readCustomBuilds().filter(savedBuild=>savedBuild.id!==build.id))){
        closeModal();
        renderComps();
      }
    };
  });
}
function openBuildImport(){openModal('build-import',modalHeader('Import loadout')+'<div class="modal-body"><textarea id="import-build-code" class="form-input build-code" placeholder="Paste OSJA loadout code"></textarea><p id="build-import-error" class="build-error"></p><div class="modal-footer"><button id="import-build-confirm" class="button primary">Import</button></div></div>');$('#import-build-confirm').onclick=()=>{try{openBuildEditor(parseBuild($('#import-build-code').value));}catch(e){$('#build-import-error').textContent=e.message;}};}
function openBuildEditor(source={},editing=false){
  const core=new Set(source.core||[]),skirmish=new Set(source.skirmish||[]);
  openModal('build-edit',modalHeader(editing?'Edit build':'New build')+'<div class="modal-body"><label class="form-label" for="custom-build-name">Name</label><input id="custom-build-name" class="form-input" maxlength="80" value="'+escape(source.name||'')+'"><label class="form-label" for="custom-build-strategy">Notes (optional)</label><textarea id="custom-build-strategy" class="form-input" maxlength="600" rows="2">'+escape(source.strategy||'')+'</textarea><input class="form-input" id="build-search" placeholder="Search abilities"><div id="build-editor-count"></div><div id="build-editor-options"></div><p id="build-editor-error" class="build-error"></p><div class="modal-footer"><button class="button secondary" data-close>Cancel</button><button class="button primary" id="save-custom-build">Save</button></div></div>',true);
  const refresh=()=>{
    const query=$('#build-search').value.toLowerCase(),wantSkirmishes=core.has('Immer_vorbereitet');
    if(!wantSkirmishes)skirmish.clear();
    const required=core.has('Verführerisches_Angebot')?6:4;
    $('#build-editor-count').textContent=core.size+' / '+required+' abilities'+
      (wantSkirmishes?' · '+skirmish.size+' / 3 skirmishes':'');

    const section=(type,selected)=>{
      const abilities=S.catalog.filter(a=>a.type===type&&(selected.has(a.key)||
        [a.name,description(a),...a.keywords].join(' ').toLowerCase().includes(query)));
      return '<div class="build-editor-grid">'+abilities.map(a=>{
        const key=escape(a.key),nameId='build-option-name-'+key,descriptionId='build-option-description-'+key;
        const keywords=a.keywords.map(k=>labels[k]||k).join(' · ');
        const describedBy=descriptionId+(keywords?' build-option-keywords-'+key:'');
        return `<label class="build-option">
          <input type="checkbox" data-build-key="${key}" data-type="${type}" aria-labelledby="${nameId}"
            aria-describedby="${describedBy}" ${selected.has(a.key)?'checked':''}>
          <span class="build-option-name" id="${nameId}">${escape(nameOf(a))}</span>
          <span class="build-option-description" id="${descriptionId}">${escape(description(a))}</span>
          ${keywords?`<small id="build-option-keywords-${key}">${escape(keywords)}</small>`:''}
        </label>`;
      }).join('')+'</div>';
    };
    $('#build-editor-options').innerHTML='<h3>Abilities</h3>'+section(0,core)+
      (wantSkirmishes?'<h3>Skirmishes</h3>'+section(1,skirmish):'');
    $$('[data-build-key]').forEach(input=>input.onchange=()=>{
      const selected=input.dataset.type==='1'?skirmish:core;
      if(input.checked)selected.add(input.dataset.buildKey);
      else selected.delete(input.dataset.buildKey);
      refresh();
    });
  };
  $('#build-search').oninput=refresh;
  refresh();
  $('#save-custom-build').onclick=()=>{const name=$('#custom-build-name').value.trim(),x={id:editing?source.id:crypto.randomUUID(),name,strategy:$('#custom-build-strategy').value.trim(),core:[...core],skirmish:[...skirmish]};const err=!name?'Enter a build name.':validBuild(x);if(err){$('#build-editor-error').textContent=err;return;}const saved=readCustomBuilds(),next=editing?saved.map(y=>y.id===x.id?x:y):[...saved,x];if(next.length>100){$('#build-editor-error').textContent='Maximum 100 saved builds.';return;}if(writeCustomBuilds(next)){if(!editing&&!isFavorite(x,true))toggleFavorite(x,true);closeModal();renderComps();toast('Build saved on this browser.');}};
}
function applyBuild(x){const err=validBuild(x);if(err)throw Error(err);S.picks=new Set(x.core);S.skirmishes=new Set(x.skirmish);renderDeck();}
function deckBuildTools(){const tools=$('#deck-build-tools');if(!tools)return;const saved=readCustomBuilds(),all=[...saved.filter(x=>isFavorite(x,true)),...builds.filter(x=>isFavorite(x,false))];tools.innerHTML='<select id="deck-build-select" class="form-select" aria-label="Saved or example build"><option value="">'+(all.length?'Select a favorite loadout':'No favorite loadouts')+'</option>'+all.map((x,j)=>'<option value="'+j+'">'+escape(x.name)+'</option>').join('')+'</select><button class="button secondary" id="deck-apply-build">Apply</button><details class="deck-paste"><summary>Paste code</summary><textarea id="deck-paste-code" class="form-input build-code" placeholder="Paste OSJA loadout code"></textarea><button class="button secondary" id="deck-paste-apply">Apply code</button><p class="build-error" id="deck-build-error"></p></details>';$('#deck-apply-build').onclick=()=>{const v=$('#deck-build-select').value;if(v==='')return;try{applyBuild(all[Number(v)]);}catch(e){toast(e.message);}};$('#deck-paste-apply').onclick=()=>{try{applyBuild(parseBuild($('#deck-paste-code').value));$('#deck-build-error').textContent='';$('.deck-paste').open=false;}catch(e){$('#deck-build-error').textContent=e.message;}};}

let previewCard=null;
function hidePreview(){const panel=$('#attack-preview');if(panel)panel.hidden=true;previewCard=null;}
function positionPreview(){const panel=$('#attack-preview'),card=previewCard;if(!card||!card.isConnected){hidePreview();return;}const r=card.getBoundingClientRect(),gap=10,edge=12,vw=document.documentElement.clientWidth,vh=window.innerHeight;if(r.bottom<edge||r.top>vh-edge){hidePreview();return;}panel.style.maxWidth=Math.min(300,vw-2*edge)+'px';panel.style.maxHeight=Math.max(80,vh-2*edge)+'px';const h=panel.offsetHeight,w=panel.offsetWidth;let top=r.top-h-gap;if(top<edge)top=r.bottom+gap;if(top+h>vh-edge)top=Math.max(edge,vh-edge-h);panel.style.left=Math.max(edge,Math.min(vw-w-edge,r.left+(r.width-w)/2))+'px';panel.style.top=top+'px';}
function showPreview(card){if(!card||!['hand','inspect'].includes(card.dataset.context))return;const panel=$('#attack-preview');previewCard=card;let keys=[];try{keys=JSON.parse(card.dataset.previewKeys||'[]');}catch{}panel.innerHTML='<strong>'+escape(card.dataset.previewName)+'</strong><p>'+escape(card.dataset.previewText)+'</p>'+previewKeywords(keys)+(card.dataset.previewStatus?'<p class="preview-status">'+escape(card.dataset.previewStatus)+'</p>':'');panel.hidden=false;positionPreview();}
document.addEventListener('pointerover',e=>{if(e.pointerType==='touch')return;const c=e.target.closest?.('#hand .ability-card');if(c&&c!==previewCard)showPreview(c);});
document.addEventListener('pointerout',e=>{const c=e.target.closest?.('#hand .ability-card');if(c&&c===previewCard&&!(e.relatedTarget instanceof Node&&c.contains(e.relatedTarget)))hidePreview();});
document.addEventListener('focusin',e=>{const c=e.target.closest?.('#hand .ability-card');if(c)showPreview(c);});
document.addEventListener('focusout',e=>{if(e.target===previewCard)hidePreview();});
document.addEventListener('click',e=>{if(e.target.closest?.('#hand .ability-card'))hidePreview();});
function fitDrawers(){
 const arena=$('.arena-panel'),bar=$('.match-sidebar');
 if(!arena||!bar||!bar.getClientRects().length)return;
 const arenaRect=arena.getBoundingClientRect();
 const top=Math.max(8,arenaRect.top+8);
 for(const drawer of $$('.battle-drawer[open]')){
  const summary=drawer.querySelector('summary'),panel=drawer.querySelector('.drawer-panel');
  if(!summary||!panel)continue;
  const room=Math.max(0,summary.getBoundingClientRect().top-top-6);
  panel.style.setProperty('--drawer-room',Math.floor(room)+'px');
 }
}
function closeBattleDrawers(){
 for(const id of ['stack-drawer','match-drawer']){
  const drawer=$('#'+id);drawer.open=false;delete drawer.dataset.autoOpened;
 }
}
for(const id of ['stack-drawer','match-drawer']){
 const drawer=$('#'+id),other=$('#'+(id==='stack-drawer'?'match-drawer':'stack-drawer'));
 drawer.querySelector('summary').addEventListener('click',()=>{delete drawer.dataset.autoOpened;});
 drawer.addEventListener('toggle',()=>{if(drawer.open){other.open=false;delete other.dataset.autoOpened;fitDrawers();}else delete drawer.dataset.autoOpened;});
}
document.addEventListener('pointerdown',e=>{
 if(!S.state||!e.target.closest?.('.arena-panel'))return;
 closeBattleDrawers();
},{capture:true});
window.addEventListener('resize',()=>{fitDrawers();if(previewCard)positionPreview();});
window.addEventListener('scroll',()=>{fitDrawers();if(previewCard)positionPreview();},{capture:true,passive:true});
const fxTimers=new WeakMap();
function motion(el,cls,duration=720){if(!el)return;let timers=fxTimers.get(el);if(!timers){timers=new Map();fxTimers.set(el,timers);}clearTimeout(timers.get(cls));el.classList.remove(cls);void el.offsetWidth;el.classList.add(cls);timers.set(cls,setTimeout(()=>{el.classList.remove(cls);timers.delete(cls);},duration));}
function actor(side,id){return id!=null?$('#'+side+'-monsters').querySelector('[data-visual="'+String(id).replace(/[^0-9-]/g,'')+'"] .monster-sprite'):$('#'+side+'-hero .fighter-sprite');}
function centerOf(el){const r=el?.getBoundingClientRect(),s=$('.arena-panel').getBoundingClientRect();return r&&r.width?{x:r.left+r.width*.5-s.left,y:r.top+r.height*.46-s.top}:null;}
const fxArt={
 equality:'<svg viewBox="0 0 100 100"><circle cx="50" cy="50" r="43" fill="#dbe8f515" stroke="#e4eefc" stroke-width="2"/><circle cx="50" cy="50" r="35" fill="none" stroke="#a8bfd9" stroke-width="1"/><path d="M27 39h46v7H27zM27 54h46v7H27z" fill="#eff6ff"/><path d="M50 0v9m0 82v9M0 50h9m82 0h9" stroke="#eff6ff" stroke-width="3"/></svg>',
 frost:'<svg viewBox="0 0 100 100"><g fill="#e7faff" stroke="#9cdcf8" stroke-width="1.5"><path d="M50 5 56 39 85 17 64 46 95 50 64 56 84 85 56 65 50 95 44 65 15 85 36 56 5 50 36 44 15 15 44 36Z"/><path d="M16 9 23 22 12 27ZM81 65 94 71 86 83ZM8 70 21 75 13 89Z"/></g></svg>',
 projectile:'<svg viewBox="0 0 90 54"><path d="M4 27 45 14 71 17 86 27 71 37 45 40Z" fill="#edb866" opacity=".35"/><path d="M15 27 55 20 74 27 55 34Z" fill="#ffd68a"/><path d="M58 25 76 27 58 29Z" fill="#fff5c9"/></svg>',
 damage:'<svg viewBox="0 0 100 100"><path d="M12 78 78 10 66 43 91 29 36 90 42 60Z" fill="#f8d69c"/><path d="M12 78 78 10 58 45 36 90Z" fill="#fff3d3"/><g fill="#e8876b"><path d="M7 39h10v10H7zM80 68h9v9h-9zM48 5h7v7h-7zM12 89h6v6h-6z"/></g></svg>',
 heal:'<svg viewBox="0 0 100 100"><g fill="#a6e6af"><path d="M43 15h14v22h22v14H57v22H43V51H21V37h22Z"/><path d="M14 66h5v5h5v5h-5v5h-5v-5H9v-5h5zM77 11h5v5h5v5h-5v5h-5v-5h-5v-5h5z"/></g><ellipse cx="50" cy="85" rx="39" ry="9" fill="none" stroke="#a6e6af" stroke-width="3"/></svg>',
 rage:'<svg viewBox="0 0 100 100"><path d="M45 10 57 34 68 22 70 45 85 36 87 63 73 87 29 87 13 67 17 40 31 52 35 29Z" fill="#de7654"/><path d="M49 32 61 56 70 51 72 69 59 84 40 84 28 69 36 54 42 63Z" fill="#ffd28a"/></svg>',
 summon:'<svg viewBox="0 0 100 100"><ellipse cx="50" cy="72" rx="45" ry="18" stroke="#d4c6ff" stroke-width="4" fill="none"/><ellipse cx="50" cy="72" rx="32" ry="11" stroke="#9e8fe9" stroke-width="3" fill="#9e8fe944"/><path d="M20 67 31 18 39 67 M47 64 50 5 55 64 M63 66 73 20 80 68" fill="#d7cdff" opacity=".7"/></svg>',
 death:'<svg viewBox="0 0 100 100"><path d="M19 68 28 43 43 54 50 25 60 51 74 42 81 68Z" fill="#b9b6cb" opacity=".7"/><path d="M21 24h7v7h-7zM72 17h8v8h-8zM44 8h6v6h-6z" fill="#dad6e2"/></svg>',
 shield:'<svg viewBox="0 0 100 100"><path d="M50 8 83 23 80 59 68 76 50 91 32 76 20 59 17 23Z" fill="#98c9e72b" stroke="#bce6f9" stroke-width="5"/><path d="M50 18 73 30 71 56 50 79 29 56 27 30Z" fill="none" stroke="#81b1dd" stroke-width="2"/></svg>',
 counter:'<svg viewBox="0 0 100 100"><path d="M18 18 30 14 50 35 70 14 83 18 85 30 64 50 85 70 81 83 69 85 50 64 30 85 17 81 15 69 36 50 15 30Z" fill="#c6a9ec" stroke="#f1d8ff" stroke-width="3"/></svg>',
 secret:'<svg viewBox="0 0 100 100"><path d="M50 5 70 28 94 50 70 72 50 95 30 72 6 50 30 28Z" fill="#a080d544" stroke="#d9b8ff" stroke-width="3"/><path d="M24 50 40 34 60 34 76 50 60 66 40 66Z" fill="#d9b8ff"/><circle cx="50" cy="50" r="10" fill="#49386c"/></svg>',
 boost:'<svg viewBox="0 0 100 100"><path d="M50 10 80 40 65 40 65 79 35 79 35 40 20 40Z" fill="#ffcf83"/><path d="M50 10 50 79 35 79 35 40 20 40Z" fill="#f1a665"/></svg>',
 prevent:'<svg viewBox="0 0 100 100"><path d="M15 46h70v8H15z" fill="#d5e5f4"/><circle cx="50" cy="50" r="35" stroke="#aecbe3" stroke-width="4" fill="none"/></svg>',
 taunt:'<svg viewBox="0 0 100 100"><path d="M25 13h7v77h-7z M32 16h52L68 38l16 21H32Z" fill="#edc780"/></svg>'
};
function effectAt(el,kind,label='',delay=0){const p=centerOf(el);if(!p)return;const node=document.createElement('div');node.className='scene-effect effect-'+kind;node.style.left=p.x+'px';node.style.top=p.y+'px';node.style.animationDelay=delay+'ms';if(kind==='damage')node.style.animationDuration='1800ms';node.innerHTML=fxArt[kind]||'';if(label){const t=document.createElement('span');t.className='effect-number';t.textContent=label;node.append(t);}$('#fx-layer').append(node);setTimeout(()=>node.remove(),(kind==='damage'?2000:kind==='frost'?1700:1250)+delay);}
function projectile(from,to){const p=centerOf(from),q=centerOf(to);if(!p||!q)return;const n=document.createElement('div');n.className='scene-projectile';n.style.left=p.x+'px';n.style.top=p.y+'px';n.style.setProperty('--dx',(q.x-p.x)+'px');n.style.setProperty('--dy',(q.y-p.y)+'px');n.style.setProperty('--flip',q.x<p.x?-1:1);n.innerHTML=fxArt.projectile;$('#fx-layer').append(n);setTimeout(()=>n.remove(),550);}
// Auras only use abilities already disclosed by the viewer's snapshot.
function syncBattleAuras(state){
 const active=state.phase===2, arena=$('.arena-panel'), layer=$('#fx-layer');
 let snow=0,green=0;
 for(const p of state.players){
  const side=p.pid===state.viewer?'friend':'enemy';
  for(const [j,c] of [p,...p.monsters].entries()){
   const el=actor(side,j===0?null:(c.visual_id??p.pid+'-'+(j-1)));
   const count=name=>active&&c.hp>0?c.attacks.filter(a=>a.name===name).length:0;
   snow+=count('Schneesturm');green+=count('Grüne Wiese');
   if(el){
    el.classList.toggle('aura-wut',active&&c.hp>0&&c.rage>0);
    el.classList.toggle('aura-metal',count('Metallschild')>0);
    el.style.setProperty('--rage-glow',Math.min(19,8+Math.max(0,c.rage||0)/8)+'px');
   }
  }
 }
 const ruhe=active?(state.ruhe_count||0):0;
 let atmosphere=layer.querySelector('.battle-atmosphere');
 if(!atmosphere){atmosphere=document.createElement('div');atmosphere.className='battle-atmosphere';atmosphere.setAttribute('aria-hidden','true');atmosphere.innerHTML='<div class="snow-aura"></div>';layer.prepend(atmosphere);}
 let floor=arena.querySelector('.battle-floor-effects');
 if(!floor){floor=document.createElement('div');floor.className='battle-floor-effects';floor.setAttribute('aria-hidden','true');floor.innerHTML='<div class="meadow-aura"></div>';arena.querySelector('.battle-background').after(floor);}
 // The floor artwork is separate from the foreground combat effects.
 const meadow=floor.querySelector('.meadow-aura');
 if(meadow.dataset.count!==String(green)){
  meadow.dataset.count=String(green);
  const count=Math.min(96,green*24);
  meadow.innerHTML=Array.from({length:count},(_,i)=>{
   const column=i%24, row=Math.floor(i/24);
   const x=(column*4.167+1.1+(i*17%11)/10+row*1.3)%97;
   const y=8+((i*37+row*11)%69);
   const size=20+(i*13%13)+(y>45?6:0);
   return '<svg class="grass-tuft" viewBox="0 0 24 20" shape-rendering="crispEdges" style="left:'+x+'%;top:'+y+'%;width:'+size+'px;animation-delay:-'+(i*13%40)/10+'s" aria-hidden="true"><path fill="#183d29" d="M2 18h20v2H2zM3 16h18v2H3z"/><path fill="#387a3d" d="M3 5h3v5h3v5h3V2h3v11h3V7h3v9h-3v2H6v-5H3z"/><path fill="#76bf4c" d="M3 5h3v5H3zM6 10h3v5H6zM12 2h3v11h-3zM18 7h3v6h-3z"/><path fill="#b5df70" d="M12 2h3v3h-3zM3 5h3v2H3zM18 7h3v2h-3z"/></svg>';
  }).join('');
 }
 // Ruhe changes the landscape, not the characters or the combat UI.
 const background=arena.querySelector('.battle-background');
 background.classList.toggle('ruhe-night',ruhe>=1);
 background.classList.toggle('ruhe-starry',ruhe>=2);
 let stars=background.querySelector('.ruhe-stars');
 if(!stars&&ruhe>=2){
  stars=document.createElement('div');stars.className='ruhe-stars';stars.setAttribute('aria-hidden','true');
  stars.innerHTML=Array.from({length:54},(_,i)=>{
   const x=2+((i*37.137+11)%96),y=3+((i*19.731+7)%91);
   const size=i%11===0?7:i%4===0?3:2;
   return '<span class="ruhe-star'+(size===7?' bright':'')+'" style="left:'+x+'%;top:'+y+'%;--star-size:'+size+'px;--star-duration:'+(3+i%5)+'s;animation-delay:-'+((i*13)%47)/10+'s"></span>';
  }).join('');
  background.prepend(stars);
 }
 const flakes=atmosphere.querySelector('.snow-aura'), density=Math.min(192,snow*32);
 while(flakes.children.length>density)flakes.lastElementChild.remove();
 while(flakes.children.length<density){
  const i=flakes.children.length,n=document.createElement('i');n.style.left=((i*43.73)%100)+'%';n.style.setProperty('--drift',((i*37)%85-42)+'px');n.style.setProperty('--flake-size',(2+i%4)+'px');n.style.animationDuration=(4+(i*17%50)/10)+'s';n.style.animationDelay=-(i*13%70)/10+'s';flakes.append(n);
 }
}
function animateChanges(old,state){
 const sideOf=pid=>pid===state.viewer?'friend':'enemy';
 const changes=state.stack.filter((x,j)=>{const prev=old.stack[j];return !prev||prev.name!==x.name||prev.owner!==x.owner;});
 for(const x of changes){const side=sideOf(x.owner);motion(actor(side,x.source_id),'casting',700);}
 for(const [side,p] of [['friend',state.players[state.viewer]],['enemy',state.players[1-state.viewer]]]){
  const before=old.players[p.pid];if(!before)continue;const own=actor(side),other=actor(side==='friend'?'enemy':'friend');
  const frost=Math.max(0,(p.snow_health_lost||0)-(before.snow_health_lost||0));
  if(frost){motion(own,'frost-hit',1500);effectAt(own,'frost','−'+frost);}
  const equalized=(p.equalized||0)>(before.equalized||0);
  const equalDelta=(p.equalized_delta||0)-(before.equalized_delta||0);
  if(equalized){effectAt(own,'equality');effectAt(other,'equality');}
  const ordinaryDelta=p.hp-before.hp-equalDelta;
  const ordinaryLoss=Math.max(0,-ordinaryDelta-frost);
  if(ordinaryLoss){const resolved=[...state.stack].reverse().find(x=>x.status===1&&x.owner!==p.pid&&(x.target===p.name||!x.target));const source=resolved?actor(sideOf(resolved.owner),resolved.source_id):other;const self=[...state.stack].reverse().find(x=>x.status===1&&x.owner===p.pid&&x.name==='Seelenschlag');if(source&&!self){motion(source,'casting');projectile(source,own);}motion(own,'hit',900);effectAt(own,'damage','−'+ordinaryLoss,source&&!self?240:0);}
  if(ordinaryDelta>0){motion(own,'casting');effectAt(own,'heal','+'+ordinaryDelta);}
  if(p.rage>before.rage)effectAt(own,'rage','+'+(p.rage-before.rage));
  if(p.shields>before.shields)effectAt(own,'shield');
  if(p.secret_count>before.secret_count)effectAt(own,'secret');
  if(p.boost>before.boost)effectAt(own,'boost','+'+(p.boost-before.boost));
  if(p.reduction>before.reduction)effectAt(own,'prevent');
  if(p.spott&&!before.spott)effectAt(own,'taunt');
  const previous=new Map(before.monsters.map((m,j)=>[String(m.visual_id??p.pid+'-'+j),m]));
  for(const [j,m] of p.monsters.entries()){const id=String(m.visual_id??p.pid+'-'+j),el=actor(side,id),prev=previous.get(id);if(!prev){effectAt(el,'summon');motion(el,'emerging');}else{if(m.hp<prev.hp){projectile(other,el);motion(el,'hit');effectAt(el,'damage','−'+(prev.hp-m.hp),220);}if(m.hp>prev.hp)effectAt(el,'heal','+'+(m.hp-prev.hp));if(m.spott&&!prev.spott)effectAt(el,'taunt');}previous.delete(id);}
  for(const id of previous.keys())effectAt(actor(side,id),'death');
 }
 for(const x of state.stack){const prev=old.stack[x.index];if(x.status===2&&(!prev||prev.status!==2||prev.name!==x.name))effectAt(actor(sideOf(x.owner),x.source_id),'counter');}
}

const scriptPromises=new Map();
function loadScript(src){if(scriptPromises.has(src))return scriptPromises.get(src);const p=new Promise((resolve,reject)=>{const s=document.createElement('script');s.src=src;s.onload=resolve;s.onerror=()=>reject(new Error('Could not load the game runtime. Check your connection and retry.'));document.head.appendChild(s);});scriptPromises.set(src,p);return p;}
async function loadEngine(selectedMode='completed',refresh=false){
  if(enginePromise){await enginePromise;if(loadedMode===selectedMode)return false;}
  const alreadyLoaded=loadedMode===selectedMode&&S.engineReady;
  if(alreadyLoaded&&!refresh)return false;
  enginePromise=(async()=>{
    if(!py){await loadScript('https://cdn.jsdelivr.net/pyodide/v0.27.7/full/pyodide.js');py=await window.loadPyodide({indexURL:'https://cdn.jsdelivr.net/pyodide/v0.27.7/full/'});}
    const files=[selectedMode==='original'?'engine.py':'engine_completed.py','bridge.py','practice_bot.py','practice_learning.py'];
    const sources=await Promise.all(files.map(async file=>{
      const response=await fetch('/py/'+file,{cache:'no-cache'});
      if(!response.ok)throw new Error('Could not load the duel rules. Try again.');
      return response.text();
    })).catch(error=>{
      if(!alreadyLoaded)throw error;
      return null;
    });
    if(!sources||(alreadyLoaded&&sources.every((source,index)=>source===loadedEngineSources[index])))return false;
    S.engineReady=false;
    const [engine,bridge,practiceBot,practiceLearning]=sources;
    try{py.FS.mkdir('/osja');}catch{}
    // Record exact Schneesturm HP loss for presentation, without changing damage rules or source files.
    const visualEngine=engine.replace(/^(\s*)(atk\.owner\.stats|lobby\.clients\[atk\.owner\.spieler_id - 1\]\.spieler\.stats)\.leben -= stürme \* 10$/gm,(_,indent,stats)=>indent+stats+'.leben -= stürme * 10\n'+indent+stats+".visual_snow_health_lost = getattr("+stats+", 'visual_snow_health_lost', 0) + stürme * 10");
    py.FS.writeFile('/osja/engine.py',visualEngine);py.FS.writeFile('/osja/bridge.py',bridge);py.FS.writeFile('/osja/practice_bot.py',practiceBot);py.FS.writeFile('/osja/practice_learning.py',practiceLearning);
    await py.runPythonAsync("import sys, json, importlib\nsys.dont_write_bytecode = True\nif '/osja' not in sys.path: sys.path.insert(0, '/osja')\nsys.modules.pop('engine', None)\nsys.modules.pop('bridge', None)\nsys.modules.pop('practice_bot', None)\nsys.modules.pop('practice_learning', None)\nimportlib.invalidate_caches()\nimport bridge");
    loadedEngineSources=sources;loadedMode=selectedMode;S.engineReady=true;
    return true;
  })();
  try{return await enginePromise;}finally{enginePromise=null;}
}
async function pyCall(method,args={}){py.globals.set('_osja_request',JSON.stringify([method,args]));return JSON.parse(await py.runPythonAsync('await bridge.call(*json.loads(_osja_request))'));}
window.osjaBridge={choose:async(pid,kind,stateJSON)=>{
  const state=JSON.parse(stateJSON);
  setClockWindow(state,pid);S.clockChoicePid=pid;
  state.clock=clockSnapshot();
  const cancelCast=!!S.castStart&&S.castStart.pid===pid&&S.castStart.length===state.stack.length&&!state.target_secret;
  try {
  if(S.isOnline&&pid===1&&S.isHost){
    const id=crypto.randomUUID();const packet={type:'choose',id,kind,state};S.waitingChoice=packet;
    const answer=new Promise((resolve,reject)=>{S.remoteChoice={id,resolve:v=>{S.waitingChoice=null;S.remoteChoice=null;resolve(JSON.stringify(v));},reject:e=>{S.waitingChoice=null;S.remoteChoice=null;reject(e);}};});
    S.clockTimeout=()=>{whisper({type:'choice-timeout',id}).catch(()=>{});if(cancelCast)S.remoteChoice?.reject(new Error('Ability cancelled.'));else S.remoteChoice?.resolve({clock_timeout:true});};
    await whisper(packet);
    return await answer;
  }
  renderState(state);const choice=chooseUI(kind,state);S.clockTimeout=()=>{if(cancelCast)S.cancelChoice?.();else S.finishTimedChoice?.();};return JSON.stringify(await choice);
  }finally{S.clockTimeout=null;S.clockChoicePid=null;pauseClock();publishClock();}
}};
function chooseUI(kind,state,promptId){
  return new Promise((resolve,reject)=>{
    setTargetReview();
    const closeChoice=()=>{S.finishTimedChoice=null;S.cancelChoice=null;S.targetControl=null;setTargetReview();$('#modal').close();S.modalType=null;};
    const finish=v=>{closeChoice();resolve(v);};S.finishTimedChoice=()=>finish({clock_timeout:true});
    S.cancelChoice=()=>{closeChoice();reject(new Error('Ability cancelled.'));};
    let content='';
    const scopedAbility=kind.startsWith('ability:');
    const players=scopedAbility?[state.players[Number(kind.slice('ability:'.length))]]:state.players;
    const chars=players.flatMap(p=>[{...p,kind:'player'},...p.monsters]);
    if(kind.startsWith('character')){
      content='<div class="target-grid">'+chars.map((p,i)=>`<button class="target-button ${p.pid!==state.viewer?'enemy-target':''}" data-target="${i}">${portrait(p.pid!==state.viewer)}<div><h3>${escape(p.name)}${p.pid===state.viewer?' · ally':' · opponent'}</h3><p>${p.hp} / ${p.max} HP${p.spott?' · Taunt':''}</p></div></button>`).join('')+'</div>';
    }else if(kind==='stack'){
      const allowed=state.stack_targets===undefined?null:new Set(state.stack_targets);
      const choices=state.stack.filter(a=>a.status===0&&(!allowed||allowed.has(a.index))).reverse();
      content='<div class="target-ability-list">'+choices.map(a=>{
        const target=stackTarget(a,state.stack);
        const context=target?`${a.owner_label} → ${target}`:a.owner_label;
        return `<button class="target-button ${a.owner!==state.viewer?'enemy-target':''}" data-stack="${a.index}"><div><h3>${escape(stackEntryName(a))}</h3><p>${escape(context)}</p><p>${escape(stackText(a))}</p>${previewKeywords(stackKeywords(a))}</div>${icon('bolt')}</button>`;
      }).join('')+'</div>';
      if(!choices.length)content='<p class="form-hint">There are no valid stack targets for this ability.</p>';
    }else{
      const allowed=kind==='copy-ability'?state.copy_targets:kind==='mind-control'?state.mind_control_targets:null;
      const eligible=allowed?new Set(allowed):null;
      content=chars.map((p,i)=>{
        const abilities=eligible?p.attacks.filter(a=>eligible.has(a.ab_id)):p.attacks;
        if(eligible&&!abilities.length)return '';
        return `<div class="target-side-label">${escape(p.name)}${p.pid===state.viewer?' · ally':' · opponent'}</div><div class="target-ability-list">${abilities.map(a=>`<button class="target-button ${p.pid!==state.viewer?'enemy-target':''}" data-ability-target="${a.ab_id}" data-character="${i}"><div><h3>${escape(nameOf(a))}</h3><p>${escape(description(a))}</p>${previewKeywords(a.keywords)}</div>${icon('cards')}</button>`).join('')||'<p class="form-hint">No revealed abilities.</p>'}</div>`;
      }).join('');
    }
    const title=kind==='copy-ability'?'Choose an ability to copy':kind==='mind-control'?'Choose an opposing ability':kind==='stack'?'Choose an ability on the stack':kind.startsWith('ability')?'Choose a character’s ability':'Choose your target';
    const secret=state.target_secret;
    const subtitle=secret?`${escape(secret.name)} triggered · ${escape(secret.description)}`:'';
    const review='<button type="button" class="button secondary" id="review-board">Review board</button>';
    const skip=kind==='character-optional'?'<button class="button secondary" id="skip-target">Skip second target</button>':'';
    function showPicker(){
      openModal('target',modalHeader(title,subtitle+(subtitle?' · ':'')+clockMarkup({pid:state.viewer}),false)+`<div class="modal-body target-modal-body"><div class="target-options">${content}</div><div class="modal-footer">${review}${skip}<button class="button secondary" id="cancel-target">Cancel ability</button></div></div>`);
      const options=promptId?new Map():null;
      function bind(button,id,choose,owner){
        button.onclick=choose;
        if(options){
          const label=owner?`${owner.name} (${owner.pid===state.viewer?'ally':'opponent'}) · ${button.innerText}`:button.innerText;
          options.set(id,{label,choose});
        }
      }
      $$('[data-target]').forEach(b=>{
        const p=chars[Number(b.dataset.target)];
        bind(b,'character:'+b.dataset.target,()=>finish({pid:p.pid,kind:p.kind,index:p.index}));
      });
      $$('[data-stack]').forEach(b=>bind(b,'stack:'+b.dataset.stack,()=>finish(Number(b.dataset.stack))));
      $$('[data-ability-target]').forEach(b=>{
        const p=chars[Number(b.dataset.character)];
        bind(b,'ability:'+b.dataset.abilityTarget,
          ()=>finish({char:{pid:p.pid,kind:p.kind,index:p.index},ab_id:Number(b.dataset.abilityTarget)}),p);
      });
      bind($('#cancel-target'),'cancel',()=>S.cancelChoice());
      if($('#skip-target'))bind($('#skip-target'),'skip',()=>finish(null));
      if(promptId)S.targetControl={promptId,title,secret,options};paintClock();
      $('#review-board').onclick=()=>{
        $('#modal').close();S.modalType=null;
        if(S.view!=='arena')showView('arena');
        setTargetReview(showPicker,secret?.name||title);
        if(S.state)renderState(S.state);
        $('#resume-target').focus();
      };
    }
    showPicker();
  });
}
function setTargetReview(resume=null,name=''){
  if(resumeTargetChoice===resume)return;
  resumeTargetChoice=resume;
  $('#target-review').hidden=!resume;
  $('#target-review-label').textContent=name;
  for(const id of ['#online-button','#settings-button','#profile-button','#flag-start','#flag-end','#flag-react']){
    $(id).disabled=!!resume;
  }
}
$('#resume-target').onclick=()=>{
  const resume=resumeTargetChoice;
  if(!resume)return;
  setTargetReview();
  if(S.view!=='arena')showView('arena');
  resume();
  $('#review-board').focus();
};
async function syncState(){
  const own=await pyCall('snapshot',{viewer:0});setClockWindow(own,own.phase===2&&(!S.isOnline||S.onlinePeer)?own.priority:null);own.clock=clockSnapshot();renderState(own);
  if(S.isOnline&&S.isHost&&S.guest){const guest=await pyCall('snapshot',{viewer:1});guest.clock=clockSnapshot();await whisper({type:'state',state:guest});}
}
async function saveCheckpoint(){
  if(!S.isOnline||!S.isHost)return;
  const graph=await pyCall('checkpoint');
  try{sessionStorage.setItem('osja-checkpoint',JSON.stringify({room:S.session.room,guest:S.guest,graph,clock:clockSnapshot()}));}catch{toast('This browser could not save a reconnect checkpoint. Keep the host tab open.');}
}
function practiceMemoryKey(mode){return 'osja-practice-memory-v1:'+mode;}
function readPracticeMemory(mode){
  try{return JSON.parse(localStorage.getItem(practiceMemoryKey(mode))||'null');}catch{return null;}
}
async function savePracticeMemory(){
  const profile=await pyCall('practice_memory');
  if(profile)try{localStorage.setItem(practiceMemoryKey(S.mode),JSON.stringify(profile));}catch{}
}
async function executeHost(pid,action,data={}){
  if(S.isOnline&&S.gameStarted&&!S.onlinePeer&&!['flags','resign'].includes(action))throw new Error('Wait for your opponent to reconnect.');
  if(action==='play'&&S.state?.priority===pid&&S.clock){settleClock(S.clock,Date.now());if(S.clock.remaining[pid]===0)throw new Error('Your turn time has expired.');}
  pauseClock();publishClock();if(action==='bot'&&S.clock?.remaining[pid]===0)action='pass';
  S.castStart=action==='play'?{pid,length:S.state?.stack.length}:null;
  S.busy=true;if(S.state)renderState(S.state);
  const saved=await pyCall('checkpoint');
  try{
    if(action==='rematch'&&S.state?.practice&&S.state.phase===3){
      const seed=await pyCall('practice_rematch_seed');
      if(await loadEngine(S.mode,true))await pyCall('start',seed);
      else await pyCall('dispatch',{pid,action,data});
    }else await pyCall('dispatch',{pid,action,data});
    await syncState();await saveCheckpoint();
    if(S.state?.practice&&(action==='bid'||S.state.phase===3))await savePracticeMemory();
    playSound('play');}
  catch(e){await pyCall('restore',saved);await syncState();throw e;}
  finally{S.castStart=null;S.busy=false;if(S.state)renderState(S.state);}
}
async function perform(action,data={},fromSiteTool=false){
  if(duelBusy()){if(fromSiteTool)throw new Error('Wait for the current move to finish.');return;}
  S.busy=true;if(S.state)renderState(S.state);
  try{
    if(S.isOnline&&!S.isHost){
      if(!S.onlinePeer)throw new Error('The host is reconnecting. Your duel will resume.');
      const id=crypto.randomUUID();
      const timeout=['play','pass','bid'].includes(action)?1200000:(fromSiteTool?180000:30000);
      const reply=new Promise((resolve,reject)=>{const timer=setTimeout(()=>{pendingRPC.delete(id);reject(new Error('The host has not confirmed this action. Reconnect before trying again.'));},timeout);pendingRPC.set(id,{resolve,reject,timer});});
      await roomChannel.publish('rpc',{id,action,data});await reply;
    }else{
      const task=()=>executeHost(0,action,data);hostQueue=hostQueue.then(task,task);await hostQueue;
      if(!S.isOnline)await pumpBot();
    }
  }catch(e){if(fromSiteTool)throw new Error(cleanError(e));console.error(e);toast(cleanError(e));}
  finally{S.busy=false;if(S.state)renderState(S.state);}
}
function cleanError(e){const msg=e.message||String(e);if(msg.includes('Ability cancelled')||msg.includes('Selection cancelled'))return 'Ability cancelled. Your move was restored.';return msg.split('\n').filter(Boolean).at(-1)||'Something interrupted the move. Please try again.';}
async function pumpBot(){
  if(botRunning||!S.state?.practice)return;
  botRunning=true;
  try{
    while(S.state?.practice&&S.state.phase===2&&S.state.priority===1){
      await new Promise(resolve=>setTimeout(resolve,150));
      await executeHost(1,'bot');
    }
  }finally{botRunning=false;}
}
async function startPractice(selectedMode='completed'){
  if(S.busy||S.isOnline)return;
  S.clock=null;S.clockView=null;S.busy=true;S.session=null;S.guest=null;S.onlinePeer=false;S.gameStarted=false;S.mode=selectedMode;
  S.selectedChar={pid:0,kind:'player'};autoScreen=null;
  clearTimeout(guestWaitTimer);realtime?.close();realtime=null;
  sessionStorage.removeItem('osja-session');sessionStorage.removeItem('osja-checkpoint');
  const button=$('#practice-button');button.disabled=true;
  setConnection('Preparing practice');
  try{
    await loadEngine(selectedMode,true);
    await pyCall('start',{names:[S.name,S.name==='The Wanderer'?'The Challenger':'The Wanderer'],selected_mode:selectedMode,is_practice:true,practice_profile:readPracticeMemory(selectedMode)});
    S.busy=false;closeModal();showView('arena');setConnection('Practice arena');await syncState();
  }catch(e){setConnection('Runtime unavailable',true);toast(cleanError(e));}
  finally{S.busy=false;button.disabled=false;}
}

let lobbyBrowser=null,lobbyGen=0,openRoomChannel=null;
function stopLobby(){lobbyGen++;lobbyBrowser?.close();lobbyBrowser=null;}
async function publishRoom(){try{openRoomChannel=realtime.channels.get('osja:lobby');await openRoomChannel.presence.enter({room:S.session.room,name:S.session.name,mage:myMage()});if(S.gameStarted)await hideRoom();}catch(e){toast('Public lobby unavailable. Room code still works.');}}
async function hideRoom(){if(openRoomChannel){try{await openRoomChannel.presence.leave();}catch{}openRoomChannel=null;}}
async function browseLobby(){stopLobby();const gen=lobbyGen;try{const session=await post('/api/room',{action:'create',name:'Lobby',mode:'completed'});await loadScript('https://cdn.ably.com/lib/ably.min-2.js');if(gen!==lobbyGen)return;lobbyBrowser=new Ably.Realtime({clientId:session.id,authCallback:(_,cb)=>post('/api/token',{proof:session.proof}).then(t=>cb(null,t),e=>cb(e,null))});const channel=lobbyBrowser.channels.get('osja:lobby');const update=async()=>{try{const members=await channel.presence.get();if(gen!==lobbyGen||!$('#open-rooms'))return;const rooms=members.filter(m=>m.clientId?.startsWith('host-')&&/^[A-HJ-NP-Z2-9]{8}$/.test(m.data?.room||''));$('#open-rooms').innerHTML=rooms.length?rooms.map(m=>'<button type="button" class="lobby-room" data-join-room="'+escape(m.data.room)+'">'+portrait(true,validMage(m.data.mage))+'<strong>'+escape(String(m.data.name||'Host').slice(0,24))+'</strong><span>'+escape(m.data.room)+'</span><span>Join</span></button>').join(''):'<p class="form-hint">No open rooms</p>';$$('[data-join-room]').forEach(b=>b.onclick=()=>{const name=$('#player-name').value.trim();if(name)S.name=name;openOnline('join',b.dataset.joinRoom);});}catch(e){if(gen===lobbyGen&&$('#open-rooms'))$('#open-rooms').textContent='Lobby unavailable';}};await channel.presence.subscribe(update);await update();}catch(e){if(gen===lobbyGen&&$('#open-rooms'))$('#open-rooms').textContent='Lobby unavailable. Use a room code.';}}
function openOnline(action='browse',code=''){if(S.isOnline){openWaiting();return;}stopLobby();openModal('online',modalHeader('Lobby')+'<div class="modal-body"><div class="room-tabs"><button data-room-tab="browse" class="'+(action==='browse'?'active':'')+'">Find battle</button><button data-room-tab="create" class="'+(action==='create'?'active':'')+'">Create</button><button data-room-tab="join" class="'+(action==='join'?'active':'')+'">Join by code</button></div><form id="room-form"><label class="form-label" for="player-name">Name</label><input id="player-name" class="form-input" maxlength="24" required value="'+escape(S.name==='You'?'':S.name)+'" placeholder="Name" autocomplete="nickname">'+(action==='browse'?'<h3 class="lobby-heading">Open rooms</h3><div id="open-rooms">Loading…</div>':action==='join'?'<label class="form-label" for="join-code">Room code</label><input class="form-input code-input" id="join-code" minlength="8" maxlength="8" required placeholder="ABCD2345" value="'+escape(code||new URL(location.href).searchParams.get('room')||'')+'">':'<label class="switch-row"><span>Public room</span><input type="checkbox" id="public-room" checked><span class="switch"></span></label>')+'<div id="room-error"></div><div class="modal-footer"><button type="button" class="button secondary" data-close>Close</button>'+(action==='browse'?'<button type="button" class="button primary" id="lobby-create">Create room</button>':'<button type="submit" class="button primary" id="room-submit">'+(action==='create'?'Create room':'Join room')+'</button>')+'</div></form></div>');$$('[data-room-tab]').forEach(b=>b.onclick=()=>{const name=$('#player-name').value.trim();if(name)S.name=name;openOnline(b.dataset.roomTab);});if(action==='browse'){$('#lobby-create').onclick=()=>{const name=$('#player-name').value.trim();if(name)S.name=name;openOnline('create');};$('#room-form').onsubmit=e=>e.preventDefault();browseLobby();return;}$('#room-form').onsubmit=async e=>{e.preventDefault();const button=$('#room-submit');button.disabled=true;button.textContent='Connecting…';const name=$('#player-name').value.trim();try{const session=await post('/api/room',{action,name,code:$('#join-code')?.value,mode:'completed'});session.publicRoom=$('#public-room')?.checked??false;S.name=name;localStorage.setItem('osja-name',name);stopLobby();await connectOnline(session);}catch(err){realtime?.close();S.isOnline=false;S.session=null;sessionStorage.removeItem('osja-session');if($('#room-error'))$('#room-error').textContent=cleanError(err);else toast(cleanError(err));button.disabled=false;button.textContent=action==='create'?'Create room':'Join room';}};}

async function post(path,data){const r=await fetch(path,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(data)});const body=await r.json();if(!r.ok)throw new Error(body.error||'Room service unavailable');return body;}
function whisper(packet,id=S.guest?.id){if(!id)return Promise.resolve();return realtime.channels.get('osja:'+S.session.room+':'+id).publish('packet',packet);}
async function connectOnline(session,resuming=false){
  S.clock=null;S.clockView=null;S.isOnline=true;S.isHost=session.role==='host';S.session=session;S.mode=session.mode;S.guest=null;S.gameStarted=false;S.onlinePeer=false;S.busy=false;S.guestChoicePending=false;autoScreen=null;S.hostId=S.isHost?session.id:null;
  sessionStorage.setItem('osja-session',JSON.stringify(session));setConnection('Connecting to room');showView('arena');
  await loadScript('https://cdn.ably.com/lib/ably.min-2.js');
  realtime?.close();realtime=new Ably.Realtime({clientId:session.id,authCallback:(_,cb)=>post('/api/token',{proof:session.proof}).then(t=>cb(null,t),e=>cb(e,null))});
  realtime.connection.on(change=>{if(change.current==='connected'){setConnection(S.onlinePeer?'Friend connected':'Room '+session.room);if(!S.isHost&&roomChannel)roomChannel.publish('hello',{name:session.name,mage:myMage()}).catch(()=>{});}else if(['disconnected','suspended','failed'].includes(change.current)){S.onlinePeer=false;if(S.isHost)pauseClock();setConnection('Reconnecting…',true);if(S.state)renderState(S.state);updateDisconnect();}});
  const connected=new Promise((resolve,reject)=>{if(realtime.connection.state==='connected')return resolve();const timer=setTimeout(()=>reject(new Error('Realtime connection timed out. Check your connection.')),20000);realtime.connection.once('connected',()=>{clearTimeout(timer);resolve();});realtime.connection.once('failed',change=>{clearTimeout(timer);reject(new Error(change.reason?.message||'Ably rejected the connection. The API key may need replacing.'));});});
  await connected;
  const prefix='osja:'+session.room+':';roomChannel=realtime.channels.get(prefix+'room');privateChannel=realtime.channels.get(prefix+session.id);
  await privateChannel.subscribe('packet',handlePacket);
  if(S.isHost){
    setConnection('Preparing room');await loadEngine(session.mode);
    if(resuming){try{const saved=JSON.parse(sessionStorage.getItem('osja-checkpoint'));if(saved?.room===session.room){await pyCall('restore',saved.graph);S.clock=saved.clock?{...saved.clock,pid:null,since:Date.now()}:null;try{const live=JSON.parse(sessionStorage.getItem('osja-live-clock')||'null');if(S.clock&&live?.room===session.room&&live.clock){const c=live.clock;if(c.turn===S.clock.turn)S.clock={...c,pid:null,since:Date.now()};else S.clock.glasses=S.clock.glasses.map((n,i)=>Math.min(n,c.glasses[i]));}}catch{}S.guest=saved.guest;S.peerMage=validMage(S.guest?.mage);S.gameStarted=true;await syncState();}}catch(e){toast('The last checkpoint could not be restored. Create a fresh room.');}}
    await roomChannel.subscribe('hello',async message=>{
      if(!message.clientId?.startsWith('guest-'))return;
      // Rejoining a target prompt must not queue behind the action awaiting it.
      if(S.guest?.id===message.clientId&&S.waitingChoice){
        S.onlinePeer=true;
        if(S.clock&&S.clockChoicePid!=null){S.clock.pid=S.clockChoicePid;S.clock.since=Date.now();S.waitingChoice.state.clock=clockSnapshot();}
        await whisper({type:'welcome',hostId:session.id,mode:session.mode,mage:myMage()});
        await whisper(S.waitingChoice);
        return;
      }
      const task=async()=>{
        if(S.guest&&S.guest.id!==message.clientId){await whisper({type:'error',message:'This room already has two duelists.'},message.clientId);return;}
        if(!S.guest){const name=String(message.data?.name||'Opponent').trim().slice(0,24);S.guest={id:message.clientId,name:name===session.name?name+' II':name,mage:validMage(message.data?.mage)};}
        S.peerMage=validMage(S.guest.mage);S.onlinePeer=true;await hideRoom();
        if(!S.gameStarted){await pyCall('start',{names:[session.name,S.guest.name],selected_mode:session.mode,is_practice:false});S.gameStarted=true;}
        await whisper({type:'welcome',hostId:session.id,mode:session.mode,mage:myMage()});await syncState();await saveCheckpoint();if(S.waitingChoice)await whisper(S.waitingChoice);setConnection('Friend connected');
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
  await roomChannel.presence.subscribe(()=>{roomChannel.presence.get().then(members=>{const id=S.isHost?S.guest?.id:S.hostId;const before=S.onlinePeer;S.onlinePeer=!!id&&members.some(m=>m.clientId===id);if(S.isHost&&S.state?.phase===2&&before!==S.onlinePeer){if(!S.onlinePeer)pauseClock();else if(S.clockTimeout&&S.clock&&S.clockChoicePid!=null){S.clock.pid=S.clockChoicePid;S.clock.since=Date.now();}else if(!S.busy)setClockWindow(S.state,S.state.priority);publishClock();}if(S.gameStarted&&before!==S.onlinePeer)toast(S.onlinePeer?'Opponent reconnected':'Opponent disconnected');setConnection(S.onlinePeer?'Friend connected':S.gameStarted?'Opponent reconnecting':'Room '+session.room,!S.onlinePeer&&S.gameStarted);if(S.gameStarted&&S.state)renderState(S.state);updateDisconnect();}).catch(()=>{});});
  await roomChannel.presence.enter({name:session.name});
  if(S.isHost){if(!S.gameStarted){openWaiting();if(session.publicRoom!==false)await publishRoom();}else await syncState();}
  else {openWaiting();await roomChannel.publish('hello',{name:session.name,mage:myMage()});guestWaitTimer=setTimeout(()=>{if(!S.gameStarted)toast('No host response yet. Check the code and ask your friend to keep their host tab open.');},15000);}
}
async function handlePacket(message){
  if(!message.clientId?.startsWith('host-')||S.isHost)return;
  if(S.hostId&&S.hostId!==message.clientId)return;
  const packet=message.data;
  const siteToolGuest=S.siteToolRoom&&S.session?.room===S.siteToolRoom;
  if(packet.type==='welcome'){S.hostId=message.clientId;S.mode=packet.mode;S.peerMage=validMage(packet.mage);S.onlinePeer=true;setConnection('Friend connected');}
  else if(packet.type==='state'){
    clearTimeout(guestWaitTimer);
    S.hostId=message.clientId;S.onlinePeer=true;S.gameStarted=true;S.guestChoicePending=false;
    acceptClock(packet.state.clock);renderState(packet.state);setConnection('Friend connected');
    if(siteToolGuest)S.onGuestProgress('state');
  }
  else if(packet.type==='ack'){const req=pendingRPC.get(packet.id);if(!req)return;clearTimeout(req.timer);pendingRPC.delete(packet.id);packet.ok?req.resolve():req.reject(new Error(packet.error));}
  else if(packet.type==='clock'){acceptClock(packet.clock);paintClock();}
  else if(packet.type==='choice-timeout'){if(S.activeChoiceId===packet.id)S.cancelChoice?.();}
  else if(packet.type==='choose'){
    if(S.activeChoiceId===packet.id){acceptClock(packet.state.clock);paintClock();return;}
    S.activeChoiceId=packet.id;
    S.gameStarted=true;S.guestChoicePending=true;
    acceptClock(packet.state.clock);renderState(packet.state);
    let answer;
    try{
      const choice=chooseUI(packet.kind,packet.state,siteToolGuest?packet.id:undefined);
      if(siteToolGuest)S.onGuestProgress('choice');
      answer={result:await choice};
    }
    catch{answer={cancelled:true};}
    if(S.activeChoiceId===packet.id)S.activeChoiceId=null;
    await roomChannel.publish('answer',{id:packet.id,...answer});
  }
  else if(packet.type==='error'){if(siteToolGuest)S.onGuestProgress('error',packet.message);toast(packet.message);closeModal();}
}
function openWaiting(){const host=S.isHost;openModal('waiting',modalHeader(S.gameStarted?'Room':host?'Waiting for opponent':'Joining room')+'<div class="modal-body"><div class="waiting-code">'+escape(S.session.room)+'</div><p class="waiting-message">'+(S.gameStarted?'':host?(S.session.publicRoom?'Public room · ':'Private room · ')+'Keep this tab open.':'Waiting for host')+'</p><div class="modal-footer"><button class="button secondary" id="leave-room">Leave room</button><button class="button primary" id="copy-invite">'+icon('copy')+'Copy invite</button>'+(S.gameStarted?'<button class="button secondary" data-close>Back to duel</button>':'')+'</div></div>');$('#copy-invite').onclick=copyInvite;$('#leave-room').onclick=async()=>{await hideRoom();clearTimeout(guestWaitTimer);realtime?.close();realtime=null;S.isOnline=false;S.session=null;S.guest=null;S.gameStarted=false;S.onlinePeer=false;S.state=null;S.picks.clear();S.skirmishes.clear();autoScreen=null;sessionStorage.removeItem('osja-session');sessionStorage.removeItem('osja-checkpoint');closeModal();renderIdle();openOnline();};}
async function copyInvite(){const link=location.origin+'/?room='+S.session.room;try{await navigator.clipboard.writeText(link);toast('Invite link copied. Your friend can join with '+S.session.room+'.');}catch{toast('Room code: '+S.session.room);}}

function preferredFlags(){try{const f=JSON.parse(localStorage.getItem('osja-windows')||'null');if(f)return {start:!!f.start,end:!!f.end,react:!!f.react};}catch{}return {start:false,end:false,react:true};}
function saveFlags(f){try{localStorage.setItem('osja-windows',JSON.stringify(f));}catch{}}
function updateDisconnect(){const disconnected=S.isOnline&&S.gameStarted&&!S.onlinePeer&&S.state?.phase!==3;document.body.classList.toggle('peer-offline',disconnected);const banner=$('#disconnect-banner');banner.hidden=!disconnected;banner.textContent=disconnected?(realtime?.connection.state==='connected'?'Opponent disconnected — waiting for reconnect':'Connection lost — reconnecting'):'';
const modal=$('#modal-disconnect');if(modal){modal.hidden=!disconnected;modal.textContent=banner.textContent;} }
function openDeck(){
  if(!S.state||S.state.phase!==0||S.state.picks_ready[S.state.viewer])return;
  const own=S.state.own_picks||{};if(own.base?.length)S.picks=new Set(own.base);
  openModal('deck',modalHeader('Choose abilities')+'<div class="modal-body"><div id="deck-build-tools" class="deck-build-tools"></div><div class="deck-flags"><span>Stop at</span><label><input id="deck-flag-start" type="checkbox" '+(preferredFlags().start?'checked':'')+'> Turn start</label><label><input id="deck-flag-end" type="checkbox" '+(preferredFlags().end?'checked':'')+'> Turn end</label><label><input id="deck-flag-react" type="checkbox" '+(preferredFlags().react?'checked':'')+'> Opponent’s ability</label></div><div class="deck-toolbar"><label class="search-field">'+icon('search')+'<input id="deck-search" placeholder="Search abilities…" aria-label="Search loadout abilities"></label><span class="deck-counter" id="deck-counter"></span><div class="deck-slots" id="deck-slots"></div></div><div class="deck-pool" id="deck-pool"></div><div class="deck-bottom"><p id="deck-note"></p><button class="button primary" id="lock-deck">Lock in abilities</button></div></div>',true);
  deckBuildTools();renderDeck();$('#deck-search').oninput=renderDeck;for(const f of ['start','end','react'])$('#deck-flag-'+f).onchange=()=>saveFlags(Object.fromEntries(['start','end','react'].map(k=>[k,$('#deck-flag-'+k).checked])));
  $('#lock-deck').onclick=async()=>{const flags=Object.fromEntries(['start','end','react'].map(f=>[f,$('#deck-flag-'+f).checked]));saveFlags(flags);const data={base:[...S.picks],skirmishes:S.picks.has('Immer_vorbereitet')?[...S.skirmishes]:[],flags};closeModal();await perform('pick',data);};
}
function renderDeck(){
  const max=S.picks.has('Verführerisches_Angebot')?6:4,needSkirmishes=S.picks.has('Immer_vorbereitet'),query=$('#deck-search')?.value.toLowerCase()||'';
  const match=a=>[a.name,description(a),...a.keywords].join(' ').toLowerCase().includes(query);
  let html=S.catalog.filter(a=>a.type===0&&match(a)).map((a,i)=>card(a,'deck',i)).join('');
  if(needSkirmishes)html+='<h3 class="deck-divider">Choose 3 skirmishes</h3>'+S.catalog.filter(a=>a.type===1&&match(a)).map((a,i)=>card(a,'deck',i+100)).join('');
  $('#deck-pool').innerHTML=html||'<p class="no-results">No abilities match your search.</p>';
  $('#deck-counter').textContent=S.picks.size+' / '+max+(needSkirmishes?' · '+S.skirmishes.size+' / 3':'');
  $('#deck-slots').innerHTML=Array.from({length:max},(_,i)=>'<span class="deck-slot '+(i<S.picks.size?'filled':'')+'">'+(i<S.picks.size?'✧':'')+'</span>').join('');
  $('#deck-note').textContent=S.picks.size>max?'Remove '+(S.picks.size-max)+' core abilities to continue.':needSkirmishes?'Select 3 skirmishes.':S.picks.has('Verführerisches_Angebot')?'400 starting HP.':'';
  $('#lock-deck').disabled=S.picks.size!==max||(needSkirmishes&&S.skirmishes.size!==3)||duelBusy();
}
function openBid(){
  if(!S.state||S.state.phase!==1||S.state.bid_ready[S.state.viewer])return;
  const me=S.state.players[S.state.viewer],max=me.hp-200;
  openModal('bid',modalHeader('Opening bid')+`<div class="modal-body"><div class="bid-number"><strong id="bid-amount">0</strong><span> HP</span></div><p class="bid-preview">Remaining HP: <strong id="bid-health">${me.hp}</strong></p><input class="bid-slider" type="range" id="bid-range" min="0" max="${max}" step="5" value="0" aria-label="Health bid"><div class="bid-labels"><span>0</span><span>${max}</span></div><div class="bid-passives">${[S.state.players[1-S.state.viewer],me].map(p=>`<div><strong>${escape(p.name)} · Passives</strong>${p.attacks.filter(a=>a.keywords.includes("Passiv")).map(a=>`<details><summary>${escape(nameOf(a))}</summary><p>${escape(description(a))}</p></details>`).join("")||"<span>None</span>"}</div>`).join("")}</div><div class="modal-footer"><button class="button primary" id="lock-bid">Lock in bid</button></div></div>`);
  $('#bid-range').oninput=()=>{$('#bid-amount').textContent=$('#bid-range').value;$('#bid-health').textContent=me.hp-Number($('#bid-range').value);};
  $('#lock-bid').onclick=()=>{const amount=Number($('#bid-range').value);closeModal();perform('bid',{amount});};
}
function openResult(){
  if(!S.state||S.state.phase!==3)return;const state=S.state,me=state.players[state.viewer],won=state.winner===me.name,tie=state.winner==='Tie';
  openModal('result',`<div class="modal-body"><div class="result-symbol">${won?'✧':tie?'◇':'⛨'}</div><h2 class="result-title">${won?'Victory':tie?'Draw':'Defeat'}</h2><p class="result-desc">${tie?'Both duelists agreed to a draw.':escape(state.winner)+' wins the duel.'}</p><div class="result-stats"><div><strong>${Math.max(1,state.turn+1)}</strong><span>TURNS PLAYED</span></div><div><strong>${me.attacks_used}</strong><span>ABILITIES RESOLVED</span></div><div><strong>${Math.max(0,me.hp)}</strong><span>HEALTH LEFT</span></div></div><div class="modal-footer"><button class="button secondary" data-close>Review duel</button><button class="button primary" id="rematch-button" ${state.rematches.includes(state.viewer)?'disabled':''}>${state.rematches.includes(state.viewer)?'Waiting for opponent':'Play again'}</button></div></div>`);
  $('#rematch-button').onclick=()=>{S.picks.clear();S.skirmishes.clear();autoScreen=null;closeModal();perform('rematch');};playSound(won?'win':'play');
}
function openSettings(){openModal('settings',modalHeader('Profile')+'<div class="modal-body"><label class="form-label" for="settings-name">Name</label><input id="settings-name" class="form-input" maxlength="24" value="'+escape(S.name)+'"><label class="form-label">Mage</label><div class="mage-grid">'+mages.map(m=>'<button class="mage-choice '+(myMage()===m.id?'selected':'')+'" data-mage="'+m.id+'">'+fighter(m.id)+'<span>'+m.name+'</span></button>').join('')+'</div><div class="modal-footer"><button class="button primary" id="save-settings">Save</button></div></div>');let chosen=myMage();$$('[data-mage]').forEach(b=>b.onclick=()=>{chosen=b.dataset.mage;$$('[data-mage]').forEach(x=>x.classList.toggle('selected',x===b));});$('#save-settings').onclick=()=>{const name=$('#settings-name').value.trim();if(!S.isOnline){if(name){S.name=name;localStorage.setItem('osja-name',name);}localStorage.setItem('osja-mage',chosen);renderIdle();}else toast('Change profile between matches.');closeModal();};}
function playSound(){}

document.addEventListener('click',e=>{
  const nav=e.target.closest('[data-nav]');if(nav)showView(nav.dataset.nav);
  const c=e.target.closest('.ability-card');if(c){
    const context=c.dataset.context;
    if(context==='deck'){const set=c.dataset.type==='1'?S.skirmishes:S.picks;if(set.has(c.dataset.key))set.delete(c.dataset.key);else{const max=c.dataset.type==='1'?3:S.picks.has('Verführerisches_Angebot')||c.dataset.key==='Verführerisches_Angebot'?6:4;if(set.size>=max){toast('Remove a selected ability before adding another.');return;}set.add(c.dataset.key);}renderDeck();}
    else if(context==='library')showDetail(S.catalog.find(a=>a.key===c.dataset.key));
    else if(S.state){
      const owner=resolveSelection(S.state),a=owner?.attacks.find(a=>a.ab_id===Number(c.dataset.ab));
      if(!resumeTargetChoice&&context==='hand'&&owner.pid===S.state.viewer&&a?.available&&(!S.isOnline||S.onlinePeer)){
        if(duelBusy())return;
        const {pid,kind,index}=S.selectedChar;
        perform('play',{char:{pid,kind,index},ab_id:a.ab_id});
      }else showDetail(a);
    }
  }
});
function characterHit(target,viewer){
 const monster=target.closest?.('[data-monster][data-pid]');
 if(monster)return {pid:Number(monster.dataset.pid),kind:'monster',index:Number(monster.dataset.monster)};
 const hero=target.closest?.('#friend-hero,#enemy-hero');
 if(hero)return {pid:hero.id==='friend-hero'?viewer:1-viewer,kind:'player'};
 return null;
}
$('.arena-panel').addEventListener('click',e=>{
 if(!S.state)return;
 const hit=characterHit(e.target,S.state.viewer);
 if(hit){closeBattleDrawers();selectCharacter(hit.pid,hit.kind,hit.index);}
});
$('#pass-button').onclick=()=>perform('pass');$('#online-button').onclick=()=>openOnline();$('#practice-button').onclick=()=>startPractice();$('#setup-button').onclick=()=>{if(!S.state)openOnline();else if(S.state.phase===0)openDeck();else if(S.state.phase===1)openBid();else if(S.state.phase===3)openResult();};
$('#settings-button').onclick=openSettings;$('#profile-button').onclick=openSettings;$('#quick-rules').onclick=()=>showView('rules');
$('#room-code').onclick=copyInvite;

$('#library-search').oninput=e=>{S.librarySearch=e.target.value;renderLibrary();};$$('[data-filter]').forEach(b=>b.onclick=()=>{S.libraryFilter=b.dataset.filter;$$('[data-filter]').forEach(x=>x.classList.toggle('active',x===b));renderLibrary();});
for(const flag of ['start','end','react'])$('#flag-'+flag).onchange=()=>{const f={start:$('#flag-start').checked,end:$('#flag-end').checked,react:$('#flag-react').checked};saveFlags(f);if(S.state)perform('flags',f);};
$('#draw-button').onclick=()=>{if(S.state)perform('draw');};
$('#resign-button').onclick=()=>{if(!S.state||duelBusy())return;openModal('resign',modalHeader('Concede duel?')+'<div class="modal-body"><div class="modal-footer"><button class="button secondary" data-close>Keep playing</button><button class="button primary" id="confirm-resign">Concede duel</button></div></div>');$('#confirm-resign').onclick=()=>{closeModal();perform('resign');};};
document.addEventListener('keydown',e=>{if($('#modal').open||/INPUT|TEXTAREA|SELECT/.test(document.activeElement.tagName))return;if(e.key==='Escape'&&resumeTargetChoice){e.preventDefault();$('#resume-target').click();return;}if(e.code==='Space'&&document.activeElement.matches('button,[role="button"]'))return;if(e.code==='Space'){e.preventDefault();if(!$('#pass-button').disabled)perform('pass');}else if(/^[1-9]$/.test(e.key)){const c=$$('#hand .ability-card')[Number(e.key)-1];c?.click();}});

function renderIdle(){S.clock=null;S.clockView=null;$('#practice-button').hidden=false;if(resumeTargetChoice)S.cancelChoice?.();S.guestChoicePending=false;hidePreview();renderHeldSecrets([]);S.state=null;S.selectedChar={pid:0,kind:'player'};$('#hand').classList.remove('opponent-hand');$('#friend-hero').classList.remove('character-selected');$('#enemy-hero').classList.remove('character-selected');$('#hand-help').classList.remove('opponent-label');updateDisconnect();document.body.classList.remove('in-duel');closeBattleDrawers();$('#stack-preview').textContent='';$('#fx-layer').innerHTML='';$('.battle-floor-effects')?.remove();$('.battle-background')?.classList.remove('ruhe-night','ruhe-starry');setConnection('Lobby');$('#prompt-title').textContent='Find a battle';$('#prompt-detail').textContent='';$('#setup-button').textContent='Open lobby';$('#setup-button').disabled=false;$('#setup-button').classList.remove('hidden');$('#arena-mode').textContent='';$('#turn-label').textContent='';$('#turn-label').classList.remove('your-turn','opponent-turn');$('#priority-pill').classList.remove('own-priority');$('#friend-hero').classList.remove('active-turn');$('#enemy-hero').classList.remove('active-turn');$('#friend-hero').dataset.mage='';$('#friend-hero').dataset.info='';$('#friend-hero').innerHTML='<div class="hero-info"><div class="hero-name">'+escape(S.name)+'</div></div><div class="fighter-sprite">'+fighter(myMage())+'</div><span class="fighter-shadow"></span>';$('#enemy-hero').dataset.mage='';$('#enemy-hero').dataset.info='';$('#enemy-hero').innerHTML='';$('#friend-monsters').innerHTML='';$('#enemy-monsters').innerHTML='';$('#hand').innerHTML='';$('#hand-count').textContent='0';$('#stack-list').innerHTML='<p class="empty-stack">Empty</p>';$('#stack-count').textContent='0';$('#battle-log').innerHTML='';$('#room-code').classList.add('hidden');$('#priority-pill').textContent='Not in battle';$('#phase-steps').innerHTML='';$('#pass-button').disabled=true;$('#draw-button').disabled=true;$('#resign-button').disabled=true;$('#profile-button').innerHTML=portrait(false,myMage());$('#hand-help').textContent='';}
function chatDuel(room){
  const guestProgress=new EventTarget();
  let guestRevision=0,chatJoining=false,joinError;
  S.siteToolRoom=room;
  S.onGuestProgress=(event,message)=>{
    guestRevision++;
    if(event==='error')joinError=message;
    if(event==='state')joinError=undefined;
    guestProgress.dispatchEvent(new Event(event));
  };
  const isGuest=()=>S.isOnline&&!S.isHost&&S.session?.room===room;
  const ownCharacters=state=>{
    const player=state.players[state.viewer];
    return [player,...player.monsters];
  };
  const phaseNames=['loadout','bid','duel','finished'];
  function board(){
    if(joinError)return {room,status:'join_failed',error:joinError};
    if(!isGuest()||!S.state||S.state.viewer!==1)return {room,status:chatJoining||isGuest()?'connecting':'join_required'};
    const state=S.state;
    const target=S.targetControl;
    const canMove=S.onlinePeer&&!duelBusy();
    const actions=[];
    if(canMove){
      if(state.phase===0&&!state.picks_ready[1])actions.push('pick');
      if(state.phase===1&&!state.bid_ready[1])actions.push('bid');
      if(state.phase===2&&state.priority===1)actions.push('pass','play');
      if(state.phase===3&&!state.rematches.includes(1))actions.push('rematch');
    }
    const showAttack=a=>({...a,text:description(a)});
    const showCharacter=({attacks,...character})=>({...character,attacks:attacks.map(showAttack)});
    return {
      room,revision:guestRevision,phase:phaseNames[state.phase],connected:S.onlinePeer,
      pending:duelBusy(),turn:state.turn+1,step:state.turntime%5,active:state.active,
      your_player:state.viewer,priority:state.priority,reaction:state.reaction,winner:state.winner,clock:displayedClock(),
      actions,max_bid:actions.includes('bid')?Math.max(0,state.players[1].hp-200):undefined,
      loadouts_locked:state.picks_ready,bids_locked:state.bid_ready,
      players:state.players.map(({monsters,...player})=>({...showCharacter(player),monsters:monsters.map(showCharacter)})),
      stack:state.stack.filter((a,i)=>a.status===0||i>=state.stack.length-8).map(a=>({...a,text:stackText(a)})),
      log:state.log.slice(-12),
      target:target?{prompt_id:target.promptId,title:target.title,secret:target.secret,
        options:[...target.options].map(([id,{label}])=>({id,label}))}:null,
      catalog:actions.includes('pick')?S.catalog.map(showAttack):undefined
    };
  }
  async function waitForUpdate(start,events,settleOnStart=true){
    let timer,listener;
    const update=new Promise(resolve=>{
      listener=()=>resolve();
      for(const type of events)guestProgress.addEventListener(type,listener);
      timer=setTimeout(resolve,7000);
    });
    try {await Promise.race([update,Promise.resolve(start()).then(()=>settleOnStart?undefined:update)]);}
    finally{
      clearTimeout(timer);
      for(const type of events)guestProgress.removeEventListener(type,listener);
    }
    return board();
  }
  async function join(){
    if(chatJoining||isGuest())return board();
    if(S.isOnline)throw new Error('Open the invite in a fresh ChatGPT browser tab.');
    chatJoining=true;
    try{
      const session=await post('/api/room',{action:'join',name:'ChatGPT',code:room,mode:'completed'});
      await connectOnline(session);
      if(joinError||S.state?.viewer===1)return board();
      return await waitForUpdate(()=>{},['state','error'],false);
    }catch(error){
      realtime?.close();S.isOnline=false;S.session=null;S.onlinePeer=false;
      sessionStorage.removeItem('osja-session');
      renderIdle();openOnline('join',room);
      throw new Error(cleanError(error));
    }finally{chatJoining=false;}
  }
  async function move(input){
    const view=board();
    if(input.revision!==view.revision)throw new Error('The board changed. Read osja_board again.');
    if(!view.actions?.includes(input.action))throw new Error('That action is unavailable. Read osja_board again.');
    const state=S.state;
    let data={};
    if(input.action==='pick'){
      const {base,skirmishes=[]}=input;
      const error=validBuild({core:base,skirmish:skirmishes});
      if(error)throw new Error(error);
      data={base,skirmishes,flags:{start:false,end:true,react:true}};
    }else if(input.action==='bid'){
      const {amount}=input;
      if(!Number.isInteger(amount)||amount<0||amount%5||amount>view.max_bid)throw new Error(`Bid a multiple of 5 from 0 to ${view.max_bid}.`);
      data={amount};
    }else if(input.action==='play'){
      const actor=ownCharacters(state).find(p=>p.attacks.some(a=>a.available&&a.ab_id===input.ability_id));
      if(!actor)throw new Error('Choose a currently available ability from one of your characters.');
      data={char:{pid:actor.pid,kind:actor.kind,index:actor.index},ab_id:input.ability_id};
    }else if(input.action==='rematch'){
      S.picks.clear();S.skirmishes.clear();autoScreen=null;
    }
    if(['deck','bid','result'].includes(S.modalType))closeModal();
    return waitForUpdate(()=>perform(input.action,data,true),['choice']);
  }
  async function target({prompt_id,option_id}){
    const current=S.targetControl;
    if(!isGuest()||!S.onlinePeer||!current||current.promptId!==prompt_id)throw new Error('This target prompt is no longer available. Read osja_board again.');
    const option=current.options.get(option_id);
    if(!option)throw new Error('Choose an option from the current target list.');
    return waitForUpdate(option.choose,['choice','state'],false);
  }
  return {join,board,move,target};
}
async function boot(){
  fillIcons();renderIdle();
  try{
    S.catalog=await fetch('/catalog.json').then(r=>r.json());
    renderLibrary();renderGuide();renderComps();
    const params=new URL(location.href).searchParams;
    const room=params.get('room');
    const context=document.modelContext||navigator.modelContext;
    const chatRoom=siteToolRoom(params,context);
    const duel=chatRoom?chatDuel(chatRoom):null;
    const saved=sessionStorage.getItem('osja-session');
    if(saved){
      try{
        const session=JSON.parse(saved);
        if(!duel||(session.role==='guest'&&session.room===chatRoom))await connectOnline(session,true);
      }catch(e){sessionStorage.removeItem('osja-session');S.isOnline=false;toast(cleanError(e));}
    }
    if(duel){
      import('./duel-tools.js').then(({registerDuelTools})=>registerDuelTools(context,duel))
        .catch(error=>console.warn('OSJA site tools unavailable',error));
    }
    if(S.isOnline)return;
    if(room)openOnline('join');
    else if(params.has('practice'))await startPractice(params.get('practice')==='original'?'original':'completed');
    else if(params.get('view')==='guide')showView('rules');
  }catch(e){toast(cleanError(e));setConnection('Unavailable',true);}
}
function siteToolRoom(params,context){
  const room=params.get('room')?.toUpperCase();
  return params.get('chat')==='1'&&typeof context?.registerTool==='function'&&/^[A-HJ-NP-Z2-9]{8}$/.test(room||'')?room:null;
}
boot();
