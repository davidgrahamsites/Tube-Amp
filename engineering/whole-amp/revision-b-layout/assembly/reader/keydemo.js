// Display the separately checked fixture teeth and sockets. No circuit rating follows from a match.
(() => {
 'use strict';
 const {design,cases,solid}=window.RenegadeKey;
 const el=k=>document.getElementById(k);
 function node(tag,text,cls){
   const a=document.createElement(tag);
   if(text!=null)a.textContent=text;
   if(cls)a.className=cls;
   return a;
 }
 function sketch(name,points,blocked,n,guide){
   const group=node('div',null,'fixture');
   group.append(node('b',name));
   const rack=node('div',null,'pattern');rack.style.setProperty('--teeth',n/2);
   for(let i=0;i<n;i++){
     const hot=points.includes(i);
     const d=node('i',blocked.includes(i)?'×':null,blocked.includes(i)?'stop':hot?(guide?'socket':'pin'):'emptycell');
     rack.append(d);
   }
   group.append(rack);return group;
 }
 function draw(){
   const a=el('sender').value,b=el('receiver').value,turn=Number(el('turn').value);
   const key=design[a],guide=design[b],n=key.n,h=n/2;
   const stack=key.pins.map(i=>((turn&1)?h-1-i%h:i%h)+h*(Math.floor(i/h)^(turn>>1)));
   const collision=stack.filter(i=>!guide.pins.includes(i));
   const result=cases.find(e=>e[0]===a&&e[1]===b&&e[2]===turn);
   const check=solid.find(e=>e[0]===a&&e[1]===b&&e[2]===turn);
   const ok=a===b&&turn===0;
   if(key.mate!==guide.mate||(!ok&&(!result||!check||result[3]!==collision.length))||(ok&&collision.length))throw Error('Key geometry does not agree with the saved test');
   el('physical').replaceChildren(sketch(a+' · Plug key',stack,collision,n,false),sketch(b+' · Guide',guide.pins,[],n,true));
   const text=ok?'Pattern fits the guide. Check the actual connector before use.':'Blocked by '+collision.length+' teeth. The solids overlap by '+check[3].toFixed(2)+' mm³ at the trial entry.';
   el('verdict').dataset.fit=ok?'match':'stop';el('verdict').textContent=text;
 }
 function swap(wrong){
   const a=el('sender').value,ref=design[a];
   const names=Object.keys(design).filter(k=>design[k].mate===ref.mate);
   el('receiver').replaceChildren(...names.map(k=>node('option',k)));
   el('receiver').value=wrong?names.find(t=>t!==a):a;el('turn').value=0;draw();
 }
 for(const id of ['turn','receiver'])el(id).onchange=draw;
 el('sender').onchange=()=>swap(true);el('match').onclick=()=>swap(false);el('mistake').onclick=()=>swap(true);
 el('sender').value='J1008';swap(true);el('receiver').value='J1107';draw();
 const views=[...document.querySelectorAll('[data-header]')];
 function choose(name,scroll){
   if(!views.some(x=>x.id===name))return;
   for(const v of views)v.hidden=v.id!==name;
   el('location').value=name;
   if(scroll)el('ports').scrollIntoView();
 }
 function open(){
   const name=location.hash.slice(1);
   if(views.some(q=>q.id===name))choose(name,true);
   else if(name&&el(name)?.tagName==='DETAILS')el(name).open=true;
 }
 function select(code){choose(code,false);history.replaceState(null,'','#'+code);}
 el('location').onchange=()=>select(el('location').value);
 document.querySelectorAll('[data-site]').forEach(k=>k.onclick=()=>select(k.dataset.site));
 choose('J1101',false);window.addEventListener('hashchange',open);open();
})();
