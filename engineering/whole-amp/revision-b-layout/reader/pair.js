/* Fixed-boundary response of a single source. Keep this separate from the operating map. */
'use strict';
(()=>{
  const db=window.B1_COUPLING,byId=id=>document.getElementById('ct-'+id);
  if(!db||db.hardware_verified||db.release)throw Error('Heat response table unavailable');
  const rows=db.order,n=rows.length;
  const values=new DataView(Uint8Array.from(atob(db.data),c=>c.charCodeAt(0)).buffer);
  if(values.byteLength!==n*n*4||n!==430)throw Error('Incorrect transfer matrix');
  const sorted=rows.map((q,i)=>({...q,i})).sort((a,b)=>a.ref.localeCompare(b.ref,'en',{numeric:true}));
  const names=new Map(sorted.map(r=>[r.ref,r.i]));
  const boards={power:'Power and Control',main:'Main',reverb:'Reverb'};
  const selector=byId('source'),sensor=byId('sensor'),power=byId('mw'),scope=byId('scope');
  function span(label,kind){
    const item=document.createElement(kind||'span');item.textContent=label;return item
  }
  for(const option of [selector,sensor]){
    for(const {ref,board} of sorted)option.add(new Option(ref+' · '+boards[board],ref))
  }
  const rise=n=>n<=0?'0 K':n<.001?(n*1e6).toPrecision(3)+' µK':n<.1?(n*1e3).toPrecision(3)+' mK':n.toFixed(3)+' K';
  const resistance=n=>Math.max(0,n).toPrecision(5)+' K/W';
  function choose(source,target){
    selector.value=source;sensor.value=target;draw()
  }
  function read(i,j){
    return Math.max(0,values.getFloat32(4*(n*i+j),true))
  }
  function draw(){
    const i=names.get(selector.value),j=names.get(sensor.value);
    const a=rows[i],b=rows[j];
    const site=r=>r.at==='junction'?'junction':'pads';
    const watts=Math.max(0,Math.min(1000,power.valueAsNumber||0))*.001;
    const coeff=read(i,j);
    const about=(o)=>o.ref+' · '+o.value+' · '+boards[o.board]+' · '+o.sheet;
    byId('description').replaceChildren(span(about(a)+' · input at '+site(a),'div'),span(about(b)+' · receiver','div'));
    let stats=[[a.ref+' '+site(a),a.at==='junction'?a.chip[a.ref]:read(i,i)],
               [b.ref+' mean pad rise',coeff]];
    if(b.at==='junction')stats.push([b.ref+' junction',a.chip[b.ref]]);
    else stats.push(['Relative rise',coeff/stats[0][1],true]);
    const slots=stats.map(([label,k,show])=>{
      const part=span('','div');
      part.append(span(label),span(show?(100*k).toPrecision(3)+'%':rise(k*watts),'strong'));
      if(!show)part.append(span(resistance(k),'small'));
      else part.append(span(b.ref+' compared with '+a.ref,'small'));
      return part
    });
    byId('results').replaceChildren(...slots);
    const top=sorted.filter(x=>x.i!==i&&(scope.value==='all'||scope.value===x.board))
      .map(x=>({...x,k:read(i,x.i)})).sort((a,b)=>b.k-a.k).slice(0,7);
    const list=top.map(x=>{
      const line=document.createElement('button');
      line.type='button';line.title=about(x);line.dataset.at=x.ref;
      line.setAttribute('aria-pressed',String(x.i===j));
      const track=span(''),ink=span('');
      track.className='ct-scale';track.append(ink);
      ink.style.width=(watts&&top[0].k?100*x.k/top[0].k:0)+'%';
      line.append(span(x.ref,'b'),span(boards[x.board]),track,span(rise(x.k*watts),'b'));
      return line
    });
    byId('sequence').replaceChildren(...list)
  }
  document.getElementById('heat-pair').onclick=e=>{
    const b=e.target.closest('button');
    if(!b)return;
    if(b.dataset.src){scope.value='all';choose(b.dataset.src,b.dataset.target)}
    if(b.dataset.at)choose(selector.value,b.dataset.at);
    if(b.id==='ct-reverse')choose(sensor.value,selector.value)
  };
  for(const node of [selector,sensor,scope])node.onchange=draw;
  power.oninput=draw;
  power.onchange=()=>{power.value=String(Math.min(1000,Math.max(0,Math.round(power.valueAsNumber||0))));draw()};
  const q=new URLSearchParams(location.search);
  choose(names.has(q.get('from'))?q.get('from'):'R22',names.has(q.get('to'))?q.get('to'):'R20')
})();
