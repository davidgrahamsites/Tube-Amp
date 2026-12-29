/* Show the same Main cells on every trial. Keep the rear in the front coordinate frame. */
(() => {
  'use strict';
  const {rect: [x0,y0,x1,y1], rows} = window.driveFields;
  const get = id => document.getElementById(id);
  const scale = 16, width = x1-x0, height = y1-y0;
  const select = get('trial'), face = get('face'), readout = get('reading');
  const palette = [[16,27,53],[28,78,127],[10,151,181],[92,205,221],
    [255,222,144],[246,120,65],[178,34,59],[105,9,61]];
  const plots = ['original','option'].map(get);
  const grids = new Map();
  rows.forEach((r,i) => {
    if (i) select.add(new Option(r.label,i));
    for (const side of Object.values(r.sides)) {
      const bin = atob(side.grid);
      if(bin.length !== 2*width*height) throw Error('Drive grid size');
      grids.set(side,Array.from({length:width*height},(_,n) =>
        (bin.charCodeAt(n*2)+256*bin.charCodeAt(n*2+1))/100));
    }
  });
  select.value = '4';
  let x=28, y=25;
  const current = () => [rows[0],rows[Number(select.value)]];
  function color(t) {
    if(!t) return '#f5f6f7';
    const v=Math.max(0,Math.min(6.9999,(t-70)*7/60)), j=Math.floor(v);
    return 'rgb('+palette[j].map((a,k)=>Math.round(a+(v-j)*(palette[j+1][k]-a))).join(',')+')';
  }
  function paint(el,row) {
    const side=row.sides[face.value], grid=grids.get(side);
    const ctx=el.getContext('2d');
    ctx.setTransform(scale,0,0,scale,0,0);
    grid.forEach((t,k) => {
      ctx.fillStyle=color(t);
      ctx.fillRect(k%width,Math.floor(k/width),1,1);
    });
    ctx.translate(-x0,-y0);
    if(get('marks').checked) for(const part of row.items) {
      const [[a,b,d],[u]] = part.pads;
      const isCap=part.ref==='C141', mid=(a+u)/2;
      const w=isCap?26.5:9, h=isCap?13:3.9;
      ctx.strokeStyle='rgba(255,255,255,.89)';
      ctx.lineWidth=.16;
      ctx.setLineDash([.65,.38]);
      ctx.strokeRect(mid-w/2,b-h/2,w,h);
      ctx.setLineDash([]);
      for(const cx of [a,u]) {
        ctx.beginPath(); ctx.arc(cx,b,d/2,0,Math.PI*2);
        ctx.strokeStyle='#12223a'; ctx.lineWidth=.45; ctx.stroke();
        ctx.strokeStyle='#fff'; ctx.lineWidth=.19; ctx.stroke();
      }
      ctx.textAlign='left'; ctx.textBaseline='middle';
      ctx.font='bold 2.65px system-ui';
      const labelX=x<13 && Math.abs(y0+y+.5-b)<5 ? x1-10.35 : x0+.42;
      ctx.fillStyle='#0a1730'; ctx.fillRect(labelX,b-1.86,9.85,3.72);
      ctx.fillStyle='#fff'; ctx.fillText(part.ref,labelX+.58,b);
    }
    ctx.translate(x0+x+.5,y0+y+.5);
    for(const [w,c] of [[.68,'#0a1730'],[.28,'white']]) {
      ctx.lineWidth=w; ctx.strokeStyle=c; ctx.beginPath();
      ctx.moveTo(-2.7,0);ctx.lineTo(-.65,0);ctx.moveTo(.65,0);ctx.lineTo(2.7,0);
      ctx.moveTo(0,-2.7);ctx.lineTo(0,-.65);ctx.moveTo(0,.65);ctx.lineTo(0,2.7);
      ctx.stroke();
    }
  }
  function refresh(){
    const trial=current(), v=trial.map(r=>grids.get(r.sides[face.value])[y*width+x]);
    for(let i=0;i<plots.length;i++) {
      const el=plots[i], row=trial[i], side=row.sides[face.value];
      paint(el,row);
      const f=el.parentElement;
      f.querySelector('.caption').textContent=row.label;
      f.querySelector('.peak').textContent='Face peak '+side.peak.toFixed(2)+' °C';
      const hot=row.items.filter(a=>a.C).sort((a,b)=>b.C-a.C)[0];
      f.querySelector('.body').textContent=hot.ref+' body '+hot.C.toFixed(2)+' °C';
      f.querySelector('.local').textContent=v[i]?v[i].toFixed(2)+' °C':'No board';
      f.querySelector('a').href='evidence/'+row.source;
    }
    const delta=v[0]&&v[1]? (v[1]-v[0]).toFixed(2)+' K change':'No comparison';
    readout.textContent='X '+(x+x0+.5)+' mm · Y '+(y+y0+.5)+' mm · '+delta;
  }
  for(const el of plots){
    el.addEventListener('pointerdown',event=>{
      const r=el.getBoundingClientRect();
      x=Math.max(0,Math.min(width-1,Math.floor((event.clientX-r.left)*width/r.width)));
      y=Math.max(0,Math.min(height-1,Math.floor((event.clientY-r.top)*height/r.height)));
      refresh();
    });
    el.addEventListener('keydown',event=>{
      const step={ArrowUp:[0,-1],ArrowRight:[1,0],ArrowDown:[0,1],ArrowLeft:[-1,0]}[event.key];
      if(!step)return;
      event.preventDefault();
      x=Math.max(0,Math.min(width-1,x+step[0]));
      y=Math.max(0,Math.min(height-1,y+step[1]));
      refresh();
    });
  }
  for(const el of [select,face,get('marks')]) el.addEventListener('change',refresh);
  refresh();
})();
