/* Reader for two capacitor cases sharing a board. All loads come from local heat records. */
(()=>{
  'use strict';
  const d=window.reservoirInputs, $=key=>document.getElementById(key);
  if(d.release||d.hardware_verified||d.pilot!==document.body.hasAttribute('data-pilot'))
    throw Error('Check the case records');
  const put=(id,t)=>{$(id).textContent=t};
  const options=(id,items)=>$(id).replaceChildren(...items.map(([v,s])=>new Option(s,v)));
  const pct=x=>(100*x).toFixed(1)+'%';
  const watts=w=>(w*1000).toFixed(1)+' mW';
  const temps=t=>t.toFixed(2)+' °C';
  const value=k=>Number($(k).value);
  const current=a=>(a*1e3).toFixed(2)+' mA';
  const limit=d.reference_C;
  options('supply',d.order.map(t=>[t,d.labels[t]]));
  options('pitch',d.grids.map(j=>[j,j+' mm']));
  options('ohm',d.ESR.map(k=>[k,k.toFixed(2)+' Ω']));
  const report=$('case-results');
  for(let i=0;i<2;i++){
    const block=$('case-template').content.cloneNode(true);
    for(const el of block.querySelectorAll('[data-name]'))el.id=el.dataset.name+i;
    block.querySelector('h3').textContent=d.cans[i];
    block.querySelector('label[data-lead] span').textContent=d.cans[i]+' leads';
    block.querySelector('label[data-air] span').textContent=d.cans[i]+' surface cooling';
    report.append(block);
    options('lead'+i,d.lead.map(k=>[k,k+' K/W']));
  }
  function draw(){
    const key=[$('cooling').value,$('pitch').value,$('supply').value].join('/');
    const entry=d.groups[key],x=entry.model;
    const g=[value('g0')/100,value('g1')/100];
    const split=value('fraction')/100;
    for(const [id,path]of [['equal','uniform'],['left','less_C29'],['right','less_C30'],['maximum','full']]){
      const on=d.paths[path].every((x,i)=>x===g[i]);
      $(id).setAttribute('aria-pressed',String(on));
    }
    const q=window.canBranches(x,value('ohm'),split,[value('lead0'),value('lead1')],g,$('rule').value);
    const k=q[0].case_C>q[1].case_C?0:1;
    const hot=q[k].case_C,guard=limit-hot;
    const all=window.canBranches(x,value('ohm'),split,[value('lead0'),value('lead1')],[.75,.75],$('rule').value);
    const uniform=Math.max(...all.map(a=>a.case_C));
    put('split-value',value('fraction')+'% / '+(100-value('fraction'))+'%');
    put('summary-can',d.cans[k]+' · '+temps(hot));
    put('clearance',Math.abs(guard).toFixed(2)+' K '+(guard>0?'below the reference':guard<0?'above the reference':'at the reference'));
    $('guard').dataset.fail=String(guard<=0);
    put('uniform',temps(uniform)+' peak with both paths at 75%');
    put('voltages',x.Vmean.toFixed(2)+' V mean · '+x.Vrms.toFixed(2)+' V RMS · '+current(x.total_A)+' combined ripple');
    $('basis-record').href='evidence/'+entry.reference;
    for(const [i,z]of q.entries()){
      put('surface'+i,temps(z.case_C));put('terminal'+i,temps(z.pad_C));
      put('amp'+i,current(z.current_A));put('leaking'+i,watts(z.leak_W));put('pulses'+i,watts(z.ripple_W));
      put('sum'+i,watts(z.heat_W));put('case-air'+i,watts(z.air_W));
      put('case-leads'+i,watts(Math.abs(z.lead_W)));
      put('direction'+i,z.lead_W>=0?'To pads':'From pads');
      put('air'+i,pct(g[i]));
      put('needed'+i,pct(entry.separate[i][1]));
      const meter=$('bar'+i);
      meter.style.width=(100*Math.min(1,Math.max(0,(z.case_C-70)/80)))+'%';
      meter.dataset.fail=String(z.case_C>=limit);
    }
    $('can-reader').dataset.case=key;
    $('can-reader').dataset.hot=String(hot);
  }
  function setG(a,b){$('g0').value=a;$('g1').value=b;draw()}
  function reset(){
    $('cooling').value='shielded';$('supply').value='102-drive-64';$('pitch').value=d.grids.at(-1);
    $('lead0').value=5;$('lead1').value=120;$('rule').value='rated_test_current';
    $('ohm').value=d.ESR.at(-1);$('fraction').value=40;setG(100,50)
  }
  for(const field of $('can-reader').querySelectorAll('input,select'))field.addEventListener('input',draw);
  $('equal').onclick=()=>setG(75,75);
  $('left').onclick=()=>setG(50,100);
  $('right').onclick=()=>setG(100,50);
  $('maximum').onclick=()=>setG(100,100);
  $('reset').onclick=reset;
  reset();
})();
