/* Inspect individual land temperatures and the matches behind the selected thermal field. */
window.HeatReadout=(()=>{
  "use strict";
  const {show,get,val,row,unit,button}=AmpUI;
  const temp=v=>v==null?"Unavailable":v.toFixed(2)+" °C";
  const gap=v=>(v>0?"+":"")+v.toFixed(2)+" K";
  const diff=(a,b)=>gap(a-b);
  const abs=(v,u="W")=>unit(v,u,4);
  function simple(id,lines){
    const t=get(id);t.replaceChildren();
    for(const line of lines)row(t,...line);
  }
  function layers(s) {
    const f=s.flow;
    simple("heatLayers",f.gap_to_next_foil.map((x,i)=>{
      const l=s.board.layers;
      return [l[i]+" → "+l[i+1],abs(x.forward_W),abs(x.reverse_W),abs(x.net_W)];
    }));
  }
  function readings(s,choose) {
    const k=s.part,code=s.tag,map=s.entry,face=map.board[code][s.face];
    const ref=s.board.parts[k],v=map.land[k],d=s.data.inputs[map.tag][k];
    const org=map.before[k],body=map.bodies[k];
    const place=map.balance.junction_C[k];
    const checks=s.data.entries.filter(x=>x.tag===map.tag&&x.mode===map.mode);
    const coarse=checks.find(x=>x.h===1&&x.state==="nominal");
    const blocked=d.W==null||d.type==="open";
    const landDiff=coarse?v.peak_C-coarse.land[k].peak_C:null;
    const delta=v.peak_C-org;
    const reversed=coarse&&delta*(coarse.land[k].peak_C-coarse.before[k])<0;
    show("facePeak",temp(face.peak_C));show("padPeak",temp(v.peak_C));
    show("bodyTitle",place!=null?"Junction estimate":body?"Body estimate":"Part loss");
    show("bodyPeak",place!=null?temp(place):body?temp(body.body_C):blocked?"Open":abs(d.W));
    show("dT",gap(delta));
    show("partTitle",k+" · "+ref.sheet);
    simple("partTable",[
      ["Land mean",temp(v.mean_C)],["Earlier land peak",temp(org)],
      ["0.5 mm minus 1 mm",landDiff==null?"No match":gap(landDiff)],
      ["Assigned current",d.A==null?"Unknown":abs(d.A,"A")],
      ["Local source",blocked?"Open":abs(d.W)],["Input type",String(d.type).replaceAll("_"," ")],
      ...(body?[["Body",temp(body.body_C)],["Body to air",abs(body.to_air_W)],...(body.to_pad_W||[]).map((x,i)=>["Body to pad "+(i+1),abs(x)])]:[]),
      ...(k==="C141"?[["Separate board probe",temp(map.plate.probe_C)],["Heat received",abs(map.plate.received_W)]]:[])
    ]);
    show("sourceNote",d.note||"Check the original part record.");
    show("gridNote",reversed?"The layout ranking changes with grid size. Treat the direction as unresolved.":
      landDiff!==null&&Math.abs(landDiff)>Math.abs(delta)?"The grid change exceeds this layout difference. Use caution.":"");
    const byPart=Object.keys(s.board.parts).sort((a,b)=>map.land[b].peak_C-map.land[a].peak_C);
    simple("hotTable",byPart.slice(0,7).map(q=>[button(q,()=>choose(q,true)),
      temp(map.land[q].peak_C),diff(map.land[q].peak_C,map.before[q])]));
    simple("meshTable",checks.map(r=>[r.h+" mm · "+r.state,temp(r.land[k].peak_C),
          diff(r.land[k].peak_C,r.before[k]),temp(r.board[code].peak_C)]));
    layers(s);
    const {watts:w,circuit:c,condition:a}=map;
    const unknown=Object.values(s.data.inputs[map.tag]).filter(p=>p.type==="open").length;
    simple("lossTable",[
      ["Part inputs",abs(w.device)],["Copper at 80 °C",abs(w.copper_80)],["Copper at local temperature",abs(w.copper_local)],
      ["Total heat in",abs(w.net_in)],["Total heat out",abs(w.net_out)],["Balance error",abs(Math.abs(map.error))],
      ["Unresolved parts",String(unknown)+" of 435"]
    ]);
    simple("faceTable",[
      ["Air",temp(a.air)],["Front face peak",temp(map.board[code].front.peak_C)],
      ["Back face peak",temp(map.board[code].back.peak_C)],["All layers",temp(map.board[code].peak_C)],
      ["Mean on this face",temp(face.mean_C)],["95th percentile",temp(face.p95_C)],
      ["Peak flow arrow",abs(s.flow.peak_W)]
    ]);
    const [px,py]=s.field.xy;
    show("vname",s.board.name+" · "+(s.face==="front"?"Front":"Back")+" · peak at "+px.toFixed(2)+", "+py.toFixed(2)+" mm");
    show("vsource",s.board.hash.slice(0,12)+"   /   "+map.tag+"   /   0.5 mm");
    show("foot",map.file+" · "+map.digest.slice(0,16)+" · "+c.mode.replaceAll("_"," ")+
      " · "+c.line_V+" V · "+c.amplifier+" · "+c.steps+" steps · "+abs(c.output_W)+" output · "+
      a.convection+" W/(m²·K) convection · "+a.exchange+" W/(m²·K) exchange");
    const [low,top]=HeatDrawing.range(s);
    show("low",low+" °C");show("high",top+" °C"+(face.peak_C>top?" and above":""));
    show("ceiling",face.peak_C>top?"Color stops at "+top+" °C. Read peaks above the scale.":"");
  }
  return {readings,temp};
})();
