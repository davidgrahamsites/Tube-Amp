'use strict';
// Project the saved CAD mesh in millimeters. Keep the depth buffer for picking.
window.fitRenderer = function(canvas, model) {
  const ctx=canvas.getContext('2d');
  const input=model.draw.map(([group,label,hex,points,indices])=>({
    group,label,base:parseInt(hex.slice(1),16),
    xyz:new Float32Array(points), p:new Float32Array(points.length),
    index:points.length>65535?new Uint32Array(indices):new Uint16Array(indices)
  }));
  let colors,ids,depth,img,w,h,world;
  const rgb=(r,g,b)=>0xff000000 | (b<<16) | (g<<8) | r;
  function resize() {
    const bounds=canvas.getBoundingClientRect();
    const z=Math.min(devicePixelRatio||1,1.55,1550/Math.max(1,bounds.width));
    const width=Math.max(1,Math.round(bounds.width*z));
    const height=Math.max(1,Math.round(bounds.height*z));
    if(w===width && h===height) return;
    canvas.width=w=width; canvas.height=h=height;
    img=ctx.createImageData(w,h);
    colors=new Uint32Array(img.data.buffer);
    ids=new Uint16Array(w*h); depth=new Float32Array(w*h);
  }
  function tone(hex,k) {
    return rgb(Math.min(255,(hex>>16)*k+3)|0,
      Math.min(255,((hex>>8)&255)*k+4)|0,Math.min(255,(hex&255)*k+7)|0);
  }
  function fill(p,a,b,c,hex,id) {
    const x=p[a],y=p[a+1],z=p[a+2];
    const ux=p[b]-x,uy=p[b+1]-y,uz=p[b+2]-z;
    const vx=p[c]-x,vy=p[c+1]-y,vz=p[c+2]-z;
    const nz=ux*vy-uy*vx;
    if(Math.abs(nz)<1e-6)return;
    const lx=Math.max(0,Math.ceil(Math.min(x,p[b],p[c])));
    const hx=Math.min(w-1,Math.floor(Math.max(x,p[b],p[c])));
    const ly=Math.max(0,Math.ceil(Math.min(y,p[b+1],p[c+1])));
    const hy=Math.min(h-1,Math.floor(Math.max(y,p[b+1],p[c+1])));
    if(hx<lx||hy<ly)return;
    const nx=uy*vz-uz*vy,ny=uz*vx-ux*vz;
    const face=(nz>=0?1:-1)/Math.sqrt(nx*nx+ny*ny+nz*nz);
    const light=0.72+0.42*Math.max(-.33,(-.45*nx-.68*ny+.58*nz)*face);
    const color=tone(hex,light);
    const da=vy/nz,db=-uy/nz;
    for(let j=ly;j<=hy;j++){
      let s=((lx-x)*vy-(j-y)*vx)/nz;
      let t=((j-y)*ux-(lx-x)*uy)/nz;
      for(let i=lx,offset=j*w+lx;i<=hx;i++,s+=da,t+=db,offset++){
        if(s<-.000001||t<-.000001||s+t>1.000001)continue;
        const front=z+s*uz+t*vz;
        if(front<=depth[offset])continue;
        depth[offset]=front; ids[offset]=id; colors[offset]=color;
      }
    }
  }
  function paint(item,id,hex){
    const {p,xyz,index}=item;
    const {az,el,scale,cx,cy,cz}=world;
    const ca=Math.cos(az),sa=Math.sin(az),se=Math.sin(el),ce=Math.cos(el);
    for(let i=0;i<xyz.length;i+=3){
      const x=xyz[i]-cx,y=xyz[i+1]-cy,z=xyz[i+2]-cz;
      const d=sa*x-ca*y;
      p[i]=w/2+(ca*x+sa*y)*scale;
      p[i+1]=h/2+(se*d-ce*z)*scale;
      p[i+2]=(ce*d+se*z)*scale;
    }
    for(let i=0;i<index.length;i+=3)
      fill(p,index[i]*3,index[i+1]*3,index[i+2]*3,hex,id);
  }
  function draw(options) {
    resize();
    const {az,el,groups,highlight,zoom,center}=options;
    const [cx,cy,cz]=center||[233.5,-77.5,191.5];
    const width=467*Math.abs(Math.cos(az))+162*Math.abs(Math.sin(az));
    const d=467*Math.abs(Math.sin(az))+162*Math.abs(Math.cos(az));
    const height=383*Math.abs(Math.cos(el))+d*Math.abs(Math.sin(el));
    world={az,el,cx,cy,cz,scale:.92*zoom*Math.min(w/width,h/height)};
    ids.fill(0); colors.fill(0); depth.fill(-Infinity);

    for(let i=0;i<input.length;i++){
      const part=input[i];
      if(!groups.has(part.group)) continue;
      const hex=part.group===highlight?0xff9238:part.base;
      paint(part,i+1,hex);
    }
    const edge=rgb(23,43,61), hi=rgb(154,63,12);
    for(let y=1;y<h-1;y++){
      let i=w*y+1;
      for(let x=1;x<w-1;x++,i++){
        const a=ids[i];
        if(!a)continue;
        if(a!==ids[i-1]||a!==ids[i-w]||a!==ids[i+1]||a!==ids[i+w]||
           depth[i]>depth[i-w]+4||depth[i]>depth[i-1]+4)
          colors[i]=input[a-1].group===highlight?hi:edge;
      }
    }
    ctx.putImageData(img,0,0);
    // Put identifiers on the front-most visible face of the large assemblies.
    // Skip marks that would spill onto another group or out of the viewport.
    ctx.save();
    const pixelRatio=w/canvas.getBoundingClientRect().width;
    function tag(key,text,height,span){
      if(!groups.has(key))return;
      const candidates=[];
      for(let j=0;j<input.length;j++)if(input[j].group===key)candidates.push(j+1);
      const b=model.parts[key]?.bounds;
      if(!b)return;
      const size=Math.max(10,Math.min(height,span*world.scale/pixelRatio))*pixelRatio;
      ctx.font='650 '+size+'px -apple-system,BlinkMacSystemFont,Arial,sans-serif';
      ctx.textAlign='center';ctx.textBaseline='middle';
      const half=ctx.measureText(text).width*.5+5*pixelRatio;
      let picked=0,distance=Infinity;
      const box=[w,h,0,0];
      for(let j=0;j<h;j+=3)for(let i=0;i<w;i+=4){
        if(!candidates.includes(ids[j*w+i]))continue;
        box[0]=Math.min(box[0],i);box[1]=Math.min(box[1],j);box[2]=Math.max(box[2],i);box[3]=Math.max(box[3],j);
      }
      if(box[2]-box[0]<2*half || box[3]-box[1]<1.7*size)return;
      const px=.5*(box[2]+box[0]),py=.5*(box[3]+box[1]);
      for(let y=Math.ceil(box[1]+size);y<box[3]-size;y+=5){
        for(let x=Math.ceil(box[0]+half);x<box[2]-half;x+=6){
          const dd=(x-px)**2+(y-py)**2;
          if(dd>=distance)continue;
          let inside=true;
          for(const k of [-.7,0,.7])for(let col=-half;col<=half;col+=6){
            if(!candidates.includes(ids[Math.round(y+k*size)*w+Math.round(x+col)]))inside=false;
          }
          if(inside){picked=[x,y];distance=dd;}
        }
      }
      if(!picked)return;
      const [x,y]=picked;
      ctx.fillStyle='rgba(8,28,46,.78)'; ctx.beginPath();
      ctx.roundRect(x-half,y-size*.8,2*half,1.6*size,4*pixelRatio);
      ctx.fill();ctx.fillStyle='#ffffff';ctx.fillText(text,x,y+pixelRatio);
    }
    if(options.tags){
      for(const [key,text]of [['Main','MAIN · B1'],['T05','T05'],['LRS','24 V'],['Power','POWER · B1'],
          ['T1','T1'],['OT','OT'],['L1','L1'],['reverb','REVERB'],['FX','FX'],
          ['tank','TANK'],['selector','AC'],['AUX','AUX'],['V5','V5'],['V6','V6']])
        tag(key,text,13,9);
    }
    ctx.restore();
    return {pixelsPerMm:world.scale/(w/canvas.getBoundingClientRect().width)};
  }
  function pick(x,y){
    const bb=canvas.getBoundingClientRect();
    const col=Math.floor((x-bb.left)*w/bb.width),row=Math.floor((y-bb.top)*h/bb.height);
    return input[ids[col+row*w]-1];
  }
  return {draw,pick};
};
