/* Compare frozen circuits with the same rail current equation as case_budget.py. */
(() => {
  'use strict';
  const d = window.ORIGINAL_AUDIO;
  const find = id => document.getElementById(id);
  const set = (id,value) => { find(id).textContent=value; };
  const tone = x => ({20:'20 Hz',1000:'1 kHz',20000:'20 kHz'})[x];
  const spec = find('specimen'), scenario = find('scenario'), gain = find('allowance');
  const scenarioText = q => q.rail_V.toFixed(1)+' V · right '+(q.right_enabled?'on':'off')+' · '+Math.round(q.unmodeled_W*1000)+' mW';
  d.rows.forEach((r,i) => spec.add(new Option(String(r.id).padStart(2,'0')+' · '+tone(r.anchor)+' · '+r.pf+' pF · '+r.low.toFixed(1)+' Ω · '+(r.side?'upper':'lower'),i)));
  d.modes.forEach((r,i) => scenario.add(new Option(scenarioText(r),i)));
  function refresh() {
    const r=d.rows[spec.selectedIndex],q=d.modes[scenario.selectedIndex],limit=d.limits[gain.value];
    set('selected',tone(r.anchor)+' selection · '+r.pf+' pF · '+r.low.toFixed(1)+' Ω and '+r.high.toFixed(1)+' Ω');
    set('fixed',r.trim.toFixed(2)+' Ω trim · '+r.cg.toFixed(2)+' pF installed · '+(limit*1000).toFixed(3)+' mA available');
    const body=find('tone-rows');
    body.replaceChildren();
    let high=0,miss=0;
    for (const [f,level,margin,input,watts,coil,rms] of r.shots) {
      const amps=q.pvcc_A+q.analog_and_protection_A+input+(watts+q.unmodeled_W)/q.rail_V;
      high=Math.max(high,amps);
      if (amps>limit) miss++;
      const tr=document.createElement('tr');
      tr.dataset.amps=String(amps);
      tr.dataset.margin=String(margin);
      const values=[tone(f),level.toFixed(3),(1000*margin).toFixed(1),(1000*amps).toFixed(3),
        ((limit-amps)*1000).toFixed(3),(coil*1000).toFixed(1)];
      values.forEach((value,index) => {
        const cell=document.createElement(index?'td':'th');
        if(!index)cell.scope='row';
        if(index===4)cell.className=amps>limit?'hot':'ok';
        cell.textContent=value;
        tr.appendChild(cell);
      });
      body.appendChild(tr);
    }
    const msg=find('verdict');
    msg.className=miss?'short':'fits';
    msg.textContent=miss?miss+' of 3 tones exceed the allowance. The largest shortage is '+((high-limit)*1000).toFixed(3)+' mA.':
      'All 3 tones fit this allowance. The smallest reserve is '+((limit-high)*1000).toFixed(3)+' mA.';
    set('batch',q.under[gain.value]+' of 162 responses fit this same current limit.');
  }
  function reset(kind) {
    spec.selectedIndex=kind==='min'?1:18;
    scenario.selectedIndex=3;
    gain.value='30';
    refresh();
  }
  [spec,scenario,gain].forEach(e => e.addEventListener('change',refresh));
  find('peak-current').addEventListener('click',() => reset('peak'));
  find('least-margin').addEventListener('click',() => reset('min'));
  reset('peak');
})();
