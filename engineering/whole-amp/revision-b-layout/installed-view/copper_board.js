/* Draw PCB shapes in native millimeters. Keep the loss tiles separate from the tracks. */
window.CopperDrawing=(()=>{
  "use strict";
  const paths=new WeakMap(),{color}=AmpUI;
  function path(rings){
    if(paths.has(rings))return paths.get(rings);
    const p=new Path2D();
    for(const row of rings){
      if(!row.length)continue;
      p.moveTo(...row[0]);
      for(let j=1;j<row.length;j++)p.lineTo(...row[j]);
      p.closePath();
    }
    paths.set(rings,p);
    return p;
  }
  function pads(board){
    return Object.entries(board.parts).flatMap(([ref,p])=>p.shapes.map(([pin,net,x,y,mask,drill,rings])=>({
      name:pin?ref+"."+pin:ref,ref,pin,net,x,y,mask,drill,rings
    })));
  }
  function raster(field,layer,board){
    if(!field)return null;
    const w=Math.ceil(board.extent[2]*2),h=Math.ceil(board.extent[3]*2);
    const q=new Float64Array(w*h);
    let peak=0,total=0,at=-1;
    for(let i=0;i<field.idx.length;i++){
      const code=field.idx[i],z=code>>>18;
      if(layer!==-1&&z!==layer)continue;
      const x=code&1023,y=(code>>>10)&255;
      if(y>=h||x>=w)throw Error("Tile outside board");
      const j=y*w+x;
      q[j]+=field.q[i];total+=field.q[i];
      if(q[j]>peak){peak=q[j];at=j}
    }
    const canvas=document.createElement("canvas");
    canvas.width=w;canvas.height=h;
    const c=canvas.getContext("2d"),im=c.createImageData(w,h);
    for(let i=0;i<q.length;i++){
      if(q[i]<=0||!peak)continue;
      const rel=Math.max(0,1+Math.log10(q[i]/peak)/5);
      im.data.set([...color(rel),Math.round(105+150*rel)],i*4);
    }
    c.putImageData(im,0,0);
    const hot=at>=0?[(at%w+.5)/2,(Math.floor(at/w)+.5)/2]:null;
    return {canvas,w,h,q,total,peak,hot};
  }
  function focus(s){
    const xy=s.pads.filter(p=>p.net===s.net).map(p=>[p.x,p.y]);
    for(const [n,l,x,y,r,t]of s.board.tracks)if(n===s.net)xy.push([x,y],[r,t]);
    if(!xy.length)return s.board.extent;
    const xx=xy.map(p=>p[0]),yy=xy.map(p=>p[1]);
    return [Math.min(...xx)-6,Math.min(...yy)-6,Math.max(...xx)+6,Math.max(...yy)+6];
  }
  function dot(c,x,y,r,fill){
    c.fillStyle=fill;c.beginPath();c.arc(x,y,r,0,Math.PI*2);c.fill();
  }
  function label(c,z,p,text,ink,lane){
    const cx=p.x,cy=p.y,dy=lane%2?-15:20;
    c.save();c.translate(cx,cy);c.scale(1/z,1/z);
    c.strokeStyle=ink;c.lineWidth=1.6;c.beginPath();c.arc(0,0,5,0,Math.PI*2);c.stroke();
    c.font="600 12px system-ui";c.textAlign="center";
    const w=c.measureText(text).width+9;
    const x=c.getTransform().e/(c.canvas.width/c.canvas.clientWidth);
    const y=c.getTransform().f/(c.canvas.height/c.canvas.clientHeight);
    let ty=dy;
    if(y+ty<15)ty=22;
    if(y+ty>c.canvas.clientHeight-5)ty=-15;
    const tx=Math.min(c.canvas.clientWidth-x-w/2-2,Math.max(-x+w/2+2,0));
    c.fillStyle="#071424ee";c.fillRect(tx-w/2,ty-13,w,18);
    c.fillStyle=ink;c.fillText(text,tx,ty);c.restore();
  }
  function draw(c,z,s){
    if(!s.board)return;
    const b=s.board,pick=s.net,layer=s.layer,all=layer===-1;
    const outline=path(b.rings);
    c.fillStyle="#182f43";c.fill(outline,"evenodd");
    c.save();c.clip(outline,"evenodd");
    c.lineJoin="round";c.lineCap="round";
    for(const [net,l,rings]of b.zones){
      if(!all&&l!==layer)continue;
      if(all&&net!==pick&&net!=="NT630")continue;
      c.fillStyle=net===pick?"#23728b77":net==="NT630"?"#6894ab":"#244963";
      c.fill(path(rings),"evenodd");
    }
    for(const active of [false,true]){
      c.strokeStyle=active?"#52c6d7":"#36536b";
      for(const [net,l,x,y,r,t,w]of b.tracks){
        if((net===pick)!==active||(!all&&l!==layer))continue;
        c.lineWidth=Math.max(w,(active?2:.6)/z);
        c.beginPath();c.moveTo(x,y);c.lineTo(r,t);c.stroke();
      }
      for(const [n,x,y,d]of b.vias)if((n===pick)===active)dot(c,x,y,d/2,active?"#a5f1fc":"#57768f");
      for(const pad of s.pads){
        if(!pad.mask||((pad.net===pick)!==active)||(!all&&!(pad.mask&(1<<layer))))continue;
        c.fillStyle=active?"#94e9f3":"#67879e";
        c.fill(path(pad.rings),"evenodd");
      }
    }
    if(s.grid){
      const g=s.grid;
      c.imageSmoothingEnabled=false;c.drawImage(g.canvas,0,0,g.w*.5,g.h*.5);
    }
    for(const [,x,y,,d]of b.vias)dot(c,x,y,d/2,"#071827");
    for(const pad of s.pads){
      if(!pad.mask){c.fillStyle="#071827";c.fill(path(pad.rings),"evenodd");continue}
      if(pad.drill)dot(c,pad.x,pad.y,pad.drill/2,"#071827");
    }
    c.restore();
    c.strokeStyle="#6a95ad";c.lineWidth=1/z;c.stroke(outline);
    const marked=new Set();
    const candidates=s.pads.filter(p=>p.net===pick&&s.mark.has(p.name));
    for(const p of candidates){
      if(!all&&!(p.mask&(1<<layer)))continue;
      if(marked.has(p.name))continue;
      marked.add(p.name);
      label(c,z,p,p.name,s.mark.get(p.name)?"#fdd9a0":"#8decff",marked.size);
    }
  }
  function near(s,x,y,z){
    let hit=null,r=Math.max(1.9,7/z);
    for(const p of s.pads){
      if(!p.net||!p.mask||(s.layer!==-1&&!(p.mask&(1<<s.layer))))continue;
      const d=Math.hypot(x-p.x,y-p.y);
      if(d<=r){hit=p;r=d}
    }
    return hit;
  }
  return {pads,raster,focus,draw,near};
})();
