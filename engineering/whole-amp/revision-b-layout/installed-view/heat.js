/* Select a solved thermal map and exact comparisons. Never interpolate across cooling or board variants. */
(()=>{
  "use strict";
  const {get,val,show,unit,status,options}=AmpUI;
  const labels={"102":"132 V Clean","134":"198 V Clean","187":"108 V Clean","251":"120 V Clean","315":"220 V Clean, hotter supply","325":"220 V Clean","379":"235.4 V Clean","443":"242 V Clean, hotter supply","453":"242 V Clean","102-quiet-64":"132 V quiet","102-half-64":"132 V half Clean","102-drive-64":"132 V Drive","325-quiet-64":"220 V quiet","325-half-64":"220 V half Clean","325-clean-64":"220 V Clean, coarse","325-drive-64":"220 V Drive","325-drive-128":"220 V Drive, fine","453-quiet-64":"242 V quiet","453-half-64":"242 V half Clean","453-drive-64":"242 V Drive","325-fine":"220 V Clean, fine","0-quiet-64":"132 V quiet, idle supply","272-quiet-64":"220 V quiet, idle supply","400-quiet-64":"242 V quiet, idle supply"};
  const sources={mated:window.matedHeat,film:window.filmHeat,return:window.returnHeat,ladder:window.ladderHeat,direct:window.directHeat,audio:window.audioHeat};
  const titles={mated:"Combined boards",film:"Film bank",return:"First return",ladder:"Wide divider",direct:"Direct return",audio:"Direct return and wider +15 V"};
  const defaults={power:"C30",main:"R21",reverb:"R642"};
  const h=HeatDrawing;
  const s={arrows:true,outlines:false,scale:"fixed"};
  const ck=get("map");
  const panel=new AmpViewport(ck,(c,z)=>h.paint(s,c,z),(x,y)=>show("cursor",h.inspect(s,x,y)),(x,y)=>{
    if(!s.image)return;
    const k=h.nearest(s,x,y);
    if(k)selectPart(k,false);
  });
  function partList(name){
    const items=Object.keys(s.board.parts);
    const level=k=>s.entry.land[k].peak_C;
    items.sort((a,b)=>val("sort")==="peak"&&level(a)!==level(b)?level(b)-level(a):
      a.localeCompare(b,"en",{numeric:true}));
    return options("part",items.map(k=>[k,k+" · "+level(k).toFixed(1)+" °C"]),name);
  }
  function selectPart(k,fit){
    if(!s.image||!(k in s.board.parts))return;
    s.part=k;
    get("part").value=k;
    HeatReadout.readings(s,selectPart);
    if(fit){
      const [x,y,r,t]=s.board.parts[k].box;
      panel.fit([x-10,y-10,r+10,t+10]);
    }else panel.refresh();
  }
  const toggles={arrows:"arrows",outlines:"outlines"};
  for(const [id,key] of Object.entries(toggles))get(id).addEventListener("click",()=>{
    s[key]=!s[key];get(id).setAttribute("aria-pressed",String(s[key]));panel.refresh();
  });
  get("sort").addEventListener("change",()=>{if(s.image)partList(s.part)});
  get("part").addEventListener("change",()=>selectPart(val("part"),false));
  get("focus").addEventListener("click",()=>selectPart(s.part,true));
  get("peakFit").addEventListener("click",()=>{
    if(!s.image)return;
    const [x,y]=s.field.xy;
    panel.fit([x-26,y-20,x+26,y+20]);
  });
  let request=0;
  async function display(fit=false){
    const token=++request;
    const data=sources[val("version")],tag=val("board"),mode=val("cool"),face=val("face");
    const code=val("load");
    const entry=data.entries.find(x=>x.tag===code&&x.mode===mode&&x.fields);
    if(!entry)throw Error("No matching field");
    const field=entry.fields[tag][face],board=data.boards[tag];
    const range=val("range"),flow=entry.flow[tag];
    get("view").dataset.ready="pending";
    status("Reading 0.5 mm grid…");
    const grid=await AmpFields.heat(field);
    if(token!==request)return;
    const keep=tag===s.tag&&s.part in board.parts;
    Object.assign(s,{entry,tag,board,field,data,flow,face,scale:range,grid,width:field.w/2,height:field.h/2});
    h.raster(s);
    const part=partList(keep?s.part:defaults[tag]);
    selectPart(part,false);
    const frame=[0,0,s.width,s.height];
    if(fit||!panel.box)panel.focus(frame);
    else {panel.board=frame;panel.refresh()}
    show("cursor","Point to a cell for temperature and flow. Select a pad to read the part.");
    status(mode==="shielded"?"Restricted cooling · 70 °C air":"Target cooling · 70 °C air",mode==="shielded"?"warn":"");
    get("view").dataset.ready=[data.set,tag,code,mode,face,range].join("/");
  }
  function fail(e){
    s.image=null;panel.refresh();
    status(e.message,"error");get("view").dataset.ready="error";
    console.error(e);
  }
  function configure(reset){
    const data=sources[val("version")];
    if(!data||data.release||data.hardware_verified||data.operation_authorized)throw Error("Unexpected review file");
    const sets=data.entries.filter(x=>x.fields);
    const keys=new Set(sets.map(x=>x.tag));
    const code=options("load",data.order.filter(k=>keys.has(k)).map(k=>[k,labels[k]]),val("load")||"102-drive-64");
    const modes=new Set(sets.filter(x=>x.tag===code).map(x=>x.mode));
    options("cool",[["target","Target"],["shielded","Restricted"]].filter(([k])=>modes.has(k)));
    display(reset).catch(fail);
  }
  options("version",Object.keys(sources).filter(k=>sources[k]).map(k=>[k,titles[k]]));
  for(const id of ["load","version","board","face","range","cool"]){
    get(id).addEventListener("change",()=>configure(id==="board"||id==="version"));
  }
  const query=new URLSearchParams(location.search);
  for(const id of ["version","board","face","range"]){
    const item=get(id);
    if([...item.options].some(x=>x.value===query.get(id)))item.value=query.get(id);
  }
  configure(true);
})();
