/* Keep a complete section index for each operating point. All positions appear once. */
'use strict';
window.B1circuits=(()=>{
  let last='',fn;
  const db=window.B1_HEAT;
  const titles={main:'Main',power:'Power and Control',reverb:'Reverb'};
  const $=x=>document.getElementById(x);
  const kelvin=x=>fn.val(Math.max(0,x),x>=1?2:3)+' K';
  function connect(api){
    fn=api;
    $('section-search').oninput=filter;
    $('section-sort').onchange=()=>{last='';fn.draw()};
    $('section-table').onclick=e=>{
      const btn=e.target.closest('button[data-scan]');
      if(!btn)return;
      const key=btn.dataset.scan,tag=db.influence.items[key].tag;
      if(fn.S.tag!==tag)fn.switchTo(tag,key);
      fn.choose(key,'',true);
      $('inspection').scrollIntoView({block:'start'})
    }
  }
  function filter(){
    const search=$('section-search').value.toLowerCase().trim().split(/\s+/);
    let n=0;
    $('section-table').querySelectorAll('tbody tr').forEach(row=>{
      row.hidden=!search.every(term=>row.dataset.key.includes(term));
      if(!row.hidden)n++
    });
    $('section-count').textContent=n+' of '+Object.keys(db.circuits).length+' sections'
  }
  function section(id,g,row){
    const calc=g.refs.map(k=>[k,row.parts[k]]),n=calc.length;
    const open=calc.filter(([,p])=>['open','excluded'].includes(p.type)).map(([k])=>k);
    const high=[...calc].sort((a,b)=>b[1].peak_C-a[1].peak_C)[0];
    const used=calc.filter(([,p])=>p.W>0).sort((a,b)=>b[1].W-a[1].W);
    const sum=used.reduce((s,[,p])=>s+p.W,0);
    return {id,g,n,open,sum,high,source:used[0]}
  }
  function make(key,row,shift,on){
    $('section-panel').hidden=!on;
    const token=[key,shift,$('section-sort').value].join('/');
    if(!on||last===token)return;
    last=token;
    const {clean,quantity,val}=fn;
    const btn=(k,label)=>'<button type="button" data-scan="'+clean(k)+'">'+clean(label||k)+'</button>';
    const all=Object.entries(db.circuits).map(([id,g])=>section(id,g,row));
    if($('section-sort').value==='watts')all.sort((a,b)=>b.sum-a.sum);
    if($('section-sort').value==='pad')all.sort((a,b)=>b.high[1].peak_C-a.high[1].peak_C);
    const value=all.reduce((z,o)=>z+o.sum,0);
    const cu=Object.values(row.totals).reduce((z,v)=>z+v.copper,0);
    if(Math.abs(value+cu-row.loss)>1.e-6)throw Error('Section heat mismatch');
    const detail=all.map(({id,g,n,open,sum,source,high})=>{
      const [k,q]=high,label=titles[g.board]+' '+g.sheet+' · '+g.title;
      const search=clean((label+' '+g.refs.join(' ')).toLowerCase());
      const desc='<details><summary>'+clean(label)+'</summary><div>'+g.refs.map(t=>btn(t)).join(' ')+'</div></details>';
      const span=open.length?'<details><summary>'+open.length+'</summary>'+open.map(t=>btn(t)).join(' ')+'</details>':'0';
      return '<tr data-key="'+search+'"><td>'+desc+'</td><td>'+n+'</td><td>'+quantity(sum)+'</td><td>'+
        (source?btn(source[0],source[0]+' · '+quantity(source[1].W)):'—')+'</td><td>'+
        btn(k,k+' · '+val(q.peak_C+shift,1)+' °C')+'</td><td>'+span+'</td></tr>'
    }).join('');
    $('section-caption').textContent=row.title+' · '+quantity(value)+' in components and '+quantity(cu)+' in assigned copper paths';
    $('section-open').textContent=row.fault?'Excluded':'Open';
    $('section-rows').innerHTML=detail;
    filter()
  }
  function incoming(row,k,box){
    const record=db.sources?.[row]?.[k];
    if(!record)return '';
    const {badge}=fn;
    let html='<div class="origin"><b>What heats the pads</b>';
    html+=box([['This part',kelvin(record.self_K)],['Same board, other parts',kelvin(record.same_board_K)],
      ['Parts on other boards',kelvin(record.other_board_K)],['All copper paths',kelvin(record.copper_K)]]);
    html+='<small>Largest other sources</small><p>'+record.other_sources.map(([r,t])=>badge('jump',r,r+' · '+kelvin(t))).join(' ')+'</p>';
    html+='<details><summary>Test the open losses</summary><p>Add 1 mW at each open position. Deposit all of it at the pads. This adds '+
      kelvin(record.open_at_1mW_K)+' at this pad group. The open source with the most effect is '+
      badge('jump',record.open_peak)+' at '+fn.val(record.open_peak_K_W,2)+' K/W.</p><p>This sensitivity test is separate from the map.</p></details></div>';
    return html
  }
  return {connect,make,incoming}
})();
