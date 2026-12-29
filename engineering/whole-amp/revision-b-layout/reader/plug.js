/* Align identical board coordinates. Local readings use the solved cell at the pointer. */
(() => {
  'use strict';
  const {cases,models,rect:[x0,y0,x1,y1]}=window.plugFields;
  const palette=window.B1colors, get=k=>document.getElementById(k);
  const which=get('condition'),face=get('face'),labels=get('boxes'),focus=get('follow');
  const plots=models.map((m,i)=>{
    const node=document.createElement('figure');
    node.innerHTML='<h3></h3><canvas tabindex="0" width="936" height="624"></canvas>'+
      '<figcaption class="readings"><div class="temperature"></div><div class="values"></div><a>Open result</a></figcaption>';
    node.querySelector('h3').textContent=m.name;
    get('plates').append(node);
    const canvas=node.querySelector('canvas');
    canvas.setAttribute('aria-label',m.name+'. Move the temperature probe with arrow keys.');
    return {node,canvas,model:m,index:i};
  });
  cases.forEach((q,i)=>which.add(new Option(q.label,i)));
  const refs=Object.keys(models[0].boxes);
  refs.forEach(k=>focus.add(new Option(k+' pads',k)));
  const celsius=t=>t===null?'No cell':t.toFixed(2)+' °C';
  let x=204,y=39;
  function clamped(a,b,c){return Math.min(c,Math.max(a,b))}
  function configure(){
    const trial=cases[Number(which.value)];
    plots.forEach((p,i)=>{
      const current=trial.layouts[i],source=current.fields[face.value];
      const grid=palette.temperatures(source,trial.step,1,0);
      p.field=palette.canvas(grid,70,140);
      p.record=current;
      p.node.querySelector('a').href='evidence/'+current.file;
      p.node.querySelector('a').title=current.file;
    });
    get('scale').style.background=plots[0].field.ramp;
    probe();
  }
  function line(g,xx,yy,r){
    g.beginPath();
    for(let sign of [-1,1]){
      g.moveTo(xx+sign*1.2,yy);g.lineTo(xx+sign*r,yy);
      g.moveTo(xx,yy+sign*1.2);g.lineTo(xx,yy+sign*r);
    }
    g.strokeStyle='#0c1727';g.lineWidth=1.7;g.stroke();
    g.strokeStyle='#fff';g.lineWidth=.75;g.stroke()
  }
  function draw(p){
    const g=p.canvas.getContext('2d'),s=p.canvas.width/(x1-x0);
    g.setTransform(s,0,0,s,0,0);
    g.clearRect(0,0,x1-x0,y1-y0);
    p.field.draw(g,1,2.3);
    g.translate(-x0,-y0);
    const ref=focus.value;
    for(const [k,[a,b,c,d]] of Object.entries(p.model.boxes)){
      if(!labels.checked && k!==ref)continue;
      const active=k===ref;
      g.strokeStyle=active?'#ffeca4':'rgba(249,253,255,.64)';
      g.lineWidth=active?1.1:.38;
      g.strokeRect(a,b,c-a,d-b);
      if(!active&&!['D3','D4','D5','D6','C29','C30','J1109'].includes(k))continue;
      let cx=(a+c)/2,cy=(b+d)/2;
      g.font='600 5.4px system-ui';
      const len=g.measureText(k).width+3.1;
      cx=clamped(cx,x0+len/2,x1-len/2);
      cy=clamped(cy,y0+3.7,y1-3.7);
      if(k==='C30'||k==='C29')cy=d-4;
      if(active)cy=clamped(b-4,y0+4,y1-4);
      g.fillStyle=active?'#ffeca4':'rgba(5,14,31,.87)';
      g.fillRect(cx-len/2,cy-3.55,len,7.1);
      g.fillStyle=active?'#111e35':'#fff';
      g.textBaseline='middle';g.textAlign='center';g.fillText(k,cx,cy);
    }
    if(ref==='point')line(g,x,y,6.2)
  }
  function probe(){
    const choice=cases[Number(which.value)],h=choice.step;
    x=clamped(Math.floor(x/h)*h+h/2,x0+h/2,x1-h/2);
    y=clamped(Math.floor(y/h)*h+h/2,y0+h/2,y1-h/2);
    const ref=focus.value,custom=ref==='point',surface=ref==='peak';
    const numbers=plots.map(p=>{
      if(custom)return p.field.point(x-x0,y-y0);
      if(surface)return p.record.fields[face.value].peak;
      return p.record.land[ref]
    });
    let title=custom?'Cell center · X '+x.toFixed(2)+' mm · Y '+y.toFixed(2)+' mm':
      surface?'Peak on this face':ref+' · highest pad temperature';
    if(numbers.every(Number.isFinite)){
      const delta=numbers[2]-numbers[1];
      title+='  /  Copper change '+(delta>0?'+':'')+delta.toFixed(2)+' °C'
    }
    get('reading').textContent=title;
    plots.forEach((p,i)=>{
      draw(p);
      p.node.querySelector('.temperature').textContent=celsius(numbers[i]);
      const r=p.record,f=r.fields[face.value];
      const info=['Face peak '+celsius(f.peak),'X '+f.globalXY[0]+' · Y '+f.globalXY[1]+' mm',
         'Board peak '+celsius(r.peak),ref in r.body?ref+' body '+celsius(r.body[ref]):'D5 body '+celsius(r.body.D5)];
      const target=p.node.querySelector('.values');
      target.replaceChildren(...info.map(text=>{const el=document.createElement('span');el.textContent=text;return el}))
    });
  }
  for(const p of plots){
    p.canvas.addEventListener('pointerdown',e=>{
      const q=p.canvas.getBoundingClientRect();
      x=x0+(e.clientX-q.left)/q.width*(x1-x0);y=y0+(e.clientY-q.top)/q.height*(y1-y0);
      focus.value='point';probe()
    });
    p.canvas.addEventListener('keydown',e=>{
      const dir={ArrowUp:[0,-1],ArrowDown:[0,1],ArrowLeft:[-1,0],ArrowRight:[1,0]}[e.key];
      if(!dir)return;
      e.preventDefault();const step=cases[Number(which.value)].step;
      x+=step*dir[0];y+=step*dir[1];focus.value='point';probe()
    })
  }
  [which,face].forEach(n=>n.addEventListener('change',configure));
  [labels,focus].forEach(n=>n.addEventListener('change',probe));
  focus.value='D5';configure()
})();
