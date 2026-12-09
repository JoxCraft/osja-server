import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import {builds} from '../public/comps.js';

function verifyComps(source,catalog,builds) {
 const assert=(condition,message)=>{if(!condition)throw Error(message);};
 const start=source.indexOf("const BUILD_STORAGE=");
 const end=source.indexOf("let previewCard",start);
 assert(start>=0&&end>start,"Composition code missing");
 const nodes=new Map(),storage=new Map(),calls=[],listeners={};let nextId=0;
 const element=()=>({value:'',checked:false,innerHTML:'',textContent:'',dataset:{},open:false,select(){},setAttribute(name,value){this[name]=String(value);}});
 const $=s=>{if(!nodes.has(s))nodes.set(s,element());return nodes.get(s);};
 const $$=s=>{
   const attr=s.slice(1,-1), pool=s==='[data-build-key]'?$('#build-editor-options').innerHTML:$('#comps-view').innerHTML;
   const out=[...pool.matchAll(new RegExp('<(?:button|input)[^>]*\\b'+attr+'="([^"]*)"[^>]*>','g'))].map(m=>{
    const el=element();for(const a of m[0].matchAll(/data-([\w-]+)="([^"]*)"/g))el.dataset[a[1].replace(/-([a-z])/g,(_,c)=>c.toUpperCase())]=a[2];
    el.checked=/\bchecked\b/.test(m[0]);return el;
   });listeners[s]=out;return out;
 };
 const localStorage={getItem:k=>storage.get(k)||null,setItem:(k,v)=>storage.set(k,String(v))};
 const S={catalog,picks:new Set(),skirmishes:new Set()};
 const escape=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
 const openModal=(type,html)=>{calls.push(type);for(const m of html.matchAll(/<(?:input|textarea)[^>]*id="([^"]+)"[^>]*>/g)){const el=$('#'+m[1]);el.value=m[0].match(/value="([^"]*)"/)?.[1]||'';}};
 const run=new Function('$','$$','localStorage','S','builds','escape','art','nameOf','description','previewKeywords','modalHeader','openModal','closeModal','toast','renderDeck','labels','crypto',source.slice(start,end)+'\nreturn {renderComps,readCustomBuilds,isFavorite,deckBuildTools,serializeBuild};');
 const api=run($,$$,localStorage,S,builds,escape,()=>'',a=>a.name,a=>a.text||'',()=>'',()=>'',openModal,()=>{},m=>calls.push(m),()=>calls.push('renderDeck'),{}, {randomUUID:()=> 'test-build-id-'+(++nextId)});
 api.renderComps();
 assert(typeof $('#new-build').onclick==='function','New build handler missing');
 assert(typeof $('#import-build').onclick==='function','Import handler missing');
 assert(listeners['[data-favorite]'].length===builds.length,'Favorite handlers missing');
 const firstStar=listeners['[data-favorite]'][0],previousMarkup=$('#comps-view').innerHTML;
 assert(/<div class="build-row">\s*<button[^>]+data-favorite="0"[^>]*>.*?<\/button>\s*<details class="build">/s.test(previousMarkup),'Favorite control is nested inside the build disclosure');
 firstStar.onclick({preventDefault(){},stopPropagation(){}});
 assert(api.isFavorite(builds[0],false),'Favorite not saved');
 assert(firstStar['aria-pressed']==='true'&&firstStar.className==='favorite-build starred','Selected visual state missing');
 assert(firstStar===listeners['[data-favorite]'][0]&&$('#comps-view').innerHTML===previousMarkup,'Favorite redraws entire composition page');
 firstStar.onclick({preventDefault(){},stopPropagation(){}});
 assert(!api.isFavorite(builds[0],false)&&firstStar['aria-pressed']==='false','Unfavorite failed');
 firstStar.onclick({preventDefault(){},stopPropagation(){}});
 api.deckBuildTools();
 assert($('#deck-build-tools').innerHTML.includes(escape(builds[0].name)),'Favorite not available in fight');
 assert(!$('#deck-build-tools').innerHTML.includes(escape(builds[1].name)),'Nonfavorite available in fight');
 $('#deck-build-select').value='0';$('#deck-apply-build').onclick();
 assert(S.picks.size===builds[0].core.length&&S.skirmishes.size===builds[0].skirmish.length,'Applying favorite failed');
 $('#new-build').onclick();assert(calls.includes('build-edit'),'New build editor failed');
 $('#custom-build-name').value='Test custom';
 const core=catalog.filter(x=>x.type===0&&!['Immer_vorbereitet','Verführerisches_Angebot'].includes(x.key)).slice(0,4);
 assert($('#build-editor-options').innerHTML.includes(escape(core[0].text)),'Build options omit the ability description');
 for(const x of core){const node=listeners['[data-build-key]'].find(el=>el.dataset.buildKey===x.key);assert(node,'Missing editor option');node.checked=true;node.onchange();}
 $('#save-custom-build').onclick();
 assert(api.readCustomBuilds().length===1&&api.readCustomBuilds()[0].name==='Test custom','Custom build not saved');
 assert(api.isFavorite(api.readCustomBuilds()[0],true),'New build is not favorited by default');
 listeners['[data-favorite]'][0].onclick();
 assert(!api.isFavorite(api.readCustomBuilds()[0],true),'New build cannot be unfavorited');
 listeners['[data-build-edit]'][0].onclick();
 $('#custom-build-name').value='Test custom';
 $('#save-custom-build').onclick();
 assert(!api.isFavorite(api.readCustomBuilds()[0],true),'Editing re-favorited an unfavorited build');
 listeners['[data-favorite]'][0].onclick();
 assert(api.isFavorite(api.readCustomBuilds()[0],true),'Custom favorite not saved');
 listeners['[data-build-edit]'].find(el=>el.dataset.local==='0').onclick();
 $('#custom-build-name').value='Copied build';
 $('#save-custom-build').onclick();
 assert(api.readCustomBuilds().length===2&&api.isFavorite(api.readCustomBuilds()[1],true),'Copied build not favorited by default');
 $('#import-build').onclick();
 $('#import-build-code').value=api.serializeBuild({...builds[0],name:'Imported build'});
 $('#import-build-confirm').onclick();
 $('#save-custom-build').onclick();
 assert(api.readCustomBuilds().length===3&&api.isFavorite(api.readCustomBuilds()[2],true),'Imported build not favorited by default');
 api.deckBuildTools();assert($('#deck-build-tools').innerHTML.includes('Test custom'),'Custom favorite missing in fight');
 $('#new-build').onclick();assert(typeof $('#save-custom-build').onclick==='function','Editor cannot reopen');
 return {exampleFavorites:1,customFavorites:3,customBuilds:3,applyChecked:true};
}

test('composition handlers initialize, persist favorites, create builds and apply favorite loadouts',()=>verifyComps(readFileSync(new URL('../public/app.js',import.meta.url),'utf8'),JSON.parse(readFileSync(new URL('../public/catalog.json',import.meta.url),'utf8')),builds));
