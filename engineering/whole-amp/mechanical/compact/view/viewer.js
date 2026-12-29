'use strict';
(function(){
 const model=window.renegadeModel;
 const get=id=>document.getElementById(id);
 const canvas=get('scene'), render=window.fitRenderer(canvas,model);
 const bands=[
  ['Boards & controls','#146a77','Power Main T05 reverb controls expbrd PWR heat ballast proof p1 p2 p3 p4'],
  ['Transformers & choke','#be633b','T1 OT AUX FX L1'],
  ['Tubes & heat sinks','#d78038','V5 V6 V12 V34 fins r151 r234 r605'],
  ['Charge & protection','#7b61a2','kt1 kt2 kt3 rh1 rh2 rh3 rh4 rh5 S51 S52 S53 S54 K1 K2 A B'],
  ['Jacks & switches','#264865','in foot jack exp send return S3 SW1 SW2 SW3 expr IEC break selector PE'],
  ['Supply & fuses','#50659e','LRS c1 c2 fu1 fu2 line branch ac hd1 hd2 c151 conv'],
  ['Speaker & reverb tank','#345066','Speaker tank'],
  ['Power trunks','#d66432','Trunks'],
  ['Baffle & rails','#a7b9cb','Baffle']
 ];
 const special={Speaker:'8FE200 and adapter',Trunks:'Power trunks',Baffle:'Baffle and rails'};
 const parts=model.parts;
 const map={};
 const state={};
 const views={angle:[.34,.235],rear:[0,0],top:[0,Math.PI/2],right:[Math.PI/2,0]};
 const label=k=>parts[k]?.label||special[k];
 const pretty=k=>/^kt|^rh/.test(k)?label(k):k+' · '+label(k);
 const fmt=v=>String(+v.toFixed(3));
 const dimensions=b=>b.slice(3).map((x,i)=>fmt(x-b[i])).join(' × ');
 const name=k=>label(k)||k;
 function initialize(){
   bands.forEach(([title,color,group],id)=>{
     const elem=document.createElement('label');
     elem.innerHTML='<input type="checkbox" checked><i></i><span></span>';
     elem.querySelector('i').style.background=color;
     elem.querySelector('span').textContent=title;
     get('filters').append(elem);
     const check=elem.querySelector('input');
     check.onchange=()=>{state.only=false; refresh();};
     const opt=document.createElement('optgroup');opt.label=title;
     for(const k of group.split(' ')){
       if(!label(k)||map[k])throw new Error('Group '+k);
       map[k]=check;
       const node=document.createElement('option');
       node.value=k; node.textContent=parts[k]?pretty(k):label(k);
       opt.append(node);
     }
     get('part').append(opt);
   });
   if(model.draw.some(obj=>!map[obj[0]]) || Object.keys(map).length!==Object.keys(parts).length+3)
      throw new Error('Missing group');
 }
 function nextGroup(){
   return model.paths[state.step];
 }
 function hideSet(){
   const removed=new Set(model.paths.slice(0,state.step).map(p=>p.key));
   if(removed.has('Power'))removed.add('fins');
   if(state.step)removed.add('Trunks');
   return removed;
 }
 function describe(k) {
   if(!k) return '<h2>Inside the cabinet</h2><p class="size">467 × 155 × 383 mm</p><p>Width × depth × height. The model uses the 155 mm rear cover limit. Select a group to see its location and removal path.</p>';
   if(!parts[k])return '<h2>'+name(k)+'</h2><p>'+({
     Speaker:'The 8-inch trial uses the 270 mm opening and a stepped adapter. The driver profile and the seal still need a physical check.',
     Baffle:'The front sheet marks the opening. Only the hole diameter is measured. The rear rails limit removal.',
     Trunks:'Check the AC and DC routes, two earth paths and three 6.3 V heater sections. Verify each terminal separately.'
   }[k])+'</p>';
   const b=parts[k].bounds;
   const ranges=['X','Y','Z'].map((ch,i)=>'<div><dt>'+ch+'</dt><dd>'+fmt(b[i])+' – '+fmt(b[i+3])+'</dd></div>').join('');
   const pos=model.paths.findIndex(p=>p.key===k);
   const info=pos<0?'Remove with the Power board.':
       'Removal '+(pos+1)+' of 70. '+path(model.paths[pos]);
   return '<h2>'+name(k)+'</h2><p class="size">'+dimensions(b)+' mm</p><dl>'+ranges+'</dl><p class="faint">Reserved space. The visible part can be smaller.</p><p>'+info+'</p>';
 }
 function path(row){
   let from=[0,0,0];
   return row.path.map(b=>{
     const i=b.findIndex((x,j)=>x!==from[j]),d=b[i]-from[i];
     from=b;
     const dir=[['left','right'],['toward the baffle','rearward'],['down','up']][i][+(d>0)];
     return 'Move '+fmt(Math.abs(d))+' mm '+dir+'.';
   }).join(' ');
 }
 let pending;
 function paint(){
    pending=false;
    render.draw({...state,highlight:state.active});
 }
 function schedule(){
    if(!pending)pending=requestAnimationFrame(paint);
 }
 function refresh(){
   const removed=hideSet();
   get('access').setAttribute('aria-pressed',String(state.inside));
   const applicable=k=>state.only?k===state.active:map[k].checked&&!removed.has(k)&&!state.hidden.has(k)&&(!state.inside||!front.has(k));
   state.groups=new Set(Object.keys(map).filter(applicable));
   if(!state.groups.has(state.active))state.active='';
   const selected=state.active;
   get('details').innerHTML=describe(selected);
   get('part').value=selected;
   get('isolate').textContent=state.only?'Show all':'Isolate';
   for(const key of ['hide','isolate','frame'])get(key).disabled=!selected;
   get('step').value=state.step;
   get('stepCount').textContent=state.step+' / 70 off';
   get('prev').disabled=state.step===0;
   get('next').disabled=state.step===70;
   const next=nextGroup();
   get('moves').textContent=next?'Next · '+name(next.key)+'. '+path(next):'All 70 groups are off. The speaker stays in place.';
   get('shown').textContent=Array.from(state.groups).filter(k=>parts[k]).length+' / 71 groups visible';
   get('zoom').value=Math.round(state.zoom*100)+'%';
   document.querySelectorAll('[data-camera]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.camera===state.cam));
   schedule();
 }
 const front=new Set("Main controls fins r234 r151 T05 c151 line r605".split(" "));
 function camera(k) {
   [state.az,state.el]=views[k];state.cam=k;state.center=null;state.zoom=1;refresh();
 }
 function reset(){
   for(const elem of Object.values(map))elem.checked=true;
   Object.assign(state,{inside:false,tags:get('tags').checked,step:0,active:'',only:false,hidden:new Set()});camera('angle');
 }
 function choose(k,reveal=false){
   if(k&&reveal){
     if(front.has(k))state.inside=false;
     state.only=false;state.hidden.delete(k);map[k].checked=true;
     if(hideSet().has(k))state.step=0;
     state.center=null;state.zoom=1;
   }
   state.active=k;
   if(!k)state.only=false;
   refresh();
 }
 function center(){
   const b=parts[state.active]?.bounds;
   if(!b)return camera('angle');
   state.center=b.slice(0,3).map((x,i)=>(x+b[3+i])*(i===1?-.5:.5));
   const d=b.slice(3).map((x,i)=>x-b[i]);
   state.zoom=Math.max(1,Math.min(5,290/Math.max(...d)));
   refresh();
 }
 function changeStep(n){
   state.inside=false;state.step=Math.min(70,Math.max(n,0));
   state.only=false;state.hidden.clear();state.center=null;state.zoom=1;
   for(const e of Object.values(map))e.checked=true;
   state.active=nextGroup()?.key||'';refresh();
 }
 function scale(n){
   state.zoom=Math.min(6,Math.max(.55,n));
   get('zoom').value=Math.round(state.zoom*100)+'%';schedule();
 }
 function turn(dx,dy){
   state.az+=dx;state.el=Math.max(-Math.PI/2,Math.min(Math.PI/2,state.el+dy));
   if(state.cam){
     state.cam='';document.querySelectorAll('[data-camera]').forEach(b=>b.setAttribute('aria-pressed','false'));
   }
   schedule();
 }
 initialize();
 get('tags').onchange=()=>{state.tags=get('tags').checked;refresh();};
 get('access').onclick=()=>{const show=!state.inside;reset();state.inside=show;refresh();};
 document.querySelectorAll('[data-camera]').forEach(b=>b.onclick=()=>camera(b.dataset.camera));
 get('part').onchange=e=>choose(e.target.value,true);
 get('frame').onclick=center;
 get('isolate').onclick=()=>{
   state.only=!state.only;
   if(state.only) center(); else {state.zoom=1;state.center=null;refresh();}
 };
 get('hide').onclick=()=>{
   state.hidden.add(state.active);state.only=false;state.zoom=1;state.center=null;choose('');
 };
 get('reset').onclick=get('restore').onclick=reset;
 get('step').oninput=e=>changeStep(+e.target.value);
 get('prev').onclick=()=>changeStep(state.step-1);
 get('next').onclick=()=>changeStep(state.step+1);
 get('in').onclick=()=>scale(state.zoom*1.25);
 get('out').onclick=()=>scale(state.zoom/1.25);
 const tip=get('tip');
 let down=null;
 canvas.addEventListener('pointerdown',e=>{
   tip.hidden=true; canvas.setPointerCapture(e.pointerId);
   down={x:e.clientX,y:e.clientY,motion:0};
 });
 canvas.addEventListener('pointermove',e=>{
   if(!down){
     const m=render.pick(e.clientX,e.clientY);
     tip.hidden=!m;
     if(m){
       const b=canvas.getBoundingClientRect();
       tip.textContent=name(m.group);
       tip.style.left=Math.max(0,Math.min(e.clientX-b.left+12,b.width-tip.offsetWidth-6))+'px';
       tip.style.top=Math.max(0,e.clientY-b.top-36)+'px';
     }
     return;
   }
   const dx=e.clientX-down.x,dy=e.clientY-down.y;
   down.motion+=Math.abs(dx)+Math.abs(dy);
   down.x=e.clientX;down.y=e.clientY;
   if(down.motion>4)turn(-dx*.009,dy*.008);
 });
 canvas.addEventListener('pointerleave',()=>tip.hidden=true);
 canvas.addEventListener('pointercancel',()=>down=null);
 canvas.addEventListener('pointerup',e=>{
   if(down&&down.motion<=4)choose(render.pick(e.clientX,e.clientY)?.group||'');
   down=null;
 });
 canvas.addEventListener('keydown',e=>{
   const n=.10, delta={ArrowLeft:[-n,0],ArrowRight:[n,0],ArrowUp:[0,n],ArrowDown:[0,-n]}[e.key];
   if(delta){turn(...delta);e.preventDefault();}
   if(e.key==='Escape')reset();
 });
 new ResizeObserver(schedule).observe(canvas);
 reset();
})();
