window.AmpUI=(()=>{
  "use strict";
  const get=id=>document.getElementById(id);
  const show=(id,v)=>{get(id).textContent=v};
  function options(id,pairs,which) {
    const item=get(id);
    const saved=String(which??item.value);
    item.replaceChildren(...pairs.map(([k,v])=>new Option(v,k)));
    item.value=pairs.some(([k])=>String(k)===saved)?saved:pairs[0][0];
    return item.value;
  }
  function row(target,...cells){
    const el=target.insertRow();
    for(const c of cells){
      const td=el.insertCell();
      if(c instanceof Node)td.append(c);else td.textContent=c;
    }
    return el;
  }
  function button(name,fn){
    const b=document.createElement("button");
    b.type="button";b.textContent=name;
    b.addEventListener("click",fn);return b;
  }
  const val=id=>get(id).value;
  function unit(q,u,digits=4){
    if(q===null||q===undefined)return "Unavailable";
    if(q===0)return "0 "+u;
    const a=Math.abs(q);
    for(const [scale,f] of [[1,""],[1e-3,"m"],[1e-6,"µ"],[1e-9,"n"],[1e-12,"p"]]){
      if(a>=scale*.99995)return Number((q/scale).toPrecision(digits))+" "+f+u;
    }
    return q.toExponential(2)+" "+u;
  }
  function meter(q,peak){
    const outer=document.createElement("span");
    outer.className="meter";
    const inner=outer.appendChild(document.createElement("i"));
    inner.style.width=(peak>0?Math.min(100,100*q/peak):0)+"%";
    return outer;
  }
  function status(text,style=""){
    get("signalStatus").className=style;
    show("signalStatus",text);
  }
  const ramp=[[25,116,153],[50,206,228],[255,229,166],[255,147,61],[240,72,53]];
  function color(t){
    const z=Math.max(0,Math.min(4,t*4)),j=Math.min(3,Math.floor(z));
    return ramp[j].map((v,k)=>Math.round(v+(ramp[j+1][k]-v)*(z-j)));
  }
  return {get,show,options,row,button,val,unit,meter,status,color};
})();
