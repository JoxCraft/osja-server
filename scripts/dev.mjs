import {createServer} from 'node:http';
import {readFileSync,existsSync} from 'node:fs';
import {resolve,extname} from 'node:path';
const port=Number(process.env.PORT||3000);
const root=resolve('public');
const types={'.html':'text/html','.css':'text/css','.js':'text/javascript','.py':'text/plain','.json':'application/json','.svg':'image/svg+xml','.md':'text/plain'};
createServer(async(req,res)=>{
  const path=new URL(req.url,'http://localhost').pathname;
  if(path==='/api/status'){res.setHeader('content-type','application/json');return res.end('{"online":false}');}
  if(path.startsWith('/api/')){res.writeHead(503,{'content-type':'application/json'});return res.end('{"error":"Online rooms are available on the published site. You can play practice here."}');}
  const file=resolve(root,'.'+(path==='/'?'/index.html':path));
  if(!file.startsWith(root+'/')||!existsSync(file)){res.writeHead(404);return res.end('Not found');}
  res.setHeader('content-type',types[extname(file)]||'application/octet-stream');res.setHeader('cache-control','no-store');res.end(readFileSync(file));
}).listen(port,'0.0.0.0',()=>console.log(`Local: http://localhost:${port}`));
