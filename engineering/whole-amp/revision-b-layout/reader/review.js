/* Compare signed heat flow through the board with temperature at one copper face. */
(() => {
  'use strict';
  const data=window.reviewSet, colors=window.B1colors, get=id=>document.getElementById(id);
  const $board=get('board'), $face=get('face'), $load=get('load'), $part=get('ref');
  const $arrows=get('arrows'), $zoom=get('zoom'), $parts=get('parts');
  const names=['target','shielded'], defaults={main:'R145',power:'C30',reverb:'U12'};
  const cache=new WeakMap(), maps=[];
  const clamp=(v,a,b)=>Math.min(Math.max(v,a),b), label=v=>v.toFixed(2)+' °C';
  let cursor=[],center=[],area=[],counter=0,refs=[];
  const options=(input,values)=>input.replaceChildren(...Object.entries(values).map(([key,text])=>new Option(text,key)));
  const matching=(mode)=>data.records.find(q=>q.fields && q.mode===mode&&q.signal===$load.value);
  function chooseBoard(){
    const b=data.boards[$board.value];
    refs=Object.keys(b.parts).sort((a,c)=>a.localeCompare(c,'en',{numeric:true}));
    options($part,Object.fromEntries(refs.map(r=>[r,r+' · '+b.parts[r].value])));
    $part.value=defaults[$board.value];
    snap();update()
  }
  function snap(){
    const subject=data.boards[$board.value].parts[$part.value], [x,y]=subject.pins[0];
    const [a,b,c,d]=subject.box;
    center=[(a+c)/2,(b+d)/2];cursor=[x,y]
  }
  const upper=board=>board==='power'?130:106;
  async function unpack(q){
    const bytes=Uint8Array.from(atob(q.raw),ch=>ch.charCodeAt(0));
    const stream=new Blob([bytes]).stream().pipeThrough(new DecompressionStream('deflate'));
    const raw=new DataView(await new Response(stream).arrayBuffer());
    if(raw.byteLength!==2*q.h*q.w)throw Error('Incomplete heat field');
    return raw
  }
  async function decode(q,board){
    if(cache.has(q))return cache.get(q);
    const [raw,prior]=await Promise.all([unpack(q),q.origin?unpack(q.origin):null]);
    if(prior&&(q.w!==q.origin.w||q.h!==q.origin.h))throw Error('Two heat grids have different dimensions');
    const a=new Float32Array(q.h*q.w);
    let peak=0;
    for(let i=0;i<a.length;i++){
      let v=raw.getUint16(i*2,true);
      if(prior)v=(v+prior.getUint16(i*2,true))&65535;
      if(v===65535){a[i]=NaN;continue}
      a[i]=v/100;peak=Math.max(peak,a[i])
    }
    if(Math.abs(peak-q.peak)>.0051)throw Error('Face peak differs from the thermal record');
    const field={a,w:q.w,h:q.h,pitch:.5,peak:q.peak,xy:q.xy};
    const view=colors.canvas(field,70,upper(board));
    cache.set(q,view);
    return view
  }
  function crop(){
    const {w,h}=maps[0].q,W=w/2,H=h/2;
    const width=$zoom.checked?Math.min(W,Math.max(55,W*.27)):W;
    const height=$zoom.checked?Math.min(H,width*.59):H;
    area=[clamp(center[0]-width/2,0,W-width),clamp(center[1]-height/2,0,H-height),width,height];
    cursor=cursor.map((x,j)=>clamp(x,area[j],area[j]+area[j+2]-.001))
  }
  function vectors(g,m,z){
    const t=m.flow,pitch=t.tile_mm,[x0,y0,w,h]=area;
    const stride=Math.max(1,Math.ceil(21/(pitch*z))), selected=new Map();
    const scale=Math.min(stride,Math.max(1,17/(pitch*z)));
    for(let j=0;j<t.rows.length;j++){
      let [vx,vy]=t.rows[j], norm=Math.hypot(vx,vy);
      if(!norm||norm<t.peak_W*.02)continue;
      const x=((j%t.w)+.5)*pitch,y=(Math.floor(j/t.w)+.5)*pitch;
      if(x<x0||y<y0||x>x0+w||y>y0+h)continue;
      if(m.view.point(x,y)===null)continue;
      const key=Math.floor((j%t.w)/stride)+t.w*Math.floor(j/t.w/stride);
      if(!selected.has(key)||norm>selected.get(key).norm)selected.set(key,{x,y,vx,vy,norm})
    }
    for(const {x,y,vx,vy,norm} of selected.values()){
      const len=pitch*scale*(.24+.58*Math.sqrt(norm/t.peak_W)),tip=len*.26;
      g.save();g.translate(x,y);g.rotate(Math.atan2(vy,vx));
      g.beginPath();g.moveTo(-len/2,0);g.lineTo(len/2,0);
      g.lineTo(len/2-tip,-tip*.62);g.moveTo(len/2,0);g.lineTo(len/2-tip,tip*.62);
      g.lineJoin=g.lineCap='round';g.strokeStyle='rgba(2,16,36,.7)';g.lineWidth=2.9/z;g.stroke();
      g.strokeStyle='rgba(250,253,255,.94)';g.lineWidth=1.23/z;g.stroke();g.restore()
    }
  }
  function paint(m){
    const [x,y,w,h]=area, c=m.c, rect=c.getBoundingClientRect(), g=c.getContext('2d');
    const resolution=Math.max(2,window.devicePixelRatio||1), width=Math.max(240,rect.width);
    const z=width/w;
    c.width=Math.round(width*resolution);c.height=Math.round(h*z*resolution);
    g.setTransform(c.width/w,0,0,c.height/h,-x*c.width/w,-y*c.height/h);
    m.view.draw(g,1,z);
    if($arrows.checked)vectors(g,m,z);
    if($parts.checked){
      g.strokeStyle='rgba(252,254,255,.45)';g.lineWidth=.75/z;
      for(const ref of refs){
        const [a,b,i,j]=m.board.parts[ref].box;
        if(i<x||a>x+w||j<y||b>y+h)continue;
        g.strokeRect(a,b,i-a,j-b)
      }
    }
    for(const [a,b,r]of m.board.openings){
      g.strokeStyle='#fff';g.lineWidth=1/z;
      g.beginPath();g.arc(a,b,r,0,2*Math.PI);g.stroke()
    }
    const item=m.board.parts[$part.value],[left,top,right,bottom]=item.box;
    for(const [stroke,pen]of [['#122337',3.4],['#fff',1.4]]){
      g.strokeStyle=stroke;g.lineWidth=pen/z;
      g.strokeRect(left,top,right-left,bottom-top);
      g.beginPath();
      const [a,b]=cursor,dl=9/z;
      g.moveTo(a-dl,b);g.lineTo(a+dl,b);g.moveTo(a,b-dl);g.lineTo(a,b+dl);g.stroke()
    }
    if($zoom.checked){
      g.font='bold '+(12/z)+'px system-ui';
      const ref=$part.value, pad=4/z, high=19/z, length=g.measureText(ref).width+2*pad;
      const a=clamp(left,x+pad,x+w-length-pad),b=top-high>y+pad?top-high-.35:clamp(bottom+.45,y+pad,y+h-high-pad);
      g.fillStyle='#102c43';g.fillRect(a,b,length,high);g.fillStyle='#fff';g.fillText(ref,a+pad,b+high*.72)
    }
  }
  function position(){
    if(maps.length!==2)return;
    const [x,y]=cursor,notes=[];
    for(const m of maps){
      paint(m);
      const temp=m.view.point(x,y), t=m.flow;
      const index=Math.floor(y/t.tile_mm)*t.w+Math.floor(x/t.tile_mm);
      const [vx,vy,loss]=t.rows[index];
      const word=temp===null?'No board':label(temp);
      const fmt=v=>Math.abs(v)<.000005?'0.00':(v*1000).toFixed(2);
      notes.push(m.name+' '+word);
      get(m.mode+'-vector').textContent=temp===null?'No board at the cursor.':
        'Right '+fmt(vx)+' mW · Down '+fmt(vy)+' mW · Net outward '+fmt(loss)+' mW';
    }
    get('probe').textContent='X '+x.toFixed(2)+' mm · Y '+y.toFixed(2)+' mm   |   '+notes.join('   |   ')
  }
  const rate=(value,unit)=>{
    if(value===0)return '0 '+unit;
    if(value>=1)return value.toFixed(3)+' '+unit;
    const steps=[[1e3,'m'],[1e6,'µ'],[1e9,'n'],[1e12,'p']];
    for(const [f,p] of steps)if(value*f>=1)return Number((value*f).toPrecision(4))+' '+p+unit;
    return '<1 p'+unit
  };
  const types={wave:'Waveform',bias:'Bias estimate',supply:'Supply model',trial:'Trial value',pair:'Split pair',
    open:'Loss unknown',inactive:'Inactive in this case',equivalent:'Equivalent model',copper:'Return copper'};
  function displayPower(ref){
    const rows=data.loss[$load.value],q=rows[ref],load=maps[0].record.speaker;
    const items=refs.map(k=>rows[k]), total=items.reduce((s,a)=>s+(a.W??0),0);
    const missing=items.filter(v=>v.type==='open').length;
    get('source-kind').textContent=types[q.type];
    get('source-kind').dataset.kind=q.type;
    get('source-loss').textContent=q.W===null?(q.type==='open'?'Open':'In copper') : rate(q.W,'W');
    get('source-current').textContent=q.A===null?'—':rate(q.A,'A');
    get('source-note').textContent=q.note;
    get('board-loss').textContent=rate(total,'W')+' · '+missing+' open';
    const watts=v=>v<.001?rate(v,'W'):v.toFixed(2)+' W';
    get('loadnote').textContent='8 Ω load · '+watts(load.resistor_W)+' total · '+watts(load.fundamental_W)+' fundamental';
    get('loadnote').dataset.high=String(load.resistor_W>26);
    get('next-open').disabled=!missing;
  }
  function describe(){
    const part=$part.value, id=$board.value, board=data.boards[id], subj=board.parts[part];
    get('selected').textContent=part+' · '+subj.value+' · '+subj.mpn;
    get('boardfile').href=board.board;
    for(const m of maps){
      const r=m.record,info=r.boards[id],pad=r.lands[part],node=r.body[part];
      get(m.mode+'-peak').textContent='Face peak '+label(m.q.peak);
      get(m.mode+'-cap').textContent='Board peak '+label(info.peak_C)+' · Copper loss '+(1000*r.copper[id]).toFixed(3)+' mW';
      let note='Hot pad '+label(pad.peak_C)+' · Pad mean '+label(pad.mean_C);
      if(node!=null)note+=' · Body '+label(node);
      else if(part==='C141')note+=' · Film estimate '+label(r.film);
      else if(r.junctions[part]!=null)note+=' · Junction '+label(r.junctions[part]);
      get(m.mode+'-part').textContent=note;
      get(m.mode+'-file').href=r.link||'evidence/'+r.file;
      const cells=info.layers.map((v,i)=>[i+1,v.peak_C,v.mean_C,r.flows[id].gap_to_next_foil[i]]);
      m.layers=cells
    }
    get('layers').replaceChildren(...maps[0].layers.map(([num,hot,avg,gap],j)=>{
      const [,other,mean,next]=maps[1].layers[j];
      const layer=num===1?'Front':num===maps[0].layers.length?'Back':'Inner '+j;
      const down=q=>q?(1000*q.net_W).toFixed(2):'—';
      const tr=document.createElement('tr');
      for(const value of [layer,hot.toFixed(2),other.toFixed(2),down(gap),down(next)]){
        const td=document.createElement('td');td.textContent=value;tr.append(td)
      }
      return tr
    }));
    displayPower(part);
    get('legend').style.background=maps[0].view.ramp;
    document.querySelectorAll('.graduations span').forEach((el,j)=>{
      el.textContent=(70+j*(upper(id)-70)/6)+(j===0||j===6?' °C':'')
    });
    get('updated').textContent='Two 0.5 mm models · '+refs.length+' parts with pads on this board';
    get('review').dispatchEvent(new CustomEvent('heat-part',{detail:{board:id,part,signal:$load.value}}))
  }
  async function update(){
    const serial=++counter, key=$board.value, side=$face.value;
    get('updated').textContent='Loading the two temperature fields…';maps.length=0;
    try{
      const next=await Promise.all(names.map(async (mode,i)=>{
        const r=matching(mode),q=r.fields[key][side];
        return {c:get(mode+'-map'),record:r,name:i?'Restricted':'Target',mode,
          flow:r.flows[key],board:data.boards[key],q,view:await decode(q,key)}
      }));
      if(serial!==counter)return;
      maps.push(...next);crop();describe();position();
      get('review').dataset.ready=[key,$load.value,side].join('/')
    }catch(e){
      if(serial===counter)get('updated').textContent='Cannot open the heat field. '+e.message;
      throw e
    }
  }
  options($board,Object.fromEntries(Object.entries(data.boards).map(([tag,b])=>[tag,b.name])));
  $load.replaceChildren(...data.signalOrder.map(k=>new Option(data.signals[k],k)));
  function jump(select){
    const a=data.loss[$load.value], key=select(a);
    if(!key)return;
    $part.value=key;
    $part.dispatchEvent(new Event('change'));
  }
  get('next-open').addEventListener('click',()=>jump(a=>{
    const i=refs.indexOf($part.value)+1;
    return [...refs.slice(i),...refs.slice(0,i)].find(k=>a[k].type==='open')
  }));
  get('largest').addEventListener('click',()=>jump(a=>refs.reduce((x,y)=>(a[y].W??-1)>(a[x].W??-1)?y:x)));
  $board.value=data.startBoard||'main';$load.value='325-drive-64';
  $board.addEventListener('change',chooseBoard);
  for(const el of [$load,$face])el.addEventListener('change',update);
  $part.addEventListener('change',()=>{snap();if(maps.length){crop();describe();position()}});
  for(const el of [$arrows,$zoom,$parts])el.addEventListener('change',()=>{if(maps.length){crop();position()}});
  for(const mode of names){
    const canvas=get(mode+'-map');
    get(mode+'-hot').addEventListener('click',()=>{
      const m=maps.find(v=>v.mode===mode);if(!m)return;
      cursor=m.q.xy.slice();center=cursor.slice();crop();position()
    });
    canvas.addEventListener('pointerdown',e=>{
      if(!maps.length)return;
      const r=canvas.getBoundingClientRect(), [x,y,w,h]=area;
      cursor=[x+w*clamp((e.clientX-r.x)/r.width,0,.99999),y+h*clamp((e.clientY-r.y)/r.height,0,.99999)];
      position()
    });
    canvas.addEventListener('keydown',e=>{
      const move={ArrowLeft:[-1,0],ArrowRight:[1,0],ArrowUp:[0,-1],ArrowDown:[0,1]}[e.key];
      if(!move||!maps.length)return;
      e.preventDefault();cursor=cursor.map((v,k)=>clamp(v+(e.shiftKey?5:.5)*move[k],area[k],area[k]+area[k+2]-.001));position()
    })
  }
  get('home').addEventListener('click',()=>{snap();if(maps.length){crop();position()}});
  window.addEventListener('resize',position);
  chooseBoard()
})();
