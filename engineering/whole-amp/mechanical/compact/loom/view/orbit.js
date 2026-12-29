'use strict';
window.orbitControl=function getCamera(canvas,render,show,select,name){
 const get=id=>document.getElementById(id);
 const views={rear:[0,0],angle:[.34,.24],top:[0,Math.PI/2],right:[Math.PI/2,0]};
 const state={center:[233.5,-77.5,191.5],zoom:1};
 let request=0,scale=1,drag=null;
 function refresh(){
   if(!request)request=requestAnimationFrame(()=>{
     request=0;
     const data=render.draw({...state,...show(),tags:false});
     scale=data.pixelsPerMm;
     get('zoom').textContent=state.zoom.toFixed(1)+'×';
     document.querySelectorAll('[data-view]').forEach(n=>n.setAttribute('aria-pressed',String(n.dataset.view===state.camera)));
   });
 }
 function rotate(x,y){
   state.az+=x;state.el=Math.max(-Math.PI/2,Math.min(Math.PI/2,state.el+y));
   state.camera='';refresh();
 }
 function pan(dx,dy){
   const a=state.az,e=state.el,c=Math.cos(a),s=Math.sin(a),v=Math.sin(e);
   const delta=[c*dx+s*v*dy,s*dx-c*v*dy,-Math.cos(e)*dy];
   state.center=state.center.map((p,k)=>p-delta[k]/scale);refresh();
 }
 function zoom(k){state.zoom=Math.max(.6,Math.min(24,state.zoom*k));refresh()}
 function view(key,home=false){
   [state.az,state.el]=views[key];state.camera=key;
   if(home){state.center=[233.5,-77.5,191.5];state.zoom=1;}
   refresh();
 }
 function locate(point,level){
   state.center=[point[0],-point[1],point[2]];
   state.zoom=Math.min(24,Math.max(.75,level));refresh();
 }
 function fit(wires){
   const hi=[-Infinity,-Infinity,-Infinity],lo=hi.map(x=>-x);
   for(const wire of wires)for(const p of wire.path)for(let k=0;k<3;k++){
     lo[k]=Math.min(lo[k],p[k]);hi[k]=Math.max(hi[k],p[k]);
   }
   const span=Math.hypot(...hi.map((x,i)=>x-lo[i]));
   locate(hi.map((x,i)=>(x+lo[i])/2),Math.min(12,360/(span+15)));
 }
 for(const b of document.querySelectorAll('[data-view]'))b.onclick=()=>view(b.dataset.view);
 get('less').onclick=()=>zoom(.8);get('more').onclick=()=>zoom(1.25);
 canvas.onwheel=e=>{e.preventDefault();zoom(Math.exp(-.0019*e.deltaY))};
 const tip=get('tip');
 canvas.onpointerdown=e=>{
   canvas.setPointerCapture(e.pointerId);
   drag={x:e.clientX,y:e.clientY,m:0,pan:get('pan').checked||e.shiftKey};
   tip.hidden=true;
 };
 function pick(e){return render.pick(e.clientX,e.clientY)?.group?.replace(/^band\//,'')}
 canvas.onpointermove=e=>{
   if(drag){
     const dx=e.clientX-drag.x,dy=e.clientY-drag.y;
     drag.x=e.clientX;drag.y=e.clientY;drag.m+=Math.hypot(dx,dy);
     if(drag.m>3)drag.pan?pan(dx,dy):rotate(-dx*.008,dy*.008);
   }else{
     const key=pick(e);
     tip.hidden=!key;
     if(key){
       const box=canvas.getBoundingClientRect();
       tip.textContent=name(key);
       tip.style.left=Math.max(0,Math.min(box.width-tip.offsetWidth-6,e.clientX-box.left+10))+'px';
       tip.style.top=Math.max(0,e.clientY-box.top-35)+'px';
     }
   }
 };
 canvas.onpointerup=e=>{if(drag&&drag.m<=3)select(pick(e));drag=null};
 canvas.onpointercancel=()=>drag=null;
 canvas.onpointerleave=()=>tip.hidden=true;
 canvas.onkeydown=e=>{
   const v={ArrowUp:[0,.1],ArrowDown:[0,-.1],ArrowLeft:[-.1,0],ArrowRight:[.1,0]}[e.key];
   if(v){e.preventDefault();e.shiftKey?pan(200*v[0],200*v[1]):rotate(...v)}
   if(e.key==='Escape')get('reset').click();
 };
 new ResizeObserver(refresh).observe(canvas);
 return {fit,locate,refresh,view};
};
