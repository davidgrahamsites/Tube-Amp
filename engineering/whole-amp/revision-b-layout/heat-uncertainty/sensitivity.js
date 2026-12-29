/* Report one source or one saved example. Keep the solder pad and semiconductor outputs separate. */
(()=>{
  "use strict";
  const {get,show,options,val,row}=AmpUI;
  const d=RiseInputs;
  const shape={target:"Target",shielded:"Restricted"};
  const group={ripple:"Bypass ripple",bridge:"Supply ripple",feed:"Feed",wet:"Wet signal",park:"Parked input",edge:"Switch transition"};
  function choice(t){
    const kind=group[t.kind],ref=t.name;
    if(t.kind==="ripple")return kind+" · "+t.hz+" Hz · "+ref;
    if(t.kind==="bridge")return kind+" · "+t.line_V+" V · "+ref;
    return kind+" · "+ref;
  }
  const nf=(x,n=4)=>Number(x.toPrecision(n)).toString();
  const sorted=Object.keys(d.ports).sort((a,b)=>a.localeCompare(b,"en",{numeric:true}));
  options("source",sorted.map(k=>[k,k+" · "+d.ports[k].board]),"R642");
  options("test",Object.values(d.trials).sort((a,b)=>a.name.localeCompare(b.name,"en",{numeric:true})).map(t=>[t.name,choice(t)]),"ripple-5");
  function update(){
    const k=val("source"),s=d.ports[k],amount=get("milliwatts").valueAsNumber;
    const trial=d.trials[val("test")];
    const valid=amount>=0&&amount<=100;
    const tab=get("coeff"),exam=get("cases");
    tab.replaceChildren();exam.replaceChildren();
    show("description",s.mpn+" · "+group[s.source]+" · X "+s.origin[0].toFixed(2)+" mm · Y "+s.origin[1].toFixed(2)+" mm");
    for(const v of d.cases) {
      const q=v.units[k],type=shape[v.mode]+" · "+v.step_mm+" mm";
      row(tab,type,q.initial_C.toFixed(2)+" °C",q.direct_K_W.toFixed(3),nf(q.additional_mW_per_K,5),
        valid?nf(.001*amount*q.direct_K_W,5)+" K":"Check input");
      const last=v.trials.find(t=>t.tag===trial.name);
      row(exam,type,last.high,nf(1000*last.rise_K,5),last.chip,nf(1000*last.chip_rise_K,5));
    }
    const src=Object.entries(trial.watts).sort((a,b)=>b[1]-a[1]);
    const meta=trial.kind==="bridge"?" · film "+trial.film_ohm+" Ω · can "+trial.can_ohm+" Ω":
      trial.kind==="ripple"?" · "+trial.volts_rms*1000+" mV RMS":"";
    show("testInfo",choice(trial)+meta+" · total "+nf(1000*trial.total_W,5)+" mW · largest input "+src[0][0]);
    show("signalStatus",valid?"Single source · example only":"Enter 0 to 100 mW.");
    get("signalStatus").className=valid?"":"warn";
    get("view").dataset.ready="yes";
  }
  get("source").addEventListener("change",update);
  get("test").addEventListener("change",update);
  get("milliwatts").addEventListener("input",update);
  update();
})();
