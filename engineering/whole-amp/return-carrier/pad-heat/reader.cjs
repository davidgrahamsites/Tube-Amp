/* Check all local links, equations and authored thermal values with a single JS thread. */
const fs=require('node:fs'), path=require('node:path'),assert=require('node:assert/strict');
const katex=require('../../../../docs/engineering-reader/assets/katex/katex.min.js');
const {cases}=require('./evidence/results.json');
const html=fs.readFileSync(path.join(__dirname,'index.html'),'utf8');
let eq=0,refs=0;
for(const [,url] of html.matchAll(/(?:href|src)="([^"]+)"/g)){
  if(url.startsWith('https://'))continue;
  const [name,fragment]=url.split('#');
  const p=path.join(__dirname,name||'index.html');
  assert(fs.existsSync(p),url);
  if(fragment)assert(fs.readFileSync(p,'utf8').includes('id="'+fragment+'"'),url);
  refs++;
}
for(const [,inl,display]of html.matchAll(/\\\((.*?)\\\)|\\\[(.*?)\\\]/gs)){
  assert(katex.renderToString(inl||display,{throwOnError:true,displayMode:!!display}).includes('katex'));
  eq++;
}
assert(eq>=10);
const tables=[...html.matchAll(/<tbody>(.*?)<\/tbody>/gs)].map(([,body])=>
    [...body.matchAll(/<tr[^>]*>(.*?)<\/tr>/gs)].map(([,row])=>
        [...row.matchAll(/<td>(.*?)<\/td>/gs)].map(([,value])=>value)));
const map=['ti_open','ti_cap','ends_32','selected','ends_16'];
for(const [i,key]of map.entries()){
  const r=cases.normal[key];
  assert.deepEqual(tables[1][i].slice(2),[r.local_K_W.toFixed(2),r.first_vias_W.toFixed(3),
      r.in1_edge_W.toFixed(3),r.back_edge_W.toFixed(3)]);
}
const test=[['thin','thick'],['near','far'],['low_k','high_k'],['normal','finished'],
  ['normal','no_power'],['smaller','larger'],['center_joint','rim_joint']];
for(const [i,keys]of test.entries())
  assert.deepEqual(tables[2][i].slice(1),keys.map(k=>cases[k].selected.local_K_W.toFixed(2)));
console.log('reader.cjs',eq,'equations,',refs,'local links,',map.length+test.length,'rows');
