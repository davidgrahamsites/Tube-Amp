/* Connect only matched layouts. Use the same part currents and controls on both maps. */
(() => {
  'use strict';
  const old=window.reviewSet, fresh=window.dischargeChanges, el=id=>document.getElementById(id);
  const src=fresh.source, readings=new Map(), modes=['target','shielded'];
  if(fresh.release||fresh.operation_authorized||fresh.hardware_verified||fresh.pilot||
     old.release||old.hardware_verified||old.partial||fresh.records.length!==48||
     old.boards.power.hash!==src.before||fresh.boards.power.hash!==src.after||
     old.sources.parts!==src.components||src.before===src.after)throw Error('Power board identification failed');
  for(const k of ['main','reverb']){
    if(old.boards[k].hash!==fresh.boards[k].hash)throw Error('Main or Reverb changed')
  }
  for(const r of fresh.records){
    const prior=old.records.find(q=>q.fields&&q.mode===r.mode&&q.signal===r.signal);
    if(!prior||r.basis!==prior.receipt||r.speaker.key!==prior.speaker.key||
       r.output!==prior.output||r.h!==.5||r.variant!=='nominal')throw Error('Electrical case does not match');
    const key=r.signal+'/'+r.mode;
    if(readings.has(key))throw Error('Duplicate heat case');
    readings.set(key,{prior,r});
    for(const board of ['main','power','reverb']){
      for(const side of ['front','back'])r.fields[board][side].origin=prior.fields[board][side];
    }
    r.link=r.mode==='target'?'can-performance/evidence/heat.json':'can-performance/evidence/stack.json'
  }
  window.sheetHeat={inputs:{'review-device-inputs.json':src.components},loads:fresh.loads,
    groups:fresh.groups,release:false,hardware_verified:false,pilot:false};
  window.reviewSet={...old,startBoard:'power',boards:fresh.boards,records:fresh.records};
  const fixed=n=>n.toFixed(2)+' °C';
  const signed=n=>Math.abs(n)<.0005?'0.000':(n>0?'+':'−')+Math.abs(n).toFixed(3);
  const jump=(board,ref)=>{
    const send=id=>el(id).dispatchEvent(new Event('change'));
    if(el('board').value!==board){el('board').value=board;send('board')}
    el('ref').value=ref;send('ref');
    el('zoom').checked=true;send('zoom');
  };
  for(const b of document.querySelectorAll('[data-pin]'))b.addEventListener('click',()=>jump('power',b.dataset.pin));
  el('review').addEventListener('heat-part',event=>{
    const {part,board,signal}=event.detail;
    el('pad-label').textContent=part+' · Hottest pad at the same load';
    const pad=(r,k)=>r.lands[k].peak_C;
    for(const mode of modes){
      const {prior,r}=readings.get(signal+'/'+mode);
      const change=k=>pad(r,k)-pad(prior,k),value=change(part);
      const group=Object.keys(fresh.boards[board].parts);
      el(mode+'-from').textContent=fixed(pad(prior,part));
      el(mode+'-to').textContent=fixed(pad(r,part));
      el(mode+'-diff').textContent=signed(value)+' °C';
      el(mode+'-diff').dataset.move=value>.0005?'warmer':value<-.0005?'cooler':'level';
      el(mode+'-copper').textContent=signed((r.copper[board]-prior.copper[board])*1000)+' mW';
      for(const side of ['rise','drop']){
        const next=group.reduce((x,y)=>(side==='rise'?1:-1)*(change(y)-change(x))>0?y:x);
        const button=el(mode+'-'+side);
        button.textContent=next+'  '+signed(change(next))+' °C';
        button.onclick=()=>jump(board,next)
      }
    }
  });
})();
