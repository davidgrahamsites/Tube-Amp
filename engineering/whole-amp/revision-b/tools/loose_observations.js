/* Display the owner's readings. Do not mark a check, choose a winding or replace typed data. */
'use strict';
(()=>{
  const q=window.MATR0206_READINGS;
  const get=id=>document.getElementById(id),b=q.bench,c=q.calculation;
  const rows=[
    ['Shorted probes',b.probes_ohm.toFixed(1)+' Ω','FB-402 · 200 Ω range'],
    ['B+ to P1',b.p1_ohm.join('–')+' Ω','FB-407 · upper contacts'],
    ['B+ to P2',b.p2_ohm+' Ω','FB-408 · upper contacts'],
    ['P1 to P2',b.series_ohm+' Ω','FB-398 · earlier 2 kΩ reading'],
    ['0 to 8 Ω',b.low_ohm+' Ω','FB-410 · about '+c.low_ohm+' Ω after lead correction'],
    ['0 to 4 Ω',b.first_ohm.join('–')+' Ω','FB-411 · raw'],
    ['4 to 8 Ω',b.second_ohm+' Ω','FB-414 · repeat after correction'],
    ['0 to B+','Display 1','FB-413 · 20 MΩ range. No insulation rating.'],
    ['Load resistors',b.resistors_kohm.join(' and ')+' kΩ','FB-416 and FB-417 · separate parts on 200 kΩ']
  ];
  if(b.parallel_kohm!==null)rows.push(['Parallel load',b.parallel_kohm+' kΩ','FB-418 · measured away from the transformer.']);
  rows.push(['Capacitor markings',b.capacitor_mark.join(' / '),'FB-419 · original lettering. Part identity open.']);
  const e=q.meter_trial;
  rows.push(['Empty Cx socket',b.empty_socket_nf.toFixed(2)+' nF','FB-421 · 20 nF range. No correction applied.']);
  for(const a of b.capacitor_trials){
    const tr=get('batch').insertRow();
    const show=xs=>xs.map(v=>v.toFixed(2)).join(a.label==='C1'?' and ':' to ')+' nF';
    for(let v of [a.label,show(a.raw_nF),show(a.if_additive_nF),a.events.map(n=>'FB-'+n).join(' and ')])tr.insertCell().textContent=v
  }
  for(let row of rows){
    let tr=get('observed').insertRow();
    for(let text of row)tr.insertCell().textContent=text
  }
  get('observed-load').textContent=c.predicted_kohm.toFixed(3)+' kΩ';
  get('observed-gap').textContent=c.gap_ohm.toFixed(1)+' Ω';
  for(const [k,units,digits] of [['p1_ohm','Ω',4],['p2_ohm','Ω',4],['parallel_kohm','kΩ',4],['cap_nF','nF',5],['physical_difference_ohm','Ω',4]]){
    get('estimate-'+k).textContent=e[k].map(v=>v.toFixed(digits)).join(' to ')+' '+units
  }
  const forecast=window.MATR0206_COMPARISON;
  const fmt=xs=>xs.map(i=>(i*.1).toFixed(4)).join(' to ')+' V';
  if(forecast.load_kohm===b.parallel_kohm&&forecast.measured_gain===null&&!forecast.hardware_verified){
    for(const [hz,values] of Object.entries(forecast.results)){
      const tr=get('expected').insertRow();
      for(const v of [Number(hz)/1000+' kHz',fmt(values.c4_indication),fmt(values.c4_if_additive),fmt(values.indicated_R_nominal_C),fmt(values.indicated_R_5pct_C)]){
        tr.insertCell().textContent=v
      }
    }
  }
  function apply(){
    const form=get('rig');
    let entries={sample:b.sample,meter:b.meter,p1:String(b.p1_ohm[1]),p2:String(b.p2_ohm)};
    if(b.parallel_kohm!==null){entries.load=String(b.parallel_kohm);entries.kind='parallel'}
    const values=Array.from(form.elements).filter(n=>n.name);
    const note=get('draft-note');
    if(values.some(n=>n.type==='checkbox'?n.checked:n.value.trim().length>0)){
      note.textContent='Current entries preserved. Open a blank worksheet to start from these readings.';return
    }
    for(let [k,t] of Object.entries(entries))form.elements.namedItem(k).value=t;
    form.elements.namedItem('sample').dispatchEvent(new Event('input',{bubbles:true}));
    note.textContent='Entered the upper P1 reading and the P2 reading. Keep the full P1 range in the error allowance. All confirmations remain open.'
  }
  get('reported-use').addEventListener('click',apply);
  if(location.hash==='#reported')get('reported').open=true
})();
