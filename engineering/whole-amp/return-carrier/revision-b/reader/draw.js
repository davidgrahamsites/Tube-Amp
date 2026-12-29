/* Board coordinates are the original KiCad page coordinates in millimeters. */
(() => {
  "use strict";
  const d=window.T05B;
  const amber="#ffb95d", cyan="#5ae6ec", pad="#e6d4be";
  const colors=["#39929f","#2e939f","#b37850","#387faa"];
  const updated={R3:cyan,R4:cyan,R6:cyan,R13:amber,R15:amber,R16:amber};
  const outputs={OUTPL:amber,LO_P:amber,OUTNL:cyan,LO_N:cyan};
  function add(parent,kind,attrs) {
    const el=document.createElementNS(parent.namespaceURI,kind);
    for(const [name,value]of Object.entries(attrs))el.setAttribute(name,value);
    parent.append(el);
    return el;
  }
  window.drawCarrier=(svg,state)=>{
    const {layer,net,part,pin,ink,flip}=state;
    svg.replaceChildren();
    const g=add(svg,"g",flip?{transform:"translate(288 0) scale(-1 1)"}:{});
    const group=net==="CHANGES"||net==="ALL";
    const base=group?colors[layer]:["#24566f","#2c6a76","#81553d","#2f607c"][layer];
    function paint(kind,attrs,name,contact="") {
      const ref=contact.split(".")[0];
      const tone=net==="CHANGES"?updated[ref]:net==="PAIR"?outputs[name]:net===name?amber:null;
      if(tone)attrs[kind==="line"?"stroke":"fill"]=tone;
      if(contact) {
        attrs.stroke=contact===pin?"#fff":"#183246";
        attrs["stroke-width"]=contact===pin ? .17 : .04;
      }
      const n=add(g,kind,{...attrs,"data-net":name,"data-pin":contact,class:"hit"});
      add(n,"title",{}).textContent=(contact?contact+" · ":"")+name;
    }
    add(g,"path",{d:d.edge,fill:"#102e45",stroke:"#5b819c","stroke-width":.13});
    for(const [name,level,path]of d.zones)if(level===layer)
      paint("path",{d:path,"fill-rule":"evenodd",fill:base},name);
    if(!layer)for(const [name,x1,y1,x2,y2,w]of d.tracks)
      paint("line",{x1,y1,x2,y2,stroke:base,"stroke-width":w,"stroke-linecap":"round"},name);
    for(const [p,[name,levels,,,path]]of Object.entries(d.pads))if(levels.includes(layer))
      paint("path",{d:path,fill:pad,"fill-rule":"evenodd"},name,p);
    for(const [name,cx,cy,width,drill]of d.vias) {
      paint("circle",{cx,cy,r:width/2,fill:"#91aaba"},name);
      add(g,"circle",{cx,cy,r:drill/2,fill:"#071d2d","pointer-events":"none"});
    }
    for(const [ref,cx,cy,h,mechanical]of d.holes) {
      const attrs=mechanical?{"data-ref":ref,class:"hit"}:{"pointer-events":"none"};
      add(g,"circle",{cx,cy,r:h/2,fill:"#061627",...attrs});
    }
    if(ink&&(layer===0||layer===3)) {
      const marks=add(g,"g",{fill:"none",stroke:"#f4f9ff","stroke-linecap":"round","stroke-linejoin":"round","pointer-events":"none",class:"silk"});
      for(const [w,path]of d.ink[layer===0?0:1])add(marks,"path",{d:path,"stroke-width":w});
    }
    function ring(cx,cy,r,tone) {
      add(g,"circle",{cx,cy,r,stroke:tone,"stroke-width":.18,fill:"none","pointer-events":"none",class:"marker"});
    }
    if(net==="CHANGES"&&!layer)for(const [ref,tone]of Object.entries(updated))ring(...d.parts[ref].center,1.63,tone);
    if(pin) {
      const [,layers,x,y]=d.pads[pin];
      if(layers.includes(layer))ring(x,y,pin==="U2.33"?6.2:1.3,"#ffffff");
    } else if(part)ring(...d.parts[part].center,2.3,amber);
    const labels=net==="CHANGES"?["Control changes","Filter changes"]:net==="PAIR"?["Positive leg","Negative leg"]:[net==="ALL"?"Copper":net==="NC"?"Open pin":"Selected net",""];
    const first=document.getElementById("first-key"),second=document.getElementById("second-key");
    first.textContent=labels[0];second.textContent=labels[1];second.hidden=!labels[1];
    first.style.setProperty("--chip",net==="ALL"?base:amber);
    const surface=d.layers[layer]+" · "+d.foil[layer]+" µm · "+(flip?"Back view":"Front view");
    document.getElementById("surface").textContent=surface;
    svg.setAttribute("aria-label",d.revision+" · "+surface+" · "+(pin||part||net));
  };
})();
