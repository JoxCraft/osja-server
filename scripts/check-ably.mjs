import {readFileSync} from 'node:fs';
import {api} from '../worker/index.js';
const config=JSON.parse(readFileSync('wrangler.jsonc','utf8'));
const env={ABLY_API_KEY:config.vars?.ABLY_API_KEY};
const request=(path,body)=>new Request('https://osja.test'+path,{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(body)});
try {
  const session=await (await api(request('/api/room',{action:'create',name:'Connection check'}),env)).json();
  const token=await (await api(request('/api/token',{proof:session.proof}),env)).json();
  if(token.error)throw new Error('The local credential endpoint rejected the configured key.');
  const r=await fetch('https://rest.ably.io/keys/'+token.keyName+'/requestToken',{method:'POST',headers:{'content-type':'application/json'},body:JSON.stringify(token),signal:AbortSignal.timeout(15000)});
  if(!r.ok)throw new Error('Ably rejected the token request (HTTP '+r.status+'). Check your key and its publish, subscribe and presence permissions.');
  console.log('Ably credentials verified. Room-scoped tokens can be issued.');
} catch(e) {console.error(e.message);process.exitCode=1;}
