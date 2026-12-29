/* Route selection, pin handoff, zoom and keyboard-accessible board controls. */
(() => {
  "use strict";
  const d=window.T05B,$=id=>document.getElementById(id),svg=$("board-vector"),frame=$("viewport");
  const order=(a,b)=>a.localeCompare(b,"en",{numeric:true});
  const state={net:"CHANGES",part:"",pin:"",layer:0,flip:false,ink:true};
  const presets={CHANGES:"Six changes",PAIR:"Both outputs",ALL:"All copper"};
  let front={...state},zoom=1,drag=null,slid=false;
  const route=$("net"),part=$("part");
  for(const [id,label]of Object.entries(presets))route.add(new Option(label,id));
  for(const name of Object.keys(d.nets).sort(order))route.add(new Option(name==="NC"?"U2.16 · Open":name,name));
  part.add(new Option("Pick",""));
  for(const r of Object.keys(d.parts).sort(order))part.add(new Option(r,r));
  function pill(container,name,id,chosen=false) {
    const button=document.createElement("button");
    button.type="button";button.dataset.pick=id;button.textContent=name;
    if(chosen)button.setAttribute("aria-current","true");
    $(container).append(button);
  }
  function details() {
    const {net,part:ref,pin,layer}=state,meta=d.parts[ref];
    const contacts=d.nets[net]||[];
    $("contacts").replaceChildren();$("pins").replaceChildren();
    $("kind").textContent=ref?"Selected part":presets[net]?"Board view":"Selected route";
    $("focus-title").textContent=meta?(pin||ref)+" · "+meta.value:presets[net]||net;
    $("part-note").textContent="";
    if(meta) {
      $("about").textContent=meta.part?[meta.part,meta.code].filter(Boolean).join(" · "):meta.padOnly?"Bare pad or mounting position":meta.footprint;
      for(const [n,k]of Object.entries(meta.pads))pill("pins",n+" · "+(k||"Open"),ref+"."+n,ref+"."+n===pin);
      $("part-note").textContent=meta.note;
    } else if(net==="CHANGES") {
      $("about").textContent="Select a resistor to see its two connections.";
      for(const [r,n]of [["R13",2],["R15",1],["R16",1],["R3",2],["R4",1],["R6",1]])pill("pins",r,r+"."+n);
    } else if(net==="PAIR") {
      $("about").textContent="The left bridge drives both pins of J3. Neither output is ground.";
      for(const p of ["U2.23","L1.1","L1.2","J3.1","U2.21","L2.1","L2.2","J3.2"])pill("pins",p,p);
    } else if(net==="ALL") {
      $("about").textContent="108 × 64 mm · 61 references · 30 named nets";
    } else {
      $("about").textContent=net==="NC"?"U2.16 is intentionally open.":"Choose any connected pad to inspect the part.";
    }
    $("path-title").textContent="Connected pads";
    if(net==="CHANGES") {
      $("path-title").textContent="Follow a route";
      $("route").textContent="R15 returns MUTE to ground. R16 does the same for MODE_BD.";
      for(const key of ["MUTE","MODE_BD","PAIR"])pill("contacts",presets[key]||key,key);
    } else if(net==="PAIR") {
      $("path-title").textContent="Switch sides at the choke";
      $("route").textContent="OUTPL → L1 → LO_P  ·  OUTNL → L2 → LO_N";
      for(const key of ["OUTPL","LO_P","OUTNL","LO_N"])pill("contacts",key,key);
    } else if(net==="ALL") {
      $("path-title").textContent=ref?"Mounting hole":"Board geometry";
      $("route").textContent=ref?"3.2 mm unplated hole. No net.":"145 pins · 204 front segments · 63 through vias";
    } else if(net==="NC") {
      $("path-title").textContent="SYNC · U2 pin 16";
      $("route").textContent="Intentional open. No track or connected pad.";
      pill("contacts","U2.16","U2.16",true);
    } else {
      const count=d.tracks.filter(q=>q[0]===net).length,vias=d.vias.filter(q=>q[0]===net).length;
      $("path-title").textContent=net+" · "+contacts.length+" pads";
      $("route").textContent=count+" front segments · "+d.lengths[net].toFixed(2)+" mm · "+vias+" vias";
      if(layer&&!(layer===2?net==="BENCH_15V":net==="GND"))$("route").textContent+=" · Select Front for tracks.";
      for(const p of contacts.slice().sort(order))pill("contacts",p,p,p===pin);
    }
  }
  function display() {
    route.value=state.net;part.value=state.part;
    $("ink").checked=state.ink;$("ink").disabled=[1,2].includes(state.layer);
    $("flip").checked=state.flip;
    for(const el of $("layers").querySelectorAll("button"))el.setAttribute("aria-pressed",String(+el.dataset.layer===state.layer));
    window.drawCarrier(svg,state);details();
  }
  function scale(value,x=.5,y=.5) {
    zoom=Math.max(1,Math.min(8,value));
    svg.style.width=(zoom*100)+"%";
    frame.scrollLeft=frame.scrollWidth*x-frame.clientWidth/2;
    frame.scrollTop=frame.scrollHeight*y-frame.clientHeight/2;
    $("minus").disabled=zoom<=1;$("plus").disabled=zoom>=8;
    frame.classList.toggle("zoomed",zoom>1);
  }
  function redrawAtCenter(action) {
    const x=(frame.scrollLeft+frame.clientWidth/2)/frame.scrollWidth;
    const y=(frame.scrollTop+frame.clientHeight/2)/frame.scrollHeight;
    const flip=state.flip;
    action();display();scale(zoom,flip===state.flip?x:1-x,y);
  }
  function resize(factor) {
    scale(zoom*factor,(frame.scrollLeft+frame.clientWidth/2)/frame.scrollWidth,(frame.scrollTop+frame.clientHeight/2)/frame.scrollHeight);
  }
  function fit(partOnly=false) {
    const {net,part:ref,flip}=state;
    let pins;
    if(partOnly&&ref)pins=Object.keys(d.parts[ref].pads).map(n=>ref+"."+n);
    else if(net==="PAIR")pins=["OUTPL","OUTNL","LO_P","LO_N"].flatMap(k=>d.nets[k]);
    else if(net==="CHANGES")pins=["R3.1","R4.2","R6.1","R13.1","R15.2","R16.2"];
    else pins=d.nets[net]||[];
    const xy=pins.map(p=>d.pads[p].slice(2,4));
    if(!partOnly&&d.nets[net]) {
      for(const [name,x1,y1,x2,y2]of d.tracks)if(name===net)xy.push([x1,y1],[x2,y2]);
      for(const [name,x,y]of d.vias)if(name===net)xy.push([x,y]);
    }
    if(!xy.length&&ref)xy.push(d.parts[ref].center);
    if(!xy.length)return scale(1);
    const limits=i=>[Math.min(...xy.map(p=>p[i])),Math.max(...xy.map(p=>p[i]))];
    const [x1,x2]=limits(0),[y1,y2]=limits(1),x=(x1+x2)/2,y=(y1+y2)/2;
    const margin=partOnly?14:11;
    scale(Math.min(110/(x2-x1+margin),66/(y2-y1+margin)),((flip?288-x:x)-89)/110,(y-64)/66);
  }
  function choose(key,focus=false,preferFront=false) {
    if(!key)key="ALL";
    if(d.parts[key]) {
      const n=Object.keys(d.parts[key].pads)[0];
      if(n)key=key+"."+n;
    }
    const p=d.pads[key];
    const ref=p?key.split(".")[0]:d.parts[key]?key:"";
    const net=p?p[0]:ref?"ALL":key;
    if(!presets[net]&&!d.nets[net])return;
    const level=state.layer;
    if(level&&(preferFront||presets[net]||p&&!p[1].includes(level)||!p&&d.nets[net]&&!["BENCH_15V","GND"].includes(net))) {
      state.layer=0;state.flip=false;
    }
    state.net=net;state.part=ref;state.pin=p?key:"";
    display();
    if(focus)fit(!!ref);else if(zoom>1&&!p)fit();
  }
  function selectLayer(layer) {
    if(layer===state.layer)return;
    if(!state.layer)front={...state};
    const ink=state.ink;
    redrawAtCenter(()=>{
      if(!layer)Object.assign(state,front,{ink});
      else Object.assign(state,{layer,flip:layer===3,net:layer===2?"BENCH_15V":"GND",pin:"",part:""});
    });
  }
  route.onchange=()=>choose(route.value);
  part.onchange=()=>choose(part.value,true,true);
  $("layers").onclick=e=>{if(e.target.hasAttribute("data-layer"))selectLayer(+e.target.dataset.layer)};
  $("ink").onchange=e=>{state.ink=e.target.checked;display()};
  $("flip").onchange=e=>redrawAtCenter(()=>{state.flip=e.target.checked});
  $("plus").onclick=()=>resize(1.65);$("minus").onclick=()=>resize(1/1.65);
  $("fit").onclick=()=>fit();$("reset").onclick=()=>scale(1);
  document.addEventListener("click",e=>{
    const b=e.target.closest("button[data-pick],button[data-jump]");
    if(!b)return;
    const jump=b.dataset.jump;
    choose(jump||b.dataset.pick,true,true);
    if(jump)$("copper").scrollIntoView({block:"start"});
  });
  frame.addEventListener("pointerdown",e=>{
    slid=false;
    if(e.pointerType==="mouse"&&zoom>1)drag={x:e.clientX,y:e.clientY,l:frame.scrollLeft,t:frame.scrollTop};
  });
  window.addEventListener("pointermove",e=>{
    if(!drag)return;
    const x=e.clientX-drag.x,y=e.clientY-drag.y;
    if(Math.abs(x)+Math.abs(y)>4)slid=true;
    if(slid){frame.scrollLeft=drag.l-x;frame.scrollTop=drag.t-y}
  });
  for(const event of ["pointerup","pointercancel"])window.addEventListener(event,()=>{drag=null});
  svg.addEventListener("click",e=>{
    const n=e.target.closest(".hit");
    if(n&&!slid)choose(n.dataset.pin||n.dataset.ref||n.dataset.net);
  });
  window.addEventListener("resize",()=>zoom>1?fit(!!state.part):scale(1));
  display();scale(1);
})();
