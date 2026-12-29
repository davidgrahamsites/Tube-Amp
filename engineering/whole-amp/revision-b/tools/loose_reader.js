/* Bind the separate Rigol reading record. Never connect to hardware or upload data. */
(function () {
  "use strict";
  const get=id=>document.getElementById(id);
  const form=get("rig"), note=get("decision"), bar=get("result");
  const boxes=[...form.elements].filter(e=>e.name);
  const fields=new Map(boxes.map(e=>[e.name,e]));
  const units={resistance:"ohm",load:"kilohm",a:"mV RMS",b:"mV RMS",y:"V RMS",U:"absolute error in same units"};
  const state=()=>Object.fromEntries(boxes.map(e=>[e.name,e.type==="checkbox"?e.checked:e.value.trim()]));
  const checks=["loose","fitted","ground","pair","differential","steady"];
  function render(event) {
    const changed=event?.target.name;
    if (changed) {
      const i=boxes.findIndex(e=>e.name===changed);
      for (const k of checks) if (boxes.indexOf(fields.get(k))>i) fields.get(k).checked=false;
      get("saved").textContent="";
    }
    const r=state(), s=looseRecord.evaluate(r);
    note.textContent=s.message;
    get("progress").textContent=s.valid?"Reading interval ready":"Hold at "+s.step;
    bar.dataset.ready=String(s.valid);
    get("chosen").textContent=s.end || "Open";
    get("span").textContent=s.valid?(Math.floor(s.range[0]*10000)/10000).toFixed(4)+" to "+(Math.ceil(s.range[1]*10000)/10000).toFixed(4)+" V/V":"Open";
    get("raw").textContent=s.ratios?"Raw ratios "+s.ratios.map(x=>x.toFixed(5)).join(" and ")+" V/V. Input change "+s.drift_mV.toFixed(4)+" mV.":"";
    get("save").disabled=!boxes.some(e=>e.type!=="checkbox" && e.value.trim());
    return s;
  }
  form.addEventListener("input",render);
  form.addEventListener("submit",e=>e.preventDefault());
  get("save").addEventListener("click",()=>{
    const time=new Date().toISOString();
    const report={schema:"Renegade-MATR0206-Rigol-1",recordCreatedUTC:time,
      units,
      method:"1 kHz input 8 to 0, simultaneous P minus B, repeat input. Ground clips at 0.",
      readings:state(),result:render(),hardwareApproved:false};
    const url=URL.createObjectURL(new Blob([JSON.stringify(report,null,2)+"\n"],{type:"application/json"}));
    const a=document.createElement("a");
    a.href=url;
    a.download="MATR0206-"+time.replace(/[:.]/g,"-")+".json";
    a.click();
    get("saved").textContent="Download requested. Keep the raw traces with the record.";
    setTimeout(()=>URL.revokeObjectURL(url),1500);
  });
  get("import").addEventListener("change",async e=>{
    const file=e.target.files[0];
    if (!file) return;
    try {
      if (file.size>32768) throw Error();
      const legacy=JSON.parse(await file.text());
      if (legacy.schema!=="Renegade-MATR0206-Rigol-1") throw Error();
      if (!legacy.units || Object.entries(units).some(([k,t])=>legacy.units[k]!==t)) throw Error();
      const v=legacy.readings;
      if (!v || Object.keys(v).length!==boxes.length) throw Error();
      for (const box of boxes) {
        const item=v[box.name];
        if (box.type==="checkbox") { if(typeof item!=="boolean") throw Error(); }
        else if (typeof item!=="string" || item.length>250 || /[\r\n]/.test(item)) throw Error();
        else if(box.tagName==="SELECT" && !Array.from(box.options).some(t=>t.value===item)) throw Error();
      }
      if (boxes.some(b=>b.type==="checkbox"?b.checked:b.value.trim()) && !window.confirm("Replace the current entries with the selected record? Save unsaved readings first.")) return;
      for (const b of boxes) {
        if (b.type==="checkbox") b.checked=false;
        else b.value=v[b.name];
      }
      render();
      get("saved").textContent="Loaded a local draft. Confirm each check again. The saved result has no authority.";
    } catch {
      get("saved").textContent="Cannot use this record. Current entries are unchanged.";
    } finally { e.target.value=""; }
  });
  render();
})();
