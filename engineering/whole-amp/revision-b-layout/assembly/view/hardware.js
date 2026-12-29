import {guides} from './part-guides.js';
import {Studio} from './studio.js';
const library=window.RenegadeParts;
const el=s=>document.getElementById(s);
const rows={
  'Transformers':['T1','OT','AUX','MATR0206','FX','L1'],
  'Tubes':['V12','V56','CLIP'],
  'Power':['LRS','C1','HD','CONV','KCH','TR100','R234','HSA'],
  'Pilot trials':['IRM','MGJ','F215'],
  'Audio':['GRID','R605','C151','CL1130','CL1160','CL1200','EXP'],
  'Controls':['KNOB','SW','S3','IEC','FUL'],
  'Earlier B1 parts':['RV10','B3B','LRS50'],
  'Line studies':['LP1K','CA10'],
  'Speakers':['SPK','RC96','RC109','JET'],
  'Tank & heater':['TANK','MID'],
  'JST plugs':['PH2','PH3','PH4','EH2','XH2','XH3','XH5','VH2'],
  'Molex plugs':['KK5','MF4'],
  'Terminal plugs':['GM2','GM3','GM4','GM5','GM6','MS5','PC2'],
  'Crimp contacts':['SPH','SEH','SXH','SVH','KKC','MFC']
};
const mm=ds=>ds.map(v=>Number(v.toFixed(2))).join(' × ')+' mm';
const box=el('partView');
let studio,active,sequence=0;
const views=Array.from(document.querySelectorAll('[data-view]'));
function highlight(v){
 for(const b of views)b.classList.toggle('on',v===b.dataset.view);
 if(active==='MATR0206'){
  const rear=v==='rear',toggle=el('lift');
  toggle.setAttribute('aria-pressed',String(rear));toggle.textContent=rear?'5 tabs':'3 tabs';toggle.classList.toggle('on',rear);
 }
}
function renderList(query=''){
 const needle=query.trim().toLowerCase();
 const list=el('catalog');list.replaceChildren();
 let n=0;
 for(const [family,keys] of Object.entries(rows)){
   const matches=keys.filter(k=>{const a=library[k];return [k,a.name,a.role,...a.uses].join(' ').toLowerCase().includes(needle)});
   if(!matches.length)continue;
   const head=document.createElement('h2');head.textContent=family;list.append(head);
   for(const k of matches){
     const line=document.createElement('a');line.href='#'+k;line.dataset.code=k;
     const id=document.createElement('b');id.textContent=k==='MATR0206'?'FX':k==='FX'?'BOX':k==='RV10'?'LUG':k;
     const text=document.createElement('span');text.textContent=library[k].name;
     line.append(id,text);list.append(line);n++;
   }
 }
 if(!n)list.textContent='No match. Try V1, LRS or J3.';
 el('catalogCount').textContent=n+' / '+Object.keys(library).length;
 markActive();
}
function markActive(){
 for(const a of document.querySelectorAll('#catalog a')){
   if(a.dataset.code===active)a.setAttribute('aria-current','page');
   else a.removeAttribute('aria-current');
 }
}
function buttons(){
 el('filter').oninput=()=>renderList(el('filter').value);
 el('filter').onkeydown=e=>{
   if(e.key==='Enter')el('catalog').querySelector('a')?.click();
   if(e.key==='Escape'){el('filter').value='';renderList();}
 };
 el('cage').onclick=()=>{
  const t=el('cage'),show=t.getAttribute('aria-pressed')!=='true';
  t.setAttribute('aria-pressed',String(show));t.classList.toggle('on',show);studio?.frameWire(show);
 };
 for(const b of views)b.onclick=()=>{studio?.preset(b.dataset.view);highlight(b.dataset.view);};
 el('lift').onclick=()=>{const f=el('lift'),on=!f.classList.contains('on');f.classList.toggle('on',on);f.setAttribute('aria-pressed',String(on));if(active==='MATR0206'){
   const v=on?'rear':'elevation';studio?.preset(v);highlight(v);f.textContent=on?'5 tabs':'3 tabs';
  }else if(active==='CLIP'){
   studio?.referenceVisibility(!on);f.textContent=on?'Show tube':'Clip only';
  }else studio?.separate(on);};
 el('closer').onclick=()=>studio?.zoom(1.2);
 el('back').onclick=()=>studio?.zoom(1/1.2);
 el('fit').onclick=()=>{highlight('angle');studio?.preset('angle');};
 el('picker').onchange=()=>{location.hash=el('picker').value};
}
function fallback(){
 el('stillHardware').src='../evidence/'+active+'-view.webp';
 box.hidden=true;el('stillHardware').hidden=false;
 el('tools').hidden=true;el('loading').hidden=true;
 document.body.dataset.ready='still';
}
async function display(){
 const code=decodeURIComponent(location.hash.slice(1));
 const key=active=Object.hasOwn(library,code)?code:'V56';
 const spec=library[key];
 const current=++sequence;
 document.body.dataset.ready='loading';document.body.dataset.key=key;
 el('picker').value=key;markActive();
 const nav=el('catalog'),hot=nav.querySelector('[aria-current]');
 if(hot){const p=hot.getBoundingClientRect(),q=nav.getBoundingClientRect();if(p.bottom>q.bottom||p.top<q.top)nav.scrollTop+=p.top-q.top-nav.clientHeight*.45;}
 el('title').textContent=spec.name;document.title=spec.name+' · Renegade parts';
 el('kicker').textContent=spec.role;el('basis').textContent=spec.basis;
 el('features').textContent=spec.note;
 el('uses').textContent=spec.uses.join(' · ');
 el('size').textContent=(spec.display_only?'Trial · ':'')+mm(spec.size);
 el('origin').textContent=spec.datum;
 el('stepFile').href='../offboard/'+encodeURIComponent(spec.step);
 el('stepFile').textContent=key==='CLIP'?'Clip STEP ↓':key==='MATR0206'?'Study STEP ↓':key==='FX'?'Reservation STEP ↓':'STEP file ↓';
 el('info').href='../packages.html#loose-'+key;
 guides(el('sources'),spec);
 el('warning').textContent=key==='FX'?'Reservation only':spec.display_only?'Estimated size':'Study only';
 el('cage').hidden=key!=='MATR0206';el('cage').classList.remove('on');el('cage').setAttribute('aria-pressed','false');
 el('lift').hidden=!['V12','V56','CLIP','MATR0206'].includes(key);
 el('lift').textContent=key==='MATR0206'?'3 tabs':key==='CLIP'?'Clip only':'Lift tube';
 el('lift').classList.remove('on');el('lift').setAttribute('aria-pressed','false');highlight('angle');

 el('stillHardware').alt=spec.name;
 el('loading').hidden=false;
 if(box.hidden){fallback();return;}
 try{
   if(!studio)studio=new Studio(box);
   if(!await studio.load(spec)||current!==sequence)return;
   document.body.dataset.ready='3d';el('loading').hidden=true;
 }catch(e){console.warn(String(e));fallback();}
}
for(const [group,keys]of Object.entries(rows)){
 const og=document.createElement('optgroup');og.label=group;
 for(const id of keys){const option=document.createElement('option');option.value=id;option.textContent=(id==='RV10'?'LUG':id)+' · '+library[id].name;og.append(option);}
 el('picker').append(og);
}
renderList();buttons();display();window.addEventListener('hashchange',display);
box.addEventListener('webglcontextlost',fallback);

