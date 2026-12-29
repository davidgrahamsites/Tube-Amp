'use strict';
(() => {
 const records=window.RENEGADE_FEED;
 const el=id=>document.getElementById(id),choose=el('extra'),slide=el('joint');
 const n=(v,d=2)=>Number(v).toFixed(d);
 const set=(id,t)=>{el(id).textContent=t};
 for(const q of records.rows){
   const opt=document.createElement('option');
   opt.value=String(q.ma);opt.textContent='+'+q.ma+' mA';
   choose.appendChild(opt);
 }
 choose.value='36';
 function show(){
   const q=records.rows.find(r=>r.ma===Number(choose.value));
   const r=Number(slide.value);
   const contact=(2*q.ip+q.im)*r;
   set('pole',n(r,1)+' mΩ per contact');
   set('volts',n(q.raw,6)+' V');
   set('sourceResult',q.usable?'Above the 16 V supply floor.':'Below 16 V. Reject this load on the supply.');
   el('sourceResult').classList.toggle('low',!q.usable);
   for(const [k,imp]of Object.entries(records.routes)){
     const d=q.ip*imp+contact,m=records.limit-d;
     set(k,n(d,3)+' mV');
     set(k+'margin',n(Math.abs(m),3)+' mV '+(m>=0?'below the limit':'over the limit'));
     el(k).classList.toggle('low',m<0);
     el(k+'margin').classList.toggle('low',m<0);
   }
   set('poleCurrent',n(q.ip*1000,3)+' mA through pin 1 and '+n((q.ip+q.im)*1000,3)+' mA assigned to pin 2.');
   set('fixed',n(contact,3)+' mV across the two contacts. The three contacts together dissipate '+n(r*(q.ip**2+q.im**2+(q.ip+q.im)**2),3)+' mW.');
 }
 slide.addEventListener('input',show);
 choose.addEventListener('change',show);
 el('reset').addEventListener('click',()=>{choose.value='36';slide.value='10';show()});
 show();
})();
