/* Draw the signed, all-layer heat flow on top of either surface. Keep the same board coordinates. */
'use strict';
window.B1flow=(()=>{
  function at(field,x,y){
    const i=Math.floor(x/field.tile_mm),j=Math.floor(y/field.tile_mm);
    if(i<0||j<0||i>=field.w||j>=field.h)return null;
    return field.rows[j*field.w+i]
  }
  function arrow(ctx,x,y,a,b,max,pitch,scale){
    let r=Math.hypot(a,b);
    if(!max||r<.0125*max)return;
    const z=Math.min(1,r/max);
    const length=Math.min(20/scale,pitch*.66)*(.42+.58*Math.sqrt(z));
    const head=Math.min(length*.42,6/scale);
    ctx.save();
    ctx.translate(x,y);
    ctx.rotate(Math.atan2(b,a));
    ctx.beginPath();
    ctx.moveTo(-length*.5,0);ctx.lineTo(length*.5,0);
    for(const side of [1,-1]){
      ctx.moveTo(length*.5-head,side*head*.57);ctx.lineTo(length*.5,0)
    }
    ctx.globalAlpha=.38+.62*Math.sqrt(z);
    ctx.strokeStyle='#081d34';ctx.lineWidth=3.2/scale;ctx.stroke();
    ctx.strokeStyle='#ffffff';ctx.lineWidth=1.45/scale;ctx.stroke();
    ctx.restore()
  }
  function decorate(z,field){
    const draw=z.draw;
    return Object.assign({},z,{draw(g,s,k){
      draw(g,s,k);
      const pitch=field.tile_mm,step=Math.max(1,Math.ceil(28/(pitch*k)));
      const [w,h]=s.board.span;
      g.save();
      g.lineCap='round';g.lineJoin='round';
      for(let j=0;j<field.h;j+=step)for(let i=0;i<field.w;i+=step){
        let item=null,best=0;
        for(let y=j;y<Math.min(j+step,field.h);y++)for(let x=i;x<Math.min(i+step,field.w);x++){
          const [a,b]=field.rows[field.w*y+x],r=Math.hypot(a,b);
          if(r<=best)continue;
          const u=Math.min(w,(x+1)*pitch),v=Math.min(h,(y+1)*pitch);
          item=[(x*pitch+u)/2,(y*pitch+v)/2,a,b];
          best=r
        }
        if(item)arrow(g,...item,field.peak_W,pitch*step,k)
      }
      g.restore()
    }})
  }
  function hint(grid,x,y,fmt){
    const r=at(grid,x,y);
    if(!r)return '';
    const [a,b,d]=r;
    return ' · '+(a<0?'← ':'→ ')+fmt(Math.abs(a))+' · '+(b<0?'↑ ':'↓ ')+fmt(Math.abs(b))+
         ' · '+(d>=0?'out ':'in ')+fmt(Math.abs(d))
  }
  function copper(z,extra){
    const paint=z.draw;
    return Object.assign({},z,{draw(ctx,s,k){
      paint(ctx,s,k);
      ctx.save();
      ctx.lineJoin='round';
      for(const [layer,obj] of Object.entries(extra)){
        if(s.board.layers[obj.layer]!==layer)throw Error('Heat trial layer changed');
        if(s.layer!==-1&&s.layer!==obj.layer)continue;
        ctx.beginPath();
        for(const shape of obj.outlines_mm)for(const ring of shape){
          ring.forEach(([x,y],i)=>i?ctx.lineTo(x,y):ctx.moveTo(x,y));
          ctx.closePath()
        }
        ctx.strokeStyle='#09324d';ctx.lineWidth=3/k;ctx.stroke();
        ctx.strokeStyle='#65f5ff';ctx.lineWidth=1.5/k;
        ctx.setLineDash([4/k,2/k]);ctx.stroke();ctx.setLineDash([])
      }
      ctx.restore()
    }})
  }
  return {decorate,at,hint,copper}
})();
