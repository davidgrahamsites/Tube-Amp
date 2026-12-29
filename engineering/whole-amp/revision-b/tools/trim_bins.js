/* This reader never operates an instrument or writes a project file. */
(function(){
  "use strict";
  const el=k=>document.getElementById(k);
  const field=el("measure"),result=el("bin-result"),save=el("export");
  function add(root,type,text){
    const node=document.createElement(type);
    if(text!=null)node.textContent=text;
    root.appendChild(node);
    return node;
  }
  function read(){
    const r=trimBins.evaluate(field.value);
    save.disabled=true;
    result.replaceChildren();
    if(r.error){
      add(result,"p",r.error);
      return;
    }
    save.disabled=false;
    add(result,"strong",r.trialSetAvailable?"1,470 pF and 820 pF candidates found.":"Hold. No complete 1,470 pF and 820 pF set.");
    add(result,"p","Screened "+r.count+" readings. Outside the ±1% part check including error — "+(r.excluded.join(", ")||"none")+".");
    for(const [title,o] of [["1,470 pF trial",r.trial],["820 pF reference",r.shunt],["1,500 pF comparison",r.baseline]]){
      add(result,"h3",title);
      add(result,"p",o.inside+" of "+o.tested+" combinations inside the initial ±0.25% band.");
      if(!o.inside)continue;
      const table=add(result,"table"),header=add(add(table,"thead"),"tr");
      for(const label of ["Sample ID","Measured range in pF","Margin in pF"])add(header,"th",label);
      const body=add(table,"tbody");
      for(const v of o.top){
        const row=add(body,"tr");
        add(row,"td",v.ids.join(" + "));
        add(row,"td",v.bounds_pF.join(" to "));
        add(row,"td",String(v.remaining_pF));
      }
    }
    add(result,"p","At most six choices per target. Candidate pairs can share a part. Recheck the assembled pair. No winding, bridge or hardware approval.");
  }
  field.addEventListener("input",read);
  el("clear").addEventListener("click",()=>{field.value="";read();field.focus()});
  save.addEventListener("click",()=>{
    const r=trimBins.evaluate(field.value);
    if(r.error)return;
    const utc=new Date().toISOString();
    const output={schema:"Renegade-timing-selection-1",savedUTC:utc,readings_pF:field.value,selection:r,hardwareApproved:false};
    const url=URL.createObjectURL(new Blob([JSON.stringify(output,null,2)+"\n"],{type:"application/json"}));
    const a=document.createElement("a");
    a.href=url;a.download="J4-capacitors-"+utc.replace(/[:.]/g,"-")+".json";a.click();
    setTimeout(()=>URL.revokeObjectURL(url),1500);
  });
  read();
})();
