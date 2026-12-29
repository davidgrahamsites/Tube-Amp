// Present the source links without fetching data or embedding vendor content.
(() => {
'use strict';
const {rows,boards}=window.RenegadeFinder;
const el=k=>document.getElementById(k), pageSize=9;
const byId=new Map(rows.map(o=>[o.id,o]));
let state={key:'direct-C150',page:0};
let selected=[];
function node(tag,txt,cls){
 const t=document.createElement(tag);
 if(txt!=null)t.textContent=txt;
 if(cls)t.className=cls;
 return t;
}
const anchor=(url,title,cls='')=>Object.assign(node('a',title,cls),{href:url});
const fitNotes={
 'loose-V56':'retainers','loose-CLIP':'retainers','loose-CA10':'devices','loose-LP1K':'devices','loose-RC96':'drivers','loose-RC109':'drivers','loose-JET':'drivers','loose-SPK':'drivers',
 'main-C150':'lead','direct-C150':'lead','power-RV10':'lead',
 'power-U5':'holes','power-Q201':'holes','power-U7':'holes','power-J1112':'plugs','power-JC031':'plugs','power-U301':'plugs','return-C17':'chips','return-C18':'chips',
 'return-C148':'chips','loose-FX':'casework','loose-MATR0206':'casework','loose-CONV':'casework','loose-IRM':'pilots','loose-MGJ':'pilots','loose-F215':'pilots','loose-HSA':'screen','panel-J902':'seating','power-J1109':'travel'
};
function external(src,i,r){
 const [url,digest]=src;
 const isLocal=!/^https?:/.test(url);
 let s='Drawing';
 if(r.id==='loose-TANK')s=['Reported size','Front photo','Bottom photo'][i];
 else if(r.id==='loose-EXP' && i===0)s='Maker model';
 else if(r.id==='loose-MATR0206')s=['Model ID','Core family','Catalog photo','Five tabs','Three tabs'][i];
 else if(r.id==='loose-CLIP')s=['Mable photos','Tube drawing','Socket drawing'][i];
 else if(r.id==='loose-CA10')s=i?'Eight-stage model':'Panel drawing';
 else if(r.id==='loose-LP1K')s=i?'Mounting drawing':'Product dimensions';
 else if(r.id==='loose-FX')s='Cabinet allowance';
 else if(isLocal&&!/\.pdf($|#)/i.test(url))s='Project record';
 else if(r.src.length>1)s+=' '+(i+1);
 const a=anchor(url,s+' ↗');a.target='_blank';a.rel='noopener';
 if(digest)a.title='SHA-256   '+digest;
 return a;
}
function show(r){
 const host=el('inspect');host.replaceChildren();
 if(!r){host.append(node('h2','No match'),node('p','Clear one filter or try a shorter part number.'));delete host.dataset.part;return;}
 host.dataset.part=r.id;document.title=r.ref+' · '+boards[r.board]+' · Renegade';
 const label=node('div',boards[r.board]+'  /  '+r.kind,'eyebrow');host.append(label);
 const h=node('div',null,'idline');h.append(node('h2',r.ref),node('b',r.basis,'grade'));host.append(h);
 host.append(node('h3',r.part));
 const isLoose=r.board==='loose';
 if(isLoose){
  const im=Object.assign(node('img'),{src:'evidence/'+r.id.slice(6)+'-view.webp',alt:r.role});
  const a=anchor(r.view,'','mini');a.append(im);host.append(a);
 }
 const list=node('dl');
 const spec=(key,v)=>{if(v!==null&&v!==''&&v!==undefined)list.append(node('dt',key),node('dd',v));};
 if(r.role!==r.part)spec(isLoose?'Use':'Value',r.role);
 spec(isLoose?'Locations':'Package',r.name);
 if(isLoose){spec('Datum',r.detail[0]);spec('Solids',r.detail[1]);}
 else {
  const [side,print,xy,height]=r.detail;
  spec('Mounted side',r.kind==='Board feature'?'Board':side);
  spec('ID layer',print);
  spec('Board X, Y',xy.map(t=>Number(t.toFixed(4))).join(', ')+' mm');
  if(height!=null)spec('Model height',height+' mm');
 }
 if(r.before)spec('Prior model',r.before);
 if(r.mm)spec(r.basis==='Photo study'?'Trial size':isLoose||r.basis==='Formed package'?'Full model':'Chip body',r.mm);
 if(r.tol.length)spec('Tolerance',r.tol.map(t=>typeof t==='number'?'±'+t:t||'Open').join(' / ')+' mm');
 host.append(list);
 const notes=node('p',r.note||'Check the board drawing.', 'caution');
 host.append(notes);
 const more=node('div',null,'actions');
 more.append(anchor(r.view,'Inspect in 3D ↗','dark'));
 if(r.step){const a=anchor(r.step,r.id==='loose-FX'?'Space model ↓':'STEP ↓','action');a.download='';more.append(a);}
 host.append(more);
 const refs=node('div',null,'subnav');
 r.src.forEach((s,i)=>refs.append(external(s,i,r)));
 if(fitNotes[r.id])refs.append(anchor('fit.html#'+fitNotes[r.id],'Fit check ↗'));
 if(r.also.length&&r.ref.startsWith('J'))refs.append(anchor('harness.html#'+r.ref,'Pin list ↗'));
 if(r.ref==='J1090'||r.ref==='J901')refs.append(anchor('harness.html#panel','Panel contacts ↗'));
 if(!r.src.length)refs.append(anchor('fit.html#scope','Board features ↗'));
 host.append(refs);
 if(r.also.length){
   const q=node('div',null,'related');q.append(node('b','Related parts','eyebrow'));
   r.also.forEach(k=>{const a=byId.get('loose-'+k);q.append(anchor('#'+a.id,a.role+' · '+a.part+' →'));});host.append(q);
 }
}
function paint(){
 const idx=state.page*pageSize,page=selected.slice(idx,idx+pageSize);
 el('hits').textContent=selected.length+' / '+rows.length;
 el('page').textContent=selected.length?(idx+1)+' – '+(idx+page.length):'0';
 el('prev').disabled=idx===0;el('next').disabled=idx+page.length>=selected.length;
 const block=el('choices');block.replaceChildren();
 page.forEach(r=>{
  const a=anchor('#'+r.id,'','entry');a.dataset.part=r.id;
  a.append(node('b',r.ref),node('span',boards[r.board]),node('span',r.part));
  if(r.id===state.key)a.setAttribute('aria-current','true');
  a.addEventListener('click',ev=>{
   if(ev.ctrlKey||ev.metaKey||ev.altKey||ev.shiftKey)return;
   ev.preventDefault();select(r);
   if(innerWidth<931)el('inspect').scrollIntoView({block:'start'});
  });
  block.append(a);
 });
 if(!page.length)block.append(node('p','No parts found.','empty'));
 show(byId.get(state.key));
}
function select(row,write=true){
 state.key=row?.id||'';
 if(write)history.replaceState(null,'',state.key?'#'+encodeURIComponent(state.key):location.href.split('#')[0]);
 paint();
}
function filter(keep='',write=true){
 const q=el('query').value.trim().toLowerCase().split(/\s+/);
 const br=el('boards').value,b=el('basis').value;
 selected=rows.filter(r=>{
   if(br&&br!==r.board||b&&b!==r.basis)return false;
   const txt=[r.ref,r.part,r.name,r.role,boards[r.board],r.basis].join(' ').toLowerCase();
   return q.every(k=>txt.includes(k));
 });
 if(q[0]){
   const rank=o=>o.ref.toLowerCase()===q[0]?0:(o.part.toLowerCase()===q[0]?1:2);
   selected.sort((a,b)=>rank(a)-rank(b));
 }
 const i=Math.max(0,selected.findIndex(r=>r.id===keep));state.page=Math.floor(i/pageSize);select(selected[i],write);
}
function load(){
 const id=decodeURIComponent(location.hash.slice(1));
 const one=byId.get(id);
 el('boards').value=one?.board||(Object.hasOwn(boards,id)?id:'');
 el('basis').value='';el('query').value='';
 filter(id||'direct-C150',false);
}
for(const k of ['query','boards','basis'])el(k).addEventListener(k==='query'?'input':'change',()=>filter());
el('clear').onclick=()=>{for(const k of ['query','boards','basis'])el(k).value='';filter();el('query').focus()};
for(const [id,step]of [['prev',-1],['next',1]])el(id).onclick=()=>{state.page+=step;select(selected[state.page*pageSize]);};
window.addEventListener('hashchange',load);load();
})();
