/* Coordinate user controls. Background calculations stay in the offline Python exporters. */
(()=>{
  "use strict";
  const {get,show,options,val,status,unit}=AmpUI;
  const labels={"102":"132 V Clean","134":"198 V Clean","187":"108 V Clean","251":"120 V Clean","315":"220 V Clean, hotter supply","325":"220 V Clean","379":"235.4 V Clean","443":"242 V Clean, hotter supply","453":"242 V Clean","102-quiet-64":"132 V quiet","102-half-64":"132 V half Clean","102-drive-64":"132 V Drive","325-quiet-64":"220 V quiet","325-half-64":"220 V half Clean","325-clean-64":"220 V Clean, coarse","325-drive-64":"220 V Drive","325-drive-128":"220 V Drive, fine","453-quiet-64":"242 V quiet","453-half-64":"242 V half Clean","453-drive-64":"242 V Drive","325-fine":"220 V Clean, fine","0-quiet-64":"132 V quiet, idle supply","272-quiet-64":"220 V quiet, idle supply","400-quiet-64":"242 V quiet, idle supply"};
  const data={mated:window.matedCopper,film:window.filmCopper,audio:window.audioCopper};
  const draw=CopperDrawing;
  const s={};
  const defaults={power:"BRK_OUT",main:"DR_P3",reverb:"IN_AC"};
  let version=0;
  const pickData=()=>data[val("version")],tag=()=>val("board");
  const records=()=>pickData().nets[tag()];
  function choices(key){
    const mode=val("order");
    const load=val("load");
    const list=Object.keys(records());
    const rank=k=>records()[k].cases[load].W80??-1;
    list.sort((a,b)=>mode==="loss"&&rank(a)!==rank(b)?rank(b)-rank(a):a.localeCompare(b,"en",{numeric:true}));
    const label=k=>k.replace("/04    Screen and preamp filters/","").replace(/^bridge-([ab])\/(.*)$/,"$2 · $1");
    return options("path",list.map(k=>[k,label(k)+(rank(k)<0?" · test only":"")]),key);
  }
  function layers(which){
    const board=pickData().layout[tag()];
    options("layer",[["-1","All layers"],...board.layers.map((n,i)=>[String(i),n])],which);
  }
  function updateCursor(x,y){
    if(!s.board)return;
    const p=draw.near(s,x,y,view.scale);
    let tip=x.toFixed(2)+" × "+y.toFixed(2)+" mm";
    if(p)tip+="   /   "+p.name+" · "+s.board.parts[p.ref].value+" · "+p.net;
    const g=s.grid;
    if(g&&x>=0&&y>=0&&x*2<g.w&&y*2<g.h){
      const v=g.q[Math.floor(2*x)+g.w*Math.floor(2*y)];
      tip+="   /   "+unit(v,"W")+" in this tile";
    }
    show("cursor",tip);
  }
  function selectPin(x,y){
    if(!s.board)return;
    const p=draw.near(s,x,y,view.scale);
    if(!p)return;
    const key=Object.keys(records()).find(k=>records()[k].probe.net===p.net);
    if(key){get("path").value=key;showMap(false)}
  }
  const view=new AmpViewport(get("map"),(c,z)=>draw.draw(c,z,s),updateCursor,selectPin);
  const focus=()=>{if(s.board)view.focus(s.board.extent,draw.focus(s))};
  async function showMap(fit=false){
    const v=++version;
    get("inspector").dataset.ready="0";
    const D=pickData(),b=tag(),key=val("path"),load=val("load");
    const test=val("mode")==="test";
    const layout=D.layout[b],item=records()[key];
    try{
      if(D.release||D.hardware_verified||D.operation_authorized||D.reference_C!==80)throw Error("Unexpected model");
      const field=await AmpFields.copper(item,load,test);
      if(v!==version)return;
      const layer=Number(val("layer"));
      const grid=draw.raster(field,layer,layout);
      Object.assign(s,{tag:b,key,load,test,field,net:item.probe.net,item,
        totals:D.totals[load],layer,board:layout,pads:draw.pads(layout),grid});
      CopperReadout(s,j=>{get("layer").value=String(j);showMap()});
      if(fit||!view.board)focus();else view.refresh();
      get("inspector").dataset.ready="1";
      show("cursor",grid?.hot?"Peak tile center   /   "+grid.hot[0].toFixed(2)+" × "+grid.hot[1].toFixed(2)+" mm":"Drag to pan. Click a pad to select its path.");
    }catch(e){
      if(v===version){
        get("inspector").dataset.ready="error";
        status(e.message,"error");
        s.board=null;view.refresh();
        console.error(e);
      }
    }
  }
  options("version",Object.keys(data).filter(k=>data[k]).map(k=>[k,k==="audio"?"Direct return and wider +15 V":k==="film"?"Film bank trial":"Combined boards"]),"mated");
  options("board",["power","main","reverb"].map(t=>[t,pickData().layout[t].name]),"power");
  options("load",pickData().order.map(k=>[k,labels[k]]),"102-drive-64");
  choices(defaults[tag()]);layers("-1");
  function on(id,f){get(id).addEventListener("change",f)}
  on("board",()=>{choices(defaults[tag()]);layers("-1");showMap(true)});
  on("version",()=>{choices();layers();showMap(true)});
  on("order",()=>{choices(val("order")==="loss"?"":val("path"));showMap(true)});
  on("load",()=>{choices();showMap()});
  on("path",()=>showMap(true));
  for(const id of ["layer","mode"])on(id,()=>showMap());
  get("focus").addEventListener("click",focus);
  showMap(true);
})();
