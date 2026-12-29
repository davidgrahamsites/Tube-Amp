/* Present the same cold setting at all three frequencies. Keep the channel state visible. */
(() => {
  'use strict';
  const d=window.FIT_REPLAY, el=id=>document.getElementById(id);
  if(!d||d.selection_only||d.hardware_verified||d.release||d.operation_authorized||
     d.rows.length!==54||d.modes.length!==12)throw Error('Incomplete filter records');
  const $s=el('specimen'), $m=el('supply'), $u=el('extra'), $c=el('clamp');
  const txt=(id,s)=>el(id).textContent=s;
  const hz=n=>n===20?'20 Hz':(n/1000)+' kHz';
  const sign=n=>(n<0?'−':'+')+Math.abs(n).toFixed(3);
  const channel=q=>q.right_enabled?'Right on · stress':'Right off · fitted';
  const draw=(q,v,k)=>q.pvcc_A+q.analog_and_protection_A+v.filter+(v.power+q.unmodeled_W)/q.rail_V+q.adjustments_A[k];
  const pick=(things,f)=>things.reduce((x,y)=>f(y)>f(x)?y:x);
  const head=(r,q,k)=>Math.max(...r.shots.map(v=>draw(q,v,k)));
  d.rows.forEach((r,i)=>$s.add(new Option(String(r.id).padStart(2,'0')+' · '+hz(r.hz)+' · '+r.pf+' pF · '+r.low.toFixed(1)+' Ω · '+(r.side?'upper':'lower'),i)));
  d.modes.forEach((q,i)=>$m.add(new Option(channel(q)+' · '+q.rail_V.toFixed(1)+' V · '+(1000*q.unmodeled_W).toFixed(0)+' mW',i)));
  function node(tag,text,css){
    const e=document.createElement(tag);
    if(text!==null)e.textContent=text;
    if(css)e.className=css;
    return e
  }
  function bars(r){
    const units=[];
    for(const a of r.shots){
      const [lo,hi]=d.bands[a.hz],position=x=>100*(x-lo)/(hi-lo);
      const b=node('div',null,'response-band');
      const title=node('div',null,'b-title');
      title.append(node('b',hz(a.hz)),node('span','Nearest limit · '+(a.head*1000).toFixed(1)+' mV'));
      const rule=node('div',null,'track');
      for(const [value,role]of [[a.prior,'prior'],[a.peak,'new']]){
        const p=node('i',null,role);
        p.style.left=Math.max(0,Math.min(100,position(value)))+'%';
        p.title=value.toFixed(4)+' V peak';
        rule.appendChild(p);
      }
      const key=node('div',null,'b-key');
      key.append(node('span',lo.toFixed(3)),node('strong',a.peak.toFixed(3)+' V peak'),node('span',hi.toFixed(3)));
      b.append(title,rule,key);
      units.push(b)
    }
    el('response-bands').replaceChildren(...units)
  }
  function render(){
    const r=d.rows[Number($s.value)],q=d.modes[Number($m.value)],inc=$u.value,k=$c.value;
    const limit=d.limits[inc],peak=head(r,q,k),reserve=limit-peak;
    const worst=pick(r.shots,v=>draw(q,v,k));
    const low=Math.min(...r.shots.map(v=>v.head));
    const mode=q.right_enabled?'right_on':'right_off';
    const total=d.aggregate[mode][k];
    txt('setup','No. '+r.id+' · '+r.pf+' pF load · '+r.low.toFixed(1)+' Ω and '+r.high.toFixed(1)+' Ω · '+(r.side?'upper':'lower')+' case');
    txt('setting','Selection at '+hz(r.hz)+' · Earlier trim '+r.oldTrim.toFixed(2)+' Ω · Revised trim '+r.trim.toFixed(2)+' Ω · Fitted capacitor '+r.cg.toFixed(2)+' pF');
    txt('head',(low*1000).toFixed(2)+' mV');
    txt('draw',(peak*1000).toFixed(3)+' mA');
    txt('balance',sign(reserve*1000)+' mA');
    el('balance').dataset.sign=reserve>=0?'fit':'miss';
    txt('limit-note','Limit '+(1000*limit).toFixed(3)+' mA');
    txt('worst-tone',hz(worst.hz)+' peak demand');
    txt('batch',q.under[k][inc]+' of 162 fit at this voltage and loss. Across the six '+(q.right_enabled?'right-on':'right-off')+' supply cases, '+total.within[inc]+' of 972 fit.');
    txt('state',channel(q));
    el('state').dataset.test=String(q.right_enabled);
    const fixed=1000*(q.pvcc_A+q.analog_and_protection_A);
    txt('terms',fixed.toFixed(3)+' mA fixed + '+(1000*worst.filter).toFixed(3)+' mA filter + '+
       (1000*(worst.power+q.unmodeled_W)/q.rail_V).toFixed(3)+' mA bridge and added loss + '+
       (1000*q.adjustments_A[k]).toFixed(3)+' mA control adjustment.');
    const rows=[];
    for(const v of r.shots){
      const amps=draw(q,v,k),room=limit-amps;
      const tr=node('tr');
      tr.dataset.case=v.test;tr.dataset.amps=String(amps);tr.dataset.margin=String(v.head);
      const vals=[hz(v.hz),v.prior.toFixed(3),v.peak.toFixed(3),sign((v.head-v.previous)*1000),
        (amps*1000).toFixed(3),sign(1000*room),(v.coil*1000).toFixed(2),(v.copper*1000).toFixed(3)];
      vals.forEach((x,i)=>{
        const cell=node(i?'td':'th',x,i===5?(room<0?'miss':'fit'):'');
        if(!i)cell.scope='row';
        tr.append(cell)
      });
      rows.push(tr)
    }
    el('matches').replaceChildren(...rows);
    bars(r);
    el('replay').dataset.current=[r.id,$m.value,k,inc].join('/')
  }
  function loadWorst(on){
    const entry=d.aggregate[on?'right_on':'right_off'][$c.value];
    $m.value=String(entry.mode);
    $s.value=String(d.rows.findIndex(x=>x.shots.some(y=>y.test===entry.test)));
    render()
  }
  el('least').onclick=()=>{const r=pick(d.rows,z=>-Math.min(...z.shots.map(v=>v.head)));$s.value=String(r.id-1);render()};
  el('highest').onclick=()=>loadWorst(false);
  el('stress').onclick=()=>loadWorst(true);
  for(const e of [$m,$s,$c,$u])e.addEventListener('change',render);
  loadWorst(false)
})();
