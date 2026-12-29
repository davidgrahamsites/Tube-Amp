/* Draw the saved results for four resistors and their eight leads. */
(()=>{
  'use strict';
  const d=window.driveLeads,get=id=>document.getElementById(id);
  const controls=['conduct','gauge','lift','contact'].map(get);
  const cases={weak:[15,.5,4,300],base:[50,.55,1,0],strong:[350,.6,1,0]};
  const names=['Target','Restricted'],modes=['target','shielded'],colors=['#126ab2','#aa3c28'];
  const f=(v,n=2)=>v.toFixed(n);
  const mk=(name,attrs,text='')=>{
    const e=document.createElementNS('http://www.w3.org/2000/svg',name);
    for(const [k,v]of Object.entries(attrs))e.setAttribute(k,v);
    e.textContent=text;return e
  };
  const text=(x,y,t,fill='#172e43',anchor='middle')=>mk('text',{x,y,fill,'text-anchor':anchor},t);
  const read=(m,choice)=>m.table.find(q=>q.k.every((v,i)=>choice[i]===v));
  const row=entries=>{
    const tr=document.createElement('tr');
    for(const v of entries){const e=document.createElement('td');e.textContent=v;tr.append(e)}
    return tr
  };
  function plot(models,key,i){
    const points=d.choices[0].map(u=>models.map(m=>read(m,[u,...key.slice(1)]).body[i]));
    const svg=get('lead-plot'),small=svg.getBoundingClientRect().width<510;
    const w=small?320:728,h=small?240:280,top=23,bot=h-35,left=39,right=w-23;
    const x=j=>left+(right-left)*j/4,y=c=>bot-(c-70)/170*(bot-top);
    const marks=[text(7,13,'°C','#334e68','start')];
    for(const t of [80,110,140,170,200,230]){
      marks.push(mk('line',{x1:left,x2:right,y1:y(t),y2:y(t),stroke:'#bfcedb','stroke-width':1}));
      marks.push(text(left-7,y(t)+4,t,'#425d74','end'));
    }
    const focus=d.choices[0].indexOf(key[0]);
    marks.push(mk('line',{x1:x(focus),x2:x(focus),y1:top-5,y2:bot,stroke:'#657c90','stroke-dasharray':'4 4'}));
    d.choices[0].forEach((v,j)=>marks.push(text(x(j),bot+21,v)));
    for(let k of [1,0]){
      const list=points.map((pair,j)=>[x(j),y(pair[k])]);
      marks.push(mk('polyline',{points:list.map(p=>p.join(',')).join(' '),fill:'none',stroke:colors[k],
        'stroke-width':2.8,'stroke-linejoin':'round','stroke-dasharray':k?'7 3':'none'}));
      for(const [j,[a,b]]of list.entries()){
        const r=j===focus?5.4:3.8;
        marks.push(mk('circle',{cx:a,cy:b,r,stroke:colors[k],'stroke-width':2.5,fill:'#fff'}));
        if(j===focus)marks.push(mk('circle',{cx:a,cy:b,r:2.7,fill:colors[k]}));
      }
    }
    svg.setAttribute('viewBox','0 0 '+w+' '+h);
    svg.replaceChildren(...marks);
    svg.setAttribute('aria-label',d.names[i]+' body temperature. '+points.map((row,j)=>d.choices[0][j]+' W/m K, '+row.map(v=>f(v)).join(' and ')+' degrees C').join('. '));
    get('plot-data').replaceChildren(...points.map((a,j)=>row([d.choices[0][j],...a.map(v=>f(v))])))
  }
  function update(){
    const i=d.names.indexOf(get('subject').value),key=controls.map(x=>Number(x.value)),grid=Number(get('size').value);
    const models=modes.map(mode=>d.models.find(m=>m.mode===mode && m.h===grid));
    const all=models.map(m=>read(m,key));
    get('name').textContent=d.names[i]+' body · '+grid+' mm grid';
    get('conductance').textContent=f(all[0].g*1000,3)+' mW/K per lead';
    const table=[];
    for(const [k,q] of all.entries()){
      const mode=modes[k],ref=d.names[i],flow=q.lead.slice(i*2,i*2+2);
      const total=flow.reduce((u,v)=>u+v);
      get(mode+'-body').textContent=f(q.body[i])+' °C';
      get(mode+'-pad').textContent='Contacts '+q.pads.slice(2*i,2*i+2).map(v=>f(v)).join(' / ')+' °C';
      get(mode+'-heat').textContent='Through both leads '+f(total*1000,1)+' mW';
      get(mode+'-film').textContent='C141 body estimate '+f(q.film)+' °C';
      get(mode+'-file').href='evidence/'+models[k].file;
      get(mode+'-file').textContent=names[k]+' calculation';
      if(k===0)get('electrical').textContent='Electrical heat '+f(models[k].power[ref]*1000,2)+' mW';
    }
    for(const [j,ref]of d.names.entries()){
      const r=row([ref,...all.map(q=>f(q.body[j])),...all.map(q=>f(1000*(q.lead[2*j]+q.lead[2*j+1]),1))]);
      if(j===i)r.className='current';
      table.push(r)
    }
    get('lead-table').replaceChildren(...table);
    plot(models,key,i);
    get('lead-view').dataset.state=[grid,d.names[i],...key].join('/');
  }
  for(const [j,select]of controls.entries()){
    for(const v of d.choices[j])select.add(new Option(j===1?f(v):String(v),v));
    select.addEventListener('change',update)
  }
  for(const n of d.names)get('subject').add(new Option(n,n));
  get('subject').value='R145';
  for(const el of [get('subject'),get('size')])el.addEventListener('change',update);
  const select=key=>{controls.forEach((el,j)=>el.value=cases[key][j]);update()};
  for(const key in cases)get(key).addEventListener('click',()=>select(key));
  window.addEventListener('resize',update);
  select('base');
})();
