'use strict';
const data=window.Fitted;
const select=id=>document.getElementById(id);
const catalog=new Map(data.stock.map(v=>[v.mpn,v]));
const details=select('detail');
function fill(){
 const text=select('query').value.trim().toLowerCase();
 const board=select('filter').value;
 const changed=select('only').checked;
 const list=data.positions.filter(v=>(!board||board===v.board)&&(!changed||v.value!==v.prior_value||v.package!==v.prior_package||v.mpn!==v.prior_mpn||v.kind==='external')&&[v.ref,v.board,v.value,v.mpn,v.package,v.review].join(' ').toLowerCase().includes(text));
 select('hits').textContent=list.length+' of 449 positions';
 const box=select('matches');box.replaceChildren();
 for(const v of list){
   const tr=document.createElement('tr');
   for(const t of [v.board,v.ref,v.value,v.mpn||v.kind,v.review]){
     const td=document.createElement('td');td.textContent=t;tr.appendChild(td);
   }
   const button=document.createElement('button');button.type='button';button.textContent=v.ref;
   button.addEventListener('click',()=>show(v));tr.children[1].replaceChildren(button);
   box.appendChild(tr);
 }
 if(list.length)show(list[0]);else details.textContent='No match. Clear the board or part filter.';
}
function show(v){
 const p=catalog.get(v.mpn);
 const pin=data.pins.filter(q=>q.board===v.board&&q.header===v.ref);
 details.replaceChildren();
 const h=document.createElement('h3');h.textContent=v.board+' / '+v.ref+'   '+v.value;details.append(h);
 const write=t=>{const el=document.createElement('p');el.textContent=t;details.append(el)};
 write(v.package+'   •   '+v.review);
 if(v.prior_package!==v.package)write('Earlier footprint   '+(v.prior_package||'Position added'));
 if(p)write('Part   '+v.mpn+'   •   '+p.study_pcs+' in the study   •   '+(p.code||'Catalog code open')+(p.checked?'   •   '+p.stock_snapshot+' listed on '+p.checked:''));
 if(pin.length){
   write('Mate   '+pin[0].mate+'   •   '+pin[0].terminal);
   write(pin.map(q=>q.pin+'   '+q.net+' → '+q.far_end).join('\n'));
   if(pin[0].other_possible_headers)write('Check the label before mating. Same family   '+pin[0].other_possible_headers);
 }
}
for(const id of ['query','filter','only'])select(id).addEventListener('input',fill);
function map(){
 const b=select('face').value,diam=Number(select('dia').value);
 select('size').textContent=diam.toFixed(1)+' mm';
 const canvas=select('board'),ctx=canvas.getContext('2d'),edge=data.profiles[b].outline_mm;
 const scale=Math.min((canvas.width-200)/Math.max(...edge.map(p=>p[0])),(canvas.height-120)/Math.max(...edge.map(p=>p[1])));
 ctx.setTransform(1,0,0,1,0,0);ctx.fillStyle='black';ctx.fillRect(0,0,canvas.width,canvas.height);
 const ox=(canvas.width-scale*Math.max(...edge.map(p=>p[0])))/2;
 ctx.translate(ox,60);ctx.beginPath();ctx.strokeStyle='#91cbff';ctx.lineWidth=3;
 for(const [x,y]of edge)ctx.lineTo(x*scale,y*scale);ctx.closePath();ctx.stroke();
 const list=select('room');list.replaceChildren();
 for(const r of data.tools.filter(q=>q.board===b)){
  const x=Number(r.x_mm)*scale,y=Number(r.y_mm)*scale,left=Number(r.radial_room_mm)-diam/2;
  const color=left>0?'#72ddf0':'#ff826c';
  ctx.strokeStyle=color;ctx.beginPath();ctx.arc(x,y,diam/2*scale,0,2*Math.PI);ctx.stroke();
  ctx.fillStyle='white';ctx.font='bold 27px Arial';ctx.textAlign=x>canvas.width*.63?'right':'left';
  ctx.fillText(r.hole,x+(ctx.textAlign==='right'?-38:38),y+9);
  const row=document.createElement('tr');
  for(const item of [r.hole,r.x_mm,r.y_mm,r.nearest_courtyard,left.toFixed(3),left>0?'Clear in plan':'Interference']){
    const cell=document.createElement('td');cell.textContent=item;row.append(cell);
  }
  list.append(row);
 }
}
for(const id of ['face','dia'])select(id).addEventListener('input',map);
select('basket').textContent='CNY '+Number(data.summary.historical_partial_cny).toFixed(2);
select('listed').textContent=data.stock.filter(q=>q.checked).length;
fill();map();
