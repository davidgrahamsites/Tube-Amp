/* Select capacitors for the two named trials. All comparisons use 0.0001 pF units. */
(function(root){
  "use strict";
  const scale=10000;
  const targets=[1000,470,820,1500];
  function number(s){
    if(!/^(?:\d{1,5}(?:\.\d{0,4})?|\.\d{1,4})$/.test(s))return 0;
    const [a,b=""]=s.split(".");
    return Number(a)*scale+Number(b.padEnd(4,"0"));
  }
  function evaluate(input){
    const rows=[],ids=new Set();
    const stop=error=>({error,release:false});
    if(typeof input!=="string" || !input.trim())return stop("Enter the measured values and the absolute errors in pF.");
    if(input.length>16384)return stop("Use at most 200 readings per group.");
    for(const [i,line] of input.split(/\r?\n/).entries()){
      if(!line.trim())continue;
      const cells=line.split(",").map(v=>v.trim());
      const [id,nom,val,err]=cells;
      if(cells.length!==4||!/^[A-Za-z0-9][A-Za-z0-9_.-]{0,31}$/.test(id))
        return stop("Check the four fields and sample ID on line "+(i+1)+".");
      if(ids.has(id.toUpperCase()))return stop("Use each sample ID once. Check line "+(i+1)+".");
      const p=number(val),u=number(err);
      if(!targets.some(k=>String(k)===nom)||!u||!(p>u))
        return stop("Check the nominal pF, reading and positive error on line "+(i+1)+". Use up to four decimal places.");
      ids.add(id.toUpperCase());
      const marked=Number(nom);
      const inGrade=Math.abs(p-marked*scale)+u<=marked*scale/100;
      rows.push({id,marked,p,u,inGrade});
    }
    if(rows.length>200)return stop("Use at most 200 readings per group.");
    const group=nom=>rows.filter(r=>r.marked===nom && r.inGrade);
    function margin(nom,...parts){
      const value=parts.reduce((s,r)=>s+r.p,0);
      const uncertainty=parts.reduce((s,r)=>s+r.u,0);
      const worst=Math.abs(value-nom*scale)+uncertainty;
      return {ids:parts.map(r=>r.id),nom,pF:value/scale,error_pF:uncertainty/scale,
        bounds_pF:[(value-uncertainty)/scale,(value+uncertainty)/scale],
        remaining_pF:(nom*scale/400-worst)/scale};
    }
    function sorted(entries){
      const ok=entries.filter(k=>k.remaining_pF>=0).sort((a,b)=>b.remaining_pF-a.remaining_pF);
      return {tested:entries.length,inside:ok.length,top:ok.slice(0,6)};
    }
    const pairs=[];
    for(const a of group(1000))for(const b of group(470))pairs.push(margin(1470,a,b));
    const shunt=sorted(group(820).map(x=>margin(820,x)));
    const trial=sorted(pairs),baseline=sorted(group(1500).map(x=>margin(1500,x)));
    return {release:false,count:rows.length,trial,baseline,shunt,excluded:rows.filter(r=>!r.inGrade).map(r=>r.id),
      trialSetAvailable:Boolean(trial.inside && shunt.inside),baselineSetAvailable:Boolean(baseline.inside && shunt.inside)};
  }
  const api={evaluate};
  if(typeof module!=="undefined" && module.exports)module.exports=api;
  else root.trimBins=api;
})(globalThis);
