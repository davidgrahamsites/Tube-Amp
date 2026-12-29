/* Render copper positions in board millimeters. Temperatures use maxima. Heat is a signed integral. */
(() => {
 "use strict";
 const size=216*128, missing=-32768;
 const warm=["#0c2547","#17517e","#19a5c6","#a9ecf8","#ffe2b7","#ff9956","#e34b36","#8b1935"];
 const direction=["#a7f4ff","#3cb8e5","#24579a","#112942","#af4732","#ff9546","#fff1bc"];
 const rgb=color=>[1,3,5].map(i=>parseInt(color.slice(i,i+2),16));
 function scale(list) {
  const colors=list.map(rgb);
  return Array.from({length:1024},(_,i)=>{
   const v=i*(colors.length-1)/1023, n=Math.min(Math.floor(v),colors.length-2);
   return colors[n].map((x,k)=>Math.round(x+(v-n)*(colors[n+1][k]-x)));
  });
 }
 const maps=[scale(warm),scale(direction)];
 async function inflate(source){
  const raw=Uint8Array.from(atob(source),c=>c.charCodeAt(0));
  const stream=new Blob([raw]).stream().pipeThrough(new DecompressionStream("deflate"));
  const bytes=await new Response(stream).arrayBuffer();
  if(bytes.byteLength!==size*14)throw Error("Unexpected grid dimensions");
  const matrix=new Int16Array(bytes);
  return Array.from({length:7},(_,n)=>matrix.subarray(n*size,(n+1)*size));
 }
 function raster(c,arr,flow,min,max){
  const tmp=document.createElement("canvas");
  tmp.width=216;tmp.height=128;
  const ctx=tmp.getContext("2d"),pixels=ctx.createImageData(216,128);
  let ceiling=1;
  if(flow)for(const q of arr)if(q!==missing)ceiling=Math.max(ceiling,Math.abs(q));
  for(let i=0;i<size;i++){
   const z=arr[i];
   if(z===missing)continue;
   const ratio=flow ? .5+.5*Math.sign(z)*Math.log1p(Math.abs(z)/5)/Math.log1p(ceiling/5):(z/100-min)/(max-min);
   const k=Math.max(0,Math.min(1023,Math.round(1023*ratio)));
   pixels.data.set(maps[+flow][k],i*4);
   pixels.data[i*4+3]=255;
  }
  ctx.putImageData(pixels,0,0);
  c.imageSmoothingEnabled=false;
  c.drawImage(tmp,0,0,108,64);
  return {ceiling,palette:flow?direction:warm};
 }
 function overlay(c,board,layer,visible){
  const actual=layer<4?layer:layer-4;
  function hole(x,y,r){c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fill();}
  c.save();
  c.lineJoin="round";c.lineCap="round";
  if(visible){
   c.strokeStyle="rgba(2,18,39,.55)";c.fillStyle="rgba(3,22,43,.17)";c.lineWidth=.1;
   for(const [,k,d]of board.zones)if(k===actual)c.stroke(new Path2D(d));
   for(const [,,levels,,,d]of board.pads)if(levels.includes(actual)){
    const shape=new Path2D(d);c.fill(shape,"evenodd");c.stroke(shape);
   }
   c.strokeStyle="rgba(10,32,58,.30)";
   for(const [,k,u,v,x,y,w]of board.tracks)if(k===actual){
    c.lineWidth=w;c.beginPath();c.moveTo(u,v);c.lineTo(x,y);c.stroke();
   }
   c.fillStyle="rgba(1,19,39,.52)";
   for(const [,x,y,d]of board.vias)hole(x,y,d/2);
  }
  c.fillStyle="#09192b";
  for(const [,x,y,,d]of board.vias)hole(x,y,d/2);
  for(const [x,y,d]of board.holes)hole(x,y,d/2);
  c.restore();
 }
 function label(c,name,x,y,primary){
  const font=primary?1.96:1.60;
  c.textAlign="center";c.textBaseline="middle";c.font="650 "+font+"px -apple-system,Arial,sans-serif";
  const width=c.measureText(name).width+1.25;
  const u=Math.max(width/2+.5,Math.min(108-width/2-.5,x));
  const y1=y>10?y-4.75:y+4.8;
  c.strokeStyle=primary?"#fff":"#f8fdffc9";c.lineWidth=.12;
  c.beginPath();c.moveTo(x,y);c.lineTo(u,y1);c.stroke();
  c.fillStyle=primary?"#fff":"#0b203bd9";
  c.beginPath();c.roundRect(u-width/2,y1-font*.81,width,font*1.62,.38);c.fill();
  c.fillStyle=primary?"#0a2545":"#fff";c.fillText(name,u,y1+.06);
 }
 function draw(canvas,board,s,fields,index,style){
  const ctx=canvas.getContext("2d"),flow=index>=4;
  const min=style.fixed?25:Math.floor(s.floor);
  const max=style.fixed?90:Math.ceil(s.peak);
  ctx.save();
  ctx.setTransform(canvas.width/108,0,0,canvas.height/64,0,0);
  ctx.clearRect(0,0,108,64);
  const edge=new Path2D(board.edge);
  ctx.clip(edge);
  const key=raster(ctx,fields[index],flow,min,max);
  overlay(ctx,board,index,style.wire);
  ctx.lineWidth=.17;ctx.strokeStyle="#bde1ff";ctx.stroke(edge);
  if(style.labels){
   const [,x,y]=board.parts[style.part];
   for(const ref of ["U1","U2","L1","L2","C17","C18","J1","J2","J3","J4","J5"]){
    const [,a,b]=board.parts[ref];
    if(Math.abs(a-x)<6.3&&Math.abs(b-y)<4.2)continue;
    label(ctx,ref,a,b,false);
   }
   label(ctx,style.part,x,y,true);
  }
  ctx.restore();
  return {...key,min,max};
 }
 function marker(canvas,source,x,y){
  const ctx=canvas.getContext("2d");
  ctx.drawImage(source,0,0);
  ctx.save();ctx.setTransform(canvas.width/108,0,0,canvas.height/64,0,0);
  for(const [w,color]of [[.51,"#0b172a"],[.23,"#fff"]]){
   ctx.strokeStyle=color;ctx.lineWidth=w;ctx.beginPath();ctx.arc(x,y,1.03,0,Math.PI*2);ctx.stroke();
  }
  ctx.restore();
 }
 window.CarrierMap={draw,marker,inflate,missing};
})();
