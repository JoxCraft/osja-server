import test from 'node:test';
import assert from 'node:assert/strict';
import {readFileSync} from 'node:fs';
import {api} from '../worker/index.js';
const env={ABLY_API_KEY:'fake-app.fake-key:fake-secret-for-tests'};
const req=(path,body,origin='https://osja.test')=>new Request('https://osja.test'+path,{method:'POST',headers:{origin,'content-type':'application/json'},body:JSON.stringify(body)});
test('create signs host identity and randomized code; token verifies HMAC and limited capability',async()=>{
  const room=await (await api(req('/api/room',{action:'create',name:'Alpha',role:'guest'}),env)).json();
  assert.equal(room.role,'host');assert.match(room.room,/^[A-HJ-NP-Z2-9]{8}$/);assert.match(room.id,/^host-/);
  const r=await api(req('/api/token',{proof:room.proof}),env);assert.equal(r.status,200);const token=await r.json();
  assert.equal(token.clientId,room.id);assert.equal(token.ttl,3600000);
  assert.deepEqual(Object.keys(JSON.parse(token.capability)),['osja:'+room.room+':*']);
  const key=await crypto.subtle.importKey('raw',new TextEncoder().encode(env.ABLY_API_KEY.split(':')[1]),{name:'HMAC',hash:'SHA-256'},false,['verify']);
  assert.equal(await crypto.subtle.verify('HMAC',key,Buffer.from(token.mac,'base64'),new TextEncoder().encode([token.keyName,token.ttl,token.capability,token.clientId,token.timestamp,token.nonce,''].join('\n'))),true);
});
test('guest cannot request host rights or arbitrary channels',async()=>{
  const guest=await (await api(req('/api/room',{action:'join',name:'Beta',code:'ABCD2345',role:'host',id:'host-spoof'}),env)).json();
  assert.equal(guest.role,'guest');assert.match(guest.id,/^guest-/);
  const token=await (await api(req('/api/token',{proof:guest.proof}),env)).json();const caps=JSON.parse(token.capability);
  assert.deepEqual(caps['osja:ABCD2345:'+guest.id],['subscribe']);assert.equal(Object.keys(caps).length,2);
  assert.equal(JSON.stringify(token).includes('fake-secret-for-tests'),false);
});
test('tampered session, invalid code, cross-origin and empty key are rejected',async()=>{
  const room=await (await api(req('/api/room',{action:'create',name:'Alpha'}),env)).json();
  assert.equal((await api(req('/api/token',{proof:room.proof+'x'}),env)).status,401);
  assert.equal((await api(req('/api/room',{action:'join',name:'Beta',code:'nope'}),env)).status,400);
  assert.equal((await api(req('/api/room',{action:'create',name:'Alpha'},'https://elsewhere.test'),env)).status,403);
  assert.equal((await api(req('/api/room',{action:'create',name:'Alpha'}),{})).status,503);
});
test('built Worker serves playable assets and has no historical embedded key',async()=>{
  const source=readFileSync('dist/server/index.js','utf8');const worker=(await import('data:text/javascript;base64,'+Buffer.from(source).toString('base64'))).default;
  for(const path of ['/','/app.js','/art.js','/py/engine.py','/py/bridge.py','/catalog.json','/rules.html']){
    const r=await worker.fetch(new Request('https://osja.test'+path),{});assert.equal(r.status,200,path);
    assert.ok(r.headers.get('content-type'));assert.ok((await r.text()).length>100,path);
  }
  assert.equal((await worker.fetch(new Request('https://osja.test/missing'),{})).status,404);
  assert.equal(source.includes('const ABLY_API_KEY ='),false);
});
