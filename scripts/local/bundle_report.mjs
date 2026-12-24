// Offline production asset measurements. Compression is calculated per file.
import { readFileSync, readdirSync, statSync } from 'node:fs';
import { gzipSync, brotliCompressSync } from 'node:zlib';
import path from 'node:path';
const root = path.resolve(process.argv[2] ?? 'frontend/dist');
const sizes = file => { const b=readFileSync(file);return {raw:b.length,gzip:gzipSync(b,{level:9}).length,brotli:brotliCompressSync(b).length}; };
const walk = dir => readdirSync(dir).flatMap(name=>{const file=path.join(dir,name);return statSync(file).isDirectory()?walk(file):[file]});
const files=walk(root).filter(f=>/\.(js|css|jpg|woff2)$/.test(f)).map(file=>({file:path.relative(root,file),...sizes(file)}));
const entry=readFileSync(path.join(root,'index.html'),'utf8').match(/<script[^>]+src="([^"]+)"/)?.[1];
const sum=rows=>Object.fromEntries(['raw','gzip','brotli'].map(k=>[k,rows.reduce((total,row)=>total+row[k],0)]));
console.log(JSON.stringify({entry,entryJS:files.find(f=>'/'+f.file===entry),allJS:sum(files.filter(f=>f.file.endsWith('.js'))),files},null,2));
