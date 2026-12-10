// Cloudflare Worker. Build embeds the authored public assets below this module.
const enc = new TextEncoder();
const json = (body, status = 200) => Response.json(body, {status, headers: {'cache-control': 'no-store'}});
function b64(bytes) { return btoa(String.fromCharCode(...new Uint8Array(bytes))).replace(/\+/g,'-').replace(/\//g,'_').replace(/=+$/,''); }
function unb64(s) { return Uint8Array.from(atob(s.replace(/-/g,'+').replace(/_/g,'/')), c => c.charCodeAt(0)); }
async function mac(secret, text) {
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), {name:'HMAC', hash:'SHA-256'}, false, ['sign']);
  return crypto.subtle.sign('HMAC', key, enc.encode(text));
}
async function signSession(secret, claims) {
  const payload = b64(enc.encode(JSON.stringify(claims)));
  return payload + '.' + b64(await mac(secret, payload));
}
async function verifySession(secret, proof) {
  if (typeof proof !== 'string' || proof.length > 2000) throw new Error('Your room session has expired. Please join again.');
  const [payload, signature] = proof.split('.');
  const key = await crypto.subtle.importKey('raw', enc.encode(secret), {name:'HMAC', hash:'SHA-256'}, false, ['verify']);
  if (!signature || !await crypto.subtle.verify('HMAC', key, unb64(signature), enc.encode(payload))) throw new Error('Invalid room session.');
  const claims = JSON.parse(new TextDecoder().decode(unb64(payload)));
  if (claims.exp < Date.now()) throw new Error('Your room session has expired. Please join again.');
  return claims;
}
export async function api(request, env) {
  const path = new URL(request.url).pathname;
  if (path === '/api/status') return json({online:!!env.ABLY_API_KEY});
  if (request.method !== 'POST') return json({error:'Method not allowed'},405);
  const origin = request.headers.get('origin');
  if (origin && origin !== new URL(request.url).origin) return json({error:'Origin not allowed'},403);
  if (!env.ABLY_API_KEY) return json({error:'Online rooms are not configured on this deployment.'},503);
  if (Number(request.headers.get('content-length')) > 4096) return json({error:'Request too large'},413);
  const raw = await request.text();
  if (raw.length > 4096) return json({error:'Request too large'},413);
  let data;
  try {data=JSON.parse(raw);} catch {return json({error:'Invalid JSON'},400);}
  const secret = env.ABLY_API_KEY;
  if (path === '/api/room') {
    const name=String(data.name||'').trim();
    if (!name || name.length>24 || /[\x00-\x1f]/.test(name)) return json({error:'Use a name between 1 and 24 characters.'},400);
    const role=data.action==='create'?'host':'guest';
    const alphabet='ABCDEFGHJKLMNPQRSTUVWXYZ23456789';
    const room=role==='host'?[...crypto.getRandomValues(new Uint8Array(8))].map(x=>alphabet[x%32]).join(''):String(data.code||'').toUpperCase().replace(/\s/g,'');
    if (!/^[A-HJ-NP-Z2-9]{8}$/.test(room)) return json({error:'Enter the 8-character room code.'},400);
    const claims={room,role,name,id:role+'-'+crypto.randomUUID(),mode:data.mode==='original'?'original':'completed',exp:Date.now()+86400000};
    return json({...claims,proof:await signSession(secret,claims)});
  }
  if (path === '/api/token') {
    let c;
    try {c=await verifySession(secret,data.proof);} catch(e) {return json({error:e.message},401);}
    const prefix='osja:'+c.room+':';
    const capabilities = c.role==='host'
      ? {[prefix+'*']:['publish','subscribe','presence']}
      : {[prefix+'room']:['publish','subscribe','presence'],[prefix+c.id]:['subscribe']};
    capabilities['osja:lobby']=c.role==='host'?['subscribe','presence']:['subscribe'];
    const token={keyName:secret.split(':')[0],ttl:3600000,capability:JSON.stringify(capabilities),clientId:c.id,timestamp:Date.now(),nonce:crypto.randomUUID().replace(/-/g,'')};
    const signText=[token.keyName,token.ttl,token.capability,token.clientId,token.timestamp,token.nonce,''].join('\n');
    token.mac=btoa(String.fromCharCode(...new Uint8Array(await mac(secret.split(':').slice(1).join(':'),signText))));
    return json(token);
  }
  return json({error:'Not found'},404);
}
export default {
  async fetch(request, env) {
    const path=new URL(request.url).pathname;
    try {
      if (path.startsWith('/api/')) return await api(request,env);
      if (path==='/rules.html') return Response.redirect(new URL('/?view=guide',request.url),302);
      const file=ASSETS[path==='/'?'/index.html':path];
      if (!file) return new Response('Not found',{status:404});
      return new Response(file.body, {headers:{
        'content-type':file.type,
        'cache-control':path==='/index.html'||path==='/'?'no-cache':'public, max-age=300',
        'x-content-type-options':'nosniff',
        'referrer-policy':'same-origin',
        'content-security-policy':"default-src 'self'; script-src 'self' 'wasm-unsafe-eval' https://cdn.jsdelivr.net https://cdn.ably.com; connect-src 'self' https://cdn.jsdelivr.net https://main.realtime.ably.net wss://main.realtime.ably.net https://*.ably.io https://*.ably-realtime.com https://*.ably.com wss://*.ably.io wss://*.ably-realtime.com; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; font-src https://fonts.gstatic.com; img-src 'self' data:; worker-src 'self' blob:; object-src 'none'; base-uri 'self'; frame-ancestors 'self' https://chatgpt.com"
      }});
    } catch {return json({error:'The room service could not complete this request.'},500);}
  }
};
