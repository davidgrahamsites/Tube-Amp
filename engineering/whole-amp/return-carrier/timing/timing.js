/* Keep the copper model, assembly readings and stock choices independent. */
(()=>{
  'use strict';
  const d=window.TimingEvidence;
  if(!d||d.release||d.operation_authorized||d.hardware_verified||d.table.length!==9||
    Object.keys(d.matrices).length!==5||d.stock.some(x=>!x.listed||x.ref!=='C9'))throw Error('Wrong timing records');
  const el=id=>document.getElementById(id), set=(id,s)=>{el(id).textContent=s};
  const unit=(n,places=3)=>n.toFixed(places)+' pF';
  const signed=n=>(n>0?'+':'')+n.toFixed(3);
  const load=()=>d.table[Number(el('load-fit').value)];
  const choose=()=>d.stock.find(x=>x.code===el('vendor').value);
  const option=(select,value,label)=>el(select).add(new Option(label,value));
  for(const [i,x] of d.table.entries())option('load-fit',i,x.shunt_pF.toLocaleString('en-US')+' pF  /  '+x.low_ohm.toFixed(1)+' Ω');
  for(const v of d.stock)option('vendor',v.code,v.nominal_pF+' pF  ·  '+v.code);

  const svg=el('window');
  const paint=(tag,attrs,text)=>{
    const e=document.createElementNS(svg.namespaceURI,tag);
    for(const [n,v] of Object.entries(attrs))e.setAttribute(n,v);
    if(text)e.textContent=text;
    svg.appendChild(e);
    return e;
  };
  svg.setAttribute('viewBox',[...d.plot.bounds.slice(0,2),19,27].join(' '));
  const paths={};
  for(const [n,path] of Object.entries(d.plot.paths)){
    const signal=d.ports.includes(n);
    const obj=paint('path',{d:path,'fill-rule':'evenodd',class:'path'+(signal?' signal':'')});
    const title=document.createElementNS(svg.namespaceURI,'title');
    title.textContent=n;
    obj.appendChild(title);
    if(signal){
      paths[n]=obj;
      obj.addEventListener('click',()=>{el('node').value=n;draw()})
    }
  }
  for(const [ref,pair] of Object.entries(d.plot.pads)){
    const [a,b]=pair;
    const cap=ref.startsWith('C'),x=cap?Math.min(a[0],b[0])-1.13:(a[0]+b[0])/2;
    const y=cap?a[1]+.24:ref==='R5'?90:ref==='R3'?89.94:ref==='R4'?94.23:95.23;
    paint('text',{x,y,'text-anchor':cap?'end':'middle'},ref)
  }
  const [px,py]=d.plot.input_pin;
  paint('rect',{x:px-1.21,y:py-.52,rx:.2,width:2.42,height:1.04,class:'pin'});
  paint('text',{x:125.15,y:py+.23},'U1.3');
  paint('path',{class:'dim',d:'M110 107.4v.35h5v-.35'});
  paint('text',{x:112.5,y:107.2,'text-anchor':'middle'},'5 mm');
  paint('text',{x:126.9,y:83.8,'text-anchor':'end'},'F.Cu');
  const label={
    DIV:'R3 and R4 set the input level. R5 connects this divider to the filter.',
    SUM_LP:'C4, C5 and C6 return to EQ_OUT. A capacitance from this junction to ground does a different job.',
    LP_IN:'R6 feeds U1 pin 3. C7, C8 and C9 connect this input to EQMID. The ground plane also takes charge.'
  };

  function draw(){
    const port=el('node').value, rows=d.matrices[el('scene').value];
    const terms=rows.filter(([a,b])=>a===port||b===port).map(([a,b,c])=>[a===port?b:a,c]).sort((a,b)=>b[1]-a[1]);
    if(terms.length!==8)throw Error('Missing coupling');
    for(const [name,path] of Object.entries(paths))path.classList.toggle('selected',name===port);
    set('reading',port+' · Front copper');
    set('area',d.area[port].toFixed(3)+' mm²');
    set('total',unit(terms.reduce((t,x)=>t+x[1],0),4));
    set('influence',label[port]);
    const body=el('mutual');
    body.replaceChildren();
    for(const [name,n] of terms){
      const row=body.insertRow();
      row.insertCell().textContent=name;
      row.insertCell().textContent=n<.000005?'<0.000005':n.toFixed(6);
    }
    svg.setAttribute('aria-label','T05-C front copper. '+port+' is highlighted in orange.');
    voltage()
  }

  function voltage(){
    const row=load(), scene=el('scene').value;
    const cases=row.screen.filter(x=>x.model===scene);
    if(cases.length!==2)throw Error('Incomplete voltage estimate');
    const vv=cases.map(x=>x.estimate_V),margin=Math.min(...cases.map(x=>x.margin_V));
    const lo=124.66996471961943,hi=134.042411299457;
    const bar=el('swing');
    bar.style.left=100*(Math.min(...vv)-lo)/(hi-lo)+'%';
    bar.style.right=100*(hi-Math.max(...vv))/(hi-lo)+'%';
    set('screen-v','Averaged estimate at 20 kHz  ·  '+(1000*margin).toFixed(1)+' mV');
    set('screen-rule',vv.map(x=>x.toFixed(3)).join(' to ')+' V peak. '+(row.increment_pF?
      'The reference cycles are 18 and 720.':'Both reference levels use cycle 18.')+' This estimate excludes switching loss.')
  }

  function numeric(k){
    const field=el(k);
    return field.validity.valid&&Number.isFinite(field.valueAsNumber)?field.valueAsNumber:NaN
  }
  function check(){
    const row=load(),unc=numeric('uncertainty');
    const flags=['f','g'].map((tag,i)=>{
      const pair=numeric('fixed-'+tag),trim=numeric('trim-'+tag);
      const total=row.banks_pF[i], allowance=.0005*row.goal_pF[i];
      const need=total-pair,err=pair+trim-total,room=allowance-unc;
      const flag=el('result-'+tag);
      flag.dataset.fit='unknown';
      set('goal-'+tag,unit(total)+' target');
      set('ask-'+tag,!Number.isFinite(pair)?'Enter the measured pair.':need<=0?'Reduce the fixed pair.':
        (i?'C9':'C6')+' at center  ·  '+unit(need));
      if(![err,room].every(Number.isFinite)){
        flag.textContent='Check each entry.';
        return null
      }
      const valid=need>0&&trim>0&&pair>0&&Math.abs(err)+unc<=allowance+1e-10;
      flag.dataset.fit=valid?'yes':'no';
      flag.textContent=(valid?'Within':'Outside')+' the assumed band. Error '+signed(err)+' pF. '+
          (room<0?'Uncertainty exceeds the band.':'Available error ±'+unit(room,4)+'.');
      return valid
    });
    set('status-fit',flags.includes(null)?'Enter all readings in pF.':flags.every(Boolean)?
      'Both sums fit the arithmetic allowance. Confirm the actual board response separately.':
      'At least one sum is outside the allowance. Check the readings and select parts again.');
    supply()
  }

  function supply(){
    const v=choose(),r=load(),pair=r.banks_pF[1]-v.nominal_pF,box=el('stock');
    const a=document.createElement('a');
    a.textContent=v.part;
    a.href=v.link;
    box.replaceChildren(a,document.createElement('br'),document.createTextNode(
      v.code+' · '+v.volts+' V · ±'+unit(v.tolerance_pF)+' · '+v.total.toLocaleString('en-US')+' shown · step '+v.step+
      ' · CNY '+v.sample_CNY.toFixed(4)));
    set('sort-note','Keep C6 at a measured 18.000 pF for this example. Sort C4 + C5 for '+unit(r.banks_pF[0]-18)+'. Select C9 below to find the other pair.');
    const delta=pair-736;
    set('pair-note','With C9 at '+unit(v.nominal_pF)+', C7 + C8 need '+unit(pair)+' ('+signed(delta)+' pF from nominal). '+
      (Math.abs(delta)>36.8?'This pair is outside the combined ±5% nameplate range.':'This value lies inside the combined ±5% nameplate range. Lot yield is unknown.'))
  }
  function refresh(){
    el('vendor').value=load().nominal_choice;
    check();
    voltage()
  }
  for(const id of ['fixed-f','fixed-g','trim-f','trim-g','uncertainty'])el(id).addEventListener('input',check);
  el('scene').addEventListener('change',draw);
  el('node').addEventListener('change',draw);
  el('load-fit').addEventListener('change',refresh);
  el('vendor').addEventListener('change',supply);
  el('example').addEventListener('click',()=>{
    for(const [id,x] of Object.entries({'fixed-f':1180,'fixed-g':736,'trim-f':18,'trim-g':47,'uncertainty':.2}))el(id).value=x;
    refresh()
  });
  el('sorted').addEventListener('click',()=>{
    const p=choose().nominal_pF,t=load().banks_pF;
    el('fixed-f').value=(t[0]-18).toFixed(3);
    el('fixed-g').value=(t[1]-p).toFixed(3);
    el('trim-f').value=18;
    el('trim-g').value=p;
    check()
  });
  draw();
  refresh();
  el('fit').dataset.ready='yes'
})();
