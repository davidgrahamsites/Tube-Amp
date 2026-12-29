/* Keep the selected run, layer, component, and probe in one view. */
(() => {
 "use strict";
 const ui=id=>document.getElementById("ht-"+id), text=(id,v)=>ui(id).textContent=v;
 const holder=document.getElementById("heat-tool"),source=window.T05_HEAT;
 const pcb=window.T05_BOARD, painter=window.CarrierMap;
 const map=ui("map"),base=document.createElement("canvas");
 base.width=map.width;base.height=map.height;
 const gaps=[...holder.querySelectorAll("[data-gap]")];
 const power=(w,n=1)=>(1000*w).toFixed(n)+" mW",temp=z=>z.toFixed(2)+" °C";
 const names={"choke:1":"Original low","choke:2":"Original high","cross:3":"Matched low","cross:4":"Matched high","bound-low":"Revised low","bound-high":"Revised high","idle":"Idle"};
 let group,rec,fields,loadId=0,layer=0,px=64,py=32;
 const locate=(x,y)=>[Math.round(x*2-.5),Math.round(y*2-.5)];
 function inspect(x,y){
  if(!fields)return;
  const [ix,iy]=locate(Math.max(.25,Math.min(107.75,x)),Math.max(.25,Math.min(63.75,y)));
  px=(ix+.5)/2;py=(iy+.5)/2;
  painter.marker(map,base,px,py);
  const n=fields[layer][ix+iy*216];
  const z=n===painter.missing?"Opening":layer<4?temp(n/100)+" peak":
   Math.abs(n)+" µW "+(n>0?"toward back":n<0?"toward front":"net");
  text("probe","X "+px.toFixed(2)+" mm · Y "+py.toFixed(2)+" mm · "+z);
 }
 function populateControls(){
  if(!ui("pop"))return;
  const [r10,r13,r15]=source.values[rec.control];
  const actual={R10:r10,R13:r13,R15:r15};
  for(const opt of ui("part").options){
   if(actual[opt.value])opt.textContent=opt.value+" · "+(actual[opt.value]/1000)+" kΩ";
  }
  text("power",rec.control_mW.toFixed(2)+" mW");
  text("res-a",rec.parts.R10[0].toFixed(2)+" mW · "+temp(rec.parts.R10[1]));
  text("res-b",rec.parts.R13[0].toFixed(2)+" mW · "+temp(rec.parts.R13[1]));
  text("population",rec.control==="B"?source.revision+" control values":"Trial control values on "+source.revision);
 }
 function current(){
  const part=ui("part").value;
  const [w,c]=rec.parts[part];
  text("contact",part+"  ·  "+w.toFixed(w<1?3:2)+" mW assigned  ·  "+temp(c)+" at pads");
  text("note",part==="U2"?"U2 uses the center solder opening. Its silicon temperature remains unknown.":
    "The part reading uses the hottest modeled cell under its pads. A zero only means the model assigns no separate heat there.");
 }
 function draw(){
  if(!fields)return;
  layer=+ui("layer").value;
  const isFlow=layer>3;
  ui("range").disabled=isFlow;
  const flags={fixed:ui("range").value==="fixed",wire:ui("wire").checked,labels:ui("id").checked,part:ui("part").value};
  const key=painter.draw(base,pcb,rec,fields,layer,flags);
  text("title",ui("layer").selectedOptions[0].textContent);
  text("environment",source.revision+" · "+group.air+" °C air · "+(isFlow?"Net flow per 0.5 mm cell":"Peak per 0.5 mm cell"));
  ui("ramp").style.background="linear-gradient(90deg,"+key.palette.join(",")+")";
  const mw=(key.ceiling/1000).toFixed(2)+" mW";
  text("min",isFlow?mw+" ↑":key.min+" °C");
  text("max",isFlow?mw+" ↓":key.max+" °C");
  ui("flow").setAttribute("aria-pressed",String(isFlow));
  ui("face").setAttribute("aria-pressed",String(layer===0));
  for(const button of gaps)button.setAttribute("aria-pressed",String(+button.dataset.gap===layer));
  current();inspect(px,py);
  holder.dataset.layer=String(layer);
 }
 function selectLayer(n){ui("layer").value=String(n);draw();}
 function populate(){
  text("peak",temp(rec.peak));text("site",pcb.layers[rec.index]+" · "+rec.xy.map(n=>n.toFixed(1)).join(", ")+" mm");
  text("total",power(rec.watts));text("cu",power(rec.copper,2)+" in copper");
  text("front",power(rec.front));text("back",power(rec.back));
  text("hf",group.h[0]+" W/(m²·K)");text("hb",group.h[1]+" W/(m²·K)");
  for(const [i,button]of gaps.entries()){
   const r=rec.through[i];
   button.querySelector("b").textContent=power(Math.abs(r.net_W))+(r.net_W>=0?" ↓":" ↑");
   button.lastElementChild.textContent="↓ "+power(r.down_W)+"   ↑ "+power(r.up_W);
  }
  ui("receipt").href=(holder.dataset.evidence||"evidence/")+group.file+".json";
  if(!ui("part").length){
   for(const name of Object.keys(rec.parts).sort((u,v)=>u.localeCompare(v,"en",{numeric:true}))){
    ui("part").add(new Option(name+" · "+pcb.parts[name][0],name));
   }
   ui("part").value="U2";
  }
  populateControls();
 }
 async function choose(){
  const ticket=++loadId;
  holder.dataset.loaded="pending";
  fields=null;
  try{
   const key=ui("case").value;
   const item=group.cases[key];
   const planes=await painter.inflate(item.grid);
   if(ticket!==loadId)return;
   rec=item;fields=planes;populate();draw();
   holder.dataset.loaded=group.file+"/"+key;
  }catch(err){holder.dataset.loaded="error";text("title","Unable to open the local map");throw err;}
 }
 function allowed(key){
  return !ui("pop")||group.cases[key].control===ui("pop").value;
 }
 function hottest(){
  const keys=Object.keys(group.cases).filter(allowed);
  return keys.reduce((best,k)=>group.cases[k].peak>group.cases[best].peak?k:best);
 }
 function change(key){
  let previous=key||ui("case").value;
  if(ui("pop")&&previous)previous=previous.slice(0,previous.lastIndexOf("-")+1)+ui("pop").value;
  group=source.groups[ui("foil").value+"-"+ui("air").value];
  ui("case").replaceChildren();
  for(const [k,r]of Object.entries(group.cases)){
   if(!allowed(k))continue;
   const title=r.label||names[r.code]||r.code;
   ui("case").add(new Option(title+" · "+r.carrier+" kHz · "+r.feed+" · "+(r.stress?"stress":"base"),k));
  }
  ui("case").value=group.cases[previous]&&allowed(previous)?previous:hottest();
  choose();
 }
 function reveal(){
  const area=map.parentElement;
  area.scrollLeft=holder.dataset.zoom==="yes"?Math.max(0,px*map.clientWidth/108-area.clientWidth/2):0;
 }
 ui("zoom").onclick=()=>{
  const enlarged=holder.dataset.zoom!=="yes";
  holder.dataset.zoom=enlarged?"yes":"no";
  ui("zoom").setAttribute("aria-pressed",String(enlarged));
  text("zoom",enlarged?"Fit board":"Enlarge");
  reveal();
 };
 function focus(ref){
  ui("part").value=ref;
  [,px,py]=pcb.parts[ref];draw();reveal();
 }
 for(const key of ["foil","air"])ui(key).onchange=()=>change();
 if(ui("pop"))ui("pop").onchange=()=>change();
 ui("case").onchange=choose;
 ui("hot").onclick=()=>{ui("layer").value="0";focus("U2");change(hottest());};
 ui("idle").onclick=()=>{
  const id=Object.keys(group.cases).find(k=>allowed(k)&&group.cases[k].code==="idle"&&!group.cases[k].stress);
  if(id)change(id);
 };
 ui("part").onchange=()=>focus(ui("part").value);
 for(const key of ["layer","range","id","wire"])ui(key).onchange=draw;
 ui("face").onclick=()=>selectLayer(0);ui("flow").onclick=()=>selectLayer(4);
 for(const gap of gaps)gap.onclick=()=>selectLayer(gap.dataset.gap);
 function point(e){
  const b=map.getBoundingClientRect();inspect((e.clientX-b.left)*108/b.width,(e.clientY-b.top)*64/b.height);
 }
 map.onpointerdown=point;
 map.onpointermove=e=>{if(e.pointerType==="mouse"&&e.buttons===1)point(e);};
 map.onkeydown=e=>{
  const move={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowLeft:[-1,0],ArrowRight:[1,0]}[e.key];
  if(!move)return;
  e.preventDefault();const d=e.shiftKey?5:.5;inspect(px+move[0]*d,py+move[1]*d);
 };
 if(!source||!pcb||source.board!==pcb.board||source.release||source.hardware_verified){
  text("title","The board and heat data differ");throw Error("Board heat identity mismatch");
 }
 change();
})();
