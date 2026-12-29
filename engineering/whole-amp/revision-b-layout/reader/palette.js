/* Decode the engineering data independently of the inspector. Units are mm, A, W and °C. */
'use strict';
window.B1colors=(()=>{
  const stops=['#102640','#19569e','#378fe4','#9490ff','#c45bbb','#ef5265','#ff9c59','#fff1d7'];
  const rgb=stops.map(h=>[1,3,5].map(i=>parseInt(h.slice(i,i+2),16)));
  const ramp='linear-gradient(90deg,'+stops.join(',')+')';
  const packed=q=>{
    const data=atob(q);
    const buffer=new ArrayBuffer(data.length);
    const a=new Uint8Array(buffer);
    for(let i=0;i<data.length;i++)a[i]=data.charCodeAt(i);
    return new DataView(buffer)
  };
  function temperatures(q,pitch,factor,offset){
    const d=packed(q.raw),a=new Float32Array(q.w*q.h);
    if(d.byteLength!==a.length*2)throw Error('Thermal field length');
    for(let j=0;j<a.length;j++){
      let code=d.getUint16(2*j,true);
      a[j]=code===65535?NaN:factor*code*(q.quantum??.01)+offset
    }
    return {w:q.w,h:q.h,pitch,a,peak:q.peak*factor+offset,xy:q.xy||q.peak_xy}
  }
  function trace(q,b,layer,current){
    const w=Math.ceil(2*b.span[0]),h=Math.ceil(2*b.span[1]),a=new Float64Array(w*h);
    const d=packed(q.row);
    if(d.byteLength!==q.count*8)throw Error('Copper field length');
    let total=0;
    for(let j=0;j<q.count;j++){
      const id=d.getUint32(j*8,true),z=id>>>18;
      if(layer>=0&&layer!==z)continue;
      const y=(id>>>10)&255,x=id&1023,v=d.getFloat32(j*8+4,true)*current*current;
      if(y>=h||x>=w)throw Error('Copper cell left the board');
      a[y*w+x]+=v;total+=v
    }
    let best=-1,peak=0;
    for(let j=0;j<a.length;j++)if(a[j]>peak){peak=a[j];best=j}
    let power=(layer===-1?q.mohm*.001:q.layers_ohm[layer])*current*current;
    if(Math.abs(power-total)>Math.max(1.e-15,power*1.e-6))throw Error('Copper sum');
    return {w,h,pitch:.5,a,peak,xy:best<0?null:[.5*((best%w)+.5),.5*(Math.floor(best/w)+.5)],total}
  }
  function canvas(field,low,high,curve=0,skip=false){
    const c=document.createElement('canvas');
    const {w,h,pitch,a}=field;
    c.width=w;c.height=h;
    const ctx=c.getContext('2d'),buf=ctx.createImageData(w,h),pixels=buf.data;
    const scale=Math.max(high-low,Number.MIN_VALUE);
    const f=curve?x=>Math.log1p(curve*x)/Math.log1p(curve):x=>x;
    const inv=curve?x=>Math.expm1(x*Math.log1p(curve))/curve:x=>x;
    for(let j=0;j<a.length;j++){
      if(!Number.isFinite(a[j])||(skip&&a[j]===0))continue;
      let v=f(Math.min(1,Math.max(0,(a[j]-low)/scale)))*(rgb.length-1);
      let l=Math.min(rgb.length-2,Math.floor(v));
      for(let k=0;k<3;k++)pixels[j*4+k]=Math.round(rgb[l][k]+(rgb[l+1][k]-rgb[l][k])*(v-l));
      pixels[j*4+3]=255
    }
    ctx.putImageData(buf,0,0);
    function draw(g,s,z){
      g.save();g.imageSmoothingEnabled=false;
      g.drawImage(c,0,0,w*pitch,h*pitch);
      if(field.xy){
        let [x,y]=field.xy;
        g.beginPath();g.arc(x,y,7/z,0,2*Math.PI);
        g.strokeStyle='#061b32';g.lineWidth=3.5/z;g.stroke();
        g.strokeStyle='white';g.lineWidth=1.5/z;g.stroke()
      }
      g.restore()
    }
    function point(x,y){
      const i=Math.floor(x/pitch),j=Math.floor(y/pitch);
      if(i<0||j<0||i>=w||j>=h)return null;
      let n=a[j*w+i];
      return Number.isFinite(n)?n:null
    }
    const ticks=[0,.25,.5,.75,1].map(q=>low+inv(q)*scale);
    return {draw,point,ticks,ramp,xy:field.xy}
  }
  return {trace,temperatures,canvas}
})();
