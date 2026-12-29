'use strict';
// Build circular tubes with a smoothly transported transverse frame.
// The display has fewer sections than the engineering clearance calculation.
window.loomMeshes=(function(){
 const add=(a,b)=>a.map((x,i)=>x+b[i]);
 const sub=(a,b)=>a.map((x,i)=>x-b[i]);
 const scale=(v,k)=>v.map(x=>x*k);
 const turn=([a,b,c],[d,e,f])=>[b*f-c*e,c*d-a*f,a*e-b*d];
 const unit=v=>scale(v,1/Math.hypot(...v));
 const camera=([x,y,z])=>[x,-y,z];
 function tube(out,path,diameter){
   const ring=10,offset=out[3].length/3,pts=out[3],tri=out[4];
   let prev;
   for(let i=0;i<path.length;i++){
     const axis=unit(sub(path[Math.min(i+1,path.length-1)],path[Math.max(0,i-1)]));
     if(i===0)prev=Math.abs(axis[0])<.9?[1,0,0]:[0,1,0];
     const q=unit(turn(axis,prev)),p=unit(turn(q,axis));
     prev=p;
     for(let j=0;j<ring;j++){
       const a=j*Math.PI*2/ring;
       const v=add(scale(p,Math.cos(a)),scale(q,Math.sin(a)));
       pts.push(...camera(add(path[i],scale(v,diameter/2))));
       if(i>0){
         const start=offset+(i-1)*ring,u=start+j,v=start+(j+1)%ring;
         tri.push(u,v,u+ring,v,v+ring,u+ring);
       }
     }
   }
   const tip=offset+(path.length-1)*ring;
   for(let j=1;j<ring-1;j++)tri.push(offset,offset+j+1,offset+j,tip,tip+j,tip+j+1);
 }
 function box(out,b){
   const s=out[3].length/3;
   for(let k=0;k<8;k++)out[3].push(...camera([b[k&1?3:0],b[k&2?4:1],b[k&4?5:2]]));
   for(const [a,b,c,d] of [[0,1,3,2],[4,6,7,5],[0,4,5,1],[2,3,7,6],[0,2,6,4],[1,5,7,3]])
     out[4].push(s+a,s+b,s+c,s+a,s+c,s+d);
 }
 return function(input,hardware,palette){
   const draw=[],parts=hardware.parts,groups=new Set();
   const housing=new Map();
   for(const [name,b]of input.boxes){
     const key='case/'+name;
     if(!housing.has(key))housing.set(key,[key,name,name.includes('cover')?'#458ba2':'#91a7bc',[],[]]);
     box(housing.get(key),b);
   }
   for(const row of hardware.draw){
     if(!['Speaker','Baffle'].includes(row[0]))continue;
     const key='case/'+row[0];
     draw.push([key,row[1],'#8a9cb1',row[3],row[4]]);
     groups.add(key);
   }
   for(const [key,b] of housing){draw.push(b);groups.add(key);}
   for(const [key,w] of Object.entries(input.wires)){
     const core=[key,key,palette(w,key),[],[]];
     tube(core,w.path,w.od);
     if(w.tails)for(const [od,path]of w.tails)tube(core,path,od);
     draw.push(core);
     if(w.bands?.length){
       const clips=['band/'+key,key,'#e6b555',[],[]];
       for(const [od,path]of w.bands)tube(clips,path,od);
       draw.push(clips);
     }
   }
   return {draw,parts,groups};
 };
})();
