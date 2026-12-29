/* Cross-link the two cooling maps and the circuit list without changing the source loads. */
(() => {
  'use strict';
  const $=id=>document.getElementById(id), map=window.reviewSet, data=window.sheetHeat;
  const pick=$('sheet-load'),base=$('sheet-base'),order=$('sheet-order'),query=$('sheet-find');
  if(data.release||data.hardware_verified||data.pilot||data.inputs['review-device-inputs.json']!==map.sources.parts)throw Error('Check the circuit inputs');
  for(const sel of [pick,base])sel.replaceChildren(...map.signalOrder.map(k=>new Option(map.signals[k],k)));
  const tags=Object.entries(data.groups);
  for(const k of map.signalOrder){
    const r=data.loads[k];
    for(const mode of ['target','shielded']){
      const a=map.records.find(x=>x.fields&&x.mode===mode&&x.signal===k);
      if(!a || a.receipt!==r.sources[mode])throw Error('The two heat records do not match');
    }
  }
  function watts(v,sign=false){
    if(v===null)return '—';
    const m=Math.abs(v);
    if(m<1e-12)return m?(v<0?'−':'')+'<1 pW':'0 W';
    const [scale,unit]=m>=1?[1,'W']:m>=.001?[1e3,'mW']:m>=.000001?[1e6,'µW']:m>=1e-9?[1e9,'nW']:[1e12,'pW'];
    return (v<0?'−':sign&&v>0?'+':'')+Number((m*scale).toPrecision(4))+' '+unit;
  }
  const unit=(n)=>n.toFixed(1)+' °C';
  function create(tag,label,under){
    const e=document.createElement(tag);
    if(label!=null)e.textContent=label;
    under.append(e);
    return e;
  }
  function part(cell,row,ref,title){
    if(!ref){cell.textContent='—';return}
    const button=create('button',title,cell);
    button.type='button';
    button.dataset.part=ref;
    button.dataset.board=row.g.board;
    button.setAttribute('aria-label','Show '+ref+' · '+title+' on '+map.boards[row.g.board].name);
  }
  function rows(){
    const a=data.loads[pick.value],b=data.loads[base.value],key=order.value;
    const terms=query.value.toLowerCase().trim().split(/\s+/);
    const items=tags.map(([id,g])=>{
      const p=a.sections[id],q=b.sections[id];
      const delta=p.W==null||q.W==null?null:p.W-q.W;
      const score={delta:Math.abs(delta??0),open:p.unknown.length,W:p.W??-1,...p.peak_C,sheet:0};
      const text=[id,map.boards[g.board].name,g.title,g.sheet,...g.refs].join(' ').toLowerCase();
      return {id,g,p,delta,sort:score[key],text};
    }).filter(x=>terms.every(t=>x.text.includes(t))).sort((x,y)=>y.sort-x.sort||x.id.localeCompare(y.id));
    const root=$('sheet-rows'),fragment=document.createDocumentFragment();
    for(const row of items){
      const {g,p}=row;
      const tr=create('tr',null,fragment);tr.dataset.id=row.id;
      const h=create('th',g.title,tr);h.scope='row';
      create('small',map.boards[g.board].name+' · '+g.sheet+' · '+g.refs.length+' locations',h);
      const value=create('td',watts(p.W),tr);
      value.title=p.assigned+' assigned locations';
      const change=create('td',watts(row.delta,true),tr);
      change.dataset.step=row.delta==null?'none':row.delta>0?'up':row.delta<0?'down':'same';
      part(create('td',null,tr),row,p.source,p.source);
      for(const mode of ['target','shielded']){
        const key=p.hot[mode];
        part(create('td',null,tr),row,key,key+' · '+unit(p.peak_C[mode]));
      }
      const pending=create('td',null,tr);
      if(p.unknown.length){part(pending,row,p.unknown[0],String(p.unknown.length));pending.title=p.unknown.join(', ')}
      else pending.textContent='0';
      const labels=['Part loss','Change','Top source','Target pad','Restricted pad','Unknown losses'];
      Array.from(tr.cells).slice(1).forEach((td,i)=>{td.dataset.title=labels[i]});
    }
    root.replaceChildren(fragment);
    const box=$('sheet-summary');box.replaceChildren();
    create('strong',items.length+' of '+tags.length+' circuit sections',box);
    create('span','All boards · '+watts(a.assigned_W)+' assigned · '+watts(a.assigned_W-b.assigned_W,true)+' change · '+a.pending+' unknown',box);
    if(!items.length)create('span','Clear the search to show all sections.',box);
    root.dataset.load=pick.value;
    root.closest('.sheet-scroll').scrollTop=0;
  }
  function switchLoad(){
    $('load').value=pick.value;
    $('load').dispatchEvent(new Event('change'));
  }
  function example(a,b){pick.value=a;base.value=b;query.value='';order.value='delta';switchLoad()}
  pick.value=$('load').value;base.value='325-quiet-64';
  pick.addEventListener('change',switchLoad);
  $('load').addEventListener('change',()=>{pick.value=$('load').value;rows()});
  $('sheet-drive').addEventListener('click',()=>example('325-drive-64','325-quiet-64'));
  $('sheet-idle').addEventListener('click',()=>example('102-quiet-64','0-quiet-64'));
  for(const e of [order,base])e.addEventListener('change',rows);
  query.addEventListener('input',rows);
  $('sheet-rows').addEventListener('click',ev=>{
    const button=ev.target.closest('button[data-part]');
    if(!button)return;
    const {board,part}=button.dataset;
    if($('board').value!==board){
      $('board').value=board;
      $('board').dispatchEvent(new Event('change'));
    }
    $('ref').value=part;
    $('ref').dispatchEvent(new Event('change'));
    $('ref').focus({preventScroll:true});
    $('review').scrollIntoView({block:'start'});
  });
  rows();
})();
