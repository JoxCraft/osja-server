import {readFileSync,writeFileSync,mkdirSync,readdirSync,statSync,rmSync,existsSync} from 'node:fs';
import {join,extname} from 'node:path';
const types={'.html':'text/html; charset=utf-8','.css':'text/css; charset=utf-8','.js':'text/javascript; charset=utf-8','.py':'text/plain; charset=utf-8','.json':'application/json','.svg':'image/svg+xml','.md':'text/plain; charset=utf-8'};
const assets={};
function walk(dir,base='') {for(const name of readdirSync(dir)){const f=join(dir,name),p=base+'/'+name;if(statSync(f).isDirectory())walk(f,p);else if(!name.endsWith('.pyc'))assets[p]={type:types[extname(name)]||'application/octet-stream',body:readFileSync(f,'utf8')};}}
walk('public');
rmSync('dist',{recursive:true,force:true});mkdirSync('dist/server',{recursive:true});mkdirSync('dist/.openai',{recursive:true});
writeFileSync('dist/server/index.js',readFileSync('worker/index.js','utf8')+'\nconst ASSETS = '+JSON.stringify(assets)+';\n');
if(existsSync('.openai/hosting.json'))writeFileSync('dist/.openai/hosting.json',readFileSync('.openai/hosting.json'));
console.log(`Built OSJA Worker with ${Object.keys(assets).length} embedded assets.`);
