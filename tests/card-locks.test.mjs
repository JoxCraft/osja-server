import {readFileSync} from 'node:fs';
import {test} from 'node:test';
import assert from 'node:assert/strict';
const source=readFileSync(new URL('../public/app.js',import.meta.url),'utf8');
const counters=new Function(source.slice(source.indexOf('function abilityCounters'),source.indexOf('function card('))+'\nreturn abilityCounters;')();
test('numbered locks appear only for Super and Wachsames Auge on live cards',()=>{
 for(const [card,context,locked,n] of [[{"keywords":[],"cooldown":1},"hand",false],[{"keywords":["Extra"],"cooldown":3},"hand",false],[{"keywords":["Super3"],"cooldown":3},"hand",true,3],[{"keywords":["Super3"],"cooldown":2},"inspect",true,2],[{"keywords":[],"watch_lock":2,"cooldown":3},"hand",true,2],[{"keywords":[],"watch_lock":1,"cooldown":0},"inspect",true,1],[{"keywords":["Super3"],"watch_lock":3,"cooldown":4},"inspect",true,4],[{"keywords":["Super3"],"cooldown":0},"hand",false],[{"keywords":["Super3"],"cooldown":3},"deck",false],[{"keywords":["Einmalig"],"limit":2,"used":1,"cooldown":1},"hand",false],[{"keywords":["Einmalig"],"limit":2,"used":1,"watch_lock":2},"inspect",true,2]]){
  const result=counters(card,context);
  assert.equal(Boolean(result.overlay),locked);
  if(locked)assert.ok(result.overlay.includes('<strong>'+n+'</strong>'));
  assert.ok(!result.html.includes('card-lock-overlay'));
 }
 assert.ok(counters({limit:2,used:1,watch_lock:2},'inspect').html.includes('1/2'));
});
