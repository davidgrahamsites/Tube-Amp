/* Read generated geometry only. Never estimate power in the viewer. */
(() => {
 "use strict";
 const data=window.T05_BOARD, by=id=>document.getElementById(id);
 const svg=by("board-vector"), area=svg.parentNode, pick=by("net-view"), endpoint=by("sink");
 const positive=["OUTPL","LO_P"], negative=["OUTNL","LO_N"];
 const palette=["#42aab9","#57c7c8","#c68151","#438ab4"];
 const revision=data.revision||"T05-A";
 let layer=0,group=data.selected||"PAIR",zoom=1,pad="",sink="",flip=false;
 const options=[["PAIR","Both output legs"],["ALL","All copper"],["BENCH_15V","BENCH_15V"],["GND","GND"]];
 for(const k of Object.keys(data.contacts).sort())if(!options.some(p=>p[0]===k))options.push([k,k]);
 for(const [k,label] of options)pick.add(new Option(label,k));
 function add(parent,tag,attrs){
  const node=document.createElementNS(svg.namespaceURI,tag);
  for(const [n,v]of Object.entries(attrs))node.setAttribute(n,v);
  parent.append(node);return node;
 }
 function shape(tag,attrs,net,ref){
  const tint=group==="PAIR"?(positive.includes(net)?"#ffb563":negative.includes(net)?"#51e5ea":""):
             group===net?"#ffb563":"";
  const node=add(root,tag,{...attrs,"data-net":net,"data-pin":ref||"",class:"target"});
  if(tint){
   node.setAttribute(tag==="line"?"stroke":"fill",tint);
   node.setAttribute("opacity",1);
  }
  if(ref){
   node.setAttribute("stroke",pad===ref?"#fff":"#1f3443");
   node.setAttribute("stroke-width",pad===ref ? .18 : .045);
  }
  add(node,"title",{}).textContent=(ref?ref+" · ":"")+net;
  return node;
 }
 let root;
 function draw(){
  svg.replaceChildren();
  root=add(svg,"g",flip?{transform:"translate(108 0) scale(-1 1)"}:{});
  const copper=group==="ALL"?palette[layer]:["#226074","#1e5d69","#76482e","#275673"][layer];
  add(root,"path",{d:data.edge,fill:"#112d46",stroke:"#819fb7","stroke-width":.1});
  for(const [net,l,d]of data.zones)if(l===layer)shape("path",{d,"fill-rule":"evenodd",fill:copper},net);
  for(const [net,l,x1,y1,x2,y2,w]of data.tracks)if(l===layer)
    shape("line",{x1,y1,x2,y2,stroke:copper,"stroke-width":w,"stroke-linecap":"round"},net);
  for(const [net,ref,stack,,,d]of data.pads)if(stack.includes(layer))
    shape("path",{d,fill:group==="ALL"?"#f7dfbb":"#d3c6b9","fill-rule":"evenodd"},net,ref);
  for(const [net,cx,cy,r,h]of data.vias){
    shape("circle",{cx,cy,r:r/2,fill:"#88b6c4"},net);
    add(root,"circle",{cx,cy,r:h/2,fill:"#08192e","pointer-events":"none"});
  }
  for(const [cx,cy,h]of data.holes)add(root,"circle",{cx,cy,r:h/2,fill:"#08192e","pointer-events":"none"});
  by("board-toggle").disabled=layer===1||layer===2;
  if(!by("board-toggle").disabled && by("board-toggle").checked){
    const ink=add(root,"g",{fill:"none",stroke:"#f7fdff","stroke-linecap":"round","stroke-linejoin":"round","pointer-events":"none"});
    for(const [w,d]of data.legend[layer===0?0:1])add(ink,"path",{d,"stroke-width":w});
  }
  by("legend-p").textContent=group==="PAIR"?"Positive leg":group==="ALL"?"Copper":"Selected net";
  by("legend-p").style.setProperty("--tone",group==="ALL"?palette[layer]:"#ffb563");
  by("legend-n").hidden=group!=="PAIR";
  by("plane-text").textContent=data.layers[layer]+" · "+[70,18,18,70][layer]+" µm · "+(flip?"Back view":"Front view");
  svg.setAttribute("aria-label",revision+" "+by("plane-text").textContent);
  for(const b of by("layers").querySelectorAll("button"))b.setAttribute("aria-pressed",String(+b.dataset.layer===layer));
  pick.value=group;
  info();
 }
 function info(){
  const key=group==="PAIR"?"OUTPL":group==="ALL"?"BENCH_15V":group;
  const pin=pad?pad.split(".")[0]:"";
  by("pin-title").textContent=pad?pad+" · "+data.parts[pin][0]:group==="PAIR"?"Left bridge output":group==="ALL"?revision+" · 108 × 64 mm":group;
  by("net-line").textContent=group==="PAIR"?"U2.23 → L1 → J3.1 and U2.21 → L2 → J3.2":group==="ALL"?"Select any pad to inspect its net.":group+" · "+data.contacts[key].length+" pads";
  by("contacts").textContent=group==="PAIR"?"C17 and C18 each return to GND. J3 floats.":group==="ALL"?`${Object.keys(data.parts).length} references · ${data.tracks.length} tracks · ${data.vias.length} vias`:data.contacts[key].join("   ");
  endpoint.disabled=!data.paths[key];
  if(endpoint.disabled){
    by("anchor").textContent="";
    endpoint.replaceChildren();
    by("reading").textContent="Plane calculation pending";
    by("sensitivity").textContent="Only the saved copper is shown.";
    return;
  }
  const [source,sinks]=data.paths[key];
  by("anchor").textContent=source+" → ";
  endpoint.replaceChildren();
  for(const n of sinks)endpoint.add(new Option(n,n));
  endpoint.value=sinks.includes(sink)?sink:sinks.includes(pad)?pad:sinks[0];
  if(group==="PAIR"&&!sinks.includes(sink))endpoint.value="L1.1";
  reading(key);
 }
 function reading(key){
  const [,sinks,a,b]=data.paths[key],i=sinks.indexOf(endpoint.value);
  by("reading").textContent=a[i].toFixed(3)+" mΩ";
  by("sensitivity").textContent="Thin copper gives "+b[i].toFixed(3)+" mΩ. "+(key==="OUTPL"||key==="OUTNL"?"The bootstrap pad is a separate terminal.":group==="ALL"?"This is the 15 V supply example.":"Other terminals draw zero net current.");
 }
 function select(net,ref=""){
   if(!data.contacts[net] && !["ALL","PAIR"].includes(net))return;
   group=net;pad=ref;sink="";
   if(!["ALL","PAIR"].includes(group)){
     const pins=data.pads.filter(p=>p[0]===group);
     if(!pins.some(p=>p[2].includes(layer)))layer=0;
   }
   draw();
 }
 function scale(z,x=.5,y=.5){
   zoom=Math.max(1,Math.min(6,z));
   svg.style.width=(zoom*100)+"%";
   svg.style.maxWidth="none";
   area.style.height=(area.clientWidth*.6+1)+"px";
   area.scrollLeft=area.scrollWidth*x-area.clientWidth/2;
   area.scrollTop=area.scrollHeight*y-area.clientHeight/2;
   by("zout").disabled=zoom<=1;
   by("zin").disabled=zoom>=6;
 }
 function focus(){
   const pins=data.pads.filter(p=>group==="PAIR"?positive.concat(negative).includes(p[0]):p[0]===group);
   if(!pins.length)return scale(1);
   const xy=pins.map(p=>[flip?108-p[3]:p[3],p[4]]);
   const span=i=>[Math.min(...xy.map(p=>p[i])),Math.max(...xy.map(p=>p[i]))];
   const [a,b]=span(0),[c,d]=span(1);
   scale(Math.min(110/(b-a+13),66/(d-c+13)),(a+b+2)/220,(c+d+2)/132);
 }
 endpoint.onchange=()=>{sink=endpoint.value;reading(group==="ALL"?"BENCH_15V":group==="PAIR"?"OUTPL":group)};
 pick.onchange=()=>select(pick.value);
 by("layers").onclick=e=>{if(e.target.hasAttribute("data-layer")){layer=+e.target.dataset.layer;draw()}};
 for(const item of document.querySelectorAll("[data-follow]")){
   item.addEventListener("click",()=>{
     layer=Number(item.dataset.side||0);
     select(item.dataset.follow,item.dataset.pad||"");
     if(item.hasAttribute("data-overview"))scale(1);
     else focus();
   });
 }
 by("board-toggle").onchange=draw;
 by("board-flip").onchange=e=>{flip=e.target.checked;draw();if(zoom>1)focus()};
 by("zin").onclick=()=>scale(zoom*1.65,(area.scrollLeft+area.clientWidth/2)/area.scrollWidth,(area.scrollTop+area.clientHeight/2)/area.scrollHeight);
 by("zout").onclick=()=>scale(zoom/1.65,(area.scrollLeft+area.clientWidth/2)/area.scrollWidth,(area.scrollTop+area.clientHeight/2)/area.scrollHeight);
 by("zreset").onclick=()=>scale(1);
 by("focus-path").onclick=focus;
 let drag=null,slid=false;
 area.addEventListener("pointerdown",e=>{
    slid=false;
    if(e.pointerType==="mouse"&&zoom>1)drag={x:e.clientX,y:e.clientY,l:area.scrollLeft,t:area.scrollTop};
 });
 window.addEventListener("pointermove",e=>{
    if(!drag)return;
    const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
    if(Math.abs(dx)+Math.abs(dy)>3)slid=true;
    if(slid){area.scrollLeft=drag.l-dx;area.scrollTop=drag.t-dy}
 });
 window.addEventListener("pointerup",()=>{drag=null});
 window.addEventListener("pointercancel",()=>{drag=null});
 svg.addEventListener("click",e=>{
   if(slid)return;
   const n=e.target.closest(".target");
   if(n?.dataset.net==="NC"){
     by("pin-title").textContent="U2.16 · SYNC";
     by("net-line").textContent="Intentional open. No DC path.";
     by("contacts").textContent="";
     endpoint.disabled=true;endpoint.replaceChildren();by("anchor").textContent="";
     by("reading").textContent="No connection";by("sensitivity").textContent=`This pad is outside the ${Object.keys(data.contacts).length} named nets.`;
   }else if(n)select(n.dataset.net,n.dataset.pin);
 });
 window.addEventListener("resize",()=>scale(zoom));
 draw();scale(1);
})();
