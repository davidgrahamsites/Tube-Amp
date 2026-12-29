import {Bench} from './bench.js';
import {mate} from './plug.js';
import {packet} from './pair.js';
const get = id=>document.getElementById(id);
const all = selector=>Array.from(document.querySelectorAll(selector));
const esc = str=>String(str).replace(/[<>&"]/g,s=>({'<':'&lt;','>':'&gt;','&':'&amp;','"':'&quot;'}[s]));
const mm = value=>(Math.round(value*100)/100)+' mm';
const cache=new Map(),tasks=new Map();
const star={pair:['RV7','RV602','J901','J1090'],direct:['J1090','C150','C15','U900'],main:['C150','C15','U900','J1011'],power:['J1112','JC031','Q201','C29','RV10','U5','J1109'],reverb:['JR7','C603','R605','K3'],return:['U2','C1','C10','J1'],panel:['RV7','RV602','J901','J902']};
const tips={
  pair:'The panel lifts straight off the card edge in this trial. Keep the three-wire reverb reader lead separate. The mounting rails, external wiring, hardware and top plate are omitted.',
  direct:'The board extension replaces J1011 through J1019. The two treble wipers stay on the panel. J1090 needs a matched socket, hard contact finish, a keyed guide and mechanical support.',
  main:'C150 needs a wider lead exit. C15 and C22 use formed leads. J1011 through J1019 still show the original control headers. See the panel trial for the proposed change.',
  power:'C29 and C30 show the 35 mm reservoir cans. Check 37 mm at the upper limit. J1101 and J1102 share a mating pattern. Their circuits differ. RV10 needs a new mounting solution.',
  reverb:'R605 belongs off the board. The model leaves its pads empty. Keep the wet return separate from chassis earth.',
  return:'This is the T05-K development carrier. Its seven wire landing pairs remain test interfaces. Keep them out of the production harness.',
  panel:'This mechanical trial uses ten board-mounted controls. Verify the shaft locations, pot taper, tab geometry and contact ratings before freezing the design.'
};
const alerts={
  'main/C150':'HOLD · The modeled lead run needs 7.80 mm. The drawing guarantees 7 mm. The exposed gap is 4.57 mm against a 5.50 mm design minimum.',
  'power/U5':'P1 · 1.35 mm hole. The original 1.10 mm hole is smaller than the maximum pin diagonal. Check part samples.',
  'power/U7':'P1 · 1.35 mm hole. Confirm lead pitch and heat sink alignment.',
  'power/Q201':'P1 · 1.35 mm holes. Move Q201 1.25 mm to the right. Check tab insulation and heat sink alignment.',
  'power/J1112':'P1 · The trial plug has 1.37 mm of space at Q201. Check the latch, cable bend and actual case sizes.',
  'power/RV10':'HOLD · The proposed extended leads need a supported, insulated mounting method.',
  'power/J1109':'HOLD · Confirm the terminal rows, cable exit and plug removal space.',
  'power/J1101':'COIL · J1102 can accept the same plug. The proposal needs a different key.',
  'power/J1102':'RAILS · J1101 can accept the same plug. The proposal needs a different key.'
};
let current,unit,chosen,bench,request=0,shown=true,problem;
window.boardPacket=(k,packet)=>{cache.set(k,packet);tasks.get(k)?.forEach(([resolve])=>resolve(packet));tasks.delete(k);};
function load(k){
  if(k==='pair')return Promise.all([load('direct'),load('panel')]).then(([a,b])=>packet(a,b));
  if(cache.has(k))return Promise.resolve(cache.get(k));
  return new Promise((yes,no)=>{
    if(tasks.has(k)){tasks.get(k).push([yes,no]);return;}
    tasks.set(k,[[yes,no]]);
    const script=document.createElement('script');script.src='../evidence/'+k+'.js';
    script.onerror=()=>{tasks.get(k)?.forEach(([,reject])=>reject(Error('Could not read the '+k+' model.')));tasks.delete(k);};
    document.head.append(script);
  });
}
function imgLink(key){return '../evidence/'+key+'.png';}
function updateAddress(ref){
  const hash='#'+current+(ref?'/'+encodeURIComponent(ref):'');
  if(hash!==location.hash)history.replaceState(null,'',hash);
}
function arm(key){
  all('#view button,#fitpair button').forEach(b=>b.classList.toggle('on',b.dataset.view===key));
}
function parts(yes){
  shown=yes;get('parts').setAttribute('aria-pressed',String(yes));bench?.showParts(yes);
}
function mateBox(ref){
  const r=mate(current,ref);
  if(!r)return '';
  const limit=r.loose?'Loose projection':r.first?'Hold · Model interference':'Unverified placement';
  const controls=bench?'<div class="actions"><button id="mate" class="action primary">Show plug</button><button id="liftMate" class="action">Lift plug</button></div>':'';
  return '<div class="plugbox'+(r.first||r.loose?' hold':'')+'"><span class="over">'+limit+'</span><strong>'+esc(r.name)+'</strong>'+controls+
    '<p id="matenote">'+esc(r.limit)+' Nearest body at rest · '+esc(r.solid[1])+' at '+r.solid[0].toFixed(3)+' mm.</p>'+
    '<a href="hardware.html#'+r.part+'">Plug ↗</a> &nbsp; <a href="../harness.html#'+ref+'">Pins ↗</a> &nbsp; <a href="../fit.html#'+(ref==='J1109'?'travel':'seating')+'">Fit check ↗</a></div>';
}
function bindMate(ref){
  const r=mate(current,ref),seat=get('mate'),lift=get('liftMate'),note=get('matenote');
  if(!seat||!r)return;
  const initial=note.textContent;
  function reset(){
    seat.textContent='Show plug';lift.textContent='Lift plug';
    seat.disabled=lift.disabled=false;note.textContent=initial;
  }
  async function change(raise,returning=false){
    if(!raise&&!returning&&bench.plug.mesh){
      bench.select(ref,true);reset();return;
    }
    seat.disabled=lift.disabled=true;note.textContent='Loading local plug model…';
    parts(true);bench.clear();arm('');
    try{
      if(!await bench.plug.show(ref,r,raise))return;
      seat.textContent='Hide plug';lift.textContent=raise?'Return plug':'Lift plug';
      note.textContent=(raise?'Lifted for inspection. ':'')+initial;
    }catch(err){note.textContent=err.message;console.error(err);}
    finally{seat.disabled=lift.disabled=false;}
  }
  seat.onclick=()=>change(false);
  lift.onclick=()=>change(get('viewer').dataset.pose!=='lifted',true);
  for(const name of ['label','focus','parts'])get(name).addEventListener('click',reset,{signal:mateEvents.signal});
}
let mateEvents=new AbortController();
function item(k,p){
  const other=p.legend[1][0]!== (p.rear?'B':'F');
  const alert=alerts[current+'/'+k]||(current==='direct'?alerts['main/'+k]:'');
  const tag={library:'KiCad library',added:'New STEP model',upgrade:'Corrected STEP model',land:'Board feature',trial:'Design trial'}[p.kind];
  const fields=[['Value',p.value],['Mounting face',p.rear?'Back':'Front'],['Printed ID',p.legend[0]?(p.legend[1][0]==='B'?'Back':'Front'):'Assembly map'],
        ['Model height',p.height==null?'—':mm(p.height)],['X / Y',p.xy.map(x=>Number(x.toFixed(2))).join(' / ')+' mm']];
  const dl=fields.map(([k,v])=>'<div><dt>'+esc(k)+'</dt><dd>'+esc(v)+'</dd></div>').join('');
  const pins=p.nets.map(([n,net])=>'<li><b>'+esc(n)+'</b> &nbsp; '+esc(net||'Unassigned')+'</li>').join('');
  return '<span class="over">'+esc(tag)+'</span><h2>'+esc(k)+'</h2><p class="mpn">'+esc(p.mpn||p.package)+'</p>'+
    (alert?'<p class="warn">'+esc(alert)+'</p>':'')+
    (other?'<p class="warn">The printed ID is on the other face.</p>':'')+
    '<div class="actions" '+(bench?'':'hidden')+'><button id="focus" class="action primary">Locate</button><button id="label" class="action">Show ID</button></div>'+
    mateBox(k)+'<dl>'+dl+'</dl><p>'+esc(p.note)+'</p>'+
    '<p>'+(p.file?'<a href="../packages/'+encodeURIComponent(p.file)+'" download>STEP file ↓</a> &nbsp; ':'')+'<a href="../packages.html#'+encodeURIComponent(current+'-'+k)+'">Drawing record</a></p>'+
    (pins?'<details><summary>Pin connections</summary><ul class="contacts">'+pins+'</ul></details>':'');
}
function select(ref,move=false){
  if(!unit||!unit.parts[ref])return;
  if(unit.pair){location.hash=(cache.get('panel').design.parts[ref]?'panel/':'direct/')+ref;return;}
  const p=unit.parts[ref];
  chosen=ref;
  get('list').hidden=true;get('query').value='';
  get('detail').innerHTML=item(ref,p);get('detail').scrollTop=0;
  all('[data-ref]').forEach(b=>b.classList.toggle('on',b.dataset.ref===ref));
  if(move&&p.kind!=='land')parts(true);
  bench?.select(ref,move);if(move)arm(p.rear?'bottom':'');
  get('focus').onclick=()=>{parts(true);bench.select(ref,true);arm(p.rear?'bottom':'')};
  get('label').onclick=()=>{parts(false);bench.select(ref,true,true);arm(p.legend[1][0]==='B'?'bottom':'top')};
  mateEvents.abort();mateEvents=new AbortController();bindMate(ref);
  updateAddress(ref);
}
function find(){
  if(!unit)return;
  const key=get('query').value.trim().toUpperCase();
  const hits=Object.entries(unit.parts).filter(([r,p])=>(r+' '+p.mpn+' '+p.value+' '+p.package).toUpperCase().includes(key))
    .sort(([a],[b])=>Number(b===key)-Number(a===key)||Number(b.startsWith(key))-Number(a.startsWith(key))||a.localeCompare(b,'en',{numeric:true}));
  get('list').innerHTML=hits.map(([r,p])=>'<button class="opt" data-choice="'+esc(r)+'"><b>'+esc(r)+'</b><span>'+esc(p.mpn||p.value)+'</span></button>').join('')||'<p>No part found on this board.</p>';
  get('list').hidden=false;get('list').scrollTop=0;
}
function fill(d){
  mateEvents.abort();unit=d;chosen=null;
  get('fitpair').hidden=!d.pair;get('view').hidden=!!d.pair;get('partGroup').hidden=!!d.pair;
  get('native').textContent=d.pair?'Open Main board ↗':'Open KiCad board ↗';
  const num=Object.values(d.parts).filter(p=>p.kind!=='land').length;
  const [x,y,r,b]=d.limits;
  get('title').textContent=d.name;
  get('specs').textContent=[mm(r-x).replace(' mm','')+' × '+mm(b-y),d.foil+' layers',num+' parts'].join('  ·  ');
  get('count').textContent=Object.keys(d.parts).length+' IDs';
  get('kicker').textContent=d.sub;get('note').textContent=tips[current];
  get('native').href='../review/'+encodeURIComponent(d.pair?cache.get('direct').design.model:d.model);
  get('full').href=imgLink(current);
  get('highlights').innerHTML='<div class="chips">'+star[current].filter(k=>d.parts[k]).map(k=>'<button data-ref="'+esc(k)+'">'+esc(k)+'</button>').join('')+'</div>';
  get('detail').innerHTML='<span class="over">On this board</span><h2>'+num+' parts</h2><p>'+Object.values(d.parts).filter(p=>['added','upgrade','trial'].includes(p.kind)).length+' positions use project models. '+Object.values(d.parts).filter(p=>p.kind==='library').length+' use the KiCad library.</p><p>Choose a part in the view or enter its ID. Use <strong>Show ID</strong> to see the printed side.</p><p><a href="../packages.html#'+current+'">Review this part list ↗</a></p>';
  if(d.pair){
    get('specs').textContent='2 boards  ·  13 contacts  ·  10 controls';
    get('detail').innerHTML='<span class="over">Panel connection</span><h2>9 cables removed</h2><p>The Main board plugs straight into the panel socket. The reverb control has its own three-pin plug.</p><p>Use <strong>Socket</strong> to see the notch. Use <strong>Apart</strong> to separate the boards. Select a part to inspect it on its own board.</p><p><a href="#main">Compare the original Main board ↗</a></p>';
  }
  get('query').value='';get('list').hidden=true;
}
async function route(){
  const id=++request;
  const [slug,ref]=decodeURIComponent(location.hash.slice(1)).split('/');
  const key=all('#boards a:not([hidden])').find(el=>el.dataset.key===slug)?.dataset.key||'pair';
  if(current===key&&unit&&ref&&unit.parts[ref]&&document.body.dataset.ready!=='loading'){select(ref,true);return;}
  get('loading').hidden=false;get('loading').textContent='Loading the local model…';
  document.body.dataset.ready='loading';
  all('#boards a').forEach(a=>a.dataset.key===key?a.setAttribute('aria-current','page'):a.removeAttribute('aria-current'));
  try{
    const data=await load(key);if(id!==request)return;
    if(bench)await bench.load(data,()=>id===request);
    if(id!==request)return;
    current=key;fill(data.design);
    const active=document.querySelector('nav [aria-current]');
    if(active)active.parentElement.scrollLeft=active.offsetLeft-active.parentElement.offsetLeft-18;
    get('loading').hidden=true;parts(true);arm('angle');
    if(!bench){
      get('still').src=imgLink(key);get('still').hidden=false;get('viewer').hidden=true;
      document.querySelector('.tools').hidden=true;
      get('legend').textContent='Still preview · WebGL is unavailable. The part finder remains active.';
    }
    if(ref&&unit.parts[ref])select(ref,true);else updateAddress('');
    document.title='Renegade · '+unit.name+' in 3D';
    requestAnimationFrame(()=>requestAnimationFrame(()=>{if(id===request)document.body.dataset.ready=bench?'3d':'still';}));
  }catch(e){if(id!==request)return;console.error(e);get('loading').textContent=e.message;document.body.dataset.ready='failed';}
}
get('query').oninput=find;get('query').onfocus=find;
get('query').onkeydown=e=>{
  if(e.key==='Enter')get('list').querySelector('button')?.click();
  if(e.key==='Escape'){get('list').hidden=true;get('query').blur();}
  if(e.key==='ArrowDown'){e.preventDefault();get('list').querySelector('button')?.focus();}
};
document.addEventListener('click',e=>{
  const b=e.target.closest('button');
  if(!e.target.closest('.finder'))get('list').hidden=true;
  if(b?.dataset.ref||b?.dataset.choice)select(b.dataset.ref||b.dataset.choice,true);
  if(b?.dataset.view){bench.fit(b.dataset.view);arm(b.dataset.view);}
});
get('minus').onclick=()=>bench.zoom(.8);get('plus').onclick=()=>bench.zoom(1.25);
get('reset').onclick=()=>{bench.clear();bench.fit('angle');arm('angle');parts(true);fill(unit);updateAddress('');};
get('parts').onclick=()=>{parts(!shown);if(chosen)bench.select(chosen);};
window.onhashchange=route;
try{bench=new Bench(get('viewer'),ref=>select(ref,false));}catch(e){problem=e;console.warn(e.message);}
route();
