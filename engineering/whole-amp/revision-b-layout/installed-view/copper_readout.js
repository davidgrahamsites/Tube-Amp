/* Present one electrical result. Never substitute the probe for an absent operating current. */
window.CopperReadout=(s,selectLayer)=>{
  const {get,show,row,button,unit,meter,status}=AmpUI;
  const probe=s.item.probe,op=s.item.cases[s.load],test=s.test;
  const watts=test?probe.watts:op.W80,amps=test?probe.calculation_A:op.A;
  const input=test?probe.source:op.flow.anchor;
  const targets=test?{[probe.sink]:amps}:op.flow.sinks_A;
  s.mark=new Map();
  const split=name=>name.split("+").map(k=>k.trim());
  split(input).forEach(k=>s.mark.set(k,false));
  for(const name of Object.keys(targets))split(name).forEach(k=>s.mark.set(k,true));
  const title=test?"Test current":op.model==="port"?"Reference RMS current":"Path RMS current";
  show("ampTitle",title);
  show("amps",unit(amps,"A"));
  show("loss",unit(watts,"W"));
  show("hole",unit(test?probe.hole_W:op.hole_W80,"W"));
  show("ohms",Number(probe.mohm.toPrecision(5))+" mΩ");
  show("vname",s.board.name+"  /  "+s.key+"  /  "+(s.layer<0?"All layers":s.board.layers[s.layer]));
  show("vsource",s.board.hash.slice(0,12)+"  ·  "+probe.grid_mm+" mm solve");
  show("peak",s.grid?unit(s.grid.peak,"W")+" peak per tile":"No operating map");
  show("layerSum",s.grid?unit(s.grid.total,"W")+" on view":"");
  show("description",test?"Independent resistance probe. The displayed current is a test setting.":op.mode==="sensitivity only"?"This circuit lacks a supported operating current. Select the test view to inspect this path.":"Modeled load. "+op.mode+".");
  status(test?"Test current only":amps===null?"Operating current unavailable":amps===0?"Zero in this model":"Operating estimate",test||amps===null?"warn":"");
  const a=get("terminals"),b=get("layerList");a.replaceChildren();b.replaceChildren();
  const reference=test?amps:op.mode==="charge covariance"?amps:amps===null?null:Object.values(targets).reduce((x,y)=>x+y,0);
  row(a,input+" · reference",unit(reference,"A"));
  for(const [label,amp]of Object.entries(targets)){
    if(label==="R21.2 + R146.2"){
      for(const k of split(label))row(a,k,unit(amp/2,"A"));
    }else row(a,label,unit(amp,"A"));
  }
  const pins=s.board.pins[s.net];
  show("pinCount",pins.length+" pins on this net. "+(pins.length<=12?pins.join("  ·  "):"The table covers only the selected path."));
  show("pair",probe.source+" to "+probe.sink+" at "+unit(probe.calculation_A,"A")+".");
  const levels=s.field?.layers;
  s.board.layers.forEach((name,i)=>{
    const q=levels?.[i];
    const btn=button(name,()=>selectLayer(i));
    btn.setAttribute("aria-pressed",String(i===s.layer));
    const r=row(b,btn,unit(q,"W"));
    if(levels)r.cells[1].append(meter(q,Math.max(...levels)));
  });
  const n=s.totals;
  show("foot",s.board.name+"  ·  "+n.available[s.tag]+" of "+(n.available[s.tag]+n.missing[s.tag])+" modeled paths. "+
    unit(n.copper_W80[s.tag],"W")+" total modeled copper loss at 80 °C. Test probes excluded. "+s.board.hash);
};
