/* Render surveyed board geometry. Input coordinates are millimeters from the top-left datum. */
'use strict';
window.B1surface = function (canvas,pick,locate) {
  const ctx=canvas.getContext('2d',{alpha:false});
  const ink=['#ed8768','#32c7bd','#6697ea','#fcb045','#d574c5','#50b9eb','#66d3b5','#7789ff'];
  let w=1,h=1,k=1,ox=0,oy=0,s,base=1,down,render=0,hover='';
  const request=()=>{if (!render) render=requestAnimationFrame(()=>{render=0;paint()})};
  const mm=(x,y)=>[(x-ox)/k,(y-oy)/k];
  function point(e){let r=canvas.getBoundingClientRect();return [e.clientX-r.left,e.clientY-r.top]}
  function resize(){
    if(!s||canvas.clientWidth<40||canvas.clientHeight<40)return;
    const d=Math.min(window.devicePixelRatio||1,2.5),u=canvas.clientWidth,v=canvas.clientHeight;
    if(u===w&&v===h)return;
    w=u;h=v;canvas.width=Math.round(w*d);canvas.height=Math.round(h*d);
    fit()
  }
  function fit(rect){
    if(!s||w<40||h<40)return;
    const [x1,y1,x2,y2]=rect||[0,0,...s.board.span];
    if(!(x2>x1&&y2>y1))return;
    base=Math.min((w-28)/s.board.span[0],(h-32)/s.board.span[1]);
    k=Math.min(95,Math.max(base,Math.min((w-36)/(x2-x1),(h-36)/(y2-y1))));
    ox=w*.5-(x2+x1)*k*.5;oy=h*.5-(y2+y1)*k*.5;request()
  }
  function zoom(r,x=w/2,y=h/2){
    let [a,b]=mm(x,y);
    k=Math.min(105,Math.max(base,k*r));ox=x-k*a;oy=y-k*b;
    if(k===base)fit();else request()
  }
  function near(x,y){
    let hit=[],pin;
    for(let [key,v] of Object.entries(s.board.parts)){
      let [l,t,r,b]=v.box;
      if(x>=l&&y>=t&&x<=r&&y<=b)hit.push([(r-l)*(b-t),key]);
      for(let [num,n,p,q,a,d] of v.pads)if(num&&Math.abs(p-x)<a/2&&Math.abs(q-y)<d/2)pin={key,num,n};
    }
    if(pin)return pin;
    if(hit.length)return {key:hit.sort((a,b)=>a[0]-b[0])[0][1]};
    let dist=4/k,found='';
    for(let [n,j,x1,y1,x2,y2,d] of s.board.tracks){
      if(s.layer!==-1&&s.layer!==j)continue;
      let dx=x2-x1,dy=y2-y1;
      let f=Math.max(0,Math.min(1,((x-x1)*dx+(y-y1)*dy)/(dx*dx+dy*dy||1)));
      let e=Math.hypot(x-(x1+f*dx),y-(y1+f*dy))-d/2;
      if(e<dist){dist=e;found=n}
    }
    return {n:found}
  }
  function poly(points){
    if(!points.length)return;
    ctx.moveTo(...points[0]);
    for(let i=1;i<points.length;i++)ctx.lineTo(...points[i]);
    ctx.closePath()
  }
  function round(x,y,a,b,r,fill,edge,lw){
    ctx.beginPath();
    ctx.roundRect(x-a/2,y-b/2,a,b,r);
    if(fill){ctx.fillStyle=fill;ctx.fill()}
    if(edge){ctx.lineWidth=lw;ctx.strokeStyle=edge;ctx.stroke()}
  }
  function words(t,x,y,size,color='#f7fcff',align='center',shadow=true){
    ctx.textBaseline='middle';ctx.textAlign=align;ctx.font='650 '+size+'px ui-monospace,Menlo,monospace';
    if(shadow){ctx.lineWidth=3/k;ctx.strokeStyle='#081823';ctx.strokeText(t,x,y)}
    ctx.fillStyle=color;ctx.fillText(t,x,y)
  }
  function paint(){
    if(!s||w<40||h<40)return;
    const b=s.board,active=s.ref||s.net,level=s.layer;
    const onNet=n=>s.net?s.net===n:(s.ref&&b.parts[s.ref].pads.some(p=>p[1]&&p[1]===n));
    const inkAt=i=>ink[i===b.layers.length-1?7:i];
    ctx.setTransform(canvas.width/w,0,0,canvas.height/h,0,0);
    ctx.fillStyle='#081725';ctx.globalAlpha=1;ctx.fillRect(0,0,w,h);
    ctx.save();ctx.translate(ox,oy);ctx.scale(k,k);ctx.lineJoin='round';ctx.lineCap='round';
    ctx.beginPath();poly(b.outline);ctx.fillStyle='#122e40';ctx.fill();
    ctx.save();ctx.clip();
    const show=function(j){return level===-1||j===level};
    let step=k<3?25:k<9?10:5;
    ctx.lineWidth=.65/k;ctx.strokeStyle='#234356';ctx.beginPath();
    for(let x=step;x<b.span[0];x+=step){ctx.moveTo(x,0);ctx.lineTo(x,b.span[1])}
    for(let y=step;y<b.span[1];y+=step){ctx.moveTo(0,y);ctx.lineTo(b.span[0],y)}
    ctx.stroke();
    if(s.overlay)s.overlay(ctx,s,k);
    if(s.zones&&!s.overlay)for(let [net,i,rings] of b.zones)if(show(i)){
      const tie=net==='NT630',on=tie?s.ref==='NT630':onNet(net);
      ctx.globalAlpha=tie?.95:on?.65:active?.075:level===-1?.11:.53;
      ctx.fillStyle=on?'#ffca66':inkAt(i);
      ctx.beginPath();for(let a of rings)poly(a);ctx.fill('evenodd')
    }
    if(s.traces)for(let top of (active?[false,true]:[false])){
      for(let [net,i,x,y,u,v,d] of b.tracks)if(show(i)&&!!onNet(net)===top){
        ctx.strokeStyle=top?'#ffce74':inkAt(i);
        ctx.globalAlpha=top?.99:s.overlay?.16:active?(i===0?.22:.14):level===-1?(i===0?.83:.57):.98;
        ctx.lineWidth=Math.max(d,top?1.2/k:.45/k);
        ctx.beginPath();ctx.moveTo(x,y);ctx.lineTo(u,v);ctx.stroke()
      }
    }
    ctx.globalAlpha=1;
    if(s.traces)for(let [n,x,y,d,r] of b.vias){
      ctx.globalAlpha=onNet(n)?1:s.overlay?.20:active?.37:1;
      round(x,y,d,d,d/2,onNet(n)?'#ffedc5':'#87bcd3');round(x,y,r,r,r/2,'#030d17')
    }
    for(let [key,v] of Object.entries(b.parts)){
      const [a,y,u,q]=v.box,own=key===s.ref,over=key===hover;
      let good=s.net&&v.pads.some(p=>p[1]===s.net);
      ctx.globalAlpha=1;
      if(s.labels||own||over||good){
        round((a+u)/2,(y+q)/2,u-a,q-y,.4,own?'rgba(255,194,95,.17)':null,
              own?'#ffcc70':over?'#fff':good?'#f6cf92':s.overlay?'#e7f2ff40':'#b9d2de63',(own||over?2:.75)/k)
      }
      for(let [id,n,x,y,a,q,r,dx,dy,mask] of v.pads){
        if(!dx&&level>0)continue;
        let hot=onNet(n)||own;
        ctx.globalAlpha=hot||over?.99:s.overlay?.32:active?.36:.94;
        if(id)round(x,y,a,q,r,hot?'#ffdf9f':!mask?'#ce755a':id==='1'?'#f1b876':'#d7e5eb');
        if(dx)round(x,y,dx,dy,Math.min(dx,dy)/2,'#03101a');
        if(id&&mask&&k>14&&Math.max(a,q)*k>14&&(hot||over||k>30))
          words(id,x,y,Math.min(10/k,.74*Math.min(a,q)),'#fff')
      }
    }
    ctx.globalAlpha=1;
    let labels=[];
    for(let [key,v] of Object.entries(b.parts)){
      let [x,y,u,q]=v.box;
      let focus=key===s.ref||key===hover;
      let good=s.net&&v.pads.some(p=>p[1]===s.net);
      if(!focus&&!s.labels)continue;
      if(!focus&&!good&&Math.max(u-x,q-y)*k<34)continue;
      let size=Math.min(13,Math.max(10,k*1.35));
      labels.push({key,x:(u+x)/2,y:(y+q)/2,rank:focus?5:good?4:/^(U|J|K|C2[95]|D20)/.test(key)?3:2,
                area:(u-x)*(q-y),width:size*key.length*.62+2,size})
    }
    const placed=[];
    for(let v of labels.sort((a,b)=>b.rank-a.rank||b.area-a.area)){
      if(v.rank<5&&placed.some(z=>Math.abs(v.y-z.y)*k<v.size+2&&Math.abs(v.x-z.x)*k<(v.width+z.width)*.5+2))continue;
      placed.push(v);
      if(active&&v.rank<4)ctx.globalAlpha=.50;
      words(v.key,v.x,v.y,v.size/k,v.rank>3?'#ffda89':'#f1f8fc');ctx.globalAlpha=1
    }
    ctx.restore();
    ctx.beginPath();poly(b.outline);ctx.strokeStyle='#b1d9ee';ctx.lineWidth=1.4/k;ctx.stroke();
    ctx.restore();
    ctx.save();ctx.fillStyle='#071725e6';ctx.fillRect(4,h-23,134,21);
    let length=[.2,.5,1,2,5,10,20,50,100].filter(v=>v*k<71).pop()||.2;
    ctx.fillStyle='#dceaf4';ctx.fillRect(10,h-13,length*k,1.5);
    words(length+' mm',17+length*k,h-12,11,'#e0eef6','left',false);ctx.restore()
  }
  canvas.addEventListener('pointerdown',e=>{
    let [x,y]=point(e);canvas.setPointerCapture(e.pointerId);down={x,y,ox,oy,drag:false}
  });
  canvas.addEventListener('pointermove',e=>{
    if(!s||w<40||h<40)return;
    let [x,y]=point(e);
    if(down){
      if(Math.hypot(x-down.x,y-down.y)>4||down.drag){
        down.drag=true;ox=down.ox+x-down.x;oy=down.oy+y-down.y;request()
      }
      return
    }
    let [a,b]=mm(x,y),hit=near(a,b);
    hover=hit.key||'';locate(a,b,hit);request()
  });
  canvas.addEventListener('pointerup',e=>{
    if(down&&!down.drag)pick(near(...mm(...point(e))));
    down=null
  });
  canvas.addEventListener('pointerleave',()=>{hover='';request()});
  canvas.addEventListener('pointercancel',()=>{down=null});
  canvas.addEventListener('wheel',e=>{
    if(!e.ctrlKey&&!e.metaKey)return;
    e.preventDefault();zoom(Math.exp(-e.deltaY*.008),...point(e))
  },{passive:false});
  canvas.addEventListener('keydown',e=>{
    if(e.key==='+'||e.key==='=')zoom(1.6);
    else if(e.key==='-')zoom(.625);
    else if(e.key==='0')fit();
    else if(e.key.startsWith('Arrow')){
      ox+=e.key==='ArrowRight'?-55:e.key==='ArrowLeft'?55:0;oy+=e.key==='ArrowUp'?55:e.key==='ArrowDown'?-55:0;
      request()
    }else return;
    e.preventDefault()
  });
  new ResizeObserver(resize).observe(canvas);
  return {set(v){s=v;resize();request()},fit,zoom,request}
};
